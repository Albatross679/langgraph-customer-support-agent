"""Throwaway PostgreSQL databases built from db/init and db/migrations, for infrastructure tests."""

import uuid
from pathlib import Path

import psycopg
from psycopg.conninfo import make_conninfo

DB_DIRECTORY = Path(__file__).resolve().parents[2] / "db"


def migration_up(path: Path) -> str:
    text = path.read_text()
    return text.split("-- migrate:up", 1)[1].split("-- migrate:down", 1)[0]


async def create_migrated_database(admin_url: str, *, seed: bool = False) -> str:
    """Create an empty database, apply every migration in order, and return its URL."""
    name = f"test_{uuid.uuid4().hex[:16]}"
    async with await psycopg.AsyncConnection.connect(admin_url, autocommit=True) as admin:
        await admin.execute(f'CREATE DATABASE "{name}"')
    url = make_conninfo(admin_url, dbname=name)
    async with await psycopg.AsyncConnection.connect(url, autocommit=True) as conn:
        for path in sorted((DB_DIRECTORY / "init").glob("*.sql")):
            await conn.execute(path.read_text())
        for path in sorted((DB_DIRECTORY / "migrations").glob("*.sql")):
            await conn.execute(migration_up(path))
        if seed:
            await conn.execute((DB_DIRECTORY / "seeds" / "dev_store.sql").read_text())
    return url


async def drop_database(admin_url: str, url: str) -> None:
    name = psycopg.conninfo.conninfo_to_dict(url)["dbname"]
    async with await psycopg.AsyncConnection.connect(admin_url, autocommit=True) as admin:
        await admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
