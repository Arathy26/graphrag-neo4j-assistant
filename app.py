"""Web interface for the GraphRAG assistant.

Run:  streamlit run app.py
"""

import streamlit as st
import streamlit.components.v1 as components

from src.graph_db import get_driver
from src.llm_client import make_client
from src.graph_overview import fetch_all_facts, fetch_types
from src.rag import answer_question, format_fact
from src.ui_helpers import (
    build_graph_html,
    fact_chip,
    legend_html,
    pipeline_html,
    split_answer,
    types_in_graph,
)

EXAMPLES = [
    "Who leads the team that runs Fleet Hub?",
    "Which projects depend on Fleet Hub, and who leads them?",
    "Who caused INC-101 and who resolved it?",
    "Who has Python skills?",
    "Who approved the retrained obstacle detection model?",
]

st.set_page_config(page_title="GraphRAG Assistant", page_icon="🕸️", layout="wide")

st.markdown(
    """
<style>
  .block-container { padding-top: 2rem; max-width: 1100px; }
  .hero { background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 55%, #db2777 100%);
          border-radius: 20px; padding: 2rem 2.2rem; color: #fff; margin-bottom: 1.4rem; }
  .hero h1 { margin: 0; font-size: 2.1rem; color: #fff; }
  .hero p { margin: .5rem 0 0; font-size: 1.02rem; opacity: .92; }
  .pill { display: inline-block; background: rgba(255,255,255,.18); border-radius: 999px;
          padding: .15rem .75rem; margin: .8rem .4rem 0 0; font-size: .82rem; }
  .answer { background: #fff; border: 1px solid #e2e8f0; border-left: 6px solid #4f46e5;
            border-radius: 14px; padding: 1.2rem 1.4rem; font-size: 1.12rem; line-height: 1.6;
            box-shadow: 0 4px 18px rgba(79,70,229,.08); }
  .chip { display: inline-block; background: #eef2ff; color: #3730a3; border-radius: 999px;
          padding: .2rem .75rem; margin: .25rem .3rem 0 0; font-size: .82rem; }
  .label { color: #64748b; font-size: .78rem; text-transform: uppercase; letter-spacing: .06em;
           margin: 1rem 0 .1rem; }
  .legend { margin: .3rem 0 .6rem; }
  .legend-item { display: inline-block; margin-right: 1rem; font-size: .85rem; color: #334155; }
  .dot { display: inline-block; width: .7rem; height: .7rem; border-radius: 50%; margin-right: .35rem; }
  .steps { display: grid; grid-template-columns: repeat(4, 1fr); gap: .7rem; margin: .4rem 0 1rem; }
  .step { display: flex; gap: .6rem; background: #fff; border: 1px solid #e2e8f0; border-radius: 12px;
          padding: .7rem .8rem; font-size: .85rem; color: #334155; }
  .step .num { background: #4f46e5; color: #fff; border-radius: 50%; min-width: 1.6rem; height: 1.6rem;
               display: flex; align-items: center; justify-content: center; font-weight: 700; }
  div[data-testid="stMetric"] { background: #fff; border: 1px solid #e2e8f0; border-radius: 12px;
                                padding: .6rem .9rem; }
</style>
<div class="hero">
  <h1>🕸️ GraphRAG Assistant</h1>
  <p>Ask about Lumora Robotics. The answer is built from connected facts in a Neo4j knowledge graph,
     not from guesses.</p>
  <span class="pill">Neo4j graph</span><span class="pill">Vector search</span>
  <span class="pill">Cypher expansion</span><span class="pill">Grounded answers</span>
</div>
""",
    unsafe_allow_html=True,
)


@st.cache_resource
def get_resources():
    """Open the Neo4j connection and the OpenAI client once, not on every click."""
    return get_driver(), make_client()


@st.cache_data(show_spinner=False)
def load_overview():
    """Entity types and every relationship, read once for the pictures and the sidebar counts."""
    driver, _ = get_resources()
    return fetch_types(driver), fetch_all_facts(driver)


