import os

import psycopg2


def execute_query(query, params=None):
    """Runs a query on the XML database and returns its rows (an empty list if it has none)."""
    connection = psycopg2.connect(
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host="db-xml",
        port="5432",
        database=os.environ["POSTGRES_DB"])
    try:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall() if cursor.description is not None else []
    finally:
        connection.close()
