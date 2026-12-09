"""Small wrapper around the Neo4j driver."""

from neo4j import GraphDatabase

from src import config


def get_driver():
    """Open a connection to Neo4j and check that it works."""
    driver = GraphDatabase.driver(
        config.NEO4J_URI,
        auth=(config.NEO4J_USERNAME, config.neo4j_password()),
    )
    try:
        driver.verify_connectivity()
    except Exception:
        driver.close()  # do not leak the connection pool if the check fails
        raise
    return driver


def run_query(driver, query: str, **params):
    """Run one Cypher query and return the rows as a list of dictionaries."""
    records, _, _ = driver.execute_query(
        query, params, database_=config.NEO4J_DATABASE
    )
    return [record.data() for record in records]
