"""Streamlit chat app for the hospital performance assistant.

    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import altair as alt
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hpa import config, db  # noqa: E402
from hpa.assistant.agent import Assistant, suggest_chart  # noqa: E402

EXAMPLES = [
    "Which 5 states have the highest average heart-failure excess readmission ratio?",
    "What does an excess readmission ratio above 1 mean?",
    "How many hospitals in New York have a 5-star overall rating?",
    "Do for-profit hospitals have higher Medicare spending per beneficiary than non-profits?",
    "Which condition has the largest share of hospitals with excess readmissions?",
    "What is PSI 90 and which hospitals in Texas score worst on it?",
]

st.set_page_config(page_title="Hospital Performance Assistant", page_icon="🏥", layout="wide")


@st.cache_resource(show_spinner="Connecting to the warehouse...")
def get_assistant() -> Assistant:
    return Assistant()


@st.cache_data(ttl=3600)
def data_source() -> str:
    try:
        return db.scalar(db.engine(config.ASSISTANT_DATABASE_URL),
                         "SELECT max(data_source) FROM audit.load_log") or "unknown"
    except Exception:
        return "unknown"


with st.sidebar:
    st.title("🏥 Hospital Performance Assistant")
    st.caption("Ask about US hospital readmissions, mortality and safety, patient experience and "
               "Medicare spending. Answers come from public CMS data; definitions cite CMS documentation.")
    if data_source() == "fixtures":
        st.warning("Demo mode: the warehouse holds SYNTHETIC test data, not real CMS figures.")
    st.subheader("Try asking")
    for q in EXAMPLES:
        if st.button(q, use_container_width=True):
            st.session_state.pending = q
    if st.button("Clear conversation", type="secondary"):
        st.session_state.messages = []
    st.divider()
    st.caption("Read-only access: the assistant can query the data but cannot change it.")

st.session_state.setdefault("messages", [])


def render_answer(msg: dict) -> None:
    st.markdown(msg["content"])
    df, sql = msg.get("df"), msg.get("sql")
    if df is not None and not df.empty:
        chart = suggest_chart(df)
        if chart:
            st.altair_chart(
                alt.Chart(df).mark_bar().encode(
                    x=alt.X(f"{chart['x']}:N", sort="-y", title=chart["x"].replace("_", " ")),
                    y=alt.Y(f"{chart['y']}:Q", title=chart["y"].replace("_", " ")),
                    tooltip=list(df.columns)),
                use_container_width=True)
        with st.expander(f"Data ({len(df)} rows)"):
            st.dataframe(df, use_container_width=True, hide_index=True)
    if sql:
        with st.expander("SQL used"):
            st.code(sql, language="sql")
    if msg.get("sources"):
        with st.expander("Sources"):
            for sid, c in msg["sources"].items():
                link = f" — [link]({c.source_url})" if c.source_url else ""
                st.markdown(f"**[{sid}]** {c.title}, *{c.section}*{link}")
    if msg.get("error"):
        st.error(msg["error"])


for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        if m["role"] == "assistant":
            render_answer(m)
        else:
            st.markdown(m["content"])

prompt = st.chat_input("Ask a question about hospital performance") or st.session_state.pop("pending", None)
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages[:-1]][-6:]
    with st.chat_message("assistant"):
        with st.spinner("Querying the warehouse..."):
            ans = get_assistant().ask(prompt, history=history)
        cited = {sid: ans.sources[sid] for sid in ans.cited if sid in ans.sources}
        msg = {"role": "assistant", "content": ans.text, "df": ans.last_result, "sql": ans.last_sql,
               "sources": cited, "error": ans.error}
        render_answer(msg)
    st.session_state.messages.append(msg)
