"""Runs the Streamlit page with fake services and checks that it renders without errors."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from src import graph_db, graph_overview, llm_client, rag  # noqa: E402


APP = Path(__file__).resolve().parent.parent / "app.py"


def fake_answer(driver, client, question, k=3, hops=2):
    return {
        "answer": "Priya Nair.\n\nBased on: Priya Nair LEADS Cloud Platform team.",
        "seeds": [{"name": "Fleet Hub", "type": "Product", "score": 0.9}],
        "facts": [("Priya Nair", "LEADS", "Cloud Platform team"), ("Cloud Platform team", "RUNS", "Fleet Hub")],
    }


def test_page_renders_and_answers(monkeypatch):
    monkeypatch.setattr(graph_db, "get_driver", lambda: object())
    monkeypatch.setattr(llm_client, "make_client", lambda: object())
    monkeypatch.setattr(rag, "answer_question", fake_answer)
    monkeypatch.setattr(graph_overview, "fetch_types", lambda driver: {"Priya Nair": "Person", "Fleet Hub": "Product"})
    monkeypatch.setattr(graph_overview, "fetch_all_facts", lambda driver: fake_answer(None, None, "")["facts"])
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    app.text_input(key="question").set_value("Who leads Fleet Hub?")
    app.button[-1].click().run()
    assert not app.exception
    assert any("Priya Nair" in m.value for m in app.markdown)
