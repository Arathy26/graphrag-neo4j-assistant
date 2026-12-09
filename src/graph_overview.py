"""Read the whole graph (names, types, relationships) for the overview picture."""

from src.graph_db import run_query
from src.retrieval import Fact

NODES_QUERY = "MATCH (e:Entity) RETURN e.name AS name, e.type AS type"
EDGES_QUERY = (
    "MATCH (s:Entity)-[r]->(t:Entity) "
    "RETURN s.name AS source, type(r) AS relation, t.name AS target"
)


def fetch_types(driver) -> dict[str, str]:
    """Map every entity name to its type."""
    return {row["name"]: row["type"] for row in run_query(driver, NODES_QUERY)}


def fetch_all_facts(driver) -> list[Fact]:
    """Every relationship in the graph as (source, relation, target)."""
    rows = run_query(driver, EDGES_QUERY)
    return [(row["source"], row["relation"], row["target"]) for row in rows]
