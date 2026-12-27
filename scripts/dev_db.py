"""Start a local PostgreSQL (bundled with the pgserver pip package) and make sure
the kitsune database exists. Only for running the demo on a laptop;
docker-compose.yml is the normal way."""
import os
import pgserver

DATA_DIR = os.environ.get("PGDATA_DIR", "/tmp/pgdata")
DB_NAME = os.environ.get("PGDATABASE_NAME", "kitsune")

os.makedirs(DATA_DIR, exist_ok=True)
server = pgserver.get_server(DATA_DIR)
dbs = server.psql("SELECT datname FROM pg_database;")
if DB_NAME not in dbs:
    server.psql(f"CREATE DATABASE {DB_NAME};")
    print(f"created database {DB_NAME}")
print(server.get_uri())
