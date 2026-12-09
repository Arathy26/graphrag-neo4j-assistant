from src import graph_overview


def test_overview_reads_types_and_facts(monkeypatch):
    def fake_run_query(driver, query, **params):
        if "RETURN e.name" in query:
            return [{"name": "Priya", "type": "Person"}]
        return [{"source": "Priya", "relation": "LEADS", "target": "Cloud"}]

    monkeypatch.setattr(graph_overview, "run_query", fake_run_query)
    assert graph_overview.fetch_types(None) == {"Priya": "Person"}
    assert graph_overview.fetch_all_facts(None) == [("Priya", "LEADS", "Cloud")]
