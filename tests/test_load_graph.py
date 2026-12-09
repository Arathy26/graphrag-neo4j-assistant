from src import load_graph


def test_groups_by_type_and_removes_duplicates():
    groups, skipped = load_graph.group_relationships([
        {"source": "A", "relation": "LEADS", "target": "B"},
        {"source": "A", "relation": "LEADS", "target": "B"},
        {"source": "B", "relation": "LOCATED_IN", "target": "C"},
    ])
    assert groups["LEADS"] == [{"source": "A", "target": "B"}]
    assert len(groups["LOCATED_IN"]) == 1
    assert skipped == []


def test_unknown_or_malicious_relation_names_are_never_written():
    groups, skipped = load_graph.group_relationships([
        {"source": "A", "relation": "HAS_ENGINEER", "target": "B"},
        {"source": "A", "relation": "X}) DETACH DELETE (n", "target": "B"},
    ])
    assert dict(groups) == {}
    assert len(skipped) == 2
