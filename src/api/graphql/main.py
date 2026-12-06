# GraphQL API over the relational database, built with magql. GraphiQL is at /graphiql.
import os
import sys

import magql
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask
from flask_cors import CORS
from flask_magql import MagqlExtension

app = Flask(__name__)
CORS(app)

DB_PARAMS = {
    "dbname": os.environ["POSTGRES_DB"],
    "user": os.environ["POSTGRES_USER"],
    "password": os.environ["POSTGRES_PASSWORD"],
    "host": "db-rel",
    "port": "5432",
}


def fetch_all(query, params=None):
    connection = psycopg2.connect(**DB_PARAMS)
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()
    finally:
        connection.close()


def row_fields(**types):
    """Fields that read their value from a database row (a dict), not from attributes."""
    return {name: magql.Field(type, resolve=magql.resolve_item) for name, type in types.items()}


Wine = magql.Object("Wine", fields=row_fields(
    id="ID!",
    name="String!",
    points="Int!",
    price="Float",
    variety="String!",
    province="String!",
    country="String!",
))

Winery = magql.Object("Winery", fields=row_fields(
    id="ID!",
    name="String!",
))

schema = magql.Schema(types=[Wine, Winery])

# Every wine query starts from this and adds its own WHERE
WINES = """
    SELECT w.id, w.name, w.points, w.price::float AS price, w.variety,
           p.name AS province, c.name AS country
    FROM wine w
    JOIN province p ON p.id = w.id_province
    JOIN country c ON c.id = p.id_country
"""


@schema.query.field("winesByCountry", "[Wine!]!", args={"country": "String!"})
def resolve_wines_by_country(parent, info, **kwargs):
    return fetch_all(WINES + " WHERE c.name = %s ORDER BY w.name", (kwargs["country"],))


@schema.query.field("winesByPoints", "[Wine!]!", args={"points": "Int!"})
def resolve_wines_by_points(parent, info, **kwargs):
    return fetch_all(WINES + " WHERE w.points = %s ORDER BY w.name", (kwargs["points"],))


@schema.query.field("wineriesOrderedByName", "[Winery!]!")
def resolve_wineries_ordered_by_name(parent, info, **kwargs):
    return fetch_all("SELECT id, name FROM winery ORDER BY name")


@schema.query.field("averagePointsByProvince", "Float", args={"province": "String!"})
def resolve_average_points_by_province(parent, info, **kwargs):
    rows = fetch_all(
        "SELECT AVG(w.points)::float AS average FROM wine w JOIN province p ON p.id = w.id_province WHERE p.name = %s",
        (kwargs["province"],),
    )
    return rows[0]["average"]


# Serves POST /graphql, GET /graphiql and GET /schema.graphql
MagqlExtension(schema).init_app(app)

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=int(sys.argv[1]))
