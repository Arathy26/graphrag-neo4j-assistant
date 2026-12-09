from src import evaluate


def rel(source, relation, target):
    return {"source": source, "relation": relation, "target": target}


def test_perfect_match_scores_one():
    triples = evaluate.to_triples([rel("A", "LEADS", "B")])
    result = evaluate.score(triples, triples)
    assert result["precision"] == result["recall"] == result["f1"] == 1.0


def test_missing_and_extra_are_reported():
    predicted = evaluate.to_triples([rel("A", "LEADS", "B"), rel("X", "LEADS", "Y")])
    gold = evaluate.to_triples([rel("A", "LEADS", "B"), rel("C", "LEADS", "D")])
    result = evaluate.score(predicted, gold)
    assert result["precision"] == 0.5 and result["recall"] == 0.5
    assert result["missing"] == [("c", "LEADS", "d")]
    assert len(result["extra"]) == 1


def test_names_are_compared_ignoring_case_and_spacing():
    assert evaluate.to_triples([rel("  Anita   Menon", "leads", "Dev Team")]) == {
        ("anita menon", "LEADS", "dev team")
    }


def test_empty_prediction_does_not_divide_by_zero():
    result = evaluate.score(set(), {("a", "LEADS", "b")})
    assert result["precision"] == 0.0 and result["f1"] == 0.0
