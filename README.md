# Wine reviews data pipeline

A system that takes a CSV of 130,000 wine reviews ([Kaggle's Wine Reviews dataset](https://www.kaggle.com/datasets/zynicide/wine-reviews)) and turns it into XML, then relational data with map coordinates. The data can then be queried through REST, GraphQL and XML-RPC APIs, and viewed in three web apps, one of them a map. It's built from about 15 Docker containers that talk through PostgreSQL, RabbitMQ and HTTP.

Course project for Systems Integration (Integração de Sistemas), BSc in Informatics Engineering, IPVC/ESTG, 2023/2024. Built by two students on a starter kit from the lecturers.

![Architecture](architecture.png)

## How the data flows

1. **importer** (Python) watches the `csv` volume. When a CSV appears, it converts it to XML in parts (countries, provinces with their coordinates, wineries, tasters and wines) and saves the documents in the **XML database** (PostgreSQL).
2. **watcher** (Go) checks the XML database for documents that haven't been migrated. It reads each one, publishes one RabbitMQ message per entity to `import_queue`, and marks the document as migrated.
3. **migrator** (Go) consumes `import_queue` and creates each entity (country, province, taster, winery or wine) through the **entities API**.
4. **entities API** (NestJS with Prisma) stores the entities in the **relational database** (PostgreSQL with PostGIS) and offers CRUD for all of them.
5. **gis-updater** (Python) consumes province messages from `coords_queue`, looks up missing coordinates with OpenStreetMap's Nominatim API, and saves them as PostGIS points.
6. Reports and views on top:
   - **GIS API** (Flask) returns provinces and their coordinates; **frontend-gis** (React and Leaflet) shows them on a map.
   - **GraphQL API** (Flask) answers queries such as the wines of a country or province, straight from the relational database.
   - **RPC server** (Python XML-RPC) runs reports directly on the XML database; the **proc API** (Flask) and **frontend-proc** (React) show them.
   - **frontend-ent** (React and MUI) lists and edits the entities.

## Who built what

The lecturers provided the starter kit: the Docker setup, the two databases, skeletons of the services and the frontends, and examples in Go and Elixir.

**Vítor Mina:**
- the XML structure and the importer, including province coordinates
- the watcher and the migrator in Go, and the RabbitMQ messaging between them
- the entities API: the Prisma schema and the CRUD for countries, provinces, tasters, wineries and wines
- the gis-updater, the GIS and GraphQL APIs, and frontend-gis and frontend-ent

**Hugo Vieira:** the RPC server and its reports, the proc API and frontend-proc.

## Run it

You need Docker.

```bash
cp .env.example .env
docker compose up --build -d
```

The dataset is already in `docker/volumes/csv/dataset.csv`, so the importer starts on its own. With the default `.env`:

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

`docker compose down` removes the containers, and the database data with them unless it's in a volume. `docker compose stop` keeps it.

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
