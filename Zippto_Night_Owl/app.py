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
    open_memo = st.button(
        "📄 CFO Memo",
        key="top_cfo_memo_btn",
        use_container_width=True,
        help="Open 1-Page CFO Decision Memo (M6)",
    )
    st.markdown("</div>", unsafe_allow_html=True)

with u_ai:
    st.markdown('<div class="ask-ai-wrap">', unsafe_allow_html=True)
    go_to_ai = st.button(
        "🤖 Ask AI",
        key="top_ask_ai_btn",
        use_container_width=True,
        help="Jump directly to Gen AI SQL Copilot (M7)",
    )
    st.markdown("</div>", unsafe_allow_html=True)

if open_memo:
    show_cfo_memo_dialog()

if go_to_ai:
    st.session_state["jump_to_ai"] = True

st.markdown(
    f"""
