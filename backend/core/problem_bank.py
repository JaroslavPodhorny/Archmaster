"""The problem bank: generated problems stored one by one in the hosted database (db.py).

A problem is stored with its solution (own table) and its origin: 'bank' for problems
generated for the bank, 'quiz' for problems generated with a quiz on the spot (quiz.py).
A bank problem also has the status the generator's checks gave it (generator/pipeline.py): 'ok', or
'review' when the owner should look at it first, and the run that made it (gen_runs). Students get
only 'ok' problems (quizzes from the bank, the counts); the bank page lists 'ok' and 'review'.
A problem written from a planner brief (generator/planner.py) gets the brief back as `brief`, read
from its trace candidate (gen_candidates), so the next plan knows what the bank holds.
"""
from __future__ import annotations

import json

import psycopg

ORIGINS = ('bank', 'quiz')
STATUSES = ('ok', 'review')       # 'rejected' problems are not saved; they stay in the trace

# A problem as the pages use it: the problem row with the fields of its first solution.
_SELECT = '''
select p.id::text as id, p.topic_id, p.topics, p.statement, p.answer_type, p.options, p.answer, p.figure,
       p.figure_issues, p.origin, p.status, p.run_id::text as run_id, p.model, p.created_at,
       s.hint, s.short_explanation, s.worked_solution, c.reasons as review_reasons,
       coalesce(c.rewritten, false) as rewritten, b.brief
from problems p
left join lateral (select * from solutions s where s.problem_id = p.id order by s.created_at limit 1) s on true
left join lateral (select c.reasons, c.parent_id is not null as rewritten from gen_candidates c
                   where c.problem_id = p.id and p.status = 'review' limit 1) c on true
left join lateral (select c.problem -> 'brief' as brief from gen_candidates c
                   where c.problem_id = p.id order by c.attempt desc limit 1) b on true
'''


def sync_topics(conn: psycopg.Connection, topics: list[dict]) -> None:
    """Insert or update the topics of the map (generator.topics())."""
    with conn.cursor() as cur:
        cur.executemany(
            'insert into topics (id, name, area) values (%(id)s, %(name)s, %(area)s) '
            'on conflict (id) do update set name = excluded.name, area = excluded.area',
            topics)
    conn.commit()


def save_problems(conn: psycopg.Connection, topic_id: str, problems: list[dict], origin: str = 'bank',
                  model: str | None = None, commit: bool = True, statuses: list[str] | None = None,
                  run_id: str | None = None) -> list[str]:
    """Store generated problems and their solutions; returns the new problem ids in order.
    `statuses` has one status per problem (default all 'ok'); `run_id` is the gen_runs row."""
    if origin not in ORIGINS:
        raise ValueError(f'origin must be one of {ORIGINS}')
    statuses = statuses or ['ok'] * len(problems)
    if len(statuses) != len(problems) or set(statuses) - set(STATUSES):
        raise ValueError(f'one status per problem, each one of {STATUSES}')
    ids = []
    with conn.cursor() as cur:
        for p, status in zip(problems, statuses):
            cur.execute(
                'insert into problems (topic_id, topics, statement, answer_type, options, answer, figure, figure_issues, '
                'origin, model, status, run_id) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id',
                (topic_id, p.get('topics') or [topic_id], p['statement'], p['answer_type'],
                 json.dumps(p['options'], ensure_ascii=False) if p.get('options') else None,
                 p['answer'], json.dumps(p['figure'], ensure_ascii=False) if p.get('figure') else None,
                 p.get('figure_issues') or None, origin, model, status, run_id))
            pid = cur.fetchone()['id']
            cur.execute(
                'insert into solutions (problem_id, hint, short_explanation, worked_solution, model) '
                'values (%s, %s, %s, %s, %s)',
                (pid, p.get('hint'), p['short_explanation'], p['worked_solution'], model))
            ids.append(str(pid))
    if commit:
        conn.commit()
    return ids


def problems_by_id(conn: psycopg.Connection, ids: list[str]) -> list[dict]:
    """The problems with these ids, in the order given (unknown ids are left out)."""
    rows = conn.execute(_SELECT + 'where p.id = any(%s::uuid[])', (ids,)).fetchall()
    by_id = {r['id']: r for r in rows}
    return [by_id[i] for i in ids if i in by_id]


def list_problems(conn: psycopg.Connection, topic_id: str | None = None, origin: str = 'bank',
                  limit: int = 200, statuses: tuple[str, ...] = STATUSES) -> list[dict]:
    """Problems of the bank (or of another origin), newest first; by topic when given
    (every topic a problem practises counts). 'ok' and 'review' ones unless `statuses` says otherwise."""
    return conn.execute(
        _SELECT + 'where p.origin = %s and p.status = any(%s) and (%s::text is null or %s = any(p.topics)) '
                  'order by p.created_at desc limit %s',
        (origin, list(statuses), topic_id, topic_id, limit)).fetchall()


def counts(conn: psycopg.Connection, status: str = 'ok') -> dict[str, int]:
    """How many bank problems of a status practise each topic (by default those students can get)."""
    rows = conn.execute(
        "select t.topic_id, count(*) as n from problems p cross join lateral unnest(p.topics) as t(topic_id) "
        "where p.origin = 'bank' and p.status = %s group by t.topic_id", (status,)).fetchall()
    return {r['topic_id']: r['n'] for r in rows}
