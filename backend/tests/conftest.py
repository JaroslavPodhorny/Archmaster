"""Builds the problem database once per test run from the real booklets
in References/Matematika and the catalog in analysis/data (takes a few seconds)."""
import os

import pytest

from backend.core import problem_db

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(scope='session')
def data_dir(tmp_path_factory) -> str:
    path = str(tmp_path_factory.mktemp('data'))
    problem_db.build_database(
        os.path.join(path, 'problems.sqlite'), os.path.join(path, 'screenshots'),
        os.path.join(ROOT, 'References/Matematika'), os.path.join(ROOT, 'analysis/data'))
    return path


@pytest.fixture(scope='session')
def db_path(data_dir) -> str:
    return os.path.join(data_dir, 'problems.sqlite')


@pytest.fixture(scope='session')
def pg_server(tmp_path_factory):
    """A throwaway local Postgres for the database tests (pixeltable-pgserver, a dev dependency),
    with the tables of backend/db and the topics of the map."""
    import pixeltable_pgserver

    from backend.core import db, generator, problem_bank
    server = pixeltable_pgserver.get_server(str(tmp_path_factory.mktemp('pg')), cleanup_mode='stop')
    url = server.get_uri()
    with db.connect(url) as conn:
        db.migrate(conn)
        db.migrate(conn)   # safe to repeat
        problem_bank.sync_topics(conn, generator.topics())
    return url


@pytest.fixture
def pg_url(pg_server, monkeypatch):
    """The test database, emptied of problems, quizzes and students, and set as DATABASE_URL."""
    from backend.core import db
    with db.connect(pg_server) as conn:
        conn.execute('truncate problems, solutions, quizzes, quiz_problems, students, attempts')
        conn.commit()
    monkeypatch.setenv('DATABASE_URL', pg_server)
    return pg_server
