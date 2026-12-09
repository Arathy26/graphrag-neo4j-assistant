"""Step 1 check: can Python talk to your local Neo4j database?

Run:  python test_connection.py
"""

from neo4j.exceptions import AuthError, ServiceUnavailable

from src import config
from src.graph_db import get_driver, run_query


def check_settings() -> None:
    """Print facts about your .env values WITHOUT showing the secrets."""
    password = config.neo4j_password()
    print("--- Settings check (secrets are never printed) ---")
    print("URI:", config.NEO4J_URI)
    print("Username:", repr(config.NEO4J_USERNAME))
    print("Database:", repr(config.NEO4J_DATABASE))
    print("Password length:", len(password))
    if password != password.strip():
        print("WARNING: the password has a space at the start or end. Remove it in .env")
    if password[:1] in ("'", '"') or password[-1:] in ("'", '"'):
        print("WARNING: the password starts or ends with a quote mark. Remove the quotes in .env")
    print("--------------------------------------------------")


def main() -> None:
    check_settings()
    print(f"Connecting to {config.NEO4J_URI} as {config.NEO4J_USERNAME} ...")
    try:
        driver = get_driver()
    except AuthError:
        print("Neo4j rejected the username or password.")
        print("Check NEO4J_PASSWORD in .env against the password you set in Neo4j Desktop.")
        return
    except ServiceUnavailable:
        print("Could not reach Neo4j. Is the instance RUNNING in Neo4j Desktop?")
        return

    try:
        info = run_query(
            driver,
            "CALL dbms.components() YIELD name, versions RETURN name, versions[0] AS version",
        )
        print("Connected. Server:", info[0]["name"], info[0]["version"])

        # Create one tiny test graph, read it back, then delete it.
        run_query(
            driver,
            "MERGE (a:TestPerson {name: 'Arathy'}) "
            "MERGE (b:TestSkill {name: 'Neo4j'}) "
            "MERGE (a)-[:LEARNING]->(b)",
        )
        rows = run_query(
            driver,
            "MATCH (a:TestPerson)-[r:LEARNING]->(b:TestSkill) "
            "RETURN a.name AS person, type(r) AS relationship, b.name AS skill",
        )
        print("Test graph read back:", rows)
        run_query(driver, "MATCH (n) WHERE n:TestPerson OR n:TestSkill DETACH DELETE n")
        print("Test data removed. Step 1 works.")
    finally:
        driver.close()


if __name__ == "__main__":
    main()
