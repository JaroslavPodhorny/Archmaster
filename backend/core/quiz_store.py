"""Storage for the quiz generator: problems, solutions, students, attempts (Postgres on Supabase).

The backend connects to the database directly with the connection string in the
environment variable DATABASE_URL, or in backend/.env (not in git). The tables are in
backend/db/*.sql.
"""
from __future__ import annotations

import json
import os
import re
from fractions import Fraction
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


def sync_topics(conn: psycopg.Connection, topics: list[dict]) -> None:
    """Insert or update the topics of the map (quiz.topics())."""
    with conn.cursor() as cur:
        cur.executemany(
            'insert into topics (id, name, area) values (%(id)s, %(name)s, %(area)s) '
            'on conflict (id) do update set name = excluded.name, area = excluded.area',
            topics)
    conn.commit()


def save_quiz(conn: psycopg.Connection, topic_id: str, problems: list[dict], model: str | None = None) -> list[str]:
    """Store generated problems and their solutions; returns the new problem ids."""
    ids = []
    with conn.cursor() as cur:
        for p in problems:
            cur.execute(
                'insert into problems (topic_id, topics, statement, answer_type, options, answer, figure, model) '
                'values (%s, %s, %s, %s, %s, %s, %s, %s) returning id',
                (topic_id, p.get('topics') or [topic_id], p['statement'], p['answer_type'],
                 json.dumps(p['options'], ensure_ascii=False) if p.get('options') else None,
                 p['answer'], json.dumps(p['figure'], ensure_ascii=False) if p.get('figure') else None, model))
            pid = cur.fetchone()['id']
            cur.execute(
                'insert into solutions (problem_id, hint, short_explanation, worked_solution, model) '
                'values (%s, %s, %s, %s, %s)',
                (pid, p.get('hint'), p['short_explanation'], p['worked_solution'], model))
            ids.append(str(pid))
    conn.commit()
    return ids


def create_student(conn: psycopg.Connection, display_name: str) -> str:
    row = conn.execute('insert into students (display_name) values (%s) returning id', (display_name,)).fetchone()
    conn.commit()
    return str(row['id'])


def student_by_name(conn: psycopg.Connection, display_name: str) -> str:
    """The id of the student with this name, created if there is none (for trying things out)."""
    row = conn.execute('select id from students where display_name = %s order by created_at limit 1',
                       (display_name,)).fetchone()
    return str(row['id']) if row else create_student(conn, display_name)


def next_problems(conn: psycopg.Connection, student_id: str, topic_id: str, limit: int = 5) -> list[dict]:
    """Problems of a topic the student has not tried yet, oldest first."""
    return conn.execute(
        'select p.* from problems p where %s = any(p.topics) '
        'and not exists (select 1 from attempts a where a.problem_id = p.id and a.student_id = %s) '
        'order by p.created_at limit %s',
        (topic_id, student_id, limit)).fetchall()


def solution(conn: psycopg.Connection, problem_id: str) -> dict | None:
    return conn.execute('select * from solutions where problem_id = %s order by created_at limit 1',
                        (problem_id,)).fetchone()


def record_attempt(conn: psycopg.Connection, student_id: str, problem_id: str, answer: str,
                   solution_viewed: bool = False, seconds: int | None = None) -> bool:
    """Check the answer, store the attempt, return whether it was correct."""
    problem = conn.execute('select answer, answer_type from problems where id = %s', (problem_id,)).fetchone()
    if problem is None:
        raise ValueError(f'unknown problem {problem_id}')
    correct = check_answer(answer, problem['answer'], problem['answer_type'])
    conn.execute(
        'insert into attempts (student_id, problem_id, answer, correct, solution_viewed, seconds) '
        'values (%s, %s, %s, %s, %s, %s)',
        (student_id, problem_id, answer, correct, solution_viewed, seconds))
    conn.commit()
    return correct


def progress(conn: psycopg.Connection, student_id: str) -> list[dict]:
    """Per topic: attempts, correct answers and the last attempt."""
    return conn.execute(
        'select tp.topic_id, t.name, tp.attempts, tp.correct, tp.last_attempt '
        'from topic_progress tp join topics t on t.id = tp.topic_id '
        'where tp.student_id = %s order by t.area, t.id',
        (student_id,)).fetchall()


# ---- answer checking (plain functions, no database) ----

def _number(text: str) -> Fraction | None:
    """Read a number the Czech way: '1 250,5', '-3/4', '2,5 cm' (a trailing unit is ignored)."""
    s = text.strip().replace('−', '-').replace(' ', ' ')
    s = re.sub(r'\s*[a-zA-Zčšžřůúěéíáýň°%²³]+[.²³]*$', '', s)   # unit at the end
    s = s.replace(' ', '').replace(',', '.')
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        return None


def _plain(text: str) -> str:
    s = text.strip().lower().replace('−', '-').replace('$', '')
    return re.sub(r'\s+', '', s).replace(',', '.').rstrip('.')


def check_answer(given: str, expected: str, answer_type: str) -> bool:
    """A simple first check; expression equivalence (SymPy) can come later."""
    if answer_type == 'choice':
        return given.strip().upper()[:1] == expected.strip().upper()[:1]
    if answer_type == 'number':
        a, b = _number(given), _number(expected)
        if a is not None and b is not None:
            return a == b
    return _plain(given) == _plain(expected)
