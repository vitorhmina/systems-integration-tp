import os

import psycopg2

def execute_query(query, params=None):
    connection = None
    cursor = None
    result = []

    try:
        connection = psycopg2.connect(user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"],
                                      host="db-xml", port="5432", database=os.environ["POSTGRES_DB"])
        cursor = connection.cursor()

        # In case the query has params, execute bind the values to the query
        cursor.execute(query, params) if params else cursor.execute(query)

        connection.commit()

        # Only queries that return rows (such as SELECT) have results to fetch
        if cursor.description is not None:
            result = cursor.fetchall()

    except (Exception, psycopg2.Error) as error:
        print("Error executing the query:", error)

    finally:
        if connection:
            cursor.close()
            connection.close()

    return result