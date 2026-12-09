"""Step 4: load data/extracted/graph.json into Neo4j.

Key idea: we use MERGE, not CREATE.
  CREATE always makes a new node, so running the script twice gives duplicates.
  MERGE finds the node if it already exists, and creates it only if it does not.
So this script is safe to run again and again.

MERGE only adds. It never deletes, so after you re-extract the graph, use --reset
to remove the old data first.

Run:  python -m src.load_graph
      python -m src.load_graph --reset        (asks before deleting)
      python -m src.load_graph --reset --yes  (does not ask)
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from src import config
from src.graph_db import get_driver, run_query
from src.schema import RELATION_TYPES

GRAPH_FILE = Path(__file__).resolve().parent.parent / "data" / "extracted" / "graph.json"


def load_graph_file(path: Path = GRAPH_FILE) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run 'python -m src.extract' first.")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def group_relationships(relationships: list[dict]) -> tuple[dict, list[dict]]:
    """Group relationships by type for batch loading.

    Duplicates are removed. Types that are not in the schema are returned separately
    and are never written. This also makes it safe to put the type into the query text
    below, because Cypher cannot take a relationship type as a parameter.
    """
    groups = defaultdict(list)
    skipped = []
    seen = set()
    for rel in relationships:
        relation = rel["relation"]
        if relation not in RELATION_TYPES:
            skipped.append(rel)
            continue
        key = (rel["source"], relation, rel["target"])
        if key in seen:
            continue
        seen.add(key)
        groups[relation].append({"source": rel["source"], "target": rel["target"]})
    return groups, skipped


def create_constraint(driver) -> None:
    """Make 'name' unique for every :Entity node. This also creates an index on name."""
    run_query(
        driver,
        "CREATE CONSTRAINT entity_name IF NOT EXISTS "
        "FOR (e:Entity) REQUIRE e.name IS UNIQUE",
    )


def write_graph(tx, entities: list[dict], groups: dict) -> None:
    """Write all nodes and relationships. Runs as ONE transaction: all or nothing."""
    tx.run(
        "UNWIND $rows AS row "
        "MERGE (e:Entity {name: row.name}) SET e.type = row.type",
        rows=entities,
    ).consume()
    for relation, rows in groups.items():
        # `relation` comes from the schema whitelist (see group_relationships).
        tx.run(
            "UNWIND $rows AS row "
            "MATCH (a:Entity {name: row.source}) "
            "MATCH (b:Entity {name: row.target}) "
            f"MERGE (a)-[:{relation}]->(b)",
            rows=rows,
        ).consume()


def count_graph(driver) -> tuple[int, int]:
    nodes = run_query(driver, "MATCH (n:Entity) RETURN count(n) AS count")[0]["count"]
    rels = run_query(driver, "MATCH (:Entity)-[r]->(:Entity) RETURN count(r) AS count")[0]["count"]
    return nodes, rels


def print_sample_question(driver) -> None:
    print("\nA first graph question (who leads what?):")
    rows = run_query(
        driver,
        "MATCH (p:Entity)-[:LEADS]->(x:Entity) "
        "RETURN p.name AS person, x.name AS led ORDER BY led",
    )
    for row in rows:
        print(f"  {row['person']} leads {row['led']}")
    if not rows:
        print("  (no LEADS relationships found)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the extracted graph into Neo4j.")
    parser.add_argument("--reset", action="store_true",
                        help="delete all :Entity nodes before loading")
    parser.add_argument("--yes", action="store_true",
                        help="do not ask for confirmation with --reset")
    args = parser.parse_args()

    graph = load_graph_file()
    entities = graph["entities"]
    groups, skipped = group_relationships(graph["relationships"])
    for rel in skipped:
        print(f"  skipped (relation not in the schema): "
              f"({rel['source']})-[:{rel['relation']}]->({rel['target']})")

    if args.reset and not args.yes:
        answer = input("This deletes every :Entity node in the database. Type 'yes' to continue: ")
        if answer.strip().lower() != "yes":
            print("Cancelled. Nothing was changed.")
            return

    driver = get_driver()
    try:
        if args.reset:
            run_query(driver, "MATCH (n:Entity) DETACH DELETE n")
            print("Old :Entity nodes deleted.")
        create_constraint(driver)
        with driver.session(database=config.NEO4J_DATABASE) as session:
            session.execute_write(write_graph, entities, groups)

        expected_nodes = len({e["name"] for e in entities})
        expected_rels = sum(len(rows) for rows in groups.values())
        nodes, rels = count_graph(driver)
        print(f"Loaded {expected_nodes} entities and {expected_rels} relationships.")
        print(f"In Neo4j now: {nodes} nodes, {rels} relationships")
        print_sample_question(driver)
        if (nodes, rels) != (expected_nodes, expected_rels):
            print(f"\nWARNING: expected {expected_nodes} nodes and {expected_rels} relationships. "
                  "The database holds other data. Run again with --reset.")
            sys.exit(1)
    finally:
        driver.close()


if __name__ == "__main__":
    main()
