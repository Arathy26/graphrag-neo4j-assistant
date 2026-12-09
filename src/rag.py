"""Step 6b: answer a question from the retrieved facts."""

from src import config
from src.retrieval import Fact, retrieve

SYSTEM_PROMPT = """You answer questions about a company using ONLY the facts provided.

Each fact has the form: source RELATION target, for example:
  Anna LEADS Dev team
means "Anna leads the Dev team".

Rules:
- Use only the facts. Do not use outside knowledge.
- Combine several facts when the answer needs it (for example a person who leads a team
  that runs a system).
- If the facts do not contain the answer, say exactly: "I do not have enough information
  to answer that."
- Be brief. Name the facts you used at the end, on one line starting with "Based on:".
"""

NO_ANSWER = "I do not have enough information to answer that."


def format_fact(fact: Fact) -> str:
    source, relation, target = fact
    return f"{source} {relation} {target}"


def build_context(facts: list[Fact]) -> str:
    return "\n".join(format_fact(fact) for fact in facts)


def generate_answer(client, question: str, facts: list[Fact]) -> str:
    """Ask the language model to answer from the facts. No facts means no call."""
    if not facts:
        return NO_ANSWER
    response = client.chat.completions.create(
        model=config.OPENAI_CHAT_MODEL,
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Facts:\n{build_context(facts)}\n\nQuestion: {question}"},
        ],
    )
    return (response.choices[0].message.content or "").strip() or NO_ANSWER


def answer_question(driver, client, question: str, k: int = 3, hops: int = 2) -> dict:
    """Full pipeline: retrieve from the graph, then answer."""
    retrieved = retrieve(driver, client, question, k=k, hops=hops)
    answer = generate_answer(client, question, retrieved["facts"])
    return {"answer": answer, "seeds": retrieved["seeds"], "facts": retrieved["facts"]}
