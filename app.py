"""
Bug Report Triage Agent - Flask Backend
Enhanced with: solution recommendations, dependency risk scoring,
RAG from historical bugs, batch + single triage, CSV/JSON export.
"""

import json
import re
import io
import csv
import os
import httpx
import pandas as pd
from datetime import datetime
from flask import Flask, jsonify, request, send_file
from flask_cors import CORS

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# ─── App Setup ───────────────────────────────────────────────────────────────
app = Flask(__name__)
CORS(app)

# ─── Data Paths ──────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, '..', 'data')

def load_json(filename):
    path = os.path.join(DATA_DIR, filename)
    with open(path, 'r') as f:
        return json.load(f)

# ─── LLM Setup ───────────────────────────────────────────────────────────────
def get_llm():
    client = httpx.Client(verify=False)
    return ChatOpenAI(
        base_url='https://genailab.tcs.in',
        model="azure_ai/genailab-maas-DeepSeek-V3-0324",
        api_key=os.environ.get("LLM_API_KEY", "sk-eRh-4hoLVISYmhl_mcXG2A"),
        http_client=client,
        temperature=0.1
    )

# ─── Helpers ─────────────────────────────────────────────────────────────────
def clean_and_parse_json(content: str) -> dict | None:
    """Robustly extract JSON from LLM response, stripping markdown / thinking traces."""
    content = re.sub(r'```json\s*', '', content)
    content = re.sub(r'```\s*', '', content)
    content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)

    start = content.find('{')
    end   = content.rfind('}')
    if start != -1 and end != -1:
        try:
            return json.loads(content[start:end + 1])
        except json.JSONDecodeError as e:
            print(f"[WARN] JSON decode error: {e}")
    return None


def compute_dependency_depth(module_id: str, modules: list) -> int:
    """BFS to count total transitive dependencies (proxy for blast radius)."""
    mod_map = {m['id']: m['dependencies'] for m in modules}
    visited = set()
    queue   = list(mod_map.get(module_id, []))
    while queue:
        dep = queue.pop(0)
        if dep not in visited:
            visited.add(dep)
            queue.extend(mod_map.get(dep, []))
    return len(visited)


def find_similar_bugs(bug: dict, history: list, top_k: int = 3) -> list:
    """Simple RAG: match on module_id + keyword overlap in title."""
    same_module = [b for b in history if b.get('module_id') == bug.get('module_id')]
    bug_words   = set(bug.get('title', '').lower().split())

    def score(h):
        h_words = set(h.get('title', '').lower().split())
        return len(bug_words & h_words)

    ranked = sorted(same_module, key=score, reverse=True)
    return ranked[:top_k]


# ─── Core Triage Prompt ──────────────────────────────────────────────────────
TRIAGE_PROMPT = ChatPromptTemplate.from_template("""
You are a Senior Software Engineering Lead performing bug triage.

SYSTEM CONTEXT:
Module Dependency Graph:
{modules}

HISTORICAL SIMILAR BUGS (for pattern recognition):
{similar_bugs}

INCOMING BUG REPORT:
Bug ID      : {bug_id}
Title       : {title}
Description : {desc}
Module      : {module_name} ({module_id})
Dependencies: {deps}
Environment : {env}
OS          : {os}
Affected Users: {users}
User Feedback : {feedback}
Dependency Depth (blast radius): {dep_depth} transitive dependencies

INSTRUCTIONS:
Analyze the above bug and return ONLY a raw JSON object with these exact fields:

1. "summary"        – One crisp developer-facing sentence explaining the root cause.
2. "priority"       – One of: Critical / High / Medium / Low
3. "risk_score"     – Integer 1–100. Factor in: affected users, env (Production=+30, Staging=+15, Dev=+5), dep_depth, severity keywords.
4. "impact_analysis"– 2–3 sentences on downstream effects across dependencies.
5. "suggested_solution" – Concrete, actionable fix steps (3–5 bullet points as a single string separated by \\n). Reference specific technologies, patterns, or config changes relevant to {module_name}.
6. "estimated_effort"   – One of: < 1 day / 1–3 days / 3–7 days / > 1 week
7. "affected_services"  – JSON array of service IDs that could cascade from this bug.

CRITICAL: Return ONLY the JSON object. No markdown. No preamble. No thinking traces.

{{
    "bug_id": "{bug_id}",
    "summary": "...",
    "priority": "...",
    "risk_score": 0,
    "impact_analysis": "...",
    "suggested_solution": "...",
    "estimated_effort": "...",
    "affected_services": []
}}
""")


def triage_single_bug(bug: dict, modules: list, history: list, llm) -> dict:
    """Run the triage chain for one bug. Returns enriched dict or error dict."""
    similar   = find_similar_bugs(bug, history)
    dep_depth = compute_dependency_depth(bug.get('module_id', ''), modules)

    chain = TRIAGE_PROMPT | llm | StrOutputParser()
    try:
        raw = chain.invoke({
            "modules"     : json.dumps(modules, indent=2),
            "similar_bugs": json.dumps(similar, indent=2),
            "bug_id"      : bug['bug_id'],
            "title"       : bug['title'],
            "desc"        : bug['description'],
            "module_name" : bug.get('module_name', ''),
            "module_id"   : bug.get('module_id', ''),
            "deps"        : json.dumps(bug.get('affected_dependencies', [])),
            "env"         : bug.get('environment', 'Unknown'),
            "os"          : bug.get('os', 'Unknown'),
            "users"       : bug.get('affected_users_count', 0),
            "feedback"    : bug.get('user_feedback', 'None'),
            "dep_depth"   : dep_depth,
        })
        analysis = clean_and_parse_json(raw)
        if analysis:
            # Enrich with original metadata
            analysis['title']        = bug['title']
            analysis['module_id']    = bug.get('module_id', '')
            analysis['module_name']  = bug.get('module_name', '')
            analysis['environment']  = bug.get('environment', '')
            analysis['affected_users'] = bug.get('affected_users_count', 0)
            analysis['dep_depth']    = dep_depth
            analysis['created_date'] = bug.get('created_date', '')
            analysis['triaged_at']   = datetime.utcnow().isoformat() + 'Z'
            return analysis
        else:
            return {"bug_id": bug['bug_id'], "error": "JSON parse failed", "raw": raw[:300]}
    except Exception as e:
        return {"bug_id": bug['bug_id'], "error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
# ROUTES
# ═══════════════════════════════════════════════════════════════════════════════

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat()})


