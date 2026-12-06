"""
Fills in the coordinates of provinces.

Every POLLING_FREQ seconds it takes up to ENTITIES_PER_ITERATION provinces that have no
coordinates yet, finds their coordinates, and saves them as a PostGIS point. Coordinates come
from coordinates.csv when the province is in it, and from OpenStreetMap's Nominatim otherwise.

Reading the work from the database, instead of from a message sent when the province is
imported, means it can't miss a province that the migrator hasn't created yet.
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import psycopg2

POLLING_FREQ = int(sys.argv[1]) if len(sys.argv) >= 2 else 60
ENTITIES_PER_ITERATION = int(sys.argv[2]) if len(sys.argv) >= 3 else 10

DB_PARAMS = {
    "dbname": os.environ["POSTGRES_DB"],
    "user": os.environ["POSTGRES_USER"],
    "password": os.environ["POSTGRES_PASSWORD"],
    "host": "db-rel",
    "port": 5432,
}

# Nominatim's usage policy: an identifying User-Agent and at most one request per second
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = os.environ.get("NOMINATIM_USER_AGENT", "WineReviewsDemo/1.0")
_last_request = 0.0

# Provinces Nominatim couldn't find, so they aren't looked up again on every pass
not_found = set()

# Coordinates looked up in earlier runs: (province, country) -> (latitude, longitude), or None
# for a place Nominatim doesn't know. Nominatim allows one request per second, so without this
# a fresh start takes minutes to fill the map.
CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "coordinates.csv")


def load_cache():
    cache = {}
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                coordinates = (float(row["latitude"]), float(row["longitude"])) if row["latitude"] else None
                cache[(row["province"], row["country"])] = coordinates
    return cache


cache = load_cache()


def fetch_coordinates(province, country):
    """Returns (latitude, longitude), or None if Nominatim doesn't know the place."""
    global _last_request
    params = {"q": f"{province}, {country}", "format": "json", "limit": 1}
    request = urllib.request.Request(
        f"{NOMINATIM_URL}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": USER_AGENT},
    )

    time.sleep(max(0.0, 1.0 - (time.monotonic() - _last_request)))
    _last_request = time.monotonic()
    with urllib.request.urlopen(request, timeout=10) as response:
        data = json.load(response)
    if data:
        return float(data[0]["lat"]), float(data[0]["lon"])
    return None


def provinces_without_coordinates(cursor):
    cursor.execute(
        """
        SELECT p.id, p.name, c.name
        FROM province p
        JOIN country c ON c.id = p.id_country
        WHERE p.coords IS NULL AND NOT (p.id = ANY(%s::uuid[]))
        LIMIT %s
        """,
        (list(not_found), ENTITIES_PER_ITERATION),
    )
    return cursor.fetchall()


def update_once():
    with psycopg2.connect(**DB_PARAMS) as connection, connection.cursor() as cursor:
        provinces = provinces_without_coordinates(cursor)
        for province_id, province, country in provinces:
            try:
                if (province, country) in cache:
                    coordinates = cache[(province, country)]
                else:
                    coordinates = fetch_coordinates(province, country)
            except Exception as e:
                print(f"Could not look up {province}, {country}: {e}")
                continue

            if coordinates is None:
                print(f"No coordinates found for {province}, {country}")
                not_found.add(province_id)
                continue

            latitude, longitude = coordinates
            cursor.execute(
                "UPDATE province SET coords = ST_SetSRID(ST_MakePoint(%s, %s), 4326) WHERE id = %s",
                (longitude, latitude, province_id),
            )
            connection.commit()
            print(f"{province}, {country}: {latitude}, {longitude}")
        return len(provinces)


if __name__ == "__main__":
    print(f"Loaded {len(cache)} cached coordinates. Looking for provinces without coordinates every {POLLING_FREQ} s")
    while True:
        try:
            updated = update_once()
        except psycopg2.Error as e:
            print(f"Database error: {e}")
            updated = 0
        # Keep going straight away while there's a backlog
        if updated < ENTITIES_PER_ITERATION:
            time.sleep(POLLING_FREQ)
