import json

import pytest

from src import extract


def answer(entities, relationships):
    return json.dumps({"entities": entities, "relationships": relationships})


def test_invalid_json_raises_value_error():
    with pytest.raises(ValueError):
        extract.parse_extraction("not json")


def test_non_object_json_raises_value_error():
    with pytest.raises(ValueError):
        extract.parse_extraction("[]")


def test_backwards_arrow_is_flipped():
    result = extract.parse_extraction(answer(
        [{"name": "Sam", "type": "Person"}, {"name": "Dev team", "type": "Team"}],
        [{"source": "Dev team", "relation": "LEADS", "target": "Sam"}],
    ))
    assert result["relationships"] == [{"source": "Sam", "relation": "LEADS", "target": "Dev team"}]
    assert result["flipped"] == 1


def test_arrow_that_fits_neither_way_is_rejected():
    result = extract.parse_extraction(answer(
        [{"name": "Sam", "type": "Person"}, {"name": "Berlin", "type": "Office"}],
        [{"source": "Sam", "relation": "LEADS", "target": "Berlin"}],
    ))
    assert result["relationships"] == []
    assert len(result["rejected"]) == 1


def test_unknown_relation_is_dropped_and_counted():
    result = extract.parse_extraction(answer(
        [{"name": "Sam", "type": "Person"}, {"name": "Dev team", "type": "Team"}],
        [{"source": "Sam", "relation": "FRIENDS_WITH", "target": "Dev team"}],
    ))
    assert result["relationships"] == []
    assert result["dropped_names"] == ["FRIENDS_WITH"]


def test_synonym_is_translated_and_reversed():
    result = extract.parse_extraction(answer(
        [{"name": "Hub", "type": "Product"}, {"name": "Cloud team", "type": "Team"}],
        [{"source": "Hub", "relation": "owned by", "target": "Cloud team"}],
    ))
    assert result["relationships"] == [{"source": "Cloud team", "relation": "OWNS", "target": "Hub"}]
    assert result["normalized"] == 1


def test_team_and_office_names_are_made_consistent():
    result = extract.parse_extraction(answer(
        [{"name": "Navigation", "type": "Team"}, {"name": "Kochi office", "type": "Office"}],
        [{"source": "Navigation", "relation": "LOCATED_IN", "target": "Kochi office"}],
    ))
    assert result["relationships"] == [
        {"source": "Navigation team", "relation": "LOCATED_IN", "target": "Kochi"}
    ]


def test_relationship_to_unlisted_entity_is_reported_not_silent():
    result = extract.parse_extraction(answer(
        [{"name": "Sam", "type": "Person"}],
        [{"source": "Sam", "relation": "LEADS", "target": "Ghost team"}],
    ))
    assert result["relationships"] == []
    assert len(result["unmatched"]) == 1


def test_junk_items_are_ignored():
    result = extract.parse_extraction(answer(["text", 5, {"name": "Sam", "type": "Person"}], ["bad"]))
    assert [e["name"] for e in result["entities"]] == ["Sam"]


def test_merge_removes_duplicates_across_documents():
    one = {"entities": [{"name": "Sam", "type": "Person"}],
           "relationships": [{"source": "Sam", "relation": "LEADS", "target": "Dev team"}]}
    two = {"entities": [{"name": "sam", "type": "Person"}],
           "relationships": [{"source": "SAM", "relation": "LEADS", "target": "dev team"}]}
    merged = extract.merge([one, two])
    assert len(merged["entities"]) == 1
    assert len(merged["relationships"]) == 1
