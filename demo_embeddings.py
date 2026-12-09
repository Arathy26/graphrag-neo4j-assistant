"""Step 5, part 1: see what an embedding is.

An embedding turns a piece of text into a list of numbers (a vector).
Texts with similar MEANING get similar vectors, even if they share no words.
We measure how similar two vectors are with cosine similarity:
  close to 1.0  = very similar meaning
  close to 0.0  = unrelated

Run:  python demo_embeddings.py
"""

import math
import sys

from openai import OpenAI, OpenAIError

from src import config

QUESTION = "Which machine carries racks around a storage facility?"
SENTENCES = [
    "Kera is a warehouse robot that moves shelves and packages.",
    "Nira is an inspection drone that checks factory equipment and rooftops.",
    "Priya Nair leads the Cloud Platform team.",
]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Dot product divided by the lengths of both vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    length_a = math.sqrt(sum(x * x for x in a))
    length_b = math.sqrt(sum(y * y for y in b))
    return dot / (length_a * length_b)


def main() -> None:
    client = OpenAI(api_key=config.openai_api_key())
    try:
        response = client.embeddings.create(
            model=config.OPENAI_EMBEDDING_MODEL,
            input=[QUESTION] + SENTENCES,
        )
    except OpenAIError as err:
        sys.exit(f"The embedding request failed: {err}")

    vectors = [item.embedding for item in response.data]
    question_vector, sentence_vectors = vectors[0], vectors[1:]

    print(f"Model: {config.OPENAI_EMBEDDING_MODEL}")
    print(f"One embedding is a list of {len(question_vector)} numbers.")
    print(f"The first 5 numbers of the question: {[round(x, 4) for x in question_vector[:5]]}\n")

    print(f'Question: "{QUESTION}"\n')
    scored = sorted(
        ((cosine_similarity(question_vector, vec), text)
         for vec, text in zip(sentence_vectors, SENTENCES)),
        reverse=True,
    )
    for score, text in scored:
        print(f"  {score:.3f}  {text}")


if __name__ == "__main__":
    main()
