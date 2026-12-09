"""Step 3: use an LLM to turn each document into entities and relationships.

Run all documents:   python -m src.extract
Test on one file:    python -m src.extract --limit 1   (saved to graph.partial.json)

The full result is saved to data/extracted/graph.json so later steps do not need to
call the LLM again (this saves money and time).
"""

import argparse
import json
import re
import sys
from pathlib import Path

from openai import OpenAI

from src import config
from src.documents import load_documents
from src.llm_client import make_client
from src.schema import ENTITY_TYPES, RELATION_RULES, RELATION_SYNONYMS, RELATION_TYPES

EXTRACTED_DIR = Path(__file__).resolve().parent.parent / "data" / "extracted"
OUTPUT_PATH = EXTRACTED_DIR / "graph.json"
PARTIAL_OUTPUT_PATH = EXTRACTED_DIR / "graph.partial.json"
REPORT_PATH = EXTRACTED_DIR / "extraction_report.txt"

# Optional file of spelling variants, for example {"Kera warehouse robot": "Kera"}.
ALIASES_PATH = Path(__file__).resolve().parent.parent / "data" / "aliases.json"


def load_aliases(path: Path = ALIASES_PATH) -> dict[str, str]:
    """Read the alias file. Keys are compared in lowercase."""
    if not path.exists():
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except json.JSONDecodeError as err:
        raise ValueError(f"{path} is not valid JSON: {err}") from err
    if not isinstance(raw, dict):
        raise ValueError(f"{path} must contain a JSON object like {{\"variant\": \"name\"}}.")
    return {str(key).strip().lower(): str(value).strip() for key, value in raw.items()}


ALIASES = load_aliases()

SYSTEM_PROMPT = f"""You extract a knowledge graph from a document.

Return ONLY a JSON object with exactly two keys:
  "entities": a list of objects {{"name": string, "type": string}}
  "relationships": a list of objects {{"source": string, "relation": string, "target": string}}

Entity rules:
- "type" must be one of: {", ".join(ENTITY_TYPES)}.
- A machine learning model is type Model (for example "Spam filter model"), not Project.
- Only create entities for named things: people, teams, projects, products, tools,
  vendors, offices, incidents, rules. Do not create entities for general nouns
  such as "drones" or "models".
- Write names exactly as in the text and keep the same spelling everywhere.
  Keep "team" in team names ("Dev team") and "Project" in project names
  ("Project Atlas"). Exception: offices use only the city name ("Berlin").
- Name an incident by its ID (for example "INC-900").
- Give a rule or decision a short descriptive name, never just "Rule"
  (for example "Database backup review rule").

Relationship rules:
- "relation" must be one of: {", ".join(RELATION_TYPES)}. If no type fits, skip the fact.
- Direction matters. Read each relationship as an active sentence: the source does
  the action to the target. Rewrite passive sentences first.
  "Dev is led by Sam" becomes source "Sam", relation "LEADS", target "Dev".
  "Sam is a member of Dev" becomes source "Sam", relation "MEMBER_OF", target "Dev".
  "Dev depends on Billing" becomes source "Dev", relation "DEPENDS_ON", target "Billing".
- For incidents, the person or team that did something is the source:
  source "Sam", relation "RESOLVED", target "INC-900". The incident is the source of
  AFFECTED and can affect several things: source "INC-900", relation "AFFECTED",
  target "Project Atlas". A rule is the source of CREATED_AFTER (target: the incident).
- For LOCATED_IN the source is the team or company and the target is the office:
  source "Dev team", relation "LOCATED_IN", target "Berlin".
- Skills: "Her main skills are Python and Go" becomes one HAS_SKILL relationship per
  skill: source "Her name", relation "HAS_SKILL", target "Python", and another for "Go".
  A skill is type Skill, or Tool if it is a named software tool.
- Use MEMBER_OF only when the text says the person is in or belongs to the team.
  Helping another team is not membership.
- Use WORKS_ON when someone works on, supports or contributes to a project, product
  or model.
- Do not guess a dependency from a side effect. Only use DEPENDS_ON when the text
  says one thing depends on another.
- Every "source" and "target" must also appear in "entities".
- Only include facts stated in the text. Do not invent anything.
"""


def normalize_relation(text: str) -> str:
    """Turn 'works in' or 'Works-In' into WORKS_IN."""
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", text.strip()).strip("_")
    return cleaned.upper()


def clean_text(value: object) -> str:
    """Convert to string and collapse repeated whitespace."""
    return " ".join(str(value).split())


def canonical_name(name: str, etype: str) -> str:
    """Force one spelling per thing, so the same entity from two documents merges."""
    if etype == "Team" and not name.lower().endswith(" team"):
        name = f"{name} team"
    elif etype == "Office" and name.lower().endswith(" office"):
        name = name[: -len(" office")].strip()
    return ALIASES.get(name.lower(), name)


