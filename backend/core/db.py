"""The hosted database (Postgres on Supabase): connection and migrations, shared by the tools.

The backend connects directly with the connection string in the environment variable
DATABASE_URL, or in backend/.env (not in git; shape in backend/.env.example). The tables
are in backend/db/*.sql. (The analysis viewer's problem database is local SQLite, not this.)
"""
from __future__ import annotations

import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

BACKEND = Path(__file__).resolve().parents[1]
MIGRATIONS = BACKEND / 'db'
ENV_FILE = BACKEND / '.env'


def database_url() -> str:
    if url := os.environ.get('DATABASE_URL'):
        return url
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding='utf-8').splitlines():
            key, _, value = line.partition('=')
            if key.strip() == 'DATABASE_URL' and value.strip():
                return value.strip().strip('"\'')
    raise RuntimeError('DATABASE_URL is not set (put it in backend/.env, see backend/.env.example)')


def configured() -> bool:
    """Whether a database connection string is set."""
    try:
        database_url()
        return True
    except RuntimeError:
        return False


def connect(url: str | None = None) -> psycopg.Connection:
    return psycopg.connect(url or database_url(), row_factory=dict_row)


def migrate(conn: psycopg.Connection) -> list[str]:
    """Run every backend/db/*.sql file in name order. They are written to be safe to repeat."""
    done = []
    for path in sorted(MIGRATIONS.glob('*.sql')):
        conn.execute(path.read_text(encoding='utf-8'))
        done.append(path.name)
    conn.commit()
    return done
