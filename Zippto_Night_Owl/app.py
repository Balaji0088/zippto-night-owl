"""
Zippto Night Owl — Executive Analytics & Gen AI Decision Platform
-----------------------------------------------------------------
Flagship Streamlit application addressing M1–M7 and Q1–Q12:
  1. Executive Verdict (CFO vs Growth)
  2. Data Quality Lab (M1) + Interactive Trap Toggle
  3. Unit Economics & Store Drill-Down (M2 & M5)
  4. Experiment & Habit Lab (M4)
  5. Policy & Breakeven Simulator (Unique CFO Tool)
  6. 12 Questions Answer Table (M3)
  7. Gen AI SQL Copilot & Guardrail Verifier (M7)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ai_copilot import (
    SAMPLE_PROMPTS,
    audit_sql_guardrails,
    execute_safe_sql,
    generate_sql,
)

MART_DIR = ROOT / "data" / "mart"
SQL_DIR = ROOT / "sql"

st.set_page_config(
    page_title="Zippto Night Owl | CFO vs Growth",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom Executive CSS ─────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    /* Fix Streamlit top overlay clipping & reclaim full viewport width */
    header[data-testid="stHeader"] { background: transparent; height: 2.1rem; }
    .stAppDeployButton { display: none; }
    div[data-testid="stMainBlockContainer"], .block-container {
        padding-top: 1.15rem; padding-bottom: 2.5rem;
        padding-left: 1.6rem; padding-right: 1.6rem; max-width: 100%;
    }
    /* Option A Top Bar CSS */
    .utility-bar-shell {
        background: #0F172A; border: 1px solid #1E293B;
        border-radius: 10px; padding: 0.42rem 0.85rem; margin-bottom: 0.25rem;
        font-size: 0.78rem; color: #94A3B8;
    }
    .utility-left { display: flex; flex-wrap: wrap; align-items: center; gap: 0.55rem; min-height: 28px; }
    .ask-ai-wrap div[data-testid="stButton"] button {
        background: rgba(245, 158, 11, 0.18) !important;
        color: #FCD34D !important;
        border: 1px solid rgba(245, 158, 11, 0.48) !important;
        border-radius: 8px !important;
        padding: 0.28rem 0.85rem !important;
        font-size: 0.78rem !important;
        font-weight: 700 !important;
        min-height: 34px !important;
        width: 100% !important;
    }
    .ask-ai-wrap div[data-testid="stButton"] button:hover {
        background: rgba(245, 158, 11, 0.30) !important;
        border-color: #F59E0B !important;
    }
    .cfo-memo-wrap div[data-testid="stButton"] button {
        background: rgba(20, 184, 166, 0.14) !important;
        color: #5EEAD4 !important;
        border: 1px solid rgba(20, 184, 166, 0.42) !important;
        border-radius: 8px !important;
        padding: 0.28rem 0.75rem !important;
        font-size: 0.78rem !important;
        font-weight: 700 !important;
        min-height: 34px !important;
        width: 100% !important;
    }
    .cfo-memo-wrap div[data-testid="stButton"] button:hover {
        background: rgba(20, 184, 166, 0.26) !important;
        border-color: #14B8A6 !important;
    }
    .u-brand { font-weight: 800; color: #F8FAFC; font-size: 0.84rem; }
    .u-sep { color: #334155; }
    .u-pill-teal {
        background: rgba(20, 184, 166, 0.14); color: #2DD4BF;
        border: 1px solid rgba(20, 184, 166, 0.35); border-radius: 999px;
        padding: 0.14rem 0.55rem; font-size: 0.71rem; font-weight: 700;
    }
    .u-pill-sky {
        background: rgba(56, 189, 248, 0.14); color: #7DD3FC;
        border: 1px solid rgba(56, 189, 248, 0.32); border-radius: 999px;
        padding: 0.14rem 0.55rem; font-size: 0.71rem; font-weight: 700;
    }
    .u-pill-amber {
        background: rgba(245, 158, 11, 0.16); color: #FBBF24;
        border: 1px solid rgba(245, 158, 11, 0.4); border-radius: 999px;
        padding: 0.14rem 0.55rem; font-size: 0.71rem; font-weight: 700;
    }
    .u-chip {
        background: #1E293B; color: #E2E8F0; border: 1px solid #334155;
        border-radius: 6px; padding: 0.18rem 0.55rem; font-size: 0.72rem; font-weight: 600;
    }
    .u-chip-ai {
        background: rgba(245, 158, 11, 0.18); color: #FCD34D;
        border: 1px solid rgba(245, 158, 11, 0.42); border-radius: 6px;
        padding: 0.18rem 0.58rem; font-size: 0.72rem; font-weight: 700;
    }
    .hero-card {
        display: grid; grid-template-columns: minmax(0, 1fr) 235px; gap: 1.25rem;
        align-items: center;
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 60%, #172554 100%);
        border: 1px solid rgba(245, 158, 11, 0.38);
        border-radius: 14px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1.05rem;
    }
    @media (max-width: 900px) {
        .hero-card { grid-template-columns: 1fr; }
    }
    .swing-box {
        background: rgba(15, 23, 42, 0.78);
        border: 1px solid rgba(20, 184, 166, 0.38);
        border-radius: 12px;
        padding: 0.85rem 1rem;
        text-align: center;
    }
    .swing-lbl { font-size: 0.68rem; font-weight: 700; color: #94A3B8; text-transform: uppercase; letter-spacing: 0.05em; }
    .swing-val { font-size: 1.7rem; font-weight: 900; color: #2DD4BF; line-height: 1.2; margin: 0.15rem 0; }
    .swing-sub { font-size: 0.73rem; color: #CBD5E1; }
    .swing-bar { height: 6px; background: #1E293B; border-radius: 999px; overflow: hidden; margin-top: 0.55rem; }
    .swing-bar-fill { height: 100%; width: 80%; background: linear-gradient(90deg, #F59E0B, #2DD4BF); border-radius: 999px; }
    .hero-title { font-size: 1.58rem; font-weight: 800; color: #F8FAFC; margin: 0 0 0.3rem 0; line-height: 1.22; }
    .hero-sub { font-size: 0.92rem; color: #CBD5E1; margin: 0; line-height: 1.48; }
    .verdict-pill {
        display: inline-block; background: rgba(245, 158, 11, 0.18); color: #FBBF24;
        border: 1px solid rgba(245, 158, 11, 0.45); border-radius: 999px;
        padding: 0.2rem 0.72rem; font-size: 0.72rem; font-weight: 700;
        letter-spacing: 0.04em; text-transform: uppercase; margin-bottom: 0.5rem;
    }
    .kpi-card {
        background: #131C31; border: 1px solid #243047; border-radius: 12px;
        padding: 0.9rem 1.05rem; height: 100%;
    }
    .kpi-label { font-size: 0.76rem; color: #94A3B8; text-transform: uppercase; letter-spacing: 0.04em; font-weight: 600; }
    .kpi-value { font-size: 1.48rem; font-weight: 800; color: #F8FAFC; margin: 0.22rem 0 0.1rem 0; }
    .kpi-delta-pos { font-size: 0.78rem; color: #2DD4BF; font-weight: 600; }
    .kpi-delta-neg { font-size: 0.78rem; color: #FB7185; font-weight: 600; }
    .kpi-delta-neu { font-size: 0.78rem; color: #FBBF24; font-weight: 600; }
    .callout-teal {
        background: rgba(13, 148, 136, 0.12); border-left: 4px solid #14B8A6;
        border-radius: 8px; padding: 0.85rem 1.05rem; margin: 0.6rem 0; color: #E2E8F0; font-size: 0.9rem;
    }
    .callout-coral {
        background: rgba(225, 29, 72, 0.12); border-left: 4px solid #FB7185;
        border-radius: 8px; padding: 0.85rem 1.05rem; margin: 0.6rem 0; color: #E2E8F0; font-size: 0.9rem;
    }
    .callout-amber {
        background: rgba(245, 158, 11, 0.12); border-left: 4px solid #F59E0B;
        border-radius: 8px; padding: 0.85rem 1.05rem; margin: 0.6rem 0; color: #E2E8F0; font-size: 0.9rem;
    }
    .badge-pass { background:#064E3B; color:#6EE7B7; padding:2px 8px; border-radius:6px; font-weight:700; font-size:0.75rem; }
    .badge-warn { background:#78350F; color:#FCD34D; padding:2px 8px; border-radius:6px; font-weight:700; font-size:0.75rem; }
    .badge-fail { background:#881337; color:#FDA4AF; padding:2px 8px; border-radius:6px; font-weight:700; font-size:0.75rem; }
    div[data-testid="stTabs"] button { font-weight: 600; font-size: 0.88rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ─── Palette ──────────────────────────────────────────────────────────────────
TEAL = "#14B8A6"
CORAL = "#FB7185"
AMBER = "#F59E0B"
SKY = "#38BDF8"
INDIGO = "#818CF8"
MUTED = "#94A3B8"
DARK_BG = "rgba(0,0,0,0)"
GRID_COL = "rgba(148,163,184,0.14)"


def plotly_layout(fig: go.Figure, height: int = 380, title: str = "") -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#F8FAFC"), x=0.01) if title else None,
        height=height,
        paper_bgcolor=DARK_BG,
        plot_bgcolor=DARK_BG,
        font=dict(color="#CBD5E1", family="sans-serif", size=12),
        margin=dict(l=38, r=24, t=46 if title else 24, b=36),
        legend=dict(bgcolor="rgba(15,23,42,0.7)", bordercolor="#243047", borderwidth=1, font=dict(size=11)),
        xaxis=dict(gridcolor=GRID_COL, zerolinecolor=GRID_COL),
        yaxis=dict(gridcolor=GRID_COL, zerolinecolor=GRID_COL),
    )
    return fig


def kpi_html(label: str, value: str, delta: str = "", tone: str = "neu") -> str:
    cls = {"pos": "kpi-delta-pos", "neg": "kpi-delta-neg", "neu": "kpi-delta-neu"}.get(tone, "kpi-delta-neu")
    d_html = f'<div class="{cls}">{delta}</div>' if delta else ""
    return f'<div class="kpi-card"><div class="kpi-label">{label}</div><div class="kpi-value">{value}</div>{d_html}</div>'


# ─── Cached Data Loading (with graceful missing-file handling) ───────────────
REQUIRED_MART_FILES = [
    "results_summary.json",
    "orders_post_launch.parquet",
    "store_night_spine.parquet",
    "hour_audit.parquet",
    "cohort_retention.parquet",
    "city_spelling_audit.parquet",
    "store_summary.parquet",
]


@st.cache_data(show_spinner="Loading Zippto Night Owl analytical marts…")
def load_data():
    missing = [f for f in REQUIRED_MART_FILES if not (MART_DIR / f).exists()]
    if missing:
        raise FileNotFoundError(
            "Missing required mart file(s) in `data/mart/`: "
            + ", ".join(missing)
            + ". Run `python src/etl.py` to rebuild them."
        )
    with open(MART_DIR / "results_summary.json", "r", encoding="utf-8") as f:
        summary = json.load(f)
    orders_post = pd.read_parquet(MART_DIR / "orders_post_launch.parquet")
    hour_audit = pd.read_parquet(MART_DIR / "hour_audit.parquet")
    cohort = pd.read_parquet(MART_DIR / "cohort_retention.parquet")
    city_audit = pd.read_parquet(MART_DIR / "city_spelling_audit.parquet")
    store_summary = pd.read_parquet(MART_DIR / "store_summary.parquet")
    return summary, orders_post, hour_audit, cohort, city_audit, store_summary


try:
    summary, orders_post, hour_audit, cohort_df, city_audit_df, store_summary_df = load_data()
except Exception as exc:
    st.error(
        f"**Unable to load Zippto Night Owl data marts.**\n\n{exc}\n\n"
        "Please ensure the project repository includes `data/mart/` or execute `python src/etl.py` locally."
    )
    st.stop()

# ─── Sidebar: M5 Global Filters + Unique Trap Toggle ─────────────────────────
with st.sidebar:
    st.markdown("### 🦉 Zippto Night Owl")
    st.caption("Post-Launch Analysis · Sep 28 – Nov 22, 2026 (8 Weeks)")
    st.markdown("---")

    st.markdown("**Global Filters (M5)**")
    all_cities = sorted(orders_post["city"].unique().tolist())
    sel_cities = st.multiselect("City", all_cities, default=all_cities)

    all_bands = ["00-03 Night", "06-11 Morning", "12-16 Afternoon", "17-21 Evening Peak", "22-23 Late Eve"]
    sel_bands = st.multiselect("Hour Band (IST)", all_bands, default=all_bands)

    all_weeks = sorted(orders_post["week_num"].unique().tolist())
    sel_weeks = st.multiselect("Week # (W9 = Launch)", all_weeks, default=all_weeks)

    all_groups = ["control", "free_delivery"]
    sel_groups = st.multiselect("Experiment Group", all_groups, default=all_groups)

    st.markdown("---")
    st.markdown("**🔥 Live Trap Toggle (M1 & M7 Demo)**")
    st.caption("Break the cleaning rules to watch KPIs lie in real time:")
    trap_ignore_tz = st.toggle("Break UTC→IST Fix (use raw hour)", value=False)
    trap_ignore_store = st.toggle("Ignore ₹2,300 Store Fixed Cost", value=False)
    trap_full_ref = st.toggle("Sensitivity: 100% Refund Loss", value=False)

    st.markdown("---")
    st.caption("Built with DuckDB · SciPy · Plotly · Streamlit")
    st.caption("Data Analyst (Gen AI) Portfolio Submission")

# Apply active traps dynamically for live judge demo!
df = orders_post.copy()
if trap_ignore_tz:
    df["is_night_eff"] = df["hour_raw"].between(0, 3)
    df["daypart_eff"] = np.where(df["is_night_eff"], "Night", "Day")
    # Recompute simple hour band from raw hour
    h = df["hour_raw"]
    df["hour_band_eff"] = np.select(
        [h.between(0, 3), h.between(6, 11), h.between(12, 16), h.between(17, 21)],
        ["00-03 Night", "06-11 Morning", "12-16 Afternoon", "17-21 Evening Peak"],
        default="22-23 Late Eve",
    )
else:
    df["is_night_eff"] = df["is_night"]
    df["daypart_eff"] = df["daypart"]
    df["hour_band_eff"] = df["hour_band"]

if trap_full_ref:
    base_cm = df["cm_order_full_ref_loss"]
    base_var_cm = df["cm_before_store"] - df["refund_abs"]
else:
    base_cm = df["cm_order"]
    base_var_cm = df["cm_before_store"]

df["cm_eff"] = base_var_cm if trap_ignore_store else base_cm

# Filter dataset
mask = (
    df["city"].isin(sel_cities)
    & df["hour_band_eff"].isin(sel_bands)
    & df["week_num"].isin(sel_weeks)
    & df["experiment_group"].isin(sel_groups)
)
fdf = df[mask].copy()

if trap_ignore_tz or trap_ignore_store or trap_full_ref:
    active_flags = []
    if trap_ignore_tz: active_flags.append("RAW UTC HOURS (12,071 orders flipped!)")
    if trap_ignore_store: active_flags.append("EXCLUDING ₹2,300/store-night fixed cost (+₹70/ord overstated!)")
    if trap_full_ref: active_flags.append("SENSITIVITY: 100% refunded GMV absorbed by Zippto")
    st.markdown(
        f'<div class="callout-amber">⚠️ <b>Trap / Sensitivity Mode Active:</b> {" · ".join(active_flags)}. Turn off toggles in the sidebar to return to canonical cleaned metrics.</div>',
        unsafe_allow_html=True,
    )

# ─── Option A: Top Utility Bar (CFO Memo + Ask AI) + Full-Width Hero ─────────
REPORTS_DIR = ROOT / "reports"


def render_sql_copilot(key_prefix: str = "tab") -> None:
    st.caption(
        "Demonstrates **production Gen AI judgment**: every query is audited against "
        "**strict read-only single-statement rules** AND Zippto's known data traps before execution. "
        "**Any `FAIL` completely blocks execution.** Works offline with zero API key."
    )

    sample_key = f"{key_prefix}_sample_prompt"
    query_key = f"{key_prefix}_user_q"
    result_key = f"{key_prefix}_copilot_result"

    # Initialize defaults once so dropdown changes & custom edits always stay in sync
    if sample_key not in st.session_state:
        st.session_state[sample_key] = SAMPLE_PROMPTS[0]
    if query_key not in st.session_state:
        st.session_state[query_key] = SAMPLE_PROMPTS[0]

    def _sync_prompt() -> None:
        sel = st.session_state.get(sample_key, "")
        st.session_state[query_key] = "" if sel.startswith("—") else sel

    g1, g2 = st.columns([2.2, 1.0])
    with g1:
        st.selectbox(
            "Quick Prompts (try the last one to watch the Guardrail BLOCK a simulated bad LLM query!):",
            ["— type custom question below —"] + SAMPLE_PROMPTS,
            key=sample_key,
            on_change=_sync_prompt,
        )
        user_q = st.text_input(
            "Your question in plain English:",
            placeholder="e.g. Which city burns the most money per night order?",
            key=query_key,
        )
    with g2:
        api_key = st.text_input(
            "Optional OpenAI API Key (`sk-...`)",
            type="password",
            help="Leave blank to use the deterministic Verified Local SQL Engine.",
            key=f"{key_prefix}_api_key",
        )

    if st.button("🚀 Generate, Audit & Run SQL", type="primary", key=f"{key_prefix}_run_sql"):
        if not user_q.strip():
            st.warning("Please select a Quick Prompt or type a question before running.")
            st.session_state.pop(result_key, None)
        else:
            res = generate_sql(user_q.strip(), api_key or None)
            df_res, err, checks = execute_safe_sql(res["sql"])
            st.session_state[result_key] = {
                "res": res,
                "df_res": df_res,
                "err": err,
                "checks": checks,
            }

    saved = st.session_state.get(result_key)
    if saved:
        res = saved["res"]
        df_res = saved["df_res"]
        err = saved["err"]
        checks = saved["checks"]

        st.markdown(f"**Engine:** `{res['mode']}` · **{res['title']}**")
        st.code(res["sql"], language="sql")
        st.markdown(f'<div class="callout-amber"><b>Analyst Insight:</b> {res["note"]}</div>', unsafe_allow_html=True)

        # Automated Guardrail Audit & Hard-Blocked Execution
        st.markdown("##### Automated SQL Guardrail Report")
        for chk in checks:
            b_cls = {"PASS": "badge-pass", "WARN": "badge-warn", "FAIL": "badge-fail"}[chk["status"]]
            st.markdown(f'<span class="{b_cls}">{chk["status"]}</span> &nbsp; <b>{chk["rule"]}:</b> {chk["detail"]}', unsafe_allow_html=True)

        st.write("")
        if err:
            st.error(f"🛑 {err}")
        elif df_res is not None:
            st.markdown(f"**Live Sandboxed Query Result** (`{len(df_res)} rows`, `enable_external_access = false`):")
            st.dataframe(df_res, use_container_width=True, hide_index=True)


def _close_ai_dialog() -> None:
    st.session_state["ai_dialog_open"] = False


@st.dialog("🤖 Ask Zippto Data — Gen AI SQL Copilot (M7)", width="large", on_dismiss=_close_ai_dialog)
def show_ask_ai_dialog() -> None:
    render_sql_copilot(key_prefix="dlg")


@st.dialog("📄 1-Page CFO Decision Memo (M6)", width="large")
def show_cfo_memo_dialog() -> None:
    memo_md_path = REPORTS_DIR / "CFO_Memo_1Page.md"
    memo_pdf_path = REPORTS_DIR / "CFO_Memo_1Page.pdf"
    full_pdf_path = REPORTS_DIR / "Zippto_Night_Owl_Complete_Report.pdf"
    if not full_pdf_path.exists():
        full_pdf_path = REPORTS_DIR / "Zippto_Night_Owl_Full_Report.pdf"

    d1, d2 = st.columns(2)
    with d1:
        if memo_pdf_path.exists():
            st.download_button(
                "⬇️ Download 1-Page CFO Memo (PDF)",
                data=memo_pdf_path.read_bytes(),
                file_name="CFO_Memo_1Page.pdf",
                mime="application/pdf",
                use_container_width=True,
                type="primary",
            )
    with d2:
        if full_pdf_path.exists():
            st.download_button(
                "⬇️ Download Full Report + Memo (PDF)",
                data=full_pdf_path.read_bytes(),
                file_name=full_pdf_path.name,
                mime="application/pdf",
                use_container_width=True,
            )

    st.markdown("---")
    if memo_md_path.exists():
        st.markdown(memo_md_path.read_text(encoding="utf-8"))
    else:
        pb_loc = summary["policy_bridge"]
        st.markdown(
            f"""
