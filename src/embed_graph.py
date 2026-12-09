"""Step 5: give every node an embedding and build a vector index in Neo4j.

A name alone ("Kera") is a poor thing to embed. So for each node we embed a short text
made of its name, its type and the facts around it, for example:

  Kera (Product). Facts: lumora robotics builds kera; navigation team builds kera

Run:  python -m src.embed_graph
"""

from src.embeddings import embed_texts
from src.graph_db import get_driver, run_query
from src.llm_client import make_client
from src.vector_index import create_index, search, wait_until_online, write_embeddings

SAMPLE_QUESTIONS = [
    "Which robot moves shelves?",
    "Who is in charge of the cloud team?",
    "What went wrong with the database migration?",
]

FACTS_QUERY = """
MATCH (e:Entity)
OPTIONAL MATCH (e)-[r]->(o:Entity)
WITH e, collect(DISTINCT e.name + ' ' + toLower(replace(type(r), '_', ' ')) + ' ' + o.name) AS outgoing
OPTIONAL MATCH (i:Entity)-[r2]->(e)
RETURN e.name AS name, e.type AS type, outgoing,
       collect(DISTINCT i.name + ' ' + toLower(replace(type(r2), '_', ' ')) + ' ' + e.name) AS incoming
ORDER BY name
"""


def build_node_text(name: str, entity_type: str, outgoing: list[str], incoming: list[str]) -> str:
    """The text that represents one node: its name, its type and the facts around it."""
    facts = sorted(set(outgoing) | set(incoming))
    facts_text = "; ".join(facts) if facts else "no known facts"
    return f"{name} ({entity_type}). Facts: {facts_text}"


def main() -> None:
    driver = get_driver()
    try:
        nodes = run_query(driver, FACTS_QUERY)
        if not nodes:
            raise SystemExit("No :Entity nodes found. Run 'python -m src.load_graph' first.")
        texts = [
            build_node_text(n["name"], n["type"], n["outgoing"], n["incoming"]) for n in nodes
        ]
        print(f"Embedding {len(texts)} nodes. Example texts:")
        for text in texts[:3]:
            print(f"  {text}")

        client = make_client()
        vectors = embed_texts(client, texts)
        dimensions = {len(vector) for vector in vectors}
        if len(dimensions) != 1:
            raise RuntimeError(f"Embeddings have different lengths: {sorted(dimensions)}")
        size = dimensions.pop()
        print(f"\nEach embedding has {size} numbers.")

        create_index(driver, size)
        rows = [{"name": n["name"], "embedding": v} for n, v in zip(nodes, vectors)]
        write_embeddings(driver, rows)
        wait_until_online(driver)
        print("Vector index is ONLINE.\n")

        question_vectors = embed_texts(client, SAMPLE_QUESTIONS)
        for question, vector in zip(SAMPLE_QUESTIONS, question_vectors):
            print(f'Question: "{question}"')
            for hit in search(driver, vector, k=3):
                print(f"  {hit['score']:.3f}  {hit['name']} ({hit['type']})")
            print()
    finally:
        driver.close()


if __name__ == "__main__":
    main()
