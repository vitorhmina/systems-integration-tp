import os

import psycopg2

# Opens a new connection for each query. The importer only runs a few queries per CSV, so a
# connection pool wouldn't be worth it.
def execute_query(query, params=None):
    connection = None
    cursor = None
    result = []

    try:
        connection = psycopg2.connect(user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"],
                                      host="db-xml", port="5432", database=os.environ["POSTGRES_DB"])
        cursor = connection.cursor()

        # psycopg2 fills in the %s placeholders, so values are never pasted into the SQL
        cursor.execute(query, params) if params else cursor.execute(query)

        connection.commit()

        # Only queries that return rows (such as SELECT) have results to fetch
        if cursor.description is not None:
            result = cursor.fetchall()

    # Only logged, so one failed query doesn't stop the importer from watching the folder
    except (Exception, psycopg2.Error) as error:
        print("Error executing the query:", error)

    finally:
        if connection:
            cursor.close()
            connection.close()

    return result