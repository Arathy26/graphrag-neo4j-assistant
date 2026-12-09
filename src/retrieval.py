"""Step 6a: GraphRAG retrieval.

1. Embed the question and find the closest nodes with the vector index (semantic search).
   These are the starting points.
2. Walk outwards from the starting points through the graph and collect the facts
   (relationships) around them. This is the "graph" part of GraphRAG: it finds
   connected facts that no similarity search could find on its own.
"""

from src.embeddings import embed_texts
from src.graph_db import run_query
from src.vector_index import search

MAX_HOPS = 3

Fact = tuple[str, str, str]  # (source, relation, target)


def expand_facts(driver, names: list[str], hops: int, max_facts: int) -> list[Fact]:
    """Collect facts within `hops` relationships of the given nodes, nearest first."""
    if not 1 <= hops <= MAX_HOPS:
        raise ValueError(f"hops must be between 1 and {MAX_HOPS}")
    facts: list[Fact] = []
    seen: set[Fact] = set()
    for distance in range(1, hops + 1):
        # The path length goes into the query text because Cypher cannot take it as a
        # parameter. It is an int that we validated above, so this is safe.
        rows = run_query(
            driver,
            "MATCH (s:Entity) WHERE s.name IN $names "
            f"MATCH p = (s)-[*{distance}]-(:Entity) "
            "UNWIND relationships(p) AS r "
            "RETURN DISTINCT startNode(r).name AS source, type(r) AS relation, "
            "endNode(r).name AS target",
            names=names,
        )
        for row in rows:
            fact = (row["source"], row["relation"], row["target"])
            if fact not in seen:
                seen.add(fact)
                facts.append(fact)
                if len(facts) >= max_facts:
                    return facts
    return facts


def retrieve(driver, client, question: str, k: int = 3, hops: int = 2,
             max_facts: int = 60) -> dict:
    """Return the starting nodes and the facts around them for a question."""
    if not question.strip():
        raise ValueError("The question is empty.")
    question_vector = embed_texts(client, [question])[0]
    seeds = search(driver, question_vector, k=k)
    names = [seed["name"] for seed in seeds]
    facts = expand_facts(driver, names, hops, max_facts) if names else []
    return {"seeds": seeds, "facts": facts}
