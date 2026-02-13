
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

# ─── Model Registry ──────────────────────────────────────────────────────────
# Only instruction-tuned / reasoning models suitable for structured JSON output.
# Excluded: text-embedding-3-large (embeddings only), whisper (speech-to-text),
#           Llama-3.2-90B-Vision / Phi-3.5-vision (vision tasks, not JSON triage).
AVAILABLE_MODELS = [
    "azure_ai/genailab-maas-DeepSeek-V3-0324",
    "azure/genailab-maas-gpt-4o-mini",
]

DEFAULT_MODEL = "azure_ai/genailab-maas-DeepSeek-V3-0324"

MODEL_NOTES = {
    "azure_ai/genailab-maas-DeepSeek-V3-0324":                       "✅ RECOMMENDED — Best JSON reliability, solution quality and speed.",
    "azure/genailab-maas-gpt-4o-mini":                                "⚡ Fastest, lowest cost. Lower solution detail.",
}

# ─── LLM Factory ─────────────────────────────────────────────────────────────
def get_llm(model: str = DEFAULT_MODEL):
    if model not in AVAILABLE_MODELS:
        print(f"[WARN] Unknown model '{model}', falling back to default.")
        model = DEFAULT_MODEL
    client = httpx.Client(verify=False)
    return ChatOpenAI(
        base_url='https://genailab.tcs.in',
        model=model,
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
    """BFS to count total transitive dependencies (blast radius proxy)."""
    mod_map = {m['id']: m['dependencies'] for m in modules}
    visited, queue = set(), list(mod_map.get(module_id, []))
    while queue:
        dep = queue.pop(0)
        if dep not in visited:
            visited.add(dep)
            queue.extend(mod_map.get(dep, []))
    return len(visited)


def find_similar_bugs(bug: dict, history: list, top_k: int = 3) -> list:
    """RAG: match on module_id + title keyword overlap."""
    same_module = [b for b in history if b.get('module_id') == bug.get('module_id')]
    bug_words   = set(bug.get('title', '').lower().split())
    ranked = sorted(same_module, key=lambda h: len(bug_words & set(h.get('title','').lower().split())), reverse=True)
    return ranked[:top_k]


# ─── Triage Prompt ───────────────────────────────────────────────────────────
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

1. "summary"            – One crisp developer-facing sentence explaining the root cause.
2. "priority"           – One of: Critical / High / Medium / Low
3. "risk_score"         – Integer 1–100. Factor in: affected users, env (Production=+30, Staging=+15, Dev=+5), dep_depth, severity keywords.
4. "impact_analysis"    – 2–3 sentences on downstream effects across dependencies.
5. "suggested_solution" – Concrete, actionable fix steps (3–5 steps as a string separated by \\n). Reference specific technologies or patterns relevant to {module_name}.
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
    """Run triage chain for one bug. Returns enriched dict or error dict."""
    similar   = find_similar_bugs(bug, history)
    dep_depth = compute_dependency_depth(bug.get('module_id', ''), modules)
    chain     = TRIAGE_PROMPT | llm | StrOutputParser()
    try:
        raw      = chain.invoke({
            "modules": json.dumps(modules, indent=2), "similar_bugs": json.dumps(similar, indent=2),
            "bug_id": bug['bug_id'], "title": bug['title'], "desc": bug['description'],
            "module_name": bug.get('module_name', ''), "module_id": bug.get('module_id', ''),
            "deps": json.dumps(bug.get('affected_dependencies', [])),
            "env": bug.get('environment', 'Unknown'), "os": bug.get('os', 'Unknown'),
            "users": bug.get('affected_users_count', 0),
            "feedback": bug.get('user_feedback', 'None'), "dep_depth": dep_depth,
        })
        analysis = clean_and_parse_json(raw)
        if analysis:
            analysis.update({
                'title': bug['title'], 'module_id': bug.get('module_id', ''),
                'module_name': bug.get('module_name', ''), 'environment': bug.get('environment', ''),
                'affected_users': bug.get('affected_users_count', 0), 'dep_depth': dep_depth,
                'created_date': bug.get('created_date', ''),
                'triaged_at': datetime.utcnow().isoformat() + 'Z',
            })
            return analysis
        return {"bug_id": bug['bug_id'], "error": "JSON parse failed", "raw": raw[:300]}
    except Exception as e:
        return {"bug_id": bug['bug_id'], "error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
# ROUTES
# ═══════════════════════════════════════════════════════════════════════════════

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat()})


@app.route('/api/models', methods=['GET'])
def get_available_models():
    """Return the list of available models with notes and the recommended default."""
    return jsonify({"models": AVAILABLE_MODELS, "default": DEFAULT_MODEL, "notes": MODEL_NOTES})


