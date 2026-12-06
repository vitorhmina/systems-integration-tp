# Wine reviews data pipeline

A system that takes a CSV of 130,000 wine reviews ([Kaggle's Wine Reviews dataset](https://www.kaggle.com/datasets/zynicide/wine-reviews)) and turns it into XML, then relational data with map coordinates. The data can then be queried through REST, GraphQL and XML-RPC APIs, and viewed in three web apps, one of them a map. It's built from 15 Docker containers that talk through PostgreSQL, RabbitMQ and HTTP.

Course project for Systems Integration (Integração de Sistemas), BSc in Informatics Engineering, IPVC/ESTG, 2023/2024.

![Architecture: the importer turns the CSV into XML in one database, the watcher and migrator move it through RabbitMQ into a relational database with PostGIS, and three web apps read it through REST, GraphQL and XML-RPC APIs](docs/architecture.drawio.svg)

The map, with each province placed from its looked-up coordinates:

![Map of wine provinces](docs/screenshots/map.png)

The entities app, listing the imported wines:

![Entities app showing the wines table](docs/screenshots/entities.png)

## How the data flows

1. **importer** (Python) watches the `csv` volume. When a CSV appears, it converts it into one XML document (countries, provinces, wineries, tasters and wines, each wine identified by its title) and saves it in the **XML database** (PostgreSQL).
2. **watcher** (Go) checks the XML database for documents that haven't been migrated. It reads each one, publishes one JSON message per entity to the durable RabbitMQ queue `import_queue`, and marks the document as migrated.
3. **migrator** (Go) consumes `import_queue` and creates each entity (country, province, taster, winery or wine) through the **entities API**, several at a time (`MIGRATOR_WORKERS`, default 8). Creating an entity that already exists returns the existing one, so a repeated import doesn't duplicate anything. Network and server errors are retried with a growing delay; a message that still fails, or that the API rejects as invalid, goes to the `import_queue.failed` queue instead of being lost.
4. **entities API** (NestJS with Prisma) stores the entities in the **relational database** (PostgreSQL with PostGIS) and offers CRUD for all of them. Its lists come one page at a time (`?page=1&size=10`, up to 100 per page).
5. **gis-updater** (Python) checks the relational database every `POLLING_FREQ` seconds for provinces without coordinates and saves them as PostGIS points. It takes them from `coordinates.csv` when the province is there, and otherwise looks them up with OpenStreetMap's Nominatim API, which allows one request per second.
6. Reports and views on top:
   - **GIS API** (Flask) returns provinces and their coordinates; **frontend-gis** (React and Leaflet) shows them on a map.
   - **GraphQL API** (Flask) answers queries such as the wines of a country, the wines with a given score or the average score of a province, straight from the relational database.
   - **RPC server** (Python XML-RPC) runs reports directly on the XML database; the **proc API** (Flask) and **frontend-proc** (React) show them.
   - **frontend-ent** (React and MUI) lists and edits the entities.

## Run it

You need Docker.

```bash
cp .env.example .env   # database and RabbitMQ credentials, ports
docker compose up --build -d
```

The dataset is already in `docker/volumes/csv/dataset.csv`, so the importer starts on its own. The first build takes about 5 minutes. After that, the apps are up in about 3 minutes, and the import of about 119,000 wines takes about 16: they appear gradually, while the map is filled straight away from the cached coordinates. With the default `.env`:

| What | Address |
| --- | --- |
| Entities app | http://localhost:30001 |
| Map | http://localhost:30002 |
| Reports | http://localhost:30003 |
| Entities API | http://localhost:20001 |
| GIS API | http://localhost:20002 |
| GraphQL API | http://localhost:20003/graphql (GraphiQL at `/graphiql`) |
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
  daemon/gis-updater   coordinates from coordinates.csv or Nominatim (Python)
  api/entities         CRUD API (NestJS, Prisma)
  api/gis              provinces and coordinates (Flask)
  api/graphql          reporting over GraphQL (Flask)
  api/proc             reports from the RPC server (Flask)
  server/rpc           XML-RPC reports on the XML database (Python)
  frontend/ent         entities app (React, MUI)
  frontend/gis         map (React, Leaflet)
  frontend/proc        reports app (React)
docker/                images and volumes (csv, xml)
docs/                  architecture diagram, screenshots, assignment (Portuguese)
```

Lecturers: Jorge Ribeiro and Luís Teófilo.