@app.route('/api/modules', methods=['GET'])
def get_modules():
    """Return the dependency graph."""
    try:
        modules = load_json('modules.json')
        return jsonify(modules)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/bugs/incoming', methods=['GET'])
def get_incoming_bugs():
    """Return raw unprocessed bugs."""
    try:
        bugs = load_json('new_bugs.json')
        return jsonify(bugs)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/bugs/history', methods=['GET'])
def get_history():
    """Return historical bug records (paginated)."""
    try:
        page     = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        module   = request.args.get('module', None)
        severity = request.args.get('severity', None)

        history = load_json('bug_reports.json')

        if module:
            history = [b for b in history if b.get('module_id') == module]
        if severity:
            history = [b for b in history if b.get('severity', '').lower() == severity.lower()]

        total  = len(history)
        start  = (page - 1) * per_page
        paged  = history[start:start + per_page]

        return jsonify({
            "total": total, "page": page, "per_page": per_page,
            "data": paged
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/triage/batch', methods=['POST'])
def triage_batch():
    """
    Triage all bugs in new_bugs.json (or a custom list POSTed as JSON array).
    Returns enriched list with summary, priority, risk_score, suggested_solution, etc.
    """
    try:
        body    = request.get_json(silent=True)
        bugs    = body if isinstance(body, list) else load_json('new_bugs.json')
        modules = load_json('modules.json')
        history = load_json('bug_reports.json')
        llm     = get_llm()

        results = []
        for bug in bugs:
            result = triage_single_bug(bug, modules, history, llm)
            results.append(result)
            print(f"[INFO] Triaged {bug['bug_id']} → {result.get('priority', 'ERR')}")

        # Sort by risk_score descending
        results.sort(key=lambda x: x.get('risk_score', 0), reverse=True)
        return jsonify({"count": len(results), "results": results})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/triage/single', methods=['POST'])
def triage_single():
    """
    Triage a single bug POSTed as JSON.
    Body: { bug_id, title, description, module_id, module_name,
            affected_dependencies, environment, os, affected_users_count, user_feedback }
    """
    try:
        bug     = request.get_json()
        if not bug:
            return jsonify({"error": "No bug data provided"}), 400

        modules = load_json('modules.json')
        history = load_json('bug_reports.json')
        llm     = get_llm()

        result = triage_single_bug(bug, modules, history, llm)
        return jsonify(result)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/export/csv', methods=['POST'])
def export_csv():
    """Accept a JSON list of triaged results and return as CSV download."""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400

        results = data if isinstance(data, list) else data.get('results', [])

        output = io.StringIO()
        if results:
            cols = ['bug_id', 'title', 'priority', 'risk_score', 'module_name',
                    'environment', 'affected_users', 'dep_depth', 'summary',
                    'impact_analysis', 'suggested_solution', 'estimated_effort',
                    'affected_services', 'triaged_at']
            writer = csv.DictWriter(output, fieldnames=cols, extrasaction='ignore')
            writer.writeheader()
            for row in results:
                # Flatten affected_services list to string
                if isinstance(row.get('affected_services'), list):
                    row['affected_services'] = ', '.join(row['affected_services'])
                writer.writerow(row)

        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode()),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'triaged_bugs_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.csv'
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/export/json', methods=['POST'])
def export_json():
    """Accept triaged results and return as JSON file download."""
    try:
        data = request.get_json()
        results = data if isinstance(data, list) else data.get('results', [])

        output = json.dumps(results, indent=2).encode()
        return send_file(
            io.BytesIO(output),
            mimetype='application/json',
            as_attachment=True,
            download_name=f'triaged_bugs_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.json'
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/stats/history', methods=['GET'])
def history_stats():
    """Aggregate stats from the historical bug database."""
    try:
        history = load_json('bug_reports.json')

        total = len(history)
        by_severity = {}
        by_module   = {}
        by_status   = {}
        resolved    = [b for b in history if b.get('resolved_date')]
        avg_res_hrs = (
            sum(b['resolution_time_hours'] for b in resolved if b.get('resolution_time_hours'))
            / max(len(resolved), 1)
        )

        for b in history:
            sev = b.get('severity', 'Unknown')
            mod = b.get('module_id', 'Unknown')
            sta = b.get('status', 'Unknown')
            by_severity[sev] = by_severity.get(sev, 0) + 1
            by_module[mod]   = by_module.get(mod, 0) + 1
            by_status[sta]   = by_status.get(sta, 0) + 1

        return jsonify({
            "total": total,
            "avg_resolution_hours": round(avg_res_hrs, 1),
            "by_severity": by_severity,
            "by_module"  : by_module,
            "by_status"  : by_status,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
