"""Page 6: Ask the Data — Chat-Style Validated Read-Only SQL Assistant."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.components import callout, format_period_badge, page_header
from src.bonus_analysis import ASK_THE_DATA_INTENTS, execute_ask_the_data

# Map backend intent categories into the 5 clean UI category tabs
CATEGORY_MAP = {
    "Profitability": ["City Profitability", "Profitability", "Hourly Performance"],
    "Revenue": ["AOV & Basket", "Refunds", "City Profitability"],
    "Customers": ["Retention"],
    "Experiment": ["Experiment Results"],
    "Delivery Performance": ["Delivery Performance"],
}


def _append_and_run(question: str, data: dict, summary: dict, filter_state: dict | None, use_filters: bool) -> None:
    res = execute_ask_the_data(
        question,
        data=data,
        summary=summary,
        filter_state=filter_state,
        use_filters=use_filters,
    )
    st.session_state["ask_history"].append({"question": question, "result": res})


def render(data: dict, summary: dict, filter_state: dict | None = None) -> None:
    page_header(
        "Ask the Data",
        "Natural-language analytics backed strictly by 15 validated, single-statement read-only SQL templates.",
        badge_text="🔒 Read-Only DuckDB SQL",
    )

    if "ask_history" not in st.session_state:
        st.session_state["ask_history"] = []

    top_l, top_r = st.columns([2.2, 1.0])
    with top_l:
        scope_choice = st.radio(
            "Query data scope",
            options=[
                "Full cleaned post-launch dataset (matches Q1–Q12 & reports)",
                "Apply sidebar global filters",
            ],
            horizontal=True,
            key="ask_scope_radio",
        )
    with top_r:
        if st.button("🗑️ Clear Chat", width="stretch"):
            st.session_state["ask_history"] = []

    use_filters = scope_choice.startswith("Apply")
    if use_filters and filter_state:
        st.caption(f"Active filter scope: {format_period_badge(filter_state)}")

    # Category browser & clickable suggested question cards
    st.markdown("#### Suggested Business Questions")
    cat_names = ["All"] + list(CATEGORY_MAP.keys())
    selected_cat = st.radio("Category", options=cat_names, horizontal=True, label_visibility="collapsed", key="ask_cat_pills")

    if selected_cat == "All":
        intents = ASK_THE_DATA_INTENTS
    else:
        allowed_cats = CATEGORY_MAP[selected_cat]
        intents = [i for i in ASK_THE_DATA_INTENTS if i["category"] in allowed_cats]

    # Render compact 3-column grid of clickable suggestion pills
    cols = st.columns(3)
    for idx, intent in enumerate(intents):
        with cols[idx % 3]:
            if st.button(intent["label"], key=f"ask_suggest_{intent['id']}", width="stretch"):
                _append_and_run(intent["label"], data, summary, filter_state, use_filters)

    # Chat input bar
    user_q = st.chat_input("Ask a question (e.g., Which city has the largest total night loss?)")
    if user_q:
        _append_and_run(user_q, data, summary, filter_state, use_filters)

    st.divider()

    # Empty state welcome guide
    if not st.session_state["ask_history"]:
        callout(
            "<strong>Welcome to Ask the Data!</strong> Click any suggested business question above or type your own question below. "
            "Every response includes the matched SQL query, result table, business interpretation, and CSV download. "
            "Destructive SQL and unsupported topics are safely rejected.",
            tone="info",
        )
        return

    # Render chat conversation (newest last, familiar chat UX)
    for idx, turn in enumerate(st.session_state["ask_history"]):
        q_text = turn["question"]
        res = turn["result"]

        with st.chat_message("user"):
            st.markdown(q_text)

        with st.chat_message("assistant", avatar="🦉"):
            status = res.get("status")
            if status == "blocked":
                st.error(f"**{res['title']}** — {res['message']}")
            elif status == "unsupported":
                st.warning(f"**{res['title']}** — {res['message']}")
            else:
                st.markdown(f"**{res['title']}**  •  `{res.get('category', '')}`")
                if res.get("scope_note"):
                    st.caption(f"Scope: {res['scope_note']}")

                df: pd.DataFrame = res["data"]
                if not df.empty:
                    st.dataframe(df, width="stretch", hide_index=True)
                    callout(f"<strong>Business Interpretation:</strong> {res['interpretation']}", tone="info")
                    dl_col, _ = st.columns([1, 3])
                    with dl_col:
                        st.download_button(
                            "⬇ Download Result CSV",
                            data=df.to_csv(index=False).encode("utf-8"),
                            file_name=f"zippto_query_{res['intent_id']}.csv",
                            mime="text/csv",
                            key=f"ask_dl_{idx}_{res['intent_id']}",
                            width="stretch",
                        )
                else:
                    st.info("No rows match your active filter selection.")

                with st.expander("View executed read-only SQL"):
                    st.code(res["sql"], language="sql")
