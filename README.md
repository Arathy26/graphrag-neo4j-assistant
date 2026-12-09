# GraphRAG Assistant: Neo4j Knowledge Graph + OpenAI

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Neo4j](https://img.shields.io/badge/Neo4j-2026.01%2B-018bff?logo=neo4j&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-embeddings%20%2B%20chat-412991?logo=openai&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/tests-37%20passing-2ea44f)

A question-answering assistant that combines a **Neo4j knowledge graph** with **Retrieval-Augmented Generation
(RAG)**. It reads documents, extracts entities and relationships with an LLM, stores them in Neo4j, and answers
questions by finding the relevant nodes with **embeddings and vector search**, then walking the graph with **Cypher**
to collect connected facts.

**Why a graph?** Plain RAG retrieves text chunks that look similar to the question. That breaks down when the answer
is spread over several documents, as in *"Who leads the team that runs Fleet Hub?"*, which needs a team, a system and a
person from three different files. A graph keeps those connections as relationships, so the system can follow them.

The sample data is a small **fictional** company (Lumora Robotics) in `data/docs/`.

<!-- Add a screenshot of the app here:  ![App screenshot](docs/app.png) -->

## Highlights

- **LLM-to-graph pipeline.** JSON-mode extraction, then validation against a schema, then an idempotent load into Neo4j.
- **Schema validation of model output.** Each relationship type lists which entity types it may connect; backwards
  arrows are flipped and impossible ones rejected, with a written report. Prompts alone did not stop direction errors.
- **Vector search inside Neo4j.** Embeddings on every node, a vector index, and the Cypher `SEARCH` clause.
- **Graph expansion.** From the matched nodes, a Cypher walk of 1 to 3 steps collects the connected facts.
- **Grounded answers.** The model may only use the retrieved facts, and says so when there are none.
- **Measured extraction quality.** Precision, recall and F1 against a hand-labeled gold set.
- **Interactive web app.** Answer with the facts it is based on, and a graph picture of the evidence.
- **Tested without services.** 37 unit tests run against fake clients, with no API key or database.

## Architecture

```mermaid
flowchart LR
    D[Documents .txt] -->|LLM extraction + schema validation| G[graph.json]
    G -->|Cypher MERGE| N[(Neo4j graph)]
    N -->|embeddings + vector index| V[Semantic search]
    Q([Question]) --> V
    V -->|starting nodes| X[Graph expansion<br/>1 to 3 hops]
    X -->|connected facts| A[LLM answers from<br/>those facts only]
    A --> R([Answer + facts used])
```

## Web app

`streamlit run app.py` opens a page with example questions, the answer with chips for the facts it is based on, and
four views of how the answer was found: the graph of the facts behind the answer (coloured by entity type, with the
starting nodes ringed), the whole company graph, the list of facts, and the starting nodes. The sidebar sets how many
starting nodes and how many graph steps to use, and shows the size of the graph.

## Evaluation

Extraction quality is measured, not judged by eye. `data/gold_graph.json` is a hand-labeled list of the relationships
the documents state, and `python -m src.evaluate` reports precision, recall and F1 against it.

| Pipeline | Gold set | Precision | Recall | F1 |
|---|---|---|---|---|
| `gpt-4o-mini` (prompt rules, type schema, synonym mapping) | v1 (60 facts) | 83% | 63% | 73% |
| `gpt-4o` (same code) | v1 (60 facts) | 79% | 88% | 83% |
| `gpt-4o` + stricter `REPORTS_TO` rule and a rule-name alias | v2 (65 facts) | 98% | 95% | 97% |

How to read these numbers:
- The first two rows use the same gold set, so they are a fair comparison of the two models.
- Gold set v2 was corrected by hand after reviewing the output (valid facts that v1 had missed were added), so the
  third row is not directly comparable with the first two.
- The data is five short, synthetic documents. The scores show the method works on this data, not that it will reach
  the same numbers on real documents.

## Quick start

Requires Python 3.10+, an OpenAI API key, and a Neo4j instance (Neo4j Desktop works). Vector search uses the Cypher
`SEARCH` clause, which needs **Neo4j 2026.01 or newer**.

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your Neo4j password and OpenAI API key. `.env` is git-ignored; never commit it.
Then check the connection:

```bash
python test_connection.py
```

## Usage

Run these in order. Steps 1 to 4 only need repeating when the documents change.

```bash
python -m src.extract                 # 1. documents -> data/extracted/graph.json
python -m src.evaluate                # 2. (optional) score the extraction against data/gold_graph.json
python -m src.load_graph --reset      # 3. load the graph into Neo4j (asks before deleting old nodes)
python -m src.embed_graph             # 4. embeddings + vector index
python -m src.ask "Who leads the team that runs Fleet Hub?"
python -m src.ask --demo --show-facts # five example questions with the retrieved facts
streamlit run app.py                  # web interface
```

`python -m src.ask` accepts `--k` (number of starting nodes) and `--hops` (graph steps, 1 to 3).

## Design decisions

- **Active-verb relationship names** (`LEADS`, `RESOLVED`) instead of passive ones (`RESOLVED_BY`), so that
  `(source)-[REL]->(target)` reads as a sentence. Alternative wordings are translated by `RELATION_SYNONYMS`.
- **Entity resolution** with a small alias file (`data/aliases.json`) and naming rules, so the same thing in two
  documents becomes one node.
- **Idempotent loading.** `MERGE` plus a uniqueness constraint on `Entity.name`, all inside one transaction.
  Relationship types are checked against the schema because Cypher cannot take them as parameters.
- **What gets embedded.** A node's embedding is made from its name, type and surrounding facts, not the name alone.
- **Answers only from retrieved facts.** The answer prompt forbids outside knowledge and returns a fixed
  "I do not have enough information" message when no facts are found.

## Project structure

```
app.py                     Streamlit web interface
.streamlit/config.toml     theme for the web interface
src/
  config.py                settings from .env
  schema.py                allowed entity types, relationship rules, synonyms
  documents.py             loads data/docs/*.txt
  extract.py               LLM extraction + validation -> graph.json
  evaluate.py              precision / recall / F1 against the gold set
  load_graph.py            graph.json -> Neo4j
  embeddings.py            OpenAI embeddings in batches
  vector_index.py          create, fill and search the vector index
  embed_graph.py           embeds every node and builds the index
  retrieval.py             semantic search + graph expansion
  rag.py                   builds the prompt and answers
  ask.py                   command-line questions
  ui_helpers.py            answer parsing, graph picture and colours for the web interface
  graph_overview.py        reads every entity and relationship for the whole-graph tab
  graph_db.py, llm_client.py   Neo4j driver and OpenAI client
data/docs/                 the sample documents
data/gold_graph.json       hand-labeled facts for evaluation
data/aliases.json          spelling variants -> one name
tests/                     pytest unit tests
test_connection.py         checks the Neo4j connection
demo_embeddings.py         small demo of embeddings and cosine similarity
```

## Testing

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests cover the extraction rules, the schema, the evaluation maths, graph loading, retrieval, the answer logic and
the web page. They use fake clients, so they need no API key or database.

## Limitations and next steps

- Descriptions in the documents (for example, what a product does) are not stored on nodes, so semantic search only
  knows a node through its relationships. Storing a one-sentence description per node would improve retrieval.
- A few facts are still missed or simplified by the model (the `MISSING` list printed by `src.evaluate` shows which).
- Question answering has no automatic score yet. `--demo` prints example questions for a manual check; a gold set of
  questions would make this measurable.
- Walking more hops collects more facts but also more noise. On large graphs the walk needs ranking and a stricter cap.
- Only `Entity` nodes get embeddings, and the graph is rebuilt in full when documents change (no incremental updates).

The company, people and incidents in `data/docs/` are fictional and written for this project.