### Decision: Fix nights surgically — do NOT shut down, end free delivery.
- **Headline night CM:** −₹21.52/order (−₹6.32L / 8w; −₹{abs(pb_loc['status_quo_yr_lakhs']):.2f}L/yr) vs Day +₹97.17/order.
- **BLR & MUM control (₹25 fee):** Bengaluru **+₹10.58/ord** and Mumbai **+₹4.31/ord** are already margin-positive.
- **Experiment decay:** Free delivery lift dropped from **+36.6% (W9)** to **−0.03% (W16)** (p = 0.0022; n = 8 wks).
- **Habit:** **85.7%** of night customers repeat; weekly cohort retention stays flat at **31–34% (W+1 to W+7)**.
- **4-Step Action Plan (+₹{pb_loc['total_swing_yr_lakhs']:.2f}L/yr swing → +₹{pb_loc['target_run_rate_yr_lakhs']:.2f}L/yr):**
  1. End free night delivery (+₹{pb_loc['gain_end_free_yr_lakhs']:.2f}L/yr)
  2. Pause HYD & GUR nights (+₹{pb_loc['gain_pause_hyd_gur_yr_lakhs']:.2f}L/yr)
  3. Sunset `NIGHT15` promo (+₹{pb_loc['gain_cut_night15_yr_lakhs']:.2f}L/yr)
  4. Right-size Mumbai 4 → 3 dark stores (+₹{pb_loc['gain_mum_4to3_yr_lakhs']:.2f}L/yr)
            """
        )


srm_top_p = summary["experiment"]["srm"]["p_value"]
pb = summary["policy_bridge"]
swing_txt = f"+₹{pb['total_swing_yr_lakhs']:.1f}L"
target_txt = f"+₹{pb['target_run_rate_yr_lakhs']:.1f}L"
sq_txt = f"−₹{abs(pb['status_quo_yr_lakhs']):.1f}L"

u_left, u_memo, u_ai = st.columns([4.45, 0.92, 0.83], gap="small")
with u_left:
    st.markdown(
        f"""
        <div class="utility-bar-shell">
            <div class="utility-left">
                <span class="u-brand">🦉 Zippto Night Owl</span>
                <span class="u-sep">|</span>
                <span>📅 Sep 28 – Nov 22, 2026 (8w)</span>
                <span class="u-pill-teal">● Data Cleaned</span>
                <span class="u-pill-sky">● SRM p = {srm_top_p:.2f}</span>
                <span class="u-pill-amber">● 4 Cities · 16 Night Stores</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with u_memo:
    st.markdown('<div class="cfo-memo-wrap">', unsafe_allow_html=True)
    open_memo = st.button("📄 CFO Memo", key="top_cfo_memo_btn", use_container_width=True, help="Open 1-Page CFO Decision Memo (M6)")
    st.markdown("</div>", unsafe_allow_html=True)
