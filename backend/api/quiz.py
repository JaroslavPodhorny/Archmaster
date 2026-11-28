"""Endpoints of the quiz generator (backend/core/quiz.py, backend/core/quiz_store.py).

Quizzes are kept as files in <data_dir>/quizzes, so they can be taken without a database.
When DATABASE_URL is set, generated problems are also stored in the database and answers
are recorded per student.
"""
from __future__ import annotations

import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.core import quiz, quiz_store


class NewQuiz(BaseModel):
    topic: str
    count: int = 5


class Answer(BaseModel):
    answer: str
    expected: str
    answer_type: str
    problem_id: str | None = None   # the problem's id in the database, if it is stored there
    student: str | None = None      # the student's name
    solution_viewed: bool = False
    seconds: int | None = None


def create_router(data_dir: str) -> APIRouter:
    quiz_dir = Path(data_dir) / 'quizzes'
    router = APIRouter(prefix='/api/quiz', tags=['quiz'])

    @router.get('/topics')
    def topics():
        return [{'id': t['id'], 'name': t['name'], 'area': t['area']} for t in quiz.topics()]

    @router.get('/status')
    def status():
        return {'database': quiz_store.configured()}

    @router.get('/quizzes')
    def quizzes():
        return quiz.list_local(quiz_dir)

    @router.get('/quizzes/{quiz_id}')
    def one_quiz(quiz_id: str):
        try:
            return {'id': quiz_id, 'problems': quiz.load_local(quiz_dir, quiz_id)}
        except (ValueError, FileNotFoundError):
            raise HTTPException(404, 'Kvíz nenalezen') from None

    @router.post('/quizzes')
    def new_quiz(body: NewQuiz):
        try:
            problems = quiz.generate_quiz(body.topic, max(1, min(body.count, 15)))
        except ValueError as e:
            raise HTTPException(400, str(e)) from None
        except RuntimeError as e:
            raise HTTPException(502, f'Generování selhalo: {e}') from None
        if quiz_store.configured():
            with quiz_store.connect() as conn:
                for p, pid in zip(problems, quiz_store.save_quiz(conn, body.topic, problems, model=quiz.MODEL)):
                    p['id'] = pid
        quiz_id = quiz.save_local(quiz_dir, body.topic, problems, time.strftime('%Y%m%d-%H%M%S'))
        return {'id': quiz_id, 'problems': problems}

    @router.post('/answer')
    def answer(body: Answer):
        if body.problem_id and body.student and quiz_store.configured():
            with quiz_store.connect() as conn:
                student = quiz_store.student_by_name(conn, body.student)
                correct = quiz_store.record_attempt(conn, student, body.problem_id, body.answer,
                                                    body.solution_viewed, body.seconds)
            return {'correct': correct, 'recorded': True}
        return {'correct': quiz_store.check_answer(body.answer, body.expected, body.answer_type), 'recorded': False}

    @router.get('/progress')
    def progress(student: str):
        if not quiz_store.configured():
            return []
        with quiz_store.connect() as conn:
            return quiz_store.progress(conn, quiz_store.student_by_name(conn, student))

    return router
