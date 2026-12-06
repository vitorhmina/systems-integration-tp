# GIS API: the provinces that have coordinates, for the map.
import os
import sys
import psycopg2
from psycopg2.extras import RealDictCursor

from flask import Flask, request, jsonify
from flask_cors import CORS

PORT = int(sys.argv[1]) if len(sys.argv) >= 2 else 9000

app = Flask(__name__)
CORS(app)  # the map is served from another port

DB_PARAMS = {
    "dbname": os.environ["POSTGRES_DB"],
    "user": os.environ["POSTGRES_USER"],
    "password": os.environ["POSTGRES_PASSWORD"],
    "host": "db-rel",
    "port": "5432",
}

# A new connection per request is fine here: the map makes one request when it loads
def fetch_all(query, params=None):
    connection = psycopg2.connect(**DB_PARAMS)
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()
    finally:
        connection.close()


@app.route('/get_provinces', methods=['GET'])
def get_provinces():
    """Provinces that have coordinates, with their country and wine statistics, most wines first."""
    try:
        limit = int(request.args.get('limit', 500))

        query = """
            SELECT p.id, p.name, c.name AS country,
                   ST_Y(p.coords) AS latitude, ST_X(p.coords) AS longitude,
                   COUNT(w.id) AS wines, ROUND(AVG(w.points), 1) AS average_points
            FROM province p
            JOIN country c ON c.id = p.id_country
            LEFT JOIN wine w ON w.id_province = p.id
            WHERE p.coords IS NOT NULL
            GROUP BY p.id, c.name
            ORDER BY wines DESC
            LIMIT %s
        """
        provinces = fetch_all(query, (limit,))

        return jsonify([
            {
                "id": province["id"],
                "name": province["name"],
                "country": province["country"],
                "latitude": province["latitude"],
                "longitude": province["longitude"],
                "wines": province["wines"],
                "average_points": float(province["average_points"]) if province["average_points"] is not None else None,
            }
            for province in provinces
        ]), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=PORT)