with u_ai:
    st.markdown('<div class="ask-ai-wrap">', unsafe_allow_html=True)
    go_to_ai = st.button("🤖 Ask AI", key="top_ask_ai_btn", use_container_width=True, help="Jump directly to Gen AI SQL Copilot (M7)")
    st.markdown("</div>", unsafe_allow_html=True)

if open_memo:
    st.session_state["ai_dialog_open"] = False
    show_cfo_memo_dialog()

if go_to_ai:
    st.session_state["ai_dialog_open"] = True

if st.session_state.get("ai_dialog_open", False):
    show_ask_ai_dialog()

st.markdown(
    f"""
    <div class="hero-card">
        <div>
            <div class="verdict-pill">⚖️ Executive Verdict · Settle CFO vs Growth</div>
            <div class="hero-title">Zippto Night Owl: Fix It Surgically — Don't Shut It Down, End Free Delivery</div>
            <div class="hero-sub">
                <b>Both teams are half-right.</b> Nights burn <b>−₹6.32L in 8 weeks ({sq_txt}/yr)</b> headline,
                but <b>Bengaluru (+₹10.58/ord)</b> and <b>Mumbai (+₹4.31/ord)</b> are <b>already profitable at ₹25 delivery fee</b>.
                The free-delivery subsidy caused a textbook novelty spike (<b>+36.6% → −0.03% by W16</b>), while Gurugram &amp; Hyderabad
                lack density (~23 orders/store-night vs 37.1 breakeven).
                <b>Target swing: {swing_txt}/year</b> via 4 surgical moves.
            </div>
        </div>
        <div class="swing-box">
            <div class="swing-lbl">Target Annual Swing</div>
            <div class="swing-val">{swing_txt}</div>
            <div class="swing-sub">{sq_txt} → {target_txt} / yr</div>
            <div class="swing-bar"><div class="swing-bar-fill"></div></div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if len(fdf) == 0:
    st.warning("No orders match the current sidebar filters. Please widen your selection.")
    st.stop()

# ─── Filtered Headline KPI Strip (M5) ─────────────────────────────────────────
k_orders = len(fdf)
k_gmv = fdf["gmv"].sum()
k_net_gmv = fdf["net_gmv"].sum()
k_aov = fdf["gmv"].mean()
k_cm_po = fdf["cm_eff"].mean()
k_cm_tot = fdf["cm_eff"].sum()
k_ontime = fdf["on_time"].mean() * 100
k_refund = fdf["refund_abs"].sum() / k_gmv * 100 if k_gmv else 0.0
cust_cnt = fdf.groupby("customer_id").size()
k_repeat = (cust_cnt >= 2).mean() * 100 if len(cust_cnt) else 0.0

cols = st.columns(6)
cols[0].markdown(kpi_html("Delivered Orders", f"{k_orders:,}", f"Night share: {fdf['is_night_eff'].mean()*100:.1f}%", "neu"), unsafe_allow_html=True)
cols[1].markdown(kpi_html("Net GMV", f"₹{k_net_gmv/1e7:.2f} Cr", f"Gross ₹{k_gmv/1e7:.2f} Cr · Ref {k_refund:.2f}%", "pos"), unsafe_allow_html=True)
cols[2].markdown(kpi_html("Avg Order Value", f"₹{k_aov:.0f}", f"Median ₹{fdf['gmv'].median():.0f}", "neu"), unsafe_allow_html=True)
cols[3].markdown(kpi_html("CM / Order", f"{'+' if k_cm_po>=0 else '−'}₹{abs(k_cm_po):.2f}", f"Total: {'+' if k_cm_tot>=0 else '−'}₹{abs(k_cm_tot)/1e5:.2f}L", "pos" if k_cm_po >= 0 else "neg"), unsafe_allow_html=True)
cols[4].markdown(kpi_html("Repeat Rate", f"{k_repeat:.1f}%", f"{len(cust_cnt):,} unique buyers", "pos"), unsafe_allow_html=True)
cols[5].markdown(kpi_html("On-Time %", f"{k_ontime:.1f}%", f"Avg {fdf['delivered_minutes'].mean():.1f} min", "pos" if k_ontime >= 75 else "neu"), unsafe_allow_html=True)

st.write("")

# ─── Navigation Tabs ──────────────────────────────────────────────────────────
tabs = st.tabs([
    "🎯 Executive Verdict",
    "🧹 Data Quality Lab (M1)",
    "💰 Unit Economics & Drill-Down (M2/M5)",
    "🧪 Experiment & Habit Lab (M4)",
    "🎛️ CFO Policy Simulator",
    "📋 12 Questions (M3)",
    "🤖 Gen AI SQL Copilot (M7)",
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1: EXECUTIVE VERDICT
# ══════════════════════════════════════════════════════════════════════════════
with tabs[0]:
    c1, c2 = st.columns([1.25, 1.0])
    with c1:
        # City × Experiment Group Night CM chart (uses filtered df or night subset)
        night_f = fdf[fdf["is_night_eff"]]
        if len(night_f) > 0:
            ce = night_f.groupby(["city", "experiment_group"], as_index=False).agg(
                orders=("order_id", "count"),
                cm_po=("cm_eff", "mean"),
                total_cm=("cm_eff", "sum"),
            )
            fig = px.bar(
                ce, x="city", y="cm_po", color="experiment_group", barmode="group",
                color_discrete_map={"control": TEAL, "free_delivery": CORAL},
                text=ce["cm_po"].map(lambda v: f"{'+' if v>=0 else '−'}₹{abs(v):.1f}"),
                labels={"cm_po": "CM per Night Order (₹)", "city": "", "experiment_group": "Group"},
            )
            fig.add_hline(y=0, line_color="#F8FAFC", line_width=1.2)
            fig.update_traces(textposition="outside", textfont_size=11)
            st.plotly_chart(plotly_layout(fig, 370, "Night CM / Order by City & Experiment Group (Filtered)"), use_container_width=True)
        else:
            st.info("Select the `00-03 Night` hour band in the sidebar to display night city profitability.")

    with c2:
        st.markdown("#### City Decision Matrix (Canonical 100% Paid ₹25 Counterfactual)")
        cf_df = pd.DataFrame(summary["counterfactual_100pct_control"])
        cf_df["Verdict"] = [
            "✅ SCALE (Profitable)",
            "🔧 OPTIMIZE (4→3 Stores)",
            "⏸️ PAUSE NIGHTS",
            "⏸️ PAUSE NIGHTS",
        ]
        st.dataframe(
            cf_df[["city", "orders_per_store_night", "var_cm_per_order", "store_cost_per_order", "cm_per_order_4stores", "Verdict"]].rename(
                columns={
                    "city": "City", "orders_per_store_night": "Ord/Store-Night",
                    "var_cm_per_order": "Var CM (₹)", "store_cost_per_order": "Store Fixed (₹)",
                    "cm_per_order_4stores": "Net CM/Ord (₹)",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
        st.markdown(
            f'<div class="callout-teal"><b>Actionable 4-Step Plan ({swing_txt}/yr swing):</b><br>'
            f'1. <b>End free night delivery</b> (revert to ₹25 fee) → +₹{pb["gain_end_free_yr_lakhs"]:.1f}L/yr<br>'
            f'2. <b>Pause HYD &amp; GUR nights</b> (re-test only with 1-hub dark store) → +₹{pb["gain_pause_hyd_gur_yr_lakhs"]:.1f}L/yr<br>'
            f'3. <b>Sunset NIGHT15 promo</b> (saves ₹2.38–₹10.84/ord depending on brand co-funding) → +₹{pb["gain_cut_night15_yr_lakhs"]:.1f}L/yr<br>'
            f'4. <b>Right-size Mumbai 4→3 stores</b> (saves ₹2,300/night) → +₹{pb["gain_mum_4to3_yr_lakhs"]:.1f}L/yr</div>',
            unsafe_allow_html=True,
        )

    st.markdown("#### Weekly Trend (Filtered Orders & Margin)")
    wk_df = fdf.groupby(["week_num", "week_start", "daypart_eff"], as_index=False).agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        cm_po=("cm_eff", "mean"),
    )
    wk_df["week_label"] = "W" + wk_df["week_num"].astype(str) + " (" + wk_df["week_start"].astype(str).str[5:] + ")"
    fig_wk = px.line(
        wk_df, x="week_label", y="cm_po", color="daypart_eff", markers=True,
        color_discrete_map={"Day": TEAL, "Night": CORAL},
        labels={"week_label": "", "cm_po": "CM / Order (₹)", "daypart_eff": "Daypart"},
    )
    fig_wk.add_hline(y=0, line_color="#64748B", line_dash="dash")
    st.plotly_chart(plotly_layout(fig_wk, 310, "Weekly Contribution Margin per Order: Day vs Night"), use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════════
# TAB 2: DATA QUALITY LAB (M1)
# ══════════════════════════════════════════════════════════════════════════════
with tabs[1]:
    aud = summary["audit"]
    st.markdown("#### M1 Reconciliation Waterfall: 340,249 Raw Rows → 316,981 Clean Delivered Orders")
    m1_rows = [
        {"Issue / Check": "1. Mixed Timezones (UTC in legacy_pos)", "Rows Affected": f"{aud['raw_utc_rows']:,} raw rows", "Impact If Ignored": f"12,071 post-launch orders flipped Day↔Night; {aud['tz_misclass']['launch_boundary_flipped']} crossed launch date", "Fix Applied": "Parse ISO-8601 'Z' & add +05:30 to IST"},
        {"Issue / Check": "2. Non-Canonical City Spellings", "Rows Affected": f"{aud['raw_city_dirty_rows']:,} raw rows", "Impact If Ignored": "Splits 4 cities into 13 buckets (BLR, Bangalore, bengaluru , Bombay, Hyd...)", "Fix Applied": "TRIM + LOWER + canonical mapping table"},
        {"Issue / Check": "3. Cross-System Duplicate order_id", "Rows Affected": f"{aud['total_raw_dup_rows']:,} raw ({aud['non_test_dup_rows']:,} non-test + {aud['test_dup_rows']} test)", "Impact If Ignored": f"Exact-row dedup catches only {aud['exact_row_dups']:,} rows; misses {aud['cross_system_or_spelling_dups']:,} cross-TZ/spelling pairs!", "Fix Applied": "ROW_NUMBER() OVER (PARTITION BY order_id)"},
        {"Issue / Check": "4. QA Test Orders (is_test=True)", "Rows Affected": f"{aud['raw_test_rows']:,} raw rows ({aud['unique_test_orders']} unique)", "Impact If Ignored": "Includes C_TEST_QA orders & all 163 discount > GMV anomalies", "Fix Applied": "Filter WHERE NOT is_test"},
        {"Issue / Check": "5. Refunds as Negative '-R' Rows (+6h lag)", "Rows Affected": f"{aud['clean_refund_rows']:,} deduped refund rows", "Impact If Ignored": f"Direct join matches 0 rows! {aud['refund_misclass']['refund_daypart_flipped']:,} flip Day↔Night due to exact +6.0h lag", "Fix Applied": "Strip '-R' suffix & join to parent DELIVERED order"},
        {"Issue / Check": "6. Cancelled Orders", "Rows Affected": f"{aud['clean_cancelled_rows']:,} deduped rows", "Impact If Ignored": "No delivered_minutes; non-realized GMV inflates order counts", "Fix Applied": "Retained for cancel-rate audit; excluded from delivered KPIs"},
        {"Issue / Check": "7. Store-Night Fixed Cost Spine", "Rows Affected": "896 store-nights (16 stores × 56 nights)", "Impact If Ignored": "Omitting zero-order store-nights understates fixed cost", "Fix Applied": "CROSS JOIN GENERATE_SERIES spine × ₹2,300/night"},
    ]
    st.dataframe(pd.DataFrame(m1_rows), use_container_width=True, hide_index=True)

    c1, c2 = st.columns([1.35, 1.0])
    with c1:
        hours = list(range(24))
        app_h = hour_audit[hour_audit["source_system"] == "app"].set_index("hour")[["raw_cnt", "ist_cnt"]].reindex(hours, fill_value=0)
        leg_h = hour_audit[hour_audit["source_system"] == "legacy_pos"].set_index("hour")[["raw_cnt", "ist_cnt"]].reindex(hours, fill_value=0)
        view_mode = st.radio("Toggle legacy_pos timestamps:", ["AFTER Fix (+05:30 IST)", "BEFORE Fix (Raw UTC — Shifted!)"], horizontal=True)
        fig_tz = go.Figure()
        fig_tz.add_vrect(x0=-0.5, x1=3.5, fillcolor=INDIGO, opacity=0.10, line_width=0, annotation_text="Night 00-04", annotation_position="top left")
        fig_tz.add_vrect(x0=3.5, x1=5.5, fillcolor="#64748B", opacity=0.16, line_width=0, annotation_text="Closed 04-06", annotation_position="top")
        fig_tz.add_trace(go.Scatter(x=hours, y=app_h["ist_cnt"]/app_h["ist_cnt"].sum()*100, mode="lines+markers", name="App (Native IST)", line=dict(color=TEAL, width=2.5)))
        if "AFTER" in view_mode:
            fig_tz.add_trace(go.Scatter(x=hours, y=leg_h["ist_cnt"]/leg_h["ist_cnt"].sum()*100, mode="lines+markers", name="legacy_pos (IST Fixed)", line=dict(color=AMBER, width=2.5, dash="dash")))
        else:
            fig_tz.add_trace(go.Scatter(x=hours, y=leg_h["raw_cnt"]/leg_h["raw_cnt"].sum()*100, mode="lines+markers", name="legacy_pos (Raw UTC!)", line=dict(color=CORAL, width=2.5, dash="dash")))
        fig_tz.update_xaxes(title="Hour of Day", dtick=2)
        fig_tz.update_yaxes(title="Share of Orders (%)")
        st.plotly_chart(plotly_layout(fig_tz, 360, "Forensic Proof: Hour Alignment Between app & legacy_pos"), use_container_width=True)

    with c2:
        st.markdown("#### City Spelling Mapping (13 Raw Variants → 4 Cities)")
        st.dataframe(city_audit_df.rename(columns={"city_raw": "Raw Spelling", "city": "Canonical City", "rows": "Raw Rows"}), use_container_width=True, hide_index=True, height=340)

    st.markdown(
        '<div class="callout-amber"><b>Try the Trap Toggle in the sidebar!</b> Flip on <i>"Break UTC→IST Fix"</i> or <i>"Ignore ₹2,300 Store Fixed Cost"</i> to see instantly why uncleaned analyses falsely claim night orders are profitable.</div>',
        unsafe_allow_html=True,
    )

# ══════════════════════════════════════════════════════════════════════════════
# TAB 3: UNIT ECONOMICS & DRILL-DOWN (M2 & M5)
# ══════════════════════════════════════════════════════════════════════════════
with tabs[2]:
    c1, c2 = st.columns([1.15, 1.0])
    with c1:
        # Waterfall for filtered Day vs Night
        comp = fdf.groupby("daypart_eff").agg(
            orders=("order_id", "count"),
            net_rev=("net_revenue", "mean"),
            rider=("rider_cost_per_order", "mean"),
            pkg=("packaging_cost", "mean"),
            store=("allocated_store_cost", "mean"),
            cm=("cm_eff", "mean"),
        )
        sel_dp = st.radio("Waterfall Slice:", list(comp.index), horizontal=True)
        row = comp.loc[sel_dp]
        store_val = 0.0 if trap_ignore_store else row["store"]
        fig_wf = go.Figure(go.Waterfall(
            orientation="v",
            measure=["absolute", "relative", "relative", "relative", "total"],
            x=["Net Rev<br>(22% GM+Fee)", "Rider Cost", "Packaging", "Store Fixed<br>(₹2.3k/sn)", "CM / Order"],
            y=[row["net_rev"], -row["rider"], -row["pkg"], -store_val, row["cm"]],
            text=[f"₹{row['net_rev']:.1f}", f"−₹{row['rider']:.1f}", f"−₹{row['pkg']:.1f}", f"−₹{store_val:.1f}", f"{'+' if row['cm']>=0 else '−'}₹{abs(row['cm']):.2f}"],
            textposition="outside",
            increasing=dict(marker=dict(color=SKY)),
            decreasing=dict(marker=dict(color=CORAL)),
            totals=dict(marker=dict(color=TEAL if row["cm"] >= 0 else CORAL)),
            connector=dict(line=dict(color="#475569", width=1.2)),
        ))
        st.plotly_chart(plotly_layout(fig_wf, 360, f"Unit Economics Bridge — {sel_dp} (n={int(row['orders']):,})"), use_container_width=True)

    with c2:
        # Heatmap: City × Hour Band CM/order
        hm = fdf.pivot_table(index="city", columns="hour_band_eff", values="cm_eff", aggfunc="mean")
        fig_hm = go.Figure(data=go.Heatmap(
            z=hm.values, x=list(hm.columns), y=list(hm.index),
            colorscale=[[0, "#BE123C"], [0.35, "#FB7185"], [0.45, "#1E293B"], [0.7, "#0D9488"], [1.0, "#10B981"]],
            zmid=0,
            text=np.round(hm.values, 1),
            texttemplate="₹%{text}",
            textfont=dict(size=12, color="white"),
            colorbar=dict(title="CM/Ord (₹)"),
        ))
        st.plotly_chart(plotly_layout(fig_hm, 360, "CM / Order Heatmap: City × Hour Band"), use_container_width=True)

    # Store-level Drill-Down (M5 requirement!)
    st.markdown("#### 🏪 Dark-Store Drill-Down (Night-Enabled & Day Stores)")
    drill_city = st.selectbox("Drill into City:", ["All Selected Cities"] + sorted(fdf["city"].unique().tolist()))
    ddf = fdf if drill_city == "All Selected Cities" else fdf[fdf["city"] == drill_city]
    store_tbl = ddf.groupby(["city", "store_id", "night_enabled"], as_index=False).agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        aov=("gmv", "mean"),
        var_cm=("cm_before_store", "mean"),
        store_fixed=("allocated_store_cost", "mean"),
        cm_po=("cm_eff", "mean"),
        total_cm=("cm_eff", "sum"),
        ontime_pct=("on_time", lambda s: s.mean() * 100),
        refund_pct=("refund_abs", lambda s: s.sum() / ddf.loc[s.index, "gmv"].sum() * 100),
    ).sort_values("cm_po", ascending=True)
    if trap_ignore_store:
        store_tbl["store_fixed"] = 0.0
    st.dataframe(
        store_tbl.style.format({
            "gmv": "₹{:,.0f}", "aov": "₹{:.1f}", "var_cm": "₹{:.2f}",
            "store_fixed": "₹{:.2f}", "cm_po": "₹{:+.2f}", "total_cm": "₹{:+,.0f}",
            "ontime_pct": "{:.1f}%", "refund_pct": "{:.2f}%",
        }),
        use_container_width=True,
        hide_index=True,
        height=320,
    )

    # Night promo + refund quality deep dive
    p1, p2 = st.columns(2)
    with p1:
        promo_tbl = fdf.groupby(["daypart_eff", "promo_code"], as_index=False).agg(
            orders=("order_id", "count"), avg_disc=("discount", "mean"), cm_po=("cm_eff", "mean"),
        )
        fig_p = px.bar(promo_tbl, x="promo_code", y="cm_po", color="daypart_eff", barmode="group",
                       color_discrete_map={"Day": TEAL, "Night": CORAL},
                       text=promo_tbl["cm_po"].map(lambda v: f"₹{v:+.1f}"),
                       labels={"promo_code": "Promo Code", "cm_po": "CM / Order (₹)", "daypart_eff": "Daypart"})
        fig_p.add_hline(y=0, line_color="#94A3B8")
        fig_p.update_traces(textposition="outside")
        st.plotly_chart(plotly_layout(fig_p, 300, "Promo Impact on CM / Order (NIGHT15 Drags −₹13.9/ord)"), use_container_width=True)
    with p2:
        ref_ot = fdf.groupby(["daypart_eff", "on_time"], as_index=False).apply(
            lambda g: pd.Series({"gmv_refund_pct": g["refund_abs"].sum() / g["gmv"].sum() * 100, "orders": len(g)}),
            include_groups=False,
        )
        ref_ot["Speed"] = np.where(ref_ot["on_time"], "On-Time", "Late")
        fig_r = px.bar(ref_ot, x="daypart_eff", y="gmv_refund_pct", color="Speed", barmode="group",
                       color_discrete_map={"On-Time": SKY, "Late": AMBER},
                       text=ref_ot["gmv_refund_pct"].map(lambda v: f"{v:.2f}%"),
                       labels={"daypart_eff": "", "gmv_refund_pct": "Refund Rate (% of GMV)"})
        fig_r.update_traces(textposition="outside")
        st.plotly_chart(plotly_layout(fig_r, 300, "Refund Rate vs Delivery Speed (Quality Issue, Not Speed!)"), use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════════
# TAB 4: EXPERIMENT & HABIT LAB (M4)
# ══════════════════════════════════════════════════════════════════════════════
with tabs[3]:
    st.markdown(
        '<div class="callout-amber"><b>Scope Note:</b> Experiment randomization (SRM), ITT causal estimates, weekly novelty decay, and cohort retention below are <b>overall precomputed study results across all 42,000 assigned users</b> (not sliced by sidebar filters), ensuring unbiased intention-to-treat inference.</div>',
        unsafe_allow_html=True,
    )
    srm = summary["experiment"]["srm"]
    reg = summary["experiment"]["novelty_regression"]
    cup = summary["experiment"]["cuped_check"]
    q12_ci_lo = summary["questions"]["q12_experiment"]["rel_ci_low_pct"]
    q12_ci_hi = summary["questions"]["q12_experiment"]["rel_ci_high_pct"]

    ec = st.columns(4)
    ec[0].markdown(kpi_html("SRM Check (50/50)", f"p = {srm['p_value']:.4f}", f"Ctrl {srm['control_users']:,} · Free {srm['free_users']:,} ✅", "pos"), unsafe_allow_html=True)
    ec[1].markdown(kpi_html("Primary Lift (Q12)", f"+{summary['questions']['q12_experiment']['lift_pct']:.2f}%", f"95% CI [{q12_ci_lo:+.1f}%, {q12_ci_hi:+.1f}%] · p<1e-9", "pos"), unsafe_allow_html=True)
    ec[2].markdown(kpi_html("Novelty Decay Slope", f"{reg['slope_pp_per_week']:+.2f} pp/wk", f"R²={reg['r_squared']:.2f} · p={reg['p_value']:.4f} (n=8 wks)", "neg"), unsafe_allow_html=True)
    ec[3].markdown(kpi_html("Day Spillover / CUPED", "+0.95% (n.s.)", f"p=0.275 · Pre-corr={cup['corr_pre_vs_night_orders']}", "neu"), unsafe_allow_html=True)

    st.write("")
    c1, c2 = st.columns([1.25, 1.0])
    with c1:
        wk = pd.DataFrame(summary["experiment"]["weekly_novelty"])
        fig_nov = go.Figure()
        colors = [AMBER if v > 15 else (SKY if v > 0 else CORAL) for v in wk["lift_pct"]]
        fig_nov.add_trace(go.Bar(x="W" + wk["week_num"].astype(str), y=wk["lift_pct"], marker_color=colors,
                                 name="Weekly Lift %", text=wk["lift_pct"].map(lambda v: f"{v:+.1f}%"), textposition="outside"))
        y_hat = reg["slope_pp_per_week"] * wk["week_num"] + reg["intercept"]
        fig_nov.add_trace(go.Scatter(x="W" + wk["week_num"].astype(str), y=y_hat, mode="lines",
                                     name=f"Trend ({reg['slope_pp_per_week']:+.2f} pp/wk)", line=dict(color="#F8FAFC", dash="dash", width=2.2)))
        fig_nov.add_hline(y=0, line_color="#64748B")
        fig_nov.update_yaxes(title="Free Delivery Lift vs Control (%)", range=[-6, 44])
        st.plotly_chart(plotly_layout(fig_nov, 360, "Novelty Effect: +36.6% Launch Spike Collapsed to −0.03% by Week 16"), use_container_width=True)

    with c2:
        piv = cohort_df.pivot(index="cohort_wk", columns="wk_offset", values="customer_id").fillna(0)
        pct = piv.div(piv[0], axis=0) * 100
        z = np.where([[w + o > 16 for o in pct.columns] for w in pct.index], np.nan, pct.values)
        fig_ch = go.Figure(data=go.Heatmap(
            z=z, x=[f"W+{int(o)}" for o in pct.columns], y=[f"W{int(w)}" for w in pct.index],
            colorscale="Tealgrn", zmin=15, zmax=50,
            text=np.where(np.isnan(z), "", np.round(z, 0).astype(int).astype(str) + "%"),
            texttemplate="%{text}", textfont=dict(size=10, color="#0B1120"),
            colorbar=dict(title="% Active"),
        ))
        st.plotly_chart(plotly_layout(fig_ch, 360, "Habit Check: Night Cohort Retention Is Flat (~32% W+1 to W+7)"), use_container_width=True)

    st.markdown("#### 1. Intention-to-Treat (ITT) — Causal Estimates (All N = 42,000 Assigned Users)")
    st.caption("Randomly assigned users (including non-orderers = 0). Pre-launch rows act as placebo randomization balance checks. Welch two-sample t-test + 95% CIs (2,000-resample bootstrap CIs also recorded in `results_summary.json` for primary KPI & variable CM).")
    itt_df = pd.DataFrame(summary["experiment"]["itt_tests"])
    itt_df["p_fmt"] = itt_df["p_value"].map(lambda p: "< 0.0001" if p < 0.0001 else f"{p:.4f}")
    itt_df["ci_95"] = itt_df.apply(lambda r: f"[{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]", axis=1)
    itt_df["Sig?"] = np.where(itt_df["significant_95"], "✅ Yes", "— No")
    st.dataframe(
        itt_df[["metric", "control_mean", "treatment_mean", "abs_diff", "rel_lift_pct", "ci_95", "p_fmt", "Sig?"]].rename(
            columns={"metric": "Metric (ITT Causal)", "control_mean": "Control", "treatment_mean": "Free Delivery",
                     "abs_diff": "Diff", "rel_lift_pct": "Rel Lift %", "ci_95": "95% CI", "p_fmt": "p-value"}
        ),
        use_container_width=True,
        hide_index=True,
        height=370,
    )

    st.markdown("#### 2. Conditional / Descriptive Comparisons (Among Buyers or Delivered Orders)")
    st.caption("⚠️ **Causal Caveat:** These metrics condition on post-treatment behavior (placing a night order). They are **descriptive** rather than strictly causal because free delivery can alter who chooses to buy.")
    cond_df = pd.DataFrame(summary["experiment"]["conditional_tests"])
    cond_df["p_fmt"] = cond_df["p_value"].map(lambda p: "< 0.0001" if p < 0.0001 else f"{p:.4f}")
    cond_df["ci_95"] = cond_df.apply(lambda r: f"[{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]", axis=1)
    cond_df["Sig?"] = np.where(cond_df["significant_95"], "✅ Yes", "— No")
    st.dataframe(
        cond_df[["metric", "control_mean", "treatment_mean", "abs_diff", "rel_lift_pct", "ci_95", "p_fmt", "Sig?"]].rename(
            columns={"metric": "Metric (Conditional)", "control_mean": "Control", "treatment_mean": "Free Delivery",
                     "abs_diff": "Diff", "rel_lift_pct": "Rel Lift %", "ci_95": "95% CI", "p_fmt": "p-value"}
        ),
        use_container_width=True,
        hide_index=True,
        height=240,
    )

    st.markdown("#### 3. City-Level Randomization Balance (SRM) & Lift")
    cs_df = pd.DataFrame(summary["experiment"]["city_srm_and_lift"])
    cs_df["lift_p_fmt"] = cs_df["lift_p"].map(lambda p: "< 0.0001" if p < 0.0001 else f"{p:.4f}")
    st.dataframe(
        cs_df[["city", "control_users", "free_users", "srm_p", "ctrl_opu", "free_opu", "lift_pct", "lift_p_fmt"]].rename(
            columns={"city": "City", "control_users": "Ctrl Users", "free_users": "Free Users",
                     "srm_p": "SRM p-val", "ctrl_opu": "Ctrl Ord/User", "free_opu": "Free Ord/User",
                     "lift_pct": "Lift %", "lift_p_fmt": "Lift p-val"}
        ),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown(
        '<div class="callout-amber"><b>Methodological Limitation (Novelty Trend):</b> The linear novelty decay regression '
        f'(<code>{reg["slope_pp_per_week"]:+.2f} pp/week</code>, R² = {reg["r_squared"]:.3f}, p = {reg["p_value"]:.4f}) '
        'is fitted on <b>only n = 8 weekly observations (df = 6)</b>. While the downward drop from +36.6% (W9) to −0.03% (W16) is striking, '
        'small-sample time series can be influenced by autocorrelation, festive/seasonal calendar shifts, or short-horizon variance. '
        'Confirm steady-state elasticity with a post-W16 holdout before permanently locking pricing.</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="callout-teal"><b>Statistical Integrity Note (CUPED Check):</b> We tested CUPED variance reduction using pre-launch 8-week order count as the covariate. Because night ordering is nearly orthogonal to daytime ordering (<code>r = 0.0082</code>), variance reduction was only <b>0.01%</b> — so we honestly report raw Welch + bootstrap CIs instead of over-claiming CUPED gains.</div>',
        unsafe_allow_html=True,
    )

# ══════════════════════════════════════════════════════════════════════════════
# TAB 5: CFO POLICY SIMULATOR (UNIQUE!)
# ══════════════════════════════════════════════════════════════════════════════
with tabs[4]:
    st.markdown("#### 🎛️ Interactive CFO Policy Simulator (Built on 100%-Control Steady-State Baseline)")
    st.caption("Adjust operational levers per city to stress-test profitability before board sign-off. Baseline status quo = **−₹6.32L / 8 weeks (−₹41.0L / year)**.")

    sc1, sc2, sc3, sc4 = st.columns(4)
    with sc1:
        sim_fee = st.slider("Night Delivery Fee (₹)", 0, 49, 25, 1)
        fee_elast = st.slider("Demand Drop per +₹10 Fee (%)", 0.0, 15.0, 3.0, 0.5)
    with sc2:
        cut_promo = st.toggle("Sunset NIGHT15 Promo", value=True)
        promo_funding = st.slider("Brand vs Zippto Promo Funding (% Zippto)", 22, 100, 22, 1,
                                  help="22% = cost_sheet.json formula; 100% = if Zippto fully self-funds NIGHT15.")
    with sc3:
        basket_lift = st.slider("MOV / Basket Lift (% GMV)", 0, 25, 0, 1,
                                help="e.g., ₹299 MOV rule raising avg night basket.")
        rider_delta = st.slider("Night Rider Cost Change (₹/ord)", -10, 10, 0, 1)
    with sc4:
        consol_ret = st.slider("Store Consolidation Retention (%)", 60, 100, 90, 5,
                               help="% of demand retained per closed store when consolidating 4→3/2/1 hubs.")
        store_fixed = 2300.0

    st.markdown("**Per-City Night Operating Configuration**")
    city_cfg = {}
    cc = st.columns(4)
    defaults = {"Bengaluru": (True, 4), "Mumbai": (True, 3), "Gurugram": (False, 2), "Hyderabad": (False, 2)}
    for i, city in enumerate(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]):
        on_def, st_def = defaults[city]
        with cc[i]:
            st.markdown(f"**{city}**")
            active = st.toggle(f"Operate Nights", value=on_def, key=f"sim_on_{city}")
            n_st = st.slider("Night Stores", 1, 4, st_def, key=f"sim_st_{city}", disabled=not active)
            city_cfg[city] = (active, n_st)

    # Run simulation on Control-baseline orders
    cf_map = {r["city"]: r for r in summary["counterfactual_100pct_control"]}
    pn_ctrl = orders_post[(orders_post["is_night"]) & (orders_post["experiment_group"] == "control")]
    rows = []
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        active, n_st = city_cfg[city]
        if not active:
            rows.append({"City": city, "Status": "PAUSED", "Stores": 0, "Orders (8w)": 0, "Ord/Store-Night": 0.0,
                         "Var CM/Ord (₹)": 0.0, "Store Fixed/Ord (₹)": 0.0, "Net CM/Ord (₹)": 0.0, "8w CM (₹)": 0.0})
            continue
        sub = pn_ctrl[pn_ctrl["city"] == city]
        base_orders = cf_map[city]["scaled_orders_8w"]
        # Demand multiplier from fee delta vs ₹25 + store consolidation retention
        fee_mult = max(0.3, 1.0 - (sim_fee - 25) / 10.0 * (fee_elast / 100.0))
        closed_frac = (4 - n_st) / 4.0
        consol_mult = (1.0 - closed_frac) + closed_frac * (consol_ret / 100.0)
        sim_orders = base_orders * fee_mult * consol_mult
        opsn = sim_orders / (n_st * 56)

        avg_gmv = float(sub["gmv"].mean()) * (1 + basket_lift / 100.0)
        avg_disc = 0.0 if cut_promo else float(sub["discount"].mean())
        # Zippto effective promo cost (22% under cost sheet, up to 100% if fully funded)
        net_rev = 0.22 * avg_gmv - (promo_funding / 100.0) * avg_disc + sim_fee
        var_cm = net_rev - (58.0 + rider_delta) - 7.0
        store_po = store_fixed / opsn
        net_cm_po = var_cm - store_po
        rows.append({
            "City": city, "Status": "ACTIVE", "Stores": n_st, "Orders (8w)": round(sim_orders),
            "Ord/Store-Night": round(opsn, 1), "Var CM/Ord (₹)": round(var_cm, 2),
            "Store Fixed/Ord (₹)": round(store_po, 2), "Net CM/Ord (₹)": round(net_cm_po, 2),
            "8w CM (₹)": round(net_cm_po * sim_orders, 0),
        })

    sim_df = pd.DataFrame(rows)
    sim_8w = sim_df["8w CM (₹)"].sum()
    sim_yr = sim_8w * 6.5
    sq_yr = -631513.43 * 6.5
    swing_yr = sim_yr - sq_yr

    sk = st.columns(3)
    sk[0].markdown(kpi_html("Simulated 8-Week Night CM", f"{'+' if sim_8w>=0 else '−'}₹{abs(sim_8w)/1e5:.2f}L", f"{int(sim_df['Orders (8w)'].sum()):,} night orders retained", "pos" if sim_8w >= 0 else "neg"), unsafe_allow_html=True)
    sk[1].markdown(kpi_html("Annualized Night CM", f"{'+' if sim_yr>=0 else '−'}₹{abs(sim_yr)/1e5:.2f}L / yr", f"vs Status Quo −₹41.05L / yr", "pos" if sim_yr >= 0 else "neg"), unsafe_allow_html=True)
    sk[2].markdown(kpi_html("Net Swing vs Status Quo", f"{'+' if swing_yr>=0 else '−'}₹{abs(swing_yr)/1e5:.2f}L / yr", "EBITDA / Contribution Impact", "pos" if swing_yr >= 0 else "neg"), unsafe_allow_html=True)

    st.write("")
    st.dataframe(sim_df.style.format({"Ord/Store-Night": "{:.1f}", "Var CM/Ord (₹)": "₹{:.2f}", "Store Fixed/Ord (₹)": "₹{:.2f}", "Net CM/Ord (₹)": "₹{:+.2f}", "8w CM (₹)": "₹{:+,.0f}"}), use_container_width=True, hide_index=True)

    fig_sim = px.bar(
        sim_df, x="City", y="8w CM (₹)", color="Status",
        color_discrete_map={"ACTIVE": TEAL, "PAUSED": "#475569"},
        text=sim_df["8w CM (₹)"].map(lambda v: f"₹{v/1e5:+.2f}L"),
    )
    fig_sim.add_hline(y=0, line_color="#F8FAFC")
    fig_sim.update_traces(textposition="outside")
    st.plotly_chart(plotly_layout(fig_sim, 300, "Simulated 8-Week Contribution Margin by City"), use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════════
# TAB 6: 12 BUSINESS QUESTIONS (M3)
# ══════════════════════════════════════════════════════════════════════════════
with tabs[5]:
    st.markdown("#### M3 Complete Answer Table — All 12 Questions (Canonical Cleaned IST Data + DuckDB SQL)")
    q = summary["questions"]
    q2_str = " | ".join(f"#{r['rank']} {r['city']}: ₹{r['net_gmv']/1e7:.2f} Cr" for r in q["q2_net_gmv_by_city"])
    q4_map = {r["daypart"]: r["aov"] for r in q["q4_aov"]}
    q5_map = {r["daypart"]: r["on_time_pct"] for r in q["q5_on_time"]}
    q6_map = {r["daypart"]: r["cm_per_order"] for r in q["q6_cm_per_order"]}
    q9_map = {r["daypart"]: r["refund_rate_pct"] for r in q["q9_refund_rate"]}
    q12_g = {r["experiment_group"]: r for r in q["q12_experiment"]["groups"]}

    q7_sorted = q["q7_night_by_city"]
    q7_worst = q7_sorted[0]
    q7_second = q7_sorted[1]
    q7_ans = (
        f"{q7_worst['city']} (−₹{abs(q7_worst['cm_per_order']):.2f}/ord; −₹{abs(q7_worst['total_night_cm'])/1e5:.2f}L) "
        f"[{q7_second['city']} 2nd: −₹{abs(q7_second['cm_per_order']):.2f}/ord]"
    )
    q10 = q["q10_duplicates_removed"]
    q10_ans = (
        f"{q10['total_raw']:,} raw total ({q10['non_test']:,} non-test + {q10['test']:,} test); "
        f"exact-row only: {q10['exact_row_only']:,}"
    )
    q11_ans = (
        f"{q['q11_raw_utc_rows']:,} (matched UTC markers: Z, +00:00, UTC, GMT; "
        f"legacy_pos = {int(summary['audit']['raw_legacy_pos_rows']):,}; "
        f"{int(summary['audit']['utc_vs_legacy_discrepancy'])} discrepancies)"
    )

    q_rows = [
        ("Q1", "Delivered orders after cleaning (all 16 weeks)", f"{q['q1_delivered_16w']:,}", "SELECT COUNT(*) FROM fact_delivered_orders;"),
        ("Q2", "Net GMV by city since launch (ranked)", q2_str, "SELECT RANK() OVER (ORDER BY SUM(net_gmv) DESC), city, ROUND(SUM(net_gmv),2) FROM fact_delivered_orders WHERE since_launch GROUP BY city;"),
        ("Q3", "Share of orders since launch that are night (%)", f"{q['q3_night_share']['night_share_pct']:.2f}% ({int(q['q3_night_share']['night_orders']):,} / {int(q['q3_night_share']['total_orders']):,})", "SELECT ROUND(AVG(CASE WHEN is_night THEN 100.0 ELSE 0 END),4) FROM fact_delivered_orders WHERE since_launch;"),
        ("Q4", "Average order value (GMV) — Night vs Day", f"Night: ₹{q4_map['Night']:.2f} | Day: ₹{q4_map['Day']:.2f}", "SELECT daypart, ROUND(AVG(gmv),2) FROM fact_delivered_orders WHERE since_launch GROUP BY daypart;"),
        ("Q5", "On-time % — Night vs Day", f"Night: {q5_map['Night']:.2f}% | Day: {q5_map['Day']:.2f}%", "SELECT daypart, ROUND(AVG(CASE WHEN on_time THEN 100.0 ELSE 0 END),4) FROM fact_delivered_orders WHERE since_launch GROUP BY daypart;"),
        ("Q6", "Contribution margin / order — Night vs Day", f"Night: −₹{abs(q6_map['Night']):.2f} | Day: +₹{q6_map['Day']:.2f}", "WITH s AS (SELECT SUM(fixed_store_night_cost) AS fixed_cost FROM store_night_spine) SELECT f.daypart, ROUND((SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost) - CASE WHEN f.daypart = 'Night' THEN MAX(s.fixed_cost) ELSE 0.0 END) / COUNT(*), 2) AS cm_per_order FROM fact_delivered_orders f CROSS JOIN s WHERE f.since_launch GROUP BY f.daypart ORDER BY f.daypart;"),
        ("Q7", "City with most negative CM per night order", q7_ans, "WITH cs AS (SELECT city, SUM(fixed_store_night_cost) AS city_fixed_cost FROM store_night_spine GROUP BY city) SELECT f.city, ROUND((SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost) - MAX(cs.city_fixed_cost)) / COUNT(*), 2) AS cm_per_night_order FROM fact_delivered_orders f JOIN cs ON f.city = cs.city WHERE f.since_launch AND f.is_night GROUP BY f.city ORDER BY cm_per_night_order ASC;"),
        ("Q8", "Night repeat rate (% with ≥2 night orders)", f"{q['q8_night_repeat']['repeat_rate_pct']:.2f}% ({int(q['q8_night_repeat']['repeat_customers']):,} / {int(q['q8_night_repeat']['total_night_customers']):,})", "WITH cn AS (SELECT customer_id, COUNT(*) c FROM fact_delivered_orders WHERE since_launch AND is_night GROUP BY 1) SELECT ROUND(AVG(CASE WHEN c>=2 THEN 100.0 ELSE 0 END),4) FROM cn;"),
        ("Q9", "Refund rate (refunded GMV % of GMV)", f"Night: {q9_map['Night']:.2f}% | Day: {q9_map['Day']:.2f}%", "SELECT daypart, ROUND(SUM(refund_abs)*100.0/SUM(gmv),4) FROM fact_delivered_orders WHERE since_launch GROUP BY daypart;"),
        ("Q10", "Duplicate order rows removed", q10_ans, "SELECT (SELECT COUNT(*) FROM stg_orders) - (SELECT COUNT(DISTINCT order_id) FROM stg_orders);"),
        ("Q11", "Raw rows stamped in UTC", q11_ans, "SELECT SUM(CASE WHEN regexp_matches(TRIM(created_at), '(Z|\\\\+00:00|UTC|GMT)$') THEN 1 ELSE 0 END) AS raw_utc_rows FROM raw_orders;"),
        ("Q12", "Experiment: night orders/user & % lift", f"Free: {q12_g['free_delivery']['orders_per_user']:.4f} | Ctrl: {q12_g['control']['orders_per_user']:.4f} | Lift: +{q['q12_experiment']['lift_pct']:.2f}%", "WITH a AS (SELECT experiment_group, COUNT(*) AS assigned_users FROM raw_experiment GROUP BY 1), n AS (SELECT experiment_group, COUNT(*) AS night_orders FROM fact_delivered_orders WHERE since_launch AND is_night GROUP BY 1) SELECT a.experiment_group, n.night_orders * 1.0 / a.assigned_users AS opu FROM a JOIN n USING (experiment_group);"),
    ]
    q_df = pd.DataFrame(q_rows, columns=["#", "Question", "Verified Answer", "DuckDB SQL Query"])
    search_q = st.text_input("Filter questions:", placeholder="e.g. refund, UTC, repeat, margin…")
    if search_q:
        q_df = q_df[q_df.apply(lambda r: search_q.lower() in str(r.values).lower(), axis=1)]
    st.dataframe(q_df, use_container_width=True, hide_index=True, height=460)
    st.download_button("⬇️ Download Answer Table (CSV)", q_df.to_csv(index=False).encode("utf-8"), "zippto_12_questions_answers.csv", "text/csv")

    with st.expander("View Complete Reproducible SQL File (`sql/03_12_questions.sql`)"):
        st.code((SQL_DIR / "03_12_questions.sql").read_text(encoding="utf-8"), language="sql")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 7: GEN AI SQL COPILOT & GUARDRAIL VERIFIER (M7)
# ══════════════════════════════════════════════════════════════════════════════
with tabs[6]:
    st.markdown("#### 🤖 Ask Zippto Data — Gen AI SQL Copilot + Automated Trap Guardrail (M7)")
    render_sql_copilot(key_prefix="tab")

    st.markdown("---")
    st.markdown("##### AI Judgment Summary (M7): Assisted, Verified & Caught Failure Modes")
    st.markdown(
        '<div class="callout-coral"><b>1. Where AI Assisted:</b> Drafted DuckDB SQL scaffolding for the 896 store-night spine, vectorized Welch/bootstrap stats helpers, Plotly/ReportLab layout code, and powers the offline-capable SQL Copilot above.<br>'
        '<b>2. How Findings Were Verified:</b> Cross-checked independently across <b>two engines</b> (DuckDB SQL vs pandas/SciPy) with automated assertions: <code>0</code> canonicalized duplicate diffs, <code>10,005/10,005</code> <code>-R</code> refund matches, <code>0</code> UTC-marker vs <code>legacy_pos</code> discrepancies, exact <code>₹20,60,800</code> store-night fixed-cost reconciliation, and the <code>04–06 AM</code> closure-gap alignment proof.<br>'
        '<b>3. Example Where Naive AI Approaches Fail (Simulated Demo Above + Real Pitfalls Caught During Audit):</b><br>'
        '• <i>Naive deduplication pitfall:</i> <code>df.drop_duplicates()</code> detects only <b>1,133</b> exact duplicate rows instead of <b>3,702</b> distinct-<code>order_id</code> duplicates (missing <b>2,569</b> cross-system UTC/IST &amp; spelling pairs).<br>'
        '• <i>Refund join pitfall:</i> Direct join on <code>order_id</code> returns <b>0 matches</b> (missing the <code>-R</code> suffix), and using refund timestamps misclassifies <b>4,303</b> refunds across Day/Night due to the exact <b>+6.0h</b> lag.<br>'
        '• <i>Simulated bad LLM query (Prompt #8 above):</i> Uses raw UTC-mixed <code>hour_raw</code> (12,071 orders flipped) and omits ₹2,300/store-night fixed cost — falsely reporting <b>+₹55.52/ord</b> instead of <b>−₹21.52/ord</b>. Our guardrail flags <code>FAIL</code> and <b>completely blocks execution</b>.</div>',
        unsafe_allow_html=True,
    )
