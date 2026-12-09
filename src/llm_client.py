"""One place that creates the OpenAI client."""

from openai import OpenAI

from src import config


def make_client() -> OpenAI:
    return OpenAI(api_key=config.openai_api_key())
