from pathlib import Path

RACINE = Path(__file__).resolve().parent

DB_PATH = RACINE / "db" / "atlas.db"
SCHEMA_PATH = RACINE / "db" / "schema.sql"