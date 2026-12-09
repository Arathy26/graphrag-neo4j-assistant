from src import schema


def test_every_relation_has_rules_and_vice_versa():
    assert set(schema.RELATION_TYPES) == set(schema.RELATION_RULES)


def test_rules_only_use_known_entity_types():
    known = set(schema.ENTITY_TYPES)
    for relation, (sources, targets) in schema.RELATION_RULES.items():
        assert sources <= known, relation
        assert targets <= known, relation


def test_synonyms_point_to_real_relations_and_do_not_shadow_them():
    for synonym, (relation, _) in schema.RELATION_SYNONYMS.items():
        assert relation in schema.RELATION_RULES, synonym
        assert synonym not in schema.RELATION_RULES, synonym
