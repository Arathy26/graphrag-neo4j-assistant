"""The graph schema: which entity types and relationship types are allowed.

This is the single source of truth. The extraction step (src/extract.py) uses it to
validate what the LLM returns, and the loader (src/load_graph.py) uses it to decide
which relationship types are safe to write into Neo4j.
"""

ENTITY_TYPES = [
    "Company", "Person", "Team", "Project", "Product",
    "Tool", "Model", "Vendor", "Office", "Incident", "Rule", "Skill",
]

# Relationship names are ACTIVE verbs: "(source) VERB (target)" reads as a sentence in
# which the source does the action. Passive names such as RESOLVED_BY invited the model
# to flip the direction.
#
# Each relationship lists the entity types it may connect:
#   (allowed source types, allowed target types)
# A backwards arrow is flipped; an arrow that fits neither way is rejected. This works
# like column types in a database.
RELATION_RULES = {
    "LEADS": ({"Person"}, {"Team", "Project"}),
    "REPORTS_TO": ({"Person"}, {"Person"}),
    "MEMBER_OF": ({"Person"}, {"Team"}),
    "WORKS_ON": ({"Person", "Team"}, {"Project", "Product", "Tool", "Model"}),
    "DEPENDS_ON": ({"Project", "Team", "Product", "Tool", "Model"}, {"Project", "Team", "Product", "Tool", "Model"}),
    "USES": ({"Project", "Team", "Person", "Product"}, {"Tool", "Vendor", "Product", "Model"}),
    "OWNS": ({"Company", "Team", "Person"}, {"Product", "Tool", "Rule", "Project"}),
    "BUILDS": ({"Company", "Team", "Person"}, {"Product", "Tool", "Project", "Model"}),
    "RUNS": ({"Team", "Person"}, {"Product", "Tool"}),
    "MAINTAINS": ({"Person", "Team"}, {"Product", "Tool", "Model"}),
    "MENTORS": ({"Person"}, {"Person"}),
    "LOCATED_IN": ({"Company", "Team", "Person"}, {"Office"}),
    "SENDS_DATA_TO": ({"Project", "Product", "Tool"}, {"Product", "Tool", "Project"}),
    "SUPPLIES": ({"Vendor"}, {"Project", "Product", "Team", "Company"}),
    "HAS_SKILL": ({"Person"}, {"Skill", "Tool"}),
    "CAUSED": ({"Person", "Team", "Product", "Tool", "Model"}, {"Incident"}),
    "AFFECTED": ({"Incident"}, {"Project", "Product", "Team", "Tool", "Model", "Company"}),
    "RESOLVED": ({"Person", "Team"}, {"Incident"}),
    "DETECTED": ({"Person", "Team"}, {"Incident"}),
    "APPROVED": ({"Person"}, {"Product", "Tool", "Model", "Project", "Rule"}),
    "RETRAINED": ({"Person", "Team"}, {"Model"}),
    "DECIDED": ({"Person", "Team"}, {"Rule"}),
    "CREATED_AFTER": ({"Rule"}, {"Incident"}),
    "JOINED": ({"Person"}, {"Company", "Team"}),
}

RELATION_TYPES = list(RELATION_RULES)

# Wordings the model often uses instead of our names. Each maps to (our relation, reverse),
# where reverse=True means the source and target must be swapped.
# "Fleet Hub OWNED_BY Cloud Platform team" becomes (Cloud Platform team)-[OWNS]->(Fleet Hub).
RELATION_SYNONYMS = {
    "OWNED_BY": ("OWNS", True),
    "LED_BY": ("LEADS", True),
    "BUILT_BY": ("BUILDS", True),
    "MAINTAINED_BY": ("MAINTAINS", True),
    "RUN_BY": ("RUNS", True),
    "CAUSED_BY": ("CAUSED", True),
    "RESOLVED_BY": ("RESOLVED", True),
    "FIXED_BY": ("RESOLVED", True),
    "DETECTED_BY": ("DETECTED", True),
    "APPROVED_BY": ("APPROVED", True),
    "RETRAINED_BY": ("RETRAINED", True),
    "DECIDED_BY": ("DECIDED", True),
    "SUPPLIED_BY": ("SUPPLIES", True),
    "MENTORED_BY": ("MENTORS", True),
    "HAS_MEMBER": ("MEMBER_OF", True),
    "HAS_ENGINEER": ("MEMBER_OF", True),
    "WORKS_IN": ("MEMBER_OF", False),
    "PART_OF": ("MEMBER_OF", False),
    "SUPPORTS": ("WORKS_ON", False),
    "STORES": ("SENDS_DATA_TO", False),
    "STORES_DATA_IN": ("SENDS_DATA_TO", False),
    "HAS_SKILLS": ("HAS_SKILL", False),
    "SKILLED_IN": ("HAS_SKILL", False),
    "LOCATED_AT": ("LOCATED_IN", False),
    "BASED_IN": ("LOCATED_IN", False),
}
