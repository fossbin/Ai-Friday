
import streamlit as st
import requests
import pandas as pd
import json
import time
import math
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# ─── Config ──────────────────────────────────────────────────────────────────
API_BASE = "http://localhost:5000/api"
st.set_page_config(
    page_title="Bug Triage Command Center",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── Custom CSS ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=Syne:wght@400;700;800&display=swap');
  html, body, [class*="css"] { font-family: 'Syne', sans-serif; background-color: #0a0e1a; color: #e2e8f0; }
  .stApp { background-color: #0a0e1a; }
  section[data-testid="stSidebar"] { background-color: #0f1526; border-right: 1px solid #1e2d4a; }

  .metric-card {
    background: linear-gradient(135deg, #111827 0%, #1a2540 100%);
    border: 1px solid #1e3a5f; border-radius: 12px; padding: 20px;
    text-align: center; margin-bottom: 8px;
  }
  .metric-card h2 { font-family: 'JetBrains Mono', monospace; font-size: 2.2rem; margin: 4px 0; }
  .metric-card p  { color: #94a3b8; font-size: 0.85rem; margin: 0; letter-spacing: 0.05em; text-transform: uppercase; }

  .badge { display: inline-block; padding: 2px 10px; border-radius: 20px; font-size: 0.75rem;
    font-weight: 700; font-family: 'JetBrains Mono', monospace; letter-spacing: 0.08em; text-transform: uppercase; }
  .badge-critical { background: #4c0519; color: #fca5a5; border: 1px solid #7f1d1d; }
  .badge-high     { background: #431407; color: #fdba74; border: 1px solid #7c2d12; }
  .badge-medium   { background: #422006; color: #fde68a; border: 1px solid #78350f; }
  .badge-low      { background: #052e16; color: #86efac; border: 1px solid #14532d; }

  .risk-bar-container { background: #1e293b; border-radius: 4px; height: 8px; width: 100%; }
  .risk-bar           { border-radius: 4px; height: 8px; }

  .bug-card { background: #111827; border: 1px solid #1e3a5f; border-radius: 10px;
    padding: 16px 20px; margin-bottom: 12px; }
  .bug-card:hover { border-color: #3b82f6; }
  .bug-card h4    { margin: 0 0 6px 0; font-size: 1rem; color: #f1f5f9; }
  .bug-meta { font-size: 0.8rem; color: #64748b; font-family: 'JetBrains Mono', monospace; }

  .solution-block { background: #0d1f0d; border-left: 3px solid #22c55e; border-radius: 0 8px 8px 0;
    padding: 12px 16px; margin-top: 10px; font-size: 0.88rem; line-height: 1.7; white-space: pre-line; }

  .section-header { font-size: 1.1rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.1em; color: #3b82f6; border-bottom: 1px solid #1e3a5f;
    padding-bottom: 6px; margin: 20px 0 14px 0; }

  .model-tag { display: inline-block; padding: 2px 8px; border-radius: 4px;
    background: #1e3a5f; color: #7dd3fc; font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem; }

  .upload-zone { background: #111827; border: 2px dashed #1e3a5f; border-radius: 12px;
    padding: 24px; text-align: center; margin-bottom: 16px; }

  .streamlit-expanderHeader { background: #111827 !important; border: 1px solid #1e3a5f !important; border-radius: 8px !important; }
  .stDataFrame { border-radius: 8px; overflow: hidden; }
  .stButton button { background: linear-gradient(90deg, #1d4ed8, #2563eb); color: white;
    border: none; border-radius: 6px; font-family: 'Syne', sans-serif; font-weight: 700; letter-spacing: 0.03em; }
  .stButton button:hover { background: linear-gradient(90deg, #2563eb, #3b82f6); }
  .stAlert { border-radius: 8px; }
  .stTabs [data-baseweb="tab-list"] { background: #0f1526; border-radius: 8px; gap: 4px; }
  .stTabs [data-baseweb="tab"]      { border-radius: 6px; color: #94a3b8; }
  .stTabs [aria-selected="true"]    { background: #1d4ed8 !important; color: white !important; }
</style>
""", unsafe_allow_html=True)

# ─── API Helpers ─────────────────────────────────────────────────────────────
def api_get(endpoint, params=None):
    try:
        r = requests.get(f"{API_BASE}{endpoint}", params=params, timeout=30)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("⚠️ Cannot connect to Flask backend. Make sure it's running on port 5000.")
        return None
    except Exception as e:
        st.error(f"API Error: {e}")
        return None

def api_post(endpoint, data):
    try:
        r = requests.post(f"{API_BASE}{endpoint}", json=data, timeout=180)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("⚠️ Cannot connect to Flask backend.")
        return None
    except Exception as e:
        st.error(f"API Error: {e}")
        return None

# ─── Utility ─────────────────────────────────────────────────────────────────
PRIORITY_ORDER  = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
PRIORITY_COLORS = {"Critical": "#ef4444", "High": "#f97316", "Medium": "#eab308", "Low": "#22c55e"}

def risk_color(score):
    if score >= 80: return "#ef4444"
    if score >= 60: return "#f97316"
    if score >= 40: return "#eab308"
    return "#22c55e"

def priority_badge(p):
    cls = f"badge-{p.lower()}" if p else "badge-low"
    return f'<span class="badge {cls}">{p or "Unknown"}</span>'

def render_bug_card(r):
    prio   = r.get('priority', 'Unknown')
    score  = r.get('risk_score', 0)
    col    = risk_color(score)
    sol    = r.get('suggested_solution', '')
    effort = r.get('estimated_effort', 'N/A')
    svcs   = r.get('affected_services', [])
    model  = r.get('model_used', '')
    if isinstance(svcs, list):
        svcs = ', '.join(svcs) if svcs else '—'
    bar_w = min(int(score), 100)
    model_tag = f'<span class="model-tag">{model.split("/")[-1]}</span>' if model else ''

    st.markdown(f"""
    <div class="bug-card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
        <h4>🐛 {r.get('bug_id','?')} — {r.get('title','')}</h4>
        <div style="display:flex; gap:6px; align-items:center;">{priority_badge(prio)} {model_tag}</div>
      </div>
      <div class="bug-meta">
        📦 {r.get('module_name','?')} &nbsp;|&nbsp; 🌐 {r.get('environment','?')} &nbsp;|&nbsp;
        👥 {r.get('affected_users', r.get('affected_users_count','?'))} users &nbsp;|&nbsp;
        🔗 {r.get('dep_depth','?')} transitive deps &nbsp;|&nbsp; ⏱️ Est. {effort}
      </div>
      <div style="margin: 10px 0 4px 0; font-size:0.8rem; color:#64748b;">
        RISK SCORE: <strong style="color:{col}; font-family:'JetBrains Mono',monospace;">{score}</strong>
      </div>
      <div class="risk-bar-container"><div class="risk-bar" style="width:{bar_w}%; background:{col};"></div></div>
      <div style="margin-top:10px; color:#cbd5e1; font-size:0.88rem;"><strong>📋 Summary:</strong> {r.get('summary','—')}</div>
      <div style="margin-top:6px; color:#94a3b8; font-size:0.83rem;"><strong>💥 Impact:</strong> {r.get('impact_analysis','—')}</div>
      <div style="margin-top:6px; font-size:0.83rem; color:#64748b;"><strong>🔗 Cascade risk:</strong> {svcs}</div>
    </div>
    """, unsafe_allow_html=True)
    if sol:
        with st.expander("🔧 View Suggested Solution", expanded=False):
            st.markdown(f'<div class="solution-block">{sol}</div>', unsafe_allow_html=True)

# ─── Sidebar ─────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🛡️ Bug Triage\n**Command Center**")
    st.divider()

    page = st.radio("Navigation", [
        "🏠 Dashboard",
        "⚡ Live Triage",
        "➕ Submit Bug",
        "📚 Bug History",
        "🗺️ Dependency Map",
    ])
    st.divider()

    # ── Model Selector ────────────────────────────────────────────────────────
    st.markdown("#### 🤖 Model Selection")
    models_data = api_get("/models")

    if models_data:
        available_models = models_data.get("models", [])
        default_model    = models_data.get("default", available_models[0] if available_models else "")
        notes            = models_data.get("notes", {})

        # Friendly display names (strip the long prefix for readability)
        def short_name(m):
            return m.split("/")[-1].replace("genailab-maas-", "")

        model_display = {short_name(m): m for m in available_models}
        default_short = short_name(default_model)

        selected_short = st.selectbox(
            "LLM for triage",
            options=list(model_display.keys()),
            index=list(model_display.keys()).index(default_short) if default_short in model_display else 0,
            help="Select the model used by the AI triage agent"
        )
        selected_model = model_display[selected_short]

        # Show note for selected model
        note = notes.get(selected_model, "")
        if note:
            if "RECOMMENDED" in note or "✅" in note:
                st.success(note)
            elif "⚡" in note:
                st.info(note)
            elif "⚠️" in note:
                st.warning(note)

        # Persist in session
        st.session_state['selected_model'] = selected_model
    else:
        # Fallback if backend offline
        st.session_state['selected_model'] = "azure_ai/genailab-maas-DeepSeek-V3-0324"
        st.caption("Model list unavailable — using default")

    st.divider()

    # Health check
    health = api_get("/health")
    if health:
        st.success("🟢 Backend Online")
    else:
        st.error("🔴 Backend Offline")
    st.caption(f"Last checked: {datetime.now().strftime('%H:%M:%S')}")

# ─── Shared model reference ───────────────────────────────────────────────────
active_model = st.session_state.get('selected_model', "azure_ai/genailab-maas-DeepSeek-V3-0324")

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════
if page == "🏠 Dashboard":
    st.markdown("# 🛡️ Bug Triage Command Center")
    st.markdown('<p style="color:#64748b; margin-top:-10px;">AI-powered summarisation · prioritisation · solution recommendations</p>', unsafe_allow_html=True)
    st.divider()

    stats    = api_get("/stats/history")
    incoming = api_get("/bugs/incoming")

    if stats:
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(f'<div class="metric-card"><p>Total Historical Bugs</p><h2 style="color:#3b82f6;">{stats["total"]:,}</h2></div>', unsafe_allow_html=True)
        with c2:
            crit = stats.get('by_severity', {}).get('Critical', 0)
            st.markdown(f'<div class="metric-card"><p>Critical Severity</p><h2 style="color:#ef4444;">{crit}</h2></div>', unsafe_allow_html=True)
        with c3:
            st.markdown(f'<div class="metric-card"><p>Avg Resolution Time</p><h2 style="color:#f97316;">{stats["avg_resolution_hours"]:.0f}h</h2></div>', unsafe_allow_html=True)
        with c4:
            inc_count = len(incoming) if incoming else 0
            st.markdown(f'<div class="metric-card"><p>Pending Triage</p><h2 style="color:#a855f7;">{inc_count}</h2></div>', unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="section-header">Severity Distribution</div>', unsafe_allow_html=True)
            sev_data = stats.get('by_severity', {})
            fig = px.pie(names=list(sev_data.keys()), values=list(sev_data.values()),
                         color=list(sev_data.keys()),
                         color_discrete_map={"Critical":"#ef4444","High":"#f97316","Medium":"#eab308","Low":"#22c55e"},
                         hole=0.55)
            fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                               font_color='#94a3b8', margin=dict(t=20,b=20))
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            st.markdown('<div class="section-header">Top 10 Bug-Prone Modules</div>', unsafe_allow_html=True)
            mod_data = dict(sorted(stats.get('by_module', {}).items(), key=lambda x: x[1], reverse=True)[:10])
            fig2 = px.bar(x=list(mod_data.values()), y=list(mod_data.keys()), orientation='h',
                          color=list(mod_data.values()), color_continuous_scale='Blues')
            fig2.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                                font_color='#94a3b8', showlegend=False, coloraxis_showscale=False,
                                xaxis=dict(gridcolor='#1e3a5f'), yaxis=dict(gridcolor='#1e3a5f'), margin=dict(t=20))
            st.plotly_chart(fig2, use_container_width=True)

        st.markdown('<div class="section-header">Bug Status Overview</div>', unsafe_allow_html=True)
        status_data = stats.get('by_status', {})
        fig3 = px.bar(x=list(status_data.keys()), y=list(status_data.values()),
                      color=list(status_data.keys()), color_discrete_sequence=px.colors.qualitative.Pastel)
        fig3.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                            font_color='#94a3b8', showlegend=False,
                            xaxis=dict(gridcolor='#1e3a5f'), yaxis=dict(gridcolor='#1e3a5f'), margin=dict(t=20))
        st.plotly_chart(fig3, use_container_width=True)

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: LIVE TRIAGE
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "⚡ Live Triage":
    st.markdown("# ⚡ Live AI Triage")
    st.markdown('<p style="color:#64748b;">Upload a bug JSON file or use the default queue. The AI agent returns priorities, risk scores, and fix recommendations.</p>', unsafe_allow_html=True)
    st.divider()

    # ── Bug Source Selection ──────────────────────────────────────────────────
    st.markdown('<div class="section-header">📂 Bug Source</div>', unsafe_allow_html=True)

    source_mode = st.radio(
        "Select bug source",
        ["📁 Upload JSON file", "🗄️ Use default (new_bugs.json)"],
        horizontal=True
    )

    bugs_to_triage = None
    source_label   = ""

    if source_mode == "📁 Upload JSON file":
        st.markdown("""
        <div class="upload-zone">
          <div style="font-size:2rem;">📂</div>
          <div style="color:#94a3b8; margin-top:8px; font-size:0.9rem;">
            Upload a JSON file containing an array of bug report objects<br>
            <span style="font-family:'JetBrains Mono',monospace; color:#3b82f6; font-size:0.8rem;">
              [ { "bug_id": "...", "title": "...", "description": "...", ... } ]
            </span>
          </div>
        </div>
        """, unsafe_allow_html=True)

        uploaded_file = st.file_uploader(
            "Choose a JSON file",
            type=["json"],
            help="File must be a JSON array of bug objects matching the expected schema"
        )

        if uploaded_file is not None:
            try:
                raw_bytes      = uploaded_file.read()
                parsed         = json.loads(raw_bytes)
                bugs_to_triage = parsed if isinstance(parsed, list) else parsed.get('bugs', parsed.get('results', []))

                if not bugs_to_triage:
                    st.error("❌ JSON parsed but no bug array found. Expected a top-level array or `{ 'bugs': [...] }`.")
                else:
                    # Validate required fields
                    required = {'bug_id', 'title', 'description'}
                    missing  = [b.get('bug_id', f'item#{i}') for i, b in enumerate(bugs_to_triage)
                                if not required.issubset(b.keys())]
                    if missing:
                        st.warning(f"⚠️ {len(missing)} bug(s) missing required fields (bug_id, title, description): {missing[:5]}")

                    source_label = f"📁 {uploaded_file.name} ({len(bugs_to_triage)} bugs)"
                    st.success(f"✅ Loaded **{len(bugs_to_triage)} bugs** from `{uploaded_file.name}`")

                    with st.expander("Preview loaded bugs", expanded=False):
                        for b in bugs_to_triage[:10]:
                            st.markdown(
                                f"**{b.get('bug_id','?')}** · {b.get('title','?')} "
                                f"· `{b.get('module_id','?')}` · {b.get('affected_users_count','?')} users"
                            )
                        if len(bugs_to_triage) > 10:
                            st.caption(f"…and {len(bugs_to_triage)-10} more")

            except json.JSONDecodeError as e:
                st.error(f"❌ Invalid JSON: {e}")
            except Exception as e:
                st.error(f"❌ Error reading file: {e}")
        else:
            st.info("👆 Upload a `.json` file to begin, or switch to the default source.")

    else:  # Default new_bugs.json
        default_bugs = api_get("/bugs/incoming")
        if default_bugs:
            bugs_to_triage = default_bugs
            source_label   = f"🗄️ new_bugs.json ({len(default_bugs)} bugs)"
            st.info(f"📥 Using default queue: **{len(default_bugs)} bugs** loaded from `new_bugs.json`")
            with st.expander("Preview queued bugs", expanded=False):
                for b in default_bugs:
                    st.markdown(f"**{b['bug_id']}** · {b['title']} · `{b['module_id']}` · {b['affected_users_count']} users")

    # ── Filters (only shown when bugs are loaded) ─────────────────────────────
    if bugs_to_triage:
        st.divider()
        st.markdown('<div class="section-header">🔎 Filters</div>', unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        with col1:
            envs = list(set(b.get('environment', '') for b in bugs_to_triage if b.get('environment')))
            filter_env = st.multiselect("Filter by Environment", options=sorted(envs), default=[])
        with col2:
            mods = list(set(b.get('module_id', '') for b in bugs_to_triage if b.get('module_id')))
            filter_mod = st.multiselect("Filter by Module", options=sorted(mods), default=[])

        filtered = bugs_to_triage
        if filter_env: filtered = [b for b in filtered if b.get('environment') in filter_env]
        if filter_mod: filtered = [b for b in filtered if b.get('module_id')    in filter_mod]

        st.markdown(f"**{len(filtered)}** bugs selected for triage"
                    + (f" (filtered from {len(bugs_to_triage)})" if len(filtered) != len(bugs_to_triage) else ""))

        # Active model display
        short_active = active_model.split("/")[-1].replace("genailab-maas-","")
        st.markdown(f'Using model: <span class="model-tag">{short_active}</span> &nbsp;_(change in sidebar)_', unsafe_allow_html=True)
        st.divider()

        # ── Run Triage ────────────────────────────────────────────────────────
        if st.button("🚀 Run AI Triage", use_container_width=True, disabled=len(filtered) == 0):
            progress = st.progress(0, text="Initialising AI agent…")
            with st.spinner(f"Agent triaging {len(filtered)} bugs with `{short_active}`… (30–120 sec)"):
                start_t = time.time()
                payload = {"bugs": filtered, "model": active_model}
                result  = api_post("/triage/batch", payload)
                elapsed = time.time() - start_t
            progress.progress(100, text="Triage complete!")

            if result and result.get('results'):
                results = result['results']
                st.session_state['triage_results']      = results
                st.session_state['triage_model_used']   = result.get('model_used', active_model)
                st.session_state['triage_source_label'] = source_label
                st.success(f"✅ Triaged **{len(results)}** bugs in **{elapsed:.1f}s** using `{short_active}`")
            else:
                st.error("Triage failed or returned no results.")

    # ── Display Results ───────────────────────────────────────────────────────
    if 'triage_results' in st.session_state:
        results      = st.session_state['triage_results']
        model_used   = st.session_state.get('triage_model_used', '')
        source_lbl   = st.session_state.get('triage_source_label', '')
        short_used   = model_used.split("/")[-1].replace("genailab-maas-","") if model_used else ''

        st.divider()
        st.markdown('<div class="section-header">Triage Results</div>', unsafe_allow_html=True)
        if source_lbl or short_used:
            st.caption(f"Source: {source_lbl}  ·  Model: {short_used}")

        # Priority summary
        prio_counts = {}
        for r in results:
            p = r.get('priority', 'Unknown')
            prio_counts[p] = prio_counts.get(p, 0) + 1

        cols = st.columns(4)
        for i, p in enumerate(["Critical", "High", "Medium", "Low"]):
            with cols[i]:
                cnt = prio_counts.get(p, 0)
                st.markdown(f'<div class="metric-card"><p>{p}</p><h2 style="color:{PRIORITY_COLORS[p]};">{cnt}</h2></div>', unsafe_allow_html=True)

        # View mode
        view_mode = st.radio("View Mode", ["Cards", "Table"], horizontal=True)

        if view_mode == "Cards":
            sort_key = st.selectbox("Sort by", ["risk_score (desc)", "priority", "affected_users (desc)"])
            if "risk_score"    in sort_key: results_sorted = sorted(results, key=lambda x: x.get('risk_score',0), reverse=True)
            elif "priority"    in sort_key: results_sorted = sorted(results, key=lambda x: PRIORITY_ORDER.get(x.get('priority','Low'),3))
            else:                            results_sorted = sorted(results, key=lambda x: x.get('affected_users',0), reverse=True)
            for r in results_sorted:
                render_bug_card(r)
        else:
            df       = pd.DataFrame(results)
            cols_tbl = ['bug_id','title','priority','risk_score','module_name','environment','affected_users','estimated_effort','summary']
            cols_tbl = [c for c in cols_tbl if c in df.columns]
            st.dataframe(df[cols_tbl].sort_values('risk_score', ascending=False), use_container_width=True, hide_index=True)

            st.markdown('<div class="section-header">Solution Recommendations</div>', unsafe_allow_html=True)
            sol_df = df[['bug_id','title','priority','suggested_solution','estimated_effort']].copy()
            st.dataframe(sol_df, use_container_width=True, hide_index=True)

        # Risk chart
        st.markdown('<div class="section-header">Risk Score Distribution</div>', unsafe_allow_html=True)
        risk_df  = pd.DataFrame([{'Bug': r.get('bug_id','?'), 'Score': r.get('risk_score',0), 'Priority': r.get('priority','?')} for r in results])
        fig_risk = px.bar(risk_df.sort_values('Score', ascending=False), x='Bug', y='Score',
                          color='Priority', color_discrete_map=PRIORITY_COLORS)
        fig_risk.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                                font_color='#94a3b8',
                                xaxis=dict(gridcolor='#1e3a5f'), yaxis=dict(gridcolor='#1e3a5f', range=[0,100]),
                                margin=dict(t=20))
        st.plotly_chart(fig_risk, use_container_width=True)

        # Export
        st.divider()
        st.markdown('<div class="section-header">Export</div>', unsafe_allow_html=True)
        ec1, ec2 = st.columns(2)
        with ec1:
            try:
                r = requests.post(f"{API_BASE}/export/csv", json=results, timeout=30)
                st.download_button("📥 Download CSV", data=r.content,
                    file_name=f"triaged_bugs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv", use_container_width=True)
            except:
                csv_str = pd.DataFrame(results).to_csv(index=False)
                st.download_button("📥 Download CSV", data=csv_str, file_name="triaged_bugs.csv",
                                   mime="text/csv", use_container_width=True)
        with ec2:
            json_str = json.dumps(results, indent=2)
            st.download_button("📥 Download JSON", data=json_str,
                file_name=f"triaged_bugs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json", use_container_width=True)

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: SUBMIT BUG
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "➕ Submit Bug":
    st.markdown("# ➕ Submit & Instantly Triage a Bug")
    st.markdown('<p style="color:#64748b;">Fill in bug details — the AI agent returns a full triage report in seconds.</p>', unsafe_allow_html=True)
    st.divider()

    modules_data = api_get("/modules")
    module_ids   = [m['id'] for m in modules_data]   if modules_data else []
    module_names = {m['id']: m['name'] for m in modules_data} if modules_data else {}

    short_active = active_model.split("/")[-1].replace("genailab-maas-","")
    st.markdown(f'Model: <span class="model-tag">{short_active}</span>', unsafe_allow_html=True)
    st.markdown("")

    with st.form("bug_form"):
        c1, c2 = st.columns(2)
        with c1:
            bug_id   = st.text_input("Bug ID *", placeholder="e.g. NEW-BUG-200")
            title    = st.text_input("Title *", placeholder="Short descriptive title")
            module   = st.selectbox("Module *", options=module_ids)
            env      = st.selectbox("Environment", ["Production", "Staging", "Development"])
        with c2:
            os_val   = st.selectbox("OS", ["Windows", "macOS", "Linux", "iOS", "Android"])
            users    = st.number_input("Affected Users", min_value=0, value=100)
            feedback = st.text_input("User Feedback", placeholder="Optional")
            deps     = st.multiselect("Affected Dependencies (optional)", options=module_ids)
        desc = st.text_area("Description *", height=120,
                            placeholder="Describe the bug — steps to reproduce, error messages, frequency…")
        submitted = st.form_submit_button("🔍 Analyse & Triage", use_container_width=True)

    if submitted:
        if not bug_id or not title or not desc:
            st.error("Please fill in Bug ID, Title, and Description.")
        else:
            payload = {
                "bug_id": bug_id, "title": title, "description": desc,
                "module_id": module, "module_name": module_names.get(module, module),
                "affected_dependencies": deps, "environment": env, "os": os_val,
                "affected_users_count": int(users), "user_feedback": feedback or "None",
                "model": active_model,
            }
            with st.spinner("🤖 AI agent is analysing your bug…"):
                result = api_post("/triage/single", payload)

            if result and 'error' not in result:
                st.success("✅ Triage complete!")
                st.divider()
                render_bug_card(result)
                with st.expander("View Raw JSON Response"):
                    st.json(result)
            elif result:
                st.error(f"Triage error: {result.get('error')}")
                if result.get('raw'): st.text(result['raw'])

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: BUG HISTORY
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "📚 Bug History":
    st.markdown("# 📚 Historical Bug Database")
    st.divider()

    modules_data = api_get("/modules") or []
    module_ids   = ["All"] + [m['id'] for m in modules_data]

    col1, col2, col3 = st.columns(3)
    with col1: sel_module   = st.selectbox("Module",   module_ids)
    with col2: sel_severity = st.selectbox("Severity", ["All","Critical","High","Medium","Low"])
    with col3: per_page     = st.selectbox("Per Page", [25, 50, 100], index=1)

    params = {"per_page": per_page}
    if sel_module   != "All": params["module"]   = sel_module
    if sel_severity != "All": params["severity"] = sel_severity

    data = api_get("/bugs/history", params=params)
    if data:
        st.markdown(f"Showing **{len(data['data'])}** of **{data['total']:,}** bugs")
        df = pd.DataFrame(data['data'])
        if not df.empty:
            show_cols = ['bug_id','title','severity','priority_score','module_id',
                         'status','environment','affected_users_count','resolution_time_hours']
            show_cols = [c for c in show_cols if c in df.columns]

            def colour_severity(val):
                return {"Critical":"background-color:#4c0519;color:#fca5a5",
                        "High"    :"background-color:#431407;color:#fdba74",
                        "Medium"  :"background-color:#422006;color:#fde68a",
                        "Low"     :"background-color:#052e16;color:#86efac"}.get(val,'')

            st.dataframe(df[show_cols].style.applymap(colour_severity, subset=['severity']),
                         use_container_width=True, hide_index=True)
            csv_str = df.to_csv(index=False)
            st.download_button("📥 Export filtered data as CSV", data=csv_str,
                               file_name="bug_history.csv", mime="text/csv")

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: DEPENDENCY MAP
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "🗺️ Dependency Map":
    st.markdown("# 🗺️ Module Dependency Graph")
    st.markdown('<p style="color:#64748b;">Visualise blast radius — which modules cascade failures downstream.</p>', unsafe_allow_html=True)
    st.divider()

    modules = api_get("/modules")
    if not modules: st.stop()

    n         = len(modules)
    positions = {m['id']: (math.cos(2*math.pi*i/n), math.sin(2*math.pi*i/n)) for i,m in enumerate(modules)}
    edges_x, edges_y, node_x, node_y, node_text = [], [], [], [], []

    for m in modules:
        x, y = positions[m['id']]
        node_x.append(x); node_y.append(y)
        node_text.append(f"{m['id']}<br>{m['name']}<br>Deps: {len(m.get('dependencies',[]))}")
        for dep in m.get('dependencies', []):
            if dep in positions:
                dx, dy = positions[dep]
                edges_x += [x, dx, None]; edges_y += [y, dy, None]

    fig = go.Figure(
        data=[
            go.Scatter(x=edges_x, y=edges_y, mode='lines', line=dict(width=1, color='#1e3a5f'), hoverinfo='none'),
            go.Scatter(x=node_x, y=node_y, mode='markers+text', hoverinfo='text',
                       text=[m['id'] for m in modules], textposition="top center", hovertext=node_text,
                       marker=dict(size=22, color='#1d4ed8', line=dict(color='#3b82f6', width=2)),
                       textfont=dict(color='#e2e8f0', size=10, family='JetBrains Mono'))
        ],
        layout=go.Layout(paper_bgcolor='#0a0e1a', plot_bgcolor='#0a0e1a', showlegend=False,
                         hovermode='closest', margin=dict(t=20,b=20,l=20,r=20), height=550,
                         xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                         yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                         font=dict(color='#94a3b8'))
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown('<div class="section-header">Module Dependency Reference</div>', unsafe_allow_html=True)
    rows = [{"Module ID": m['id'], "Module Name": m['name'],
             "Depends On": ', '.join(m.get('dependencies',[])) or '—',
             "Dep Count": len(m.get('dependencies',[]))} for m in modules]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)