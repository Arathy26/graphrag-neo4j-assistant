from src import ui_helpers


def test_split_answer_extracts_evidence():
    answer, evidence = ui_helpers.split_answer(
        "Priya Nair leads it.\n\nBased on: Cloud Platform team RUNS Fleet Hub, Priya Nair LEADS Cloud Platform team."
    )
    assert answer == "Priya Nair leads it."
    assert evidence == ["Cloud Platform team RUNS Fleet Hub", "Priya Nair LEADS Cloud Platform team"]


def test_split_answer_without_evidence():
    assert ui_helpers.split_answer("I do not have enough information to answer that.") == (
        "I do not have enough information to answer that.", [])


def test_graph_data_marks_seeds_and_caps_edges():
    facts = [("A", "LEADS", "B"), ("B", "RUNS", "C"), ("C", "OWNS", "D")]
    data = ui_helpers.graph_data(facts, {"A"}, max_edges=2)
    assert [n["id"] for n in data["nodes"]] == ["A", "B", "C"]
    assert data["nodes"][0]["color"]["border"] == ui_helpers.SEED_BORDER
    assert data["nodes"][1]["borderWidth"] == 1
    assert data["edges"][0] == {"from": "A", "to": "B", "label": "leads"}
    assert len(data["edges"]) == 2


def test_graph_html_cannot_be_broken_by_script_text():
    html = ui_helpers.build_graph_html([("</script><b>", "LEADS", "X")], set())
    assert "</script><b>" not in html


def test_fact_chip_escapes_html():
    assert "&lt;b&gt;" in ui_helpers.fact_chip("<b>")


def test_nodes_are_coloured_by_type_and_legend_lists_types():
    types = {"Priya": "Person", "Cloud": "Team"}
    data = ui_helpers.graph_data([("Priya", "LEADS", "Cloud")], set(), types)
    assert data["nodes"][0]["color"]["background"] == ui_helpers.TYPE_COLORS["Person"]
    assert data["nodes"][0]["title"] == "Priya (Person)"
    assert ui_helpers.types_in_graph([("Priya", "LEADS", "Cloud")], types) == ["Person", "Team"]
    assert "Person" in ui_helpers.legend_html(["Person"])


def test_pipeline_html_escapes_names():
    html = ui_helpers.pipeline_html(10, [{"name": "<x>"}], 3, 2)
    assert "&lt;x&gt;" in html and "3 facts" in html
