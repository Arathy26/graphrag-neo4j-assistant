"""Measure how good the extracted graph is, instead of judging it by eye.

Compares data/extracted/graph.json with data/gold_graph.json, a hand-labeled list of
the facts that the documents really state.

  precision = of the relationships we extracted, how many are in the gold list
  recall    = of the gold relationships, how many did we extract
  f1        = one number combining both

Run:  python -m src.evaluate
"""

import argparse
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
GRAPH_FILE = DATA_DIR / "extracted" / "graph.json"
GOLD_FILE = DATA_DIR / "gold_graph.json"


def normalize(text: str) -> str:
    return " ".join(text.lower().split())


def to_triples(relationships: list[dict]) -> set[tuple[str, str, str]]:
    """Turn relationships into comparable (source, relation, target) tuples."""
    return {
        (normalize(r["source"]), r["relation"].upper(), normalize(r["target"]))
        for r in relationships
    }


def score(predicted: set, gold: set) -> dict:
    correct = predicted & gold
    precision = len(correct) / len(predicted) if predicted else 0.0
    recall = len(correct) / len(gold) if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "correct": len(correct),
        "predicted": len(predicted),
        "gold": len(gold),
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "missing": sorted(gold - predicted),
        "extra": sorted(predicted - gold),
    }


def load_relationships(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found.")
    with open(path, encoding="utf-8") as f:
        return json.load(f)["relationships"]


def fmt(triple: tuple[str, str, str]) -> str:
    return f"({triple[0]})-[:{triple[1]}]->({triple[2]})"


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the extracted graph against gold facts.")
    parser.add_argument("--graph", type=Path, default=GRAPH_FILE)
    parser.add_argument("--gold", type=Path, default=GOLD_FILE)
    args = parser.parse_args()

    result = score(
        to_triples(load_relationships(args.graph)),
        to_triples(load_relationships(args.gold)),
    )
    print(f"Gold facts: {result['gold']}   Extracted: {result['predicted']}   "
          f"Correct: {result['correct']}")
    print(f"Precision: {result['precision']:.0%}   Recall: {result['recall']:.0%}   "
          f"F1: {result['f1']:.0%}")

    print(f"\nMISSING ({len(result['missing'])}): in the documents but not extracted")
    for triple in result["missing"]:
        print(f"  {fmt(triple)}")
    print(f"\nNOT IN GOLD ({len(result['extra'])}): extracted but not in the gold list. "
          "Check each one: it is either wrong or a fact the gold list lacks.")
    for triple in result["extra"]:
        print(f"  {fmt(triple)}")


if __name__ == "__main__":
    main()
