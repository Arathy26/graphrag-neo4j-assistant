"""Step 2: load the sample documents from data/docs."""

from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent.parent / "data" / "docs"


def load_documents() -> list[dict]:
    """Return every .txt file in data/docs as {id, title, text}."""
    documents = []
    for path in sorted(DOCS_DIR.glob("*.txt")):
        documents.append(
            {
                "id": path.stem,
                "title": path.stem.split("_", 1)[-1].replace("_", " ").title(),
                "text": path.read_text(encoding="utf-8").strip(),
            }
        )
    return documents


if __name__ == "__main__":
    docs = load_documents()
    print(f"Loaded {len(docs)} documents from {DOCS_DIR}\n")
    for doc in docs:
        words = len(doc["text"].split())
        print(f"- {doc['id']}: '{doc['title']}' ({words} words)")
