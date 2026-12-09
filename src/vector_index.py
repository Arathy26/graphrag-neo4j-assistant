"""Create, fill and search the Neo4j vector index for :Entity nodes.

Needs Neo4j 2026.01 or newer, because the search uses the SEARCH clause.
"""

import time

from src.graph_db import run_query

INDEX_NAME = "entity_embedding"
WRITE_BATCH_SIZE = 500


def create_index(driver, dimensions: int) -> None:
    """Create the vector index. The dimensions must match the embedding model's output."""
    run_query(
        driver,
        f"CYPHER 25 CREATE VECTOR INDEX {INDEX_NAME} IF NOT EXISTS "
        f"FOR (e:Entity) ON (e.embedding) "
        f"OPTIONS {{indexConfig: {{`vector.dimensions`: {int(dimensions)}, "
        f"`vector.similarity_function`: 'cosine'}}}}",
    )


def write_embeddings(driver, rows: list[dict]) -> None:
    """Store each embedding on its node. rows look like {"name": ..., "embedding": [...]}."""
    for start in range(0, len(rows), WRITE_BATCH_SIZE):
        run_query(
            driver,
            "UNWIND $rows AS row "
            "MATCH (e:Entity {name: row.name}) "
            "SET e.embedding = row.embedding",
            rows=rows[start:start + WRITE_BATCH_SIZE],
        )


def wait_until_online(driver, timeout_seconds: int = 60) -> None:
    """The index fills in the background. Wait until it is ready to be searched."""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        rows = run_query(
            driver,
            "SHOW VECTOR INDEXES YIELD name, state, populationPercent "
            "WHERE name = $name RETURN state, populationPercent",
            name=INDEX_NAME,
        )
        if rows and rows[0]["state"] == "ONLINE" and rows[0]["populationPercent"] >= 100.0:
            return
        if rows and rows[0]["state"] == "FAILED":
            raise RuntimeError(f"Vector index {INDEX_NAME} failed to build. Check the Neo4j logs.")
        time.sleep(1)
    raise TimeoutError(f"Vector index {INDEX_NAME} was not ONLINE after {timeout_seconds} seconds.")


def search(driver, query_embedding: list[float], k: int = 3) -> list[dict]:
    """Return the k nodes whose embeddings are closest to the query embedding."""
    return run_query(
        driver,
        "CYPHER 25 "
        "MATCH (e:Entity) "
        f"SEARCH e IN (VECTOR INDEX {INDEX_NAME} FOR $embedding LIMIT {int(k)}) "
        "SCORE AS score "
        "RETURN e.name AS name, e.type AS type, score "
        "ORDER BY score DESC",
        embedding=query_embedding,
    )
