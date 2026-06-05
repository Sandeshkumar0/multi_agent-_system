import html
import time

import streamlit as st

from agents import (
    build_critic_chain,
    build_reader_agent,
    build_search_agent,
    build_writer_chain,
)


st.set_page_config(
    page_title="ResearchMind - AI Research Agent",
    page_icon="RM",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
html, body, [class*="css"] {
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    color: #e8e4dc;
}
.stApp {
    background:
        radial-gradient(circle at 8% 0%, rgba(255, 140, 50, 0.14), transparent 28rem),
        radial-gradient(circle at 92% 100%, rgba(64, 190, 140, 0.09), transparent 24rem),
        #0a0a0f;
}
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 2rem 3rem 4rem; max-width: 1180px; }
.hero { padding: 2.75rem 0 2rem; }
.eyebrow {
    color: #ff9d46;
    font-size: .72rem;
    font-weight: 700;
    letter-spacing: .18em;
    text-transform: uppercase;
}
.hero h1 {
    color: #f4efe6;
    font-size: clamp(2.5rem, 6vw, 4.8rem);
    line-height: 1;
    margin: .55rem 0 .8rem;
}
.hero p { color: #b8afa5; max-width: 42rem; line-height: 1.7; margin: 0; }
.divider {
    height: 1px;
    background: linear-gradient(90deg, rgba(255, 157, 70, .35), transparent);
    margin: 1.5rem 0 2rem;
}
.panel {
    background: rgba(255, 255, 255, .035);
    border: 1px solid rgba(255, 255, 255, .08);
    border-radius: 8px;
    padding: 1.25rem;
}
.step-card {
    border: 1px solid rgba(255,255,255,.08);
    border-left: 3px solid rgba(255,255,255,.12);
    border-radius: 8px;
    padding: 1rem 1.1rem;
    margin-bottom: .85rem;
    background: rgba(255,255,255,.03);
}
.step-card.done { border-left-color: #50c878; }
.step-card.running { border-left-color: #ff9d46; background: rgba(255,157,70,.055); }
.step-head { display:flex; align-items:center; gap:.65rem; }
.step-num { color:#ff9d46; font-size:.72rem; font-weight:700; letter-spacing:.12em; }
.step-title { color:#f4efe6; font-weight:700; }
.step-status { margin-left:auto; font-size:.72rem; color:#aaa196; }
.result-title {
    color: #ff9d46;
    font-size: .72rem;
    font-weight: 700;
    letter-spacing: .14em;
    text-transform: uppercase;
    margin-bottom: .8rem;
}
.result-body { color:#d4cdc4; line-height:1.7; white-space:pre-wrap; }
.stTextInput input {
    background: rgba(255,255,255,.05) !important;
    border: 1px solid rgba(255,157,70,.25) !important;
    color: #f4efe6 !important;
}
.stButton button {
    background: #ff9d46 !important;
    color: #111117 !important;
    border: 0 !important;
    border-radius: 8px !important;
    font-weight: 800 !important;
}
</style>
""",
    unsafe_allow_html=True,
)


STEPS = [
    ("search", "01", "Search Agent", "Gathers recent web information"),
    ("reader", "02", "Reader Agent", "Scrapes and extracts deeper content"),
    ("writer", "03", "Writer Chain", "Drafts the research report"),
    ("critic", "04", "Critic Chain", "Reviews and scores the report"),
]


def step_state(step: str) -> str:
    results = st.session_state.results
    if step in results:
        return "done"
    if st.session_state.running:
        for key, *_ in STEPS:
            if key not in results:
                return "running" if key == step else "waiting"
    return "waiting"


def step_card(num: str, title: str, state: str, desc: str) -> None:
    label = {"waiting": "Waiting", "running": "Running", "done": "Done"}[state]
    st.markdown(
        f"""
<div class="step-card {state}">
    <div class="step-head">
        <span class="step-num">{num}</span>
        <span class="step-title">{html.escape(title)}</span>
        <span class="step-status">{label}</span>
    </div>
    <div style="color:#8f867d;font-size:.84rem;margin-top:.35rem;">{html.escape(desc)}</div>
</div>
""",
        unsafe_allow_html=True,
    )


def result_panel(title: str, body: str) -> None:
    st.markdown(
        f"""
<div class="panel">
    <div class="result-title">{html.escape(title)}</div>
    <div class="result-body">{html.escape(body)}</div>
</div>
""",
        unsafe_allow_html=True,
    )


def run_pipeline(topic: str) -> dict[str, str]:
    results: dict[str, str] = {}

    with st.spinner("Search agent is working..."):
        search_agent = build_search_agent()
        search_result = search_agent.invoke(
            {"messages": [("user", f"Find recent, reliable, detailed information about: {topic}")]}
        )
        results["search"] = search_result["messages"][-1].content
        st.session_state.results = dict(results)

    with st.spinner("Reader agent is scraping top resources..."):
        reader_agent = build_reader_agent()
        reader_result = reader_agent.invoke(
            {
                "messages": [
                    (
                        "user",
                        f"Based on the following search results about '{topic}', pick the "
                        "most relevant URL and scrape it for deeper content.\n\n"
                        f"Search Results:\n{results['search'][:1200]}",
                    )
                ]
            }
        )
        results["reader"] = reader_result["messages"][-1].content
        st.session_state.results = dict(results)

    with st.spinner("Writer is drafting the report..."):
        research = (
            f"SEARCH RESULTS:\n{results['search']}\n\n"
            f"DETAILED SCRAPED CONTENT:\n{results['reader']}"
        )
        results["writer"] = build_writer_chain().invoke({"topic": topic, "research": research})
        st.session_state.results = dict(results)

    with st.spinner("Critic is reviewing the report..."):
        results["critic"] = build_critic_chain().invoke({"report": results["writer"]})
        st.session_state.results = dict(results)

    return results


for key, default in {"results": {}, "running": False, "done": False}.items():
    if key not in st.session_state:
        st.session_state[key] = default

st.markdown(
    """
<div class="hero">
    <div class="eyebrow">Multi-agent AI system</div>
    <h1>ResearchMind</h1>
    <p>Search, read, write, and critique a research report with a compact LangChain agent pipeline.</p>
</div>
<div class="divider"></div>
""",
    unsafe_allow_html=True,
)

col_input, col_pipeline = st.columns([1.25, 1], gap="large")

with col_input:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    topic = st.text_input(
        "Research topic",
        placeholder="Example: quantum computing breakthroughs in 2025",
        key="topic_input",
    )
    run_btn = st.button("Run research pipeline", use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

with col_pipeline:
    st.subheader("Pipeline")
    for key, num, title, desc in STEPS:
        step_card(num, title, step_state(key), desc)

if run_btn:
    if not topic.strip():
        st.warning("Please enter a research topic first.")
    else:
        st.session_state.results = {}
        st.session_state.running = True
        st.session_state.done = False
        try:
            run_pipeline(topic.strip())
            st.session_state.done = True
        except Exception as exc:
            st.session_state.results["error"] = str(exc)
            st.error(str(exc))
        finally:
            st.session_state.running = False

results = st.session_state.results
if results:
    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
    st.subheader("Results")

    if "error" in results:
        st.error(results["error"])
    if "search" in results:
        with st.expander("Search results", expanded=False):
            result_panel("Search agent output", results["search"])
    if "reader" in results:
        with st.expander("Scraped content", expanded=False):
            result_panel("Reader agent output", results["reader"])
    if "writer" in results:
        st.markdown("#### Final research report")
        st.markdown(results["writer"])
        st.download_button(
            label="Download report",
            data=results["writer"],
            file_name=f"research_report_{int(time.time())}.md",
            mime="text/markdown",
        )
    if "critic" in results:
        st.markdown("#### Critic feedback")
        st.markdown(results["critic"])
