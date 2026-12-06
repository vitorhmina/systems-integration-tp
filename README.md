# Wine reviews data pipeline

A system that takes a CSV of 130,000 wine reviews ([Kaggle's Wine Reviews dataset](https://www.kaggle.com/datasets/zynicide/wine-reviews)) and turns it into XML, then relational data with map coordinates. The data can then be queried through REST, GraphQL and XML-RPC APIs, and viewed in three web apps, one of them a map. It's built from about 15 Docker containers that talk through PostgreSQL, RabbitMQ and HTTP.

Course project for Systems Integration (Integração de Sistemas), BSc in Informatics Engineering, IPVC/ESTG, 2023/2024.

![Architecture](architecture.png)

The map, with each province placed from its looked-up coordinates:

![Map of wine provinces](docs/screenshots/map.png)

The entities app, listing the imported wines:

![Entities app showing the wines table](docs/screenshots/entities.png)

## How the data flows

1. **importer** (Python) watches the `csv` volume. When a CSV appears, it converts it to XML in parts (countries, provinces, wineries, tasters and wines) and saves the documents in the **XML database** (PostgreSQL).
2. **watcher** (Go) checks the XML database for documents that haven't been migrated. It reads each one, publishes one RabbitMQ message per entity to `import_queue`, and marks the document as migrated.
3. **migrator** (Go) consumes `import_queue` and creates each entity (country, province, taster, winery or wine) through the **entities API**.
4. **entities API** (NestJS with Prisma) stores the entities in the **relational database** (PostgreSQL with PostGIS) and offers CRUD for all of them.
5. **gis-updater** (Python) checks the relational database every `POLLING_FREQ` seconds for provinces without coordinates, looks them up with OpenStreetMap's Nominatim API, and saves them as PostGIS points.
6. Reports and views on top:
   - **GIS API** (Flask) returns provinces and their coordinates; **frontend-gis** (React and Leaflet) shows them on a map.
   - **GraphQL API** (Flask) answers queries such as the wines of a country or province, straight from the relational database.
   - **RPC server** (Python XML-RPC) runs reports directly on the XML database; the **proc API** (Flask) and **frontend-proc** (React) show them.
   - **frontend-ent** (React and MUI) lists and edits the entities.

## Run it

You need Docker.

```bash
cp .env.example .env
docker compose up --build -d
```

The dataset is already in `docker/volumes/csv/dataset.csv`, so the importer starts on its own. The first start takes a few minutes while the Node services install their packages, and the import itself takes a while: the wines appear gradually, and the map fills in as the gis-updater looks up coordinates (Nominatim allows one lookup per second). With the default `.env`:

| What | Address |
| --- | --- |
| Entities app | http://localhost:30001 |
| Map | http://localhost:30002 |
| Reports | http://localhost:30003 |
| Entities API | http://localhost:20001 |
| GIS API | http://localhost:20002 |
| GraphQL API | http://localhost:20003 |
| Reports API | http://localhost:20004 |
| RabbitMQ management | http://localhost:15672 |
| XML database | localhost:10001 |
| Relational database | localhost:10002 |

`docker compose down` removes the containers but keeps the databases, which live in named volumes. `docker compose down -v` deletes the data as well.

## Project structure

```text
src/
  daemon/importer      CSV to XML, into the XML database (Python)
  daemon/watcher       XML database to RabbitMQ (Go)
  daemon/migrator      RabbitMQ to the entities API (Go)
  daemon/gis-updater   coordinates from Nominatim (Python)
  api/entities         CRUD API (NestJS, Prisma)
  api/gis              provinces and coordinates (Flask)
  api/graphql          reporting over GraphQL (Flask)
  api/proc             reports from the RPC server (Flask)
  server/rpc           XML-RPC reports on the XML database (Python)
  frontend/ent         entities app (React, MUI)
  frontend/gis         map (React, Leaflet)
  frontend/proc        reports app (React)
docker/                images and volumes (csv, xml)
docs/                  assignment (Portuguese)
```

Lecturers: Jorge Ribeiro and Luís Teófilo.
