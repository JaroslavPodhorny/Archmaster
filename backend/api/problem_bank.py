"""Endpoints of the problem bank page (backend/core/problem_bank.py, generator/pipeline.py): generate
problems into the bank through the checking pipeline (traced in the gen_* tables) and read them. Everything but the topic list needs the hosted database (DATABASE_URL);
without it they answer 503.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.core import db, generator, problem_bank
from backend.core.generator import pipeline
from backend.core.generator.trace import DbTrace


class Generate(BaseModel):
    topic: str
    count: int = 5


def _require_database() -> None:
    if not db.configured():
        raise HTTPException(503, 'Databáze není připojená (DATABASE_URL v backend/.env).')


def create_router() -> APIRouter:
    router = APIRouter(prefix='/api/bank', tags=['bank'])

    @router.get('/topics')
    def topics():
        """The topics of the map with how many bank problems practise each: `count` 'ok', `review` waiting
        for the owner (0 without a database)."""
        ok, review = {}, {}
        if db.configured():
            with db.connect() as conn:
                ok, review = problem_bank.counts(conn), problem_bank.counts(conn, 'review')
        return [{'id': t['id'], 'name': t['name'], 'area': t['area'], 'count': ok.get(t['id'], 0),
                 'review': review.get(t['id'], 0)} for t in generator.topics()]

    @router.get('/status')
    def status():
        return {'database': db.configured()}

    @router.get('/problems')
    def problems(topic: str | None = None, limit: int = 200):
        """The bank's problems ('ok' and 'review', with their status), newest first; by topic when given."""
        _require_database()
        with db.connect() as conn:
            return problem_bank.list_problems(conn, topic, limit=max(1, min(limit, 500)))

    @router.post('/generate')
    def generate(body: Generate):
        """Let the AI write new problems on a topic and check them (a few minutes). The 'ok' and 'review'
        ones go into the bank and are returned with their status; rejected ones stay in the trace."""
        _require_database()
        with db.connect() as conn:
            trace = DbTrace(conn)
            try:
                candidates = pipeline.generate(body.topic, max(1, min(body.count, 15)), ask=generator.claude_cli,
                                               trace=trace, bank_problems=problem_bank.list_problems(conn, body.topic),
                                               trigger='page')
            except ValueError as e:
                raise HTTPException(400, str(e)) from None
            except RuntimeError as e:
                raise HTTPException(502, f'Generování selhalo: {e}') from None
            ids = pipeline.save(conn, body.topic, candidates, trace, model=generator.MODEL)
            return problem_bank.problems_by_id(conn, ids)

    return router
