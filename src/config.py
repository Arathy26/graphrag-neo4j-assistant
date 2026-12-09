"""Central place for all settings. Every other file imports from here."""

import os

from dotenv import load_dotenv

# Reads the .env file in the project folder and puts its values into the environment.
load_dotenv()


def _get(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None or value == "":
        raise RuntimeError(
            f"Missing setting {name}. Open your .env file and fill it in."
        )
    return value


NEO4J_URI = _get("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USERNAME = _get("NEO4J_USERNAME", "neo4j")
NEO4J_DATABASE = _get("NEO4J_DATABASE", "neo4j")


def neo4j_password() -> str:
    return _get("NEO4J_PASSWORD")


def openai_api_key() -> str:
    return _get("OPENAI_API_KEY")


OPENAI_CHAT_MODEL = _get("OPENAI_CHAT_MODEL", "gpt-4o")
OPENAI_EMBEDDING_MODEL = _get("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