@app.route('/api/modules', methods=['GET'])
def get_modules():
    try:
        return jsonify(load_json('modules.json'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/bugs/incoming', methods=['GET'])
def get_incoming_bugs():
    try:
        return jsonify(load_json('new_bugs.json'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/bugs/history', methods=['GET'])
def get_history():
    try:
        page, per_page = int(request.args.get('page', 1)), int(request.args.get('per_page', 50))
        module, severity = request.args.get('module'), request.args.get('severity')
        history = load_json('bug_reports.json')
        if module:   history = [b for b in history if b.get('module_id') == module]
        if severity: history = [b for b in history if b.get('severity','').lower() == severity.lower()]
        total, start = len(history), (page - 1) * per_page
        return jsonify({"total": total, "page": page, "per_page": per_page, "data": history[start:start+per_page]})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/triage/batch', methods=['POST'])
def triage_batch():
    """
    Triage a list of bugs.
    Body (JSON object): { "bugs": [...], "model": "azure_ai/..." }
    Body (JSON array):  [...bug objects...]  — uses DEFAULT_MODEL
    """
    try:
        body  = request.get_json(silent=True)
        model = DEFAULT_MODEL
        if isinstance(body, list):
            bugs = body
        elif isinstance(body, dict):
            bugs  = body.get('bugs') or load_json('new_bugs.json')
            model = body.get('model', DEFAULT_MODEL)
        else:
            bugs = load_json('new_bugs.json')

        if model not in AVAILABLE_MODELS:
            model = DEFAULT_MODEL

        modules, history = load_json('modules.json'), load_json('bug_reports.json')
        llm = get_llm(model)
        print(f"[INFO] Batch triage | model={model} | bugs={len(bugs)}")

        results = []
        for bug in bugs:
            result = triage_single_bug(bug, modules, history, llm)
            results.append(result)
            print(f"[INFO]   {bug['bug_id']} → {result.get('priority','ERR')}")

        results.sort(key=lambda x: x.get('risk_score', 0), reverse=True)
        return jsonify({"count": len(results), "model_used": model, "results": results})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/triage/single', methods=['POST'])
def triage_single():
    """
    Triage a single bug.
    Body: { bug_id, title, description, module_id, module_name,
            affected_dependencies, environment, os, affected_users_count,
            user_feedback, model (optional) }
    """
    try:
        body = request.get_json()
        if not body:
            return jsonify({"error": "No bug data provided"}), 400
        model = body.pop('model', DEFAULT_MODEL)
        if model not in AVAILABLE_MODELS:
            model = DEFAULT_MODEL
        modules, history = load_json('modules.json'), load_json('bug_reports.json')
        llm    = get_llm(model)
        print(f"[INFO] Single triage | model={model} | bug={body.get('bug_id','?')}")
        result = triage_single_bug(body, modules, history, llm)
        result['model_used'] = model
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/export/csv', methods=['POST'])
def export_csv():
    try:
        data    = request.get_json()
        results = data if isinstance(data, list) else data.get('results', [])
        output  = io.StringIO()
        if results:
            cols = ['bug_id','title','priority','risk_score','module_name','environment',
                    'affected_users','dep_depth','summary','impact_analysis',
                    'suggested_solution','estimated_effort','affected_services','model_used','triaged_at']
            writer = csv.DictWriter(output, fieldnames=cols, extrasaction='ignore')
            writer.writeheader()
            for row in results:
                if isinstance(row.get('affected_services'), list):
                    row['affected_services'] = ', '.join(row['affected_services'])
                writer.writerow(row)
        output.seek(0)
        return send_file(io.BytesIO(output.getvalue().encode()), mimetype='text/csv',
                         as_attachment=True,
                         download_name=f'triaged_bugs_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.csv')
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/export/json', methods=['POST'])
def export_json():
    try:
        data    = request.get_json()
        results = data if isinstance(data, list) else data.get('results', [])
        output  = json.dumps(results, indent=2).encode()
        return send_file(io.BytesIO(output), mimetype='application/json',
                         as_attachment=True,
                         download_name=f'triaged_bugs_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.json')
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/stats/history', methods=['GET'])
def history_stats():
    try:
        history  = load_json('bug_reports.json')
        resolved = [b for b in history if b.get('resolved_date')]
        avg_hrs  = (sum(b['resolution_time_hours'] for b in resolved if b.get('resolution_time_hours'))
                    / max(len(resolved), 1))
        by_sev, by_mod, by_sta = {}, {}, {}
        for b in history:
            by_sev[b.get('severity','?')]   = by_sev.get(b.get('severity','?'), 0) + 1
            by_mod[b.get('module_id','?')]  = by_mod.get(b.get('module_id','?'), 0) + 1
            by_sta[b.get('status','?')]     = by_sta.get(b.get('status','?'), 0) + 1
        return jsonify({"total": len(history), "avg_resolution_hours": round(avg_hrs,1),
                        "by_severity": by_sev, "by_module": by_mod, "by_status": by_sta})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)