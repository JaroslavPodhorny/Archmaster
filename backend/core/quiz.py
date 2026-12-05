"""Quizzes: a list of problems for a student to work through, made in one of two ways.

- 'bank': drawn from the problem bank (problem_bank.py), problems the student has tried
  least first.
- 'generated': written by the AI on the spot for this quiz (generator.py); its problems are
  stored too, with origin 'quiz', so attempts can point at them, but are not drawn into
  quizzes from the bank.

Also here: students, their attempts and progress, and the answer check.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from pathlib import Path

import psycopg

from backend.core import generator, problem_bank
from backend.core.generator.checks.maths import answers_equal

KINDS = ('bank', 'generated')


def from_bank(conn: psycopg.Connection, topic_id: str, count: int = 5, student_id: str | None = None) -> str:
    """A quiz of up to `count` bank problems on the topic (status 'ok' only): those the student has
    tried least come first, ties at random. Raises LookupError when the bank has none."""
    rows = conn.execute(
        "select p.id::text as id from problems p "
        "where p.origin = 'bank' and p.status = 'ok' and %s = any(p.topics) "
        "order by (select count(*) from attempts a where a.problem_id = p.id and a.student_id = %s::uuid), random() "
        "limit %s",
        (topic_id, student_id, count)).fetchall()
    if not rows:
        raise LookupError(f'the bank has no problems on {topic_id!r} yet')
    return _create(conn, 'bank', topic_id, [r['id'] for r in rows], student_id)


def generate(conn: psycopg.Connection, topic_id: str, count: int = 5, ask: generator.Ask | None = None,
             note: str = '', student_id: str | None = None) -> str:
    """A quiz the AI writes on the spot (takes a minute or two)."""
    problems = generator.generate_problems(topic_id, count, ask=ask, note=note)
    ids = problem_bank.save_problems(conn, topic_id, problems, origin='quiz', model=generator.MODEL, commit=False)
    return _create(conn, 'generated', topic_id, ids, student_id)


def _create(conn: psycopg.Connection, kind: str, topic_id: str, problem_ids: list[str],
            student_id: str | None = None, created_at: datetime | None = None) -> str:
    row = conn.execute(
        'insert into quizzes (kind, topic_id, student_id, created_at) values (%s, %s, %s, coalesce(%s, now())) '
        'returning id::text', (kind, topic_id, student_id, created_at)).fetchone()
    with conn.cursor() as cur:
        cur.executemany('insert into quiz_problems (quiz_id, position, problem_id) values (%s, %s, %s)',
                        [(row['id'], i, pid) for i, pid in enumerate(problem_ids, 1)])
    conn.commit()
    return row['id']


def get_quiz(conn: psycopg.Connection, quiz_id: str) -> dict | None:
    """The quiz with its problems in order, or None."""
    try:
        uuid.UUID(quiz_id)
    except ValueError:
        return None
    quiz = conn.execute('select id::text as id, kind, topic_id, created_at from quizzes where id = %s',
                        (quiz_id,)).fetchone()
    if quiz is None:
        return None
    ids = [r['problem_id'] for r in conn.execute(
        'select problem_id::text as problem_id from quiz_problems where quiz_id = %s order by position',
        (quiz_id,)).fetchall()]
    return {**quiz, 'problems': problem_bank.problems_by_id(conn, ids)}


def list_quizzes(conn: psycopg.Connection, limit: int = 100) -> list[dict]:
    """The quizzes made so far, newest first: id, kind, topic, when, how many problems."""
    return conn.execute(
        'select q.id::text as id, q.kind, q.topic_id, t.name as topic, q.created_at, '
        '(select count(*) from quiz_problems qp where qp.quiz_id = q.id) as count '
        'from quizzes q join topics t on t.id = q.topic_id order by q.created_at desc limit %s',
        (limit,)).fetchall()


def import_file(conn: psycopg.Connection, path: Path) -> str:
    """Store a quiz kept as a file before the bank existed (backend/data/quizzes/<topic>-<YYYYmmdd-HHMMSS>.json)
    as a generated quiz; returns its id."""
    m = re.fullmatch(r'(.+)-(\d{8}-\d{6})', path.stem)
    if not m:
        raise ValueError(f'not a quiz file name: {path.name}')
    topic_id, created = m.group(1), datetime.strptime(m.group(2), '%Y%m%d-%H%M%S').astimezone()
    problems = json.loads(path.read_text(encoding='utf-8'))
    ids = problem_bank.save_problems(conn, topic_id, problems, origin='quiz', model=generator.MODEL, commit=False)
    return _create(conn, 'generated', topic_id, ids, created_at=created)


# ---- students, attempts, progress ----

def create_student(conn: psycopg.Connection, display_name: str) -> str:
    row = conn.execute('insert into students (display_name) values (%s) returning id', (display_name,)).fetchone()
    conn.commit()
    return str(row['id'])


def student_by_name(conn: psycopg.Connection, display_name: str) -> str:
    """The id of the student with this name, created if there is none (for trying things out)."""
    row = conn.execute('select id from students where display_name = %s order by created_at limit 1',
                       (display_name,)).fetchone()
    return str(row['id']) if row else create_student(conn, display_name)


def answer(conn: psycopg.Connection, problem_id: str, given: str, student_id: str | None = None,
           quiz_id: str | None = None, solution_viewed: bool = False, seconds: int | None = None) -> bool:
    """Check an answer against the stored one; with a student, also store the attempt."""
    try:
        uuid.UUID(problem_id)
    except ValueError:
        raise LookupError(f'unknown problem {problem_id}') from None
    problem = conn.execute('select answer, answer_type from problems where id = %s', (problem_id,)).fetchone()
    if problem is None:
        raise LookupError(f'unknown problem {problem_id}')
    correct = check_answer(given, problem['answer'], problem['answer_type'])
    if student_id:
        conn.execute(
            'insert into attempts (student_id, problem_id, quiz_id, answer, correct, solution_viewed, seconds) '
            'values (%s, %s, %s, %s, %s, %s, %s)',
            (student_id, problem_id, quiz_id, given, correct, solution_viewed, seconds))
        conn.commit()
    return correct


def progress(conn: psycopg.Connection, student_id: str) -> list[dict]:
    """Per topic: attempts, correct answers and the last attempt."""
    return conn.execute(
        'select tp.topic_id, t.name, tp.attempts, tp.correct, tp.last_attempt '
        'from topic_progress tp join topics t on t.id = tp.topic_id '
        'where tp.student_id = %s order by t.area, t.id',
        (student_id,)).fetchall()


# ---- answer checking (no database) ----

def check_answer(given: str, expected: str, answer_type: str) -> bool:
    """Whether the student's answer is the stored one: the generator's equivalence check (numbers with
    units, fractions, several values in any order, expressions by SymPy, option letters)."""
    return answers_equal(given, expected, answer_type)
