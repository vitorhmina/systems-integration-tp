import sys
import psycopg2
from psycopg2.extras import RealDictCursor

from flask import Flask, request, jsonify
from flask_cors import CORS

PORT = int(sys.argv[1]) if len(sys.argv) >= 2 else 9000

app = Flask(__name__)
app.config["DEBUG"] = True
CORS(app)  # the map is served from another port

DB_PARAMS = {
    "dbname": "is",
    "user": "is",
    "password": "is",
    "host": "db-rel",
    "port": "5432",
}

def execute_query(query, params=None, fetchall=True, commit=False):
    connection = psycopg2.connect(**DB_PARAMS)
    cursor = connection.cursor(cursor_factory=RealDictCursor)

    try:
        cursor.execute(query, params)
        result = cursor.fetchall() if fetchall else cursor.fetchone()
        if commit:
            connection.commit()
        return result

    finally:
        cursor.close()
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
        provinces = execute_query(query, (limit,), fetchall=True)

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

@app.route('/update_province_coords', methods=['PATCH'])
def update_province_coords():
    try:
        data = request.json
        province_name = data.get('province_name')
        latitude = data.get('latitude')
        longitude = data.get('longitude')

        if not province_name or latitude is None or longitude is None:
            return jsonify({"error": "Missing required data"}), 400

        update_query = "UPDATE province SET coords = ST_SetSRID(ST_MakePoint(%s, %s), 4326) WHERE name = %s RETURNING id"
        updated = execute_query(update_query, (float(longitude), float(latitude), province_name), fetchall=True, commit=True)

        if not updated:
            return jsonify({"error": f"No province named {province_name}"}), 404
        return jsonify({"message": "Coordinates updated successfully"}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/get_plain_coordinates', methods=['GET'])
def get_plain_coordinates():
    try:
        province_id = request.args.get('province_id')

        if not province_id:
            return jsonify({"error": "Missing 'province_id' parameter"}), 400

        # Use parameterized query to avoid SQL injection
        query = "SELECT ST_AsText(coords) FROM province WHERE id = %s"

        try:
            # Execute execute_query with the query and parameters
            result = execute_query(query, (province_id,), fetchall=False)

            # Check if result is not None
            if result:
                # Extract coordinates from the result
                text_coordinates = result.get('st_astext')
                if text_coordinates:
                    # Extracting latitude and longitude from the "POINT(lon lat)" format
                    lon_lat_str = text_coordinates.replace('POINT(', '').replace(')', '')
                    lon, lat = map(float, lon_lat_str.split())
                    return jsonify({"longitude": lon, "latitude": lat}), 200
                else:
                    return jsonify({"error": "Coordinates not found for the given id"}), 404
            else:
                return jsonify({"error": f"No province with id {province_id}"}), 404
        except Exception as e:
            # Handle exceptions related to database operations
            return jsonify({"error": f"Database error: {str(e)}"}), 500

    except Exception as e:
        # Handle other exceptions
        return jsonify({"error": f"Internal server error: {str(e)}"}), 500


if __name__ == '__main__':
    app.run(host="0.0.0.0", port=PORT)
