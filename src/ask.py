"""Step 6c: ask questions from the command line.

Run:  python -m src.ask "Who leads the team that runs Fleet Hub?"
      python -m src.ask --demo        (runs five example questions)
"""

import argparse
import sys

from openai import OpenAIError

from src.graph_db import get_driver
from src.llm_client import make_client
from src.rag import answer_question, format_fact

DEMO_QUESTIONS = [
    ("Who leads the team that runs Fleet Hub?", "Priya Nair"),
    ("Which projects depend on Fleet Hub, and who leads them?",
     "Project Kera-2 (Anita Menon) and Project Nira-Vision (Rohan Das)"),
    ("Who caused INC-101 and who resolved it?",
     "Caused by Arjun Verma; resolved by Priya Nair and Karthik Iyer"),
    ("Who has Python skills?", "Karthik Iyer and Sneha Kulkarni"),
    ("Who approved the retrained obstacle detection model?", "Rohan Das"),
]


def run_question(driver, client, question: str, k: int, hops: int, show_facts: bool) -> None:
    result = answer_question(driver, client, question, k=k, hops=hops)
    print(f"Question: {question}")
    print("Starting nodes: " + ", ".join(
        f"{seed['name']} ({seed['score']:.2f})" for seed in result["seeds"]))
    if show_facts:
        print(f"Facts given to the model ({len(result['facts'])}):")
        for fact in result["facts"]:
            print(f"  {format_fact(fact)}")
    print(f"Answer: {result['answer']}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask a question about the knowledge graph.")
    parser.add_argument("question", nargs="?", help="the question to ask")
    parser.add_argument("--demo", action="store_true", help="run the example questions")
    parser.add_argument("--k", type=int, default=3, help="number of starting nodes (default 3)")
    parser.add_argument("--hops", type=int, default=2, help="graph steps to walk out (1-3, default 2)")
    parser.add_argument("--show-facts", action="store_true", help="print the retrieved facts")
    args = parser.parse_args()
    if not args.question and not args.demo:
        parser.error("give a question or use --demo")

    driver = get_driver()
    try:
        client = make_client()
        if args.demo:
            for question, expected in DEMO_QUESTIONS:
                run_question(driver, client, question, args.k, args.hops, args.show_facts)
                print(f"Expected: {expected}\n" + "-" * 60)
        else:
            run_question(driver, client, args.question, args.k, args.hops, args.show_facts)
    except (OpenAIError, ValueError) as err:
        sys.exit(f"Error: {err}")
    finally:
        driver.close()


if __name__ == "__main__":
    main()
