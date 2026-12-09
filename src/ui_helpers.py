"""Helpers for the web interface that do not need Streamlit, so they can be unit tested."""

import json
import re
from html import escape

from src.retrieval import Fact

BASED_ON_PATTERN = re.compile(r"\n*\s*Based on:\s*(.*)$", re.IGNORECASE | re.DOTALL)
SEED_BORDER = "#f59e0b"
DEFAULT_COLOR = "#6366f1"
MAX_GRAPH_EDGES = 60
TYPE_COLORS = {
    "Company": "#0f172a",
    "Person": "#2563eb",
    "Team": "#059669",
    "Project": "#7c3aed",
    "Product": "#db2777",
    "Tool": "#0891b2",
    "Model": "#ea580c",
    "Vendor": "#65a30d",
    "Office": "#64748b",
    "Incident": "#dc2626",
    "Rule": "#ca8a04",
    "Skill": "#0d9488",
}


def split_answer(text: str) -> tuple[str, list[str]]:
    """Separate the answer from its trailing 'Based on: ...' line.

    Returns (answer_text, evidence), where evidence is the list of cited facts.
    """
    match = BASED_ON_PATTERN.search(text)
    if not match:
        return text.strip(), []
    answer = text[: match.start()].strip()
    cited = [part.strip().rstrip(".") for part in match.group(1).split(",") if part.strip()]
    return answer, cited


def graph_data(
    facts: list[Fact],
    seed_names: set[str],
    types: dict[str, str] | None = None,
    max_edges: int = MAX_GRAPH_EDGES,
) -> dict:
    """Turn facts into nodes and edges for the graph picture (nearest facts first).

    Nodes are coloured by entity type; starting nodes get a larger size and an orange ring.
    """
    types = types or {}
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    for source, relation, target in facts[:max_edges]:
        for name in (source, target):
            if name in nodes:
                continue
            fill = TYPE_COLORS.get(types.get(name, ""), DEFAULT_COLOR)
            is_seed = name in seed_names
            nodes[name] = {
                "id": name,
                "label": name,
                "title": f"{name} ({types[name]})" if name in types else name,
                "color": {"background": fill, "border": SEED_BORDER if is_seed else fill},
                "borderWidth": 5 if is_seed else 1,
                "size": 28 if is_seed else 16,
            }
        edges.append({"from": source, "to": target, "label": relation.replace("_", " ").lower()})
    return {"nodes": list(nodes.values()), "edges": edges}


def legend_html(types_present: list[str]) -> str:
    """A row of coloured dots naming each entity type shown in a graph."""
    items = "".join(
        f'<span class="legend-item"><span class="dot" style="background:{TYPE_COLORS.get(t, DEFAULT_COLOR)}"></span>'
        f"{escape(t)}</span>"
        for t in types_present
    )
    return f'<div class="legend">{items}</div>'


def types_in_graph(facts: list[Fact], types: dict[str, str], max_edges: int = MAX_GRAPH_EDGES) -> list[str]:
    """Entity types that actually appear in the drawn part of a graph, in a stable order."""
    names = {name for source, _, target in facts[:max_edges] for name in (source, target)}
    return sorted({types[name] for name in names if name in types})


def build_graph_html(
    facts: list[Fact],
    seed_names: set[str],
    types: dict[str, str] | None = None,
    height: int = 520,
    max_edges: int = MAX_GRAPH_EDGES,
) -> str:
    """A self-contained interactive graph (vis-network) of the facts behind an answer."""
    data = json.dumps(graph_data(facts, seed_names, types, max_edges)).replace("</", "<\\/")
    return f"""
<div id="graph" style="height:{height}px;border:1px solid #e2e8f0;border-radius:14px;background:#ffffff;"></div>
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<script>
  const data = {data};
  const options = {{
    nodes: {{ shape: "dot", font: {{ size: 13, color: "#0f172a" }} }},
    edges: {{
      arrows: {{ to: {{ enabled: true, scaleFactor: 0.6 }} }},
      font: {{ size: 10, color: "#475569", strokeWidth: 3, strokeColor: "#ffffff" }},
      color: {{ color: "#94a3b8" }}, smooth: {{ type: "dynamic" }}
    }},
    physics: {{ solver: "forceAtlas2Based", stabilization: {{ iterations: 150 }} }},
    interaction: {{ hover: true, tooltipDelay: 100 }}
  }};
  new vis.Network(document.getElementById("graph"),
    {{ nodes: new vis.DataSet(data.nodes), edges: new vis.DataSet(data.edges) }}, options);
</script>
"""


def fact_chip(fact_text: str) -> str:
    """One cited fact as a small rounded label (HTML, text is escaped)."""
    return f'<span class="chip">{escape(fact_text)}</span>'


def pipeline_html(question_len: int, seeds: list[dict], fact_count: int, hops: int) -> str:
    """Four small cards that explain how this answer was found (HTML, text is escaped)."""
    seed_text = ", ".join(escape(seed["name"]) for seed in seeds[:3]) or "none"
    steps = [
        ("1", "Embed the question", f"The {question_len}-character question becomes 1536 numbers."),
        ("2", "Find starting nodes", f"Closest in meaning: {seed_text}."),
        ("3", "Walk the graph", f"Followed relationships up to {hops} steps and collected {fact_count} facts."),
        ("4", "Write the answer", "The language model answers using only those facts."),
    ]
    cards = "".join(
        f'<div class="step"><div class="num">{num}</div><div><b>{escape(title)}</b>'
        f"<br><span>{text}</span></div></div>"
        for num, title, text in steps
    )
    return f'<div class="steps">{cards}</div>'
