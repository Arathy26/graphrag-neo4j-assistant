"""Turn texts into embedding vectors with the OpenAI API."""

from src import config


def embed_texts(client, texts: list[str], batch_size: int = 100) -> list[list[float]]:
    """Return one embedding per text, in the same order as the input.

    Texts are sent in batches, because one request can carry many texts.
    """
    if any(not text.strip() for text in texts):
        raise ValueError("Cannot embed an empty text.")
    vectors: list[list[float]] = []
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        response = client.embeddings.create(
            model=config.OPENAI_EMBEDDING_MODEL,
            input=batch,
        )
        # Each item carries its position; sort so the order is always the input order.
        items = sorted(response.data, key=lambda item: item.index)
        vectors.extend(item.embedding for item in items)
    return vectors
