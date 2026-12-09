import types

import pytest

from src import rag, retrieval, embed_graph


class FakeChat:
    def __init__(self, text):
        self.text = text
        self.calls = 0
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls += 1
        self.kwargs = kwargs
        message = types.SimpleNamespace(content=self.text)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)])


def test_format_and_context():
    facts = [("Anna", "LEADS", "Dev team"), ("Dev team", "RUNS", "Hub")]
    assert rag.format_fact(facts[0]) == "Anna LEADS Dev team"
    assert rag.build_context(facts) == "Anna LEADS Dev team\nDev team RUNS Hub"


def test_no_facts_means_no_model_call():
    client = FakeChat("should not be used")
    assert rag.generate_answer(client, "Who?", []) == rag.NO_ANSWER
    assert client.calls == 0


def test_facts_are_sent_to_the_model_with_the_question():
    client = FakeChat("  Anna.  ")
    answer = rag.generate_answer(client, "Who leads Dev team?", [("Anna", "LEADS", "Dev team")])
    assert answer == "Anna."
    user_message = client.kwargs["messages"][1]["content"]
    assert "Anna LEADS Dev team" in user_message and "Who leads Dev team?" in user_message
    assert client.kwargs["temperature"] == 0


def test_empty_model_answer_falls_back_to_no_answer():
    assert rag.generate_answer(FakeChat(""), "Q?", [("a", "LEADS", "b")]) == rag.NO_ANSWER


def test_expand_facts_is_nearest_first_deduplicated_and_capped(monkeypatch):
    queries = []

    def fake_run_query(driver, query, **params):
        queries.append(query)
        if "[*1]" in query:
            return [{"source": "A", "relation": "LEADS", "target": "B"}]
        return [{"source": "A", "relation": "LEADS", "target": "B"},
                {"source": "B", "relation": "RUNS", "target": "C"},
                {"source": "C", "relation": "OWNS", "target": "D"}]

    monkeypatch.setattr(retrieval, "run_query", fake_run_query)
    facts = retrieval.expand_facts(None, ["A"], hops=2, max_facts=3)
    assert facts == [("A", "LEADS", "B"), ("B", "RUNS", "C"), ("C", "OWNS", "D")]
    assert "[*1]" in queries[0] and "[*2]" in queries[1]


@pytest.mark.parametrize("hops", [0, 4])
def test_expand_facts_rejects_bad_hops(hops):
    with pytest.raises(ValueError):
        retrieval.expand_facts(None, ["A"], hops=hops, max_facts=10)


def test_retrieve_rejects_empty_question():
    with pytest.raises(ValueError):
        retrieval.retrieve(None, None, "   ")


def test_node_text_contains_name_type_and_sorted_unique_facts():
    text = embed_graph.build_node_text("Kera", "Product", ["b", "a"], ["a", "c"])
    assert text == "Kera (Product). Facts: a; b; c"
    assert embed_graph.build_node_text("X", "Person", [], []).endswith("no known facts")