try:
    TYPES, ALL_FACTS = load_overview()
except Exception:  # the question box still reports the real error when Neo4j is down
    TYPES, ALL_FACTS = {}, []

with st.sidebar:
    if TYPES:
        st.markdown("### Knowledge graph")
        left, right = st.columns(2)
        left.metric("Entities", len(TYPES))
        right.metric("Relations", len(ALL_FACTS))
    st.header("Retrieval settings")
    k = st.slider("Starting nodes (semantic search)", 1, 5, 3,
                  help="How many graph nodes the question is matched to first.")
    hops = st.slider("Graph steps to walk out", 1, 3, 2,
                     help="More steps collect more connected facts, and more noise.")
    st.caption("Orange nodes in the picture are the starting nodes; purple nodes were reached by walking the graph.")

st.markdown('<div class="label">Try an example</div>', unsafe_allow_html=True)
example_cols = st.columns(len(EXAMPLES))
for column, example in zip(example_cols, EXAMPLES):
    if column.button(example, use_container_width=True, key=f"ex-{example}"):
        st.session_state["question"] = example
        st.session_state["run"] = True

with st.form("ask-form", border=False):
    st.text_input("Your question", key="question", placeholder="Who leads the team that runs Fleet Hub?")
    submitted = st.form_submit_button("Ask", type="primary")

if submitted:
    st.session_state["run"] = True

question = (st.session_state.get("question") or "").strip()
if st.session_state.pop("run", False) and question:
    try:
        driver, client = get_resources()
        with st.spinner("Searching the graph..."):
            result = answer_question(driver, client, question, k=k, hops=hops)
    except Exception as err:  # show any failure on the page instead of a stack trace
        st.error(f"Something went wrong: {err}")
    else:
        answer, evidence = split_answer(result["answer"])
        st.markdown(f'<div class="label">Answer</div><div class="answer">{answer}</div>', unsafe_allow_html=True)
        if evidence:
            chips = "".join(fact_chip(item) for item in evidence)
            st.markdown(f'<div class="label">Based on</div>{chips}', unsafe_allow_html=True)

        st.write("")
        seeds = result["seeds"]
        metrics = st.columns(3)
        metrics[0].metric("Starting nodes", len(seeds))
        metrics[1].metric("Facts used", len(result["facts"]))
        metrics[2].metric("Graph steps", hops)

        st.markdown('<div class="label">How this answer was found</div>', unsafe_allow_html=True)
        st.markdown(pipeline_html(len(question), seeds, len(result["facts"]), hops), unsafe_allow_html=True)

        graph_tab, full_tab, facts_tab, seeds_tab = st.tabs(
            ["Facts behind the answer", "Whole company graph", "Facts given to the model", "Starting nodes"]
        )
        seed_names = {s["name"] for s in seeds}
        with graph_tab:
            if result["facts"]:
                st.markdown(legend_html(types_in_graph(result["facts"], TYPES)), unsafe_allow_html=True)
                components.html(build_graph_html(result["facts"], seed_names, TYPES), height=540, scrolling=False)
                st.caption("Orange ring = starting node. Drag nodes to rearrange; hover for the type. "
                           "Only the nearest facts are drawn.")
            else:
                st.info("No facts were found for this question.")
        with full_tab:
            if ALL_FACTS:
                st.markdown(legend_html(types_in_graph(ALL_FACTS, TYPES, 500)), unsafe_allow_html=True)
                components.html(build_graph_html(ALL_FACTS, seed_names, TYPES, height=620, max_edges=500),
                                height=640, scrolling=False)
                st.caption("Every entity and relationship in the database. Starting nodes keep their orange ring.")
        with facts_tab:
            for fact in result["facts"]:
                st.text(format_fact(fact))
        with seeds_tab:
            for seed in seeds:
                st.write(f"**{seed['name']}** ({seed['type']}) - similarity {seed['score']:.2f}")