def as_dict_items(value: object) -> list[dict]:
    """Return only the dictionary items of a list; anything else gives an empty list."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def parse_extraction(raw_json: str) -> dict:
    """Parse the LLM answer and keep only well-formed, consistent items.

    Raises ValueError if the answer is not a JSON object.
    """
    try:
        data = json.loads(raw_json)
    except (TypeError, json.JSONDecodeError) as err:
        raise ValueError("The model did not return valid JSON.") from err
    if not isinstance(data, dict):
        raise ValueError("The model answer must be a JSON object.")

    entities = {}
    renames = {}  # original name (lowercase) -> canonical name
    for item in as_dict_items(data.get("entities")):
        name = clean_text(item.get("name", ""))
        etype = clean_text(item.get("type", "")).title()
        if not name:
            continue
        if etype not in ENTITY_TYPES:
            etype = "Entity"
        canonical = canonical_name(name, etype)
        renames[name.lower()] = canonical
        entities[canonical.lower()] = {"name": canonical, "type": etype}

    relationships = []
    dropped_names = []
    rejected = []
    unmatched = []
    normalized = 0
    flipped = 0
    for item in as_dict_items(data.get("relationships")):
        source = clean_text(item.get("source", ""))
        target = clean_text(item.get("target", ""))
        relation = normalize_relation(clean_text(item.get("relation", "")))
        if not (source and target and relation):
            continue
        # Translate common alternative wordings, for example OWNED_BY -> OWNS (reversed).
        if relation in RELATION_SYNONYMS:
            relation, reverse = RELATION_SYNONYMS[relation]
            if reverse:
                source, target = target, source
            normalized += 1
        # Keep only relation types from the schema.
        if relation not in RELATION_RULES:
            dropped_names.append(relation)
            continue
        source = renames.get(source.lower(), source)
        target = renames.get(target.lower(), target)
        # Skip relationships that point to an entity the LLM did not list.
        if source.lower() not in entities or target.lower() not in entities:
            unmatched.append(f"({source})-[:{relation}]->({target})")
            continue
        # Check the entity types. Flip a backwards arrow, reject one that fits neither way.
        source_type = entities[source.lower()]["type"]
        target_type = entities[target.lower()]["type"]
        allowed_sources, allowed_targets = RELATION_RULES[relation]
        if source_type in allowed_sources and target_type in allowed_targets:
            pass
        elif target_type in allowed_sources and source_type in allowed_targets:
            source, target = target, source
            flipped += 1
        else:
            rejected.append(f"({source})-[:{relation}]->({target})  [{source_type} -> {target_type}]")
            continue
        relationships.append({"source": source, "relation": relation, "target": target})

    return {
        "entities": list(entities.values()),
        "relationships": relationships,
        "dropped_names": dropped_names,
        "flipped": flipped,
        "normalized": normalized,
        "rejected": rejected,
        "unmatched": unmatched,
    }


def extract_from_text(client: OpenAI, text: str) -> dict:
    """Send one document to the LLM and return the validated entities and relationships."""
    response = client.chat.completions.create(
        model=config.OPENAI_CHAT_MODEL,
        response_format={"type": "json_object"},
        temperature=0,  # same input should give (almost) the same output
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
    )
    return parse_extraction(response.choices[0].message.content)


def merge(results: list[dict]) -> dict:
    """Combine the results of all documents and remove duplicates."""
    entities = {}
    relationships = {}
    for result in results:
        for entity in result["entities"]:
            entities.setdefault(entity["name"].lower(), entity)
        for rel in result["relationships"]:
            key = (rel["source"].lower(), rel["relation"], rel["target"].lower())
            relationships.setdefault(key, rel)
    return {
        "entities": sorted(entities.values(), key=lambda e: e["name"]),
        "relationships": list(relationships.values()),
    }


def positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract a knowledge graph from the documents.")
    parser.add_argument("--limit", type=positive_int, default=None,
                        help="only process the first N documents (saved to graph.partial.json)")
    args = parser.parse_args()

    documents = load_documents()
    if not documents:
        sys.exit("No documents found in data/docs. Add .txt files and try again.")
    if args.limit:
        documents = documents[: args.limit]

    client = make_client()
    results = []
    report = [f"model: {config.OPENAI_CHAT_MODEL}"]  # audit trail, saved next to the graph so every decision can be reviewed
    for doc in documents:
        print(f"Extracting from {doc['id']} ...")
        try:
            result = extract_from_text(client, doc["text"])
        except ValueError as err:
            sys.exit(f"Extraction failed for {doc['id']}: {err}")
        print(f"  {len(result['entities'])} entities, {len(result['relationships'])} relationships")
        print(f"  {result['normalized']} renamed from synonyms, {result['flipped']} flipped, "
              f"{len(result['rejected'])} rejected by type rules, "
              f"{len(result['dropped_names'])} dropped (relation not in the schema), "
              f"{len(result['unmatched'])} skipped (entity not listed)")
        report.append(f"== {doc['id']}: {len(result['entities'])} entities, "
                      f"{len(result['relationships'])} relationships, {result['normalized']} "
                      f"from synonyms, {result['flipped']} flipped")
        for line in result["unmatched"]:
            print(f"    skipped, entity not listed: {line}")
            report.append(f"  skipped, entity not listed: {line}")
        for line in result["rejected"]:
            print(f"    rejected: {line}")
            report.append(f"  rejected by type rules: {line}")
        if result["dropped_names"]:
            print(f"    dropped relation names: {', '.join(result['dropped_names'])}")
            report.append(f"  dropped relation names: {', '.join(result['dropped_names'])}")
        results.append(result)

    graph = merge(results)
    output_path = PARTIAL_OUTPUT_PATH if args.limit else OUTPUT_PATH
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(graph, indent=2, ensure_ascii=False), encoding="utf-8")

    REPORT_PATH.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"\nSaved {len(graph['entities'])} entities and {len(graph['relationships'])} relationships")
    print(f"to {output_path}")
    print(f"Review report: {REPORT_PATH}")
    print("\nAll relationships (read every line and compare with the documents):")
    for rel in graph["relationships"]:
        print(f"  ({rel['source']})-[:{rel['relation']}]->({rel['target']})")


if __name__ == "__main__":
    main()
