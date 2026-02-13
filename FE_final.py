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
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── Custom CSS ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@300;400;500;600&display=swap');

  html, body, [class*="css"] {
    font-family: 'IBM Plex Sans', sans-serif;
    background-color: #f7f7f7;
    color: #1a1a1a;
  }
  .stApp { background-color: #f7f7f7; }

  section[data-testid="stSidebar"] {
    background-color: #ffffff;
    border-right: 1px solid #e2e2e2;
  }

  .metric-card {
    background: #ffffff;
    border: 1px solid #e2e2e2;
    border-radius: 8px;
    padding: 20px;
    text-align: center;
    margin-bottom: 8px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
  }
  .metric-card h2 {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 2.2rem;
    margin: 4px 0;
    color: #1a1a1a;
  }
  .metric-card p {
    color: #888888;
    font-size: 0.75rem;
    margin: 0;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    font-family: 'IBM Plex Mono', monospace;
  }

  .badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 4px;
    font-size: 0.7rem;
    font-weight: 600;
    font-family: 'IBM Plex Mono', monospace;
    letter-spacing: 0.07em;
    text-transform: uppercase;
  }
  .badge-critical { background: #fef2f2; color: #b91c1c; border: 1px solid #fca5a5; }
  .badge-high     { background: #fff7ed; color: #c2410c; border: 1px solid #fdba74; }
  .badge-medium   { background: #fefce8; color: #854d0e; border: 1px solid #fde68a; }
  .badge-low      { background: #f0fdf4; color: #166534; border: 1px solid #bbf7d0; }

  .risk-bar-container {
    background: #ebebeb;
    border-radius: 3px;
    height: 5px;
    width: 100%;
  }
  .risk-bar { border-radius: 3px; height: 5px; }

  .bug-card {
    background: #ffffff;
    border: 1px solid #e2e2e2;
    border-left: 3px solid #d4d4d4;
    border-radius: 8px;
    padding: 16px 20px;
    margin-bottom: 10px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    transition: border-left-color 0.15s, box-shadow 0.15s;
  }
  .bug-card:hover {
    border-left-color: #1a1a1a;
    box-shadow: 0 2px 10px rgba(0,0,0,0.09);
  }
  .bug-card h4    { margin: 0 0 6px 0; font-size: 0.96rem; color: #1a1a1a; font-weight: 600; }
  .bug-meta { font-size: 0.76rem; color: #888888; font-family: 'IBM Plex Mono', monospace; }

  .solution-block {
    background: #f6fdf8;
    border-left: 3px solid #4ade80;
    border-radius: 0 6px 6px 0;
    padding: 12px 16px;
    margin-top: 10px;
    font-size: 0.84rem;
    line-height: 1.75;
    white-space: pre-line;
    color: #166534;
    font-family: 'IBM Plex Mono', monospace;
  }

  .section-header {
    font-size: 0.67rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.15em;
    color: #999999;
    border-bottom: 1px solid #e2e2e2;
    padding-bottom: 7px;
    margin: 26px 0 14px 0;
    font-family: 'IBM Plex Mono', monospace;
  }

  .model-tag {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 4px;
    background: #f3f3f3;
    color: #555555;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.7rem;
    border: 1px solid #e2e2e2;
  }

  .upload-zone {
    background: #ffffff;
    border: 2px dashed #d4d4d4;
    border-radius: 8px;
    padding: 28px;
    text-align: center;
    margin-bottom: 16px;
  }

  .streamlit-expanderHeader {
    background: #fafafa !important;
    border: 1px solid #e2e2e2 !important;
    border-radius: 6px !important;
  }
  .stDataFrame { border-radius: 6px; overflow: hidden; }

  .stButton > button {
    background: #1a1a1a;
    color: #ffffff;
    border: none;
    border-radius: 6px;
    font-family: 'IBM Plex Sans', sans-serif;
    font-weight: 600;
    letter-spacing: 0.02em;
    transition: background 0.15s;
  }
  .stButton > button:hover { background: #333333; color: #ffffff; }
  .stButton > button:disabled { background: #cccccc; color: #888888; }

  .stAlert { border-radius: 6px !important; }

  .stTabs [data-baseweb="tab-list"] {
    background: #ffffff;
    border-radius: 6px;
    gap: 2px;
    border: 1px solid #e2e2e2;
    padding: 3px;
  }
  .stTabs [data-baseweb="tab"] {
    border-radius: 4px;
    color: #888888;
    font-family: 'IBM Plex Sans', sans-serif;
    font-size: 0.84rem;
  }
  .stTabs [aria-selected="true"] {
    background: #1a1a1a !important;
    color: #ffffff !important;
  }

  div[data-testid="stRadio"] label,
  .stSelectbox label,
  .stTextInput label,
  .stNumberInput label,
  .stTextArea label,
  .stMultiSelect label {
    color: #555555 !important;
    font-size: 0.82rem !important;
  }

  hr { border-color: #e2e2e2 !important; }

  ::-webkit-scrollbar { width: 4px; height: 4px; }
  ::-webkit-scrollbar-track { background: #f7f7f7; }
  ::-webkit-scrollbar-thumb { background: #cccccc; border-radius: 2px; }
</style>
""", unsafe_allow_html=True)

# ─── API Helpers ─────────────────────────────────────────────────────────────
def api_get(endpoint, params=None):
    try:
        r = requests.get(f"{API_BASE}{endpoint}", params=params, timeout=30)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to Flask backend. Make sure it is running on port 5000.")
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
        st.error("Cannot connect to Flask backend.")
        return None
    except Exception as e:
        st.error(f"API Error: {e}")
        return None

# ─── Utility ─────────────────────────────────────────────────────────────────
PRIORITY_ORDER  = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
PRIORITY_COLORS = {"Critical": "#dc2626", "High": "#ea580c", "Medium": "#ca8a04", "Low": "#16a34a"}

def risk_color(score):
    if score >= 80: return "#dc2626"
    if score >= 60: return "#ea580c"
    if score >= 40: return "#ca8a04"
    return "#16a34a"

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
        <h4>{r.get('bug_id','?')} &nbsp;—&nbsp; {r.get('title','')}</h4>
        <div style="display:flex; gap:6px; align-items:center;">{priority_badge(prio)} {model_tag}</div>
      </div>
      <div class="bug-meta">
        {r.get('module_name','?')} &nbsp;·&nbsp; {r.get('environment','?')} &nbsp;·&nbsp;
        {r.get('affected_users', r.get('affected_users_count','?'))} users &nbsp;·&nbsp;
        {r.get('dep_depth','?')} deps &nbsp;·&nbsp; Est. {effort}
      </div>
      <div style="margin: 10px 0 4px 0; font-size:0.8rem; color:#888888;">
        RISK SCORE: <strong style="color:{col}; font-family:'IBM Plex Mono',monospace;">{score}</strong>
      </div>
      <div class="risk-bar-container"><div class="risk-bar" style="width:{bar_w}%; background:{col};"></div></div>
      <div style="margin-top:10px; color:#333333; font-size:0.88rem;"><strong style="color:#888888;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.08em;">Summary</strong><br> {r.get('summary','—')}</div>
      <div style="margin-top:6px; color:#666666; font-size:0.83rem;"><strong style="color:#888888;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.08em;">Impact</strong><br> {r.get('impact_analysis','—')}</div>
      <div style="margin-top:6px; font-size:0.83rem; color:#888888;"><strong style="color:#888888;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.08em;">Cascade Risk</strong><br> {svcs}</div>
    </div>
    """, unsafe_allow_html=True)
    if sol:
        with st.expander("View Suggested Solution", expanded=False):
            st.markdown(f'<div class="solution-block">{sol}</div>', unsafe_allow_html=True)

# ─── Sidebar ─────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### Bug Triage · Command Center")
    st.divider()

    page = st.radio("Navigation", [
        "Dashboard",
        "Live Triage",
        "Submit Bug",
        "Bug History",
        "Dependency Map",
    ])
    st.divider()

    # ── Model Selector ────────────────────────────────────────────────────────
    st.markdown("**Model**", help="LLM used by the triage agent")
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
        st.success("Backend Online")
    else:
        st.error("Backend Offline")
    st.caption(f"Last checked: {datetime.now().strftime('%H:%M:%S')}")

# ─── Shared model reference ───────────────────────────────────────────────────
active_model = st.session_state.get('selected_model', "azure_ai/genailab-maas-DeepSeek-V3-0324")

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════
if page == "Dashboard":
    st.markdown("# Bug Triage Command Center")
    st.markdown('<p style="color:#888888; margin-top:-10px;">AI-powered summarisation · prioritisation · solution recommendations</p>', unsafe_allow_html=True)
    st.divider()

    stats    = api_get("/stats/history")
    incoming = api_get("/bugs/incoming")

    if stats:
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(f'<div class="metric-card"><p>Total Historical Bugs</p><h2 style="color:#1a1a1a;">{stats["total"]:,}</h2></div>', unsafe_allow_html=True)
        with c2:
            crit = stats.get('by_severity', {}).get('Critical', 0)
            st.markdown(f'<div class="metric-card"><p>Critical Severity</p><h2 style="color:#b91c1c;">{crit}</h2></div>', unsafe_allow_html=True)
        with c3:
            st.markdown(f'<div class="metric-card"><p>Avg Resolution Time</p><h2 style="color:#555555;">{stats["avg_resolution_hours"]:.0f}h</h2></div>', unsafe_allow_html=True)
        with c4:
            inc_count = len(incoming) if incoming else 0
            st.markdown(f'<div class="metric-card"><p>Pending Triage</p><h2 style="color:#1a1a1a;">{inc_count}</h2></div>', unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="section-header">Severity Distribution</div>', unsafe_allow_html=True)
            sev_data = stats.get('by_severity', {})
            fig = px.pie(names=list(sev_data.keys()), values=list(sev_data.values()),
                         color=list(sev_data.keys()),
                         color_discrete_map={"Critical":"#dc2626","High":"#ea580c","Medium":"#ca8a04","Low":"#16a34a"},
                         hole=0.55)
            fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                               font_color='#888888', margin=dict(t=20,b=20))
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            st.markdown('<div class="section-header">Top 10 Bug-Prone Modules</div>', unsafe_allow_html=True)
            mod_data = dict(sorted(stats.get('by_module', {}).items(), key=lambda x: x[1], reverse=True)[:10])
            fig2 = px.bar(x=list(mod_data.values()), y=list(mod_data.keys()), orientation='h',
                          color=list(mod_data.values()), color_continuous_scale='Greys')
            fig2.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                                font_color='#888888', showlegend=False, coloraxis_showscale=False,
                                xaxis=dict(gridcolor='#e2e2e2'), yaxis=dict(gridcolor='#e2e2e2'), margin=dict(t=20))
            st.plotly_chart(fig2, use_container_width=True)

        st.markdown('<div class="section-header">Bug Status Overview</div>', unsafe_allow_html=True)
        status_data = stats.get('by_status', {})
        fig3 = px.bar(x=list(status_data.keys()), y=list(status_data.values()),
                      color=list(status_data.keys()), color_discrete_sequence=['#1a1a1a','#555555','#888888','#aaaaaa','#cccccc'])
        fig3.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                            font_color='#888888', showlegend=False,
                            xaxis=dict(gridcolor='#e2e2e2'), yaxis=dict(gridcolor='#e2e2e2'), margin=dict(t=20))
        st.plotly_chart(fig3, use_container_width=True)

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: LIVE TRIAGE
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "Live Triage":
    st.markdown("# Live AI Triage")
    st.markdown('<p style="color:#888888;">Upload a bug JSON file or use the default queue. The AI agent returns priorities, risk scores, and fix recommendations.</p>', unsafe_allow_html=True)
    st.divider()

    # ── Bug Source Selection ──────────────────────────────────────────────────
    st.markdown('<div class="section-header">Bug Source</div>', unsafe_allow_html=True)

    source_mode = st.radio(
        "Select bug source",
        ["Upload JSON file", "Use default (new_bugs.json)"],
        horizontal=True
    )

    bugs_to_triage = None
    source_label   = ""

    if source_mode == "Upload JSON file":
        st.markdown("""
        <div class="upload-zone">

          <div style="color:#666666; margin-top:8px; font-size:0.9rem;">
            Upload a JSON file containing an array of bug report objects<br>
            <span style="font-family:'IBM Plex Mono',monospace; color:#888888; font-size:0.8rem;">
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
                    st.error("JSON parsed but no bug array found. Expected a top-level array or `{ 'bugs': [...] }`.")
                else:
                    # Validate required fields
                    required = {'bug_id', 'title', 'description'}
                    missing  = [b.get('bug_id', f'item#{i}') for i, b in enumerate(bugs_to_triage)
                                if not required.issubset(b.keys())]
                    if missing:
                        st.warning(f"{len(missing)} bug(s) missing required fields (bug_id, title, description): {missing[:5]}")

                    source_label = f"{uploaded_file.name} ({len(bugs_to_triage)} bugs)"
                    st.success(f"Loaded {len(bugs_to_triage)} bugs from {uploaded_file.name}")

                    with st.expander("Preview loaded bugs", expanded=False):
                        for b in bugs_to_triage[:10]:
                            st.markdown(
                                f"**{b.get('bug_id','?')}** · {b.get('title','?')} "
                                f"· `{b.get('module_id','?')}` · {b.get('affected_users_count','?')} users"
                            )
                        if len(bugs_to_triage) > 10:
                            st.caption(f"…and {len(bugs_to_triage)-10} more")

            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON: {e}")
            except Exception as e:
                st.error(f"Error reading file: {e}")
        else:
            st.info("Upload a .json file to begin, or switch to the default source.")

    else:  # Default new_bugs.json
        default_bugs = api_get("/bugs/incoming")
        if default_bugs:
            bugs_to_triage = default_bugs
            source_label   = f"new_bugs.json ({len(default_bugs)} bugs)"
            st.info(f"Using default queue — {len(default_bugs)} bugs loaded from new_bugs.json")
            with st.expander("Preview queued bugs", expanded=False):
                for b in default_bugs:
                    st.markdown(f"**{b['bug_id']}** · {b['title']} · `{b['module_id']}` · {b['affected_users_count']} users")

    # ── Filters (only shown when bugs are loaded) ─────────────────────────────
    if bugs_to_triage:
        st.divider()
        st.markdown('<div class="section-header">Filters</div>', unsafe_allow_html=True)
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
        if st.button("Run Triage", use_container_width=True, disabled=len(filtered) == 0):
            progress = st.progress(0, text="Initialising AI agent…")
            with st.spinner(f"Triaging {len(filtered)} bugs with {short_active}… (30–120 sec)"):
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
                st.success(f"Triaged {len(results)} bugs in {elapsed:.1f}s using {short_active}")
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
                                font_color='#888888',
                                xaxis=dict(gridcolor='#e2e2e2'), yaxis=dict(gridcolor='#e2e2e2', range=[0,100]),
                                margin=dict(t=20))
        st.plotly_chart(fig_risk, use_container_width=True)

        # Export
        st.divider()
        st.markdown('<div class="section-header">Export</div>', unsafe_allow_html=True)
        ec1, ec2 = st.columns(2)
        with ec1:
            try:
                r = requests.post(f"{API_BASE}/export/csv", json=results, timeout=30)
                st.download_button("Download CSV", data=r.content,
                    file_name=f"triaged_bugs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv", use_container_width=True)
            except:
                csv_str = pd.DataFrame(results).to_csv(index=False)
                st.download_button("Download CSV", data=csv_str, file_name="triaged_bugs.csv",
                                   mime="text/csv", use_container_width=True)
        with ec2:
            json_str = json.dumps(results, indent=2)
            st.download_button("Download JSON", data=json_str,
                file_name=f"triaged_bugs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json", use_container_width=True)

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: SUBMIT BUG
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "Submit Bug":
    st.markdown("# Submit & Instantly Triage a Bug")
    st.markdown('<p style="color:#888888;">Fill in bug details — the AI agent returns a full triage report in seconds.</p>', unsafe_allow_html=True)
    st.divider()

    modules_data = api_get("/modules")
    module_ids   = [m['id'] for m in modules_data]   if modules_data else []
    module_names = {m['id']: m['name'] for m in modules_data} if modules_data else {}

    short_active = active_model.split("/")[-1].replace("genailab-maas-","")
    st.markdown(f'<span class="model-tag">{short_active}</span>', unsafe_allow_html=True)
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
        submitted = st.form_submit_button("Analyse & Triage", use_container_width=True)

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
            with st.spinner("Analysing bug…"):
                result = api_post("/triage/single", payload)

            if result and 'error' not in result:
                st.success("Triage complete.")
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
elif page == "Bug History":
    st.markdown("# Historical Bug Database")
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
                return {"Critical":"background-color:#fef2f2;color:#b91c1c",
                        "High"    :"background-color:#fff7ed;color:#c2410c",
                        "Medium"  :"background-color:#fefce8;color:#854d0e",
                        "Low"     :"background-color:#f0fdf4;color:#166534"}.get(val,'')

            st.dataframe(df[show_cols].style.applymap(colour_severity, subset=['severity']),
                         use_container_width=True, hide_index=True)
            csv_str = df.to_csv(index=False)
            st.download_button("Export filtered data as CSV", data=csv_str,
                               file_name="bug_history.csv", mime="text/csv")

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: DEPENDENCY MAP
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "Dependency Map":
    st.markdown("# Module Dependency Graph")
    st.markdown('<p style="color:#888888;">Visualise blast radius — which modules cascade failures downstream.</p>', unsafe_allow_html=True)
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
            go.Scatter(x=edges_x, y=edges_y, mode='lines', line=dict(width=1, color='#cccccc'), hoverinfo='none'),
            go.Scatter(x=node_x, y=node_y, mode='markers+text', hoverinfo='text',
                       text=[m['id'] for m in modules], textposition="top center", hovertext=node_text,
                       marker=dict(size=22, color='#1a1a1a', line=dict(color='#555555', width=2)),
                       textfont=dict(color='#1a1a1a', size=10, family='IBM Plex Mono'))
        ],
        layout=go.Layout(paper_bgcolor='#f7f7f7', plot_bgcolor='#f7f7f7', showlegend=False,
                         hovermode='closest', margin=dict(t=20,b=20,l=20,r=20), height=550,
                         xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                         yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                         font=dict(color='#888888'))
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown('<div class="section-header">Module Dependency Reference</div>', unsafe_allow_html=True)
    rows = [{"Module ID": m['id'], "Module Name": m['name'],
             "Depends On": ', '.join(m.get('dependencies',[])) or '—',
             "Dep Count": len(m.get('dependencies',[]))} for m in modules]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)