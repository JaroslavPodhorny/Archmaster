"""The problem bank and quizzes against a throwaway local Postgres (fixtures in conftest.py),
and the answer check, which needs no database."""
import json

import pytest

from backend.core import db, problem_bank, quiz
from backend.core.quiz import check_answer


def problem(n: int, topics=('procenta',), **extra) -> dict:
    return {'statement': f'Úloha {n}', 'answer_type': 'number', 'answer': str(n), 'hint': 'h',
            'short_explanation': 's', 'worked_solution': 'w', 'topics': list(topics), **extra}


@pytest.mark.parametrize('given, expected, kind, ok', [
    ('8', '8', 'number', True),
    ('8 h', '8', 'number', True),
    ('2,5', '2.5', 'number', True),
    ('1 250', '1250', 'number', True),
    ('−3/4', '-0,75', 'number', True),
    ('7', '8', 'number', False),
    ('b', 'B', 'choice', True),
    ('C', 'B', 'choice', False),
    ('3y(x − 3)', '3y(x-3)', 'expression', True),
    ('y = 3, x = 2', 'x = 2, y = 3', 'number', True),     # several values in another order
    ('x = 2, y = 4', 'x = 2, y = 3', 'number', False),
])
def test_check_answer(given, expected, kind, ok):
    assert check_answer(given, expected, kind) is ok


def test_bank_stores_problems_with_solutions(pg_url):
    with db.connect(pg_url) as conn:
        options = [{'text': '1', 'why': 'ne'}, {'text': '2', 'why': 'ano'}]
        ids = problem_bank.save_problems(conn, 'procenta', [
            problem(1, figure={'kind': 'tabulka'}),
            problem(2, topics=('procenta', 'zlomky'), answer_type='choice', options=options, answer='B'),
        ])
        [p1, p2] = problem_bank.problems_by_id(conn, ids)
        assert p1['figure'] == {'kind': 'tabulka'} and p1['hint'] == 'h' and p1['origin'] == 'bank'
        assert p2['options'] == options
        assert problem_bank.counts(conn) == {'procenta': 2, 'zlomky': 1}
        assert [p['id'] for p in problem_bank.list_problems(conn, 'zlomky')] == [ids[1]]


def test_quiz_from_bank_takes_least_tried_first_and_skips_quiz_problems(pg_url):
    with db.connect(pg_url) as conn:
        bank = problem_bank.save_problems(conn, 'procenta', [problem(n) for n in range(1, 4)])
        problem_bank.save_problems(conn, 'procenta', [problem(9)], origin='quiz')
        student = quiz.create_student(conn, 'Test')
        for pid in bank[:2]:
            quiz.answer(conn, pid, '0', student)
        q = quiz.get_quiz(conn, quiz.from_bank(conn, 'procenta', 2, student))
        assert q['kind'] == 'bank' and len(q['problems']) == 2
        assert q['problems'][0]['id'] == bank[2]
        assert all(p['origin'] == 'bank' for p in q['problems'])
        with pytest.raises(LookupError):
            quiz.from_bank(conn, 'kombinatorika')


def test_generated_quiz_stores_its_problems_outside_the_bank(pg_url):
    def fake_ask(system, prompt, schema):
        return {'problems': [problem(1), problem(2)]}

    with db.connect(pg_url) as conn:
        q = quiz.get_quiz(conn, quiz.generate(conn, 'procenta', 2, ask=fake_ask))
        assert q['kind'] == 'generated' and [p['statement'] for p in q['problems']] == ['Úloha 1', 'Úloha 2']
        assert problem_bank.counts(conn) == {}
        assert [x['id'] for x in quiz.list_quizzes(conn)] == [q['id']]


def test_answers_and_progress(pg_url):
    with db.connect(pg_url) as conn:
        [pid] = problem_bank.save_problems(conn, 'procenta', [problem(10, topics=('procenta', 'zlomky'))])
        assert quiz.answer(conn, pid, '10 ') is True          # no student: checked, not stored
        student = quiz.create_student(conn, 'Test')
        quiz_id = quiz.from_bank(conn, 'procenta', 1, student)
        assert quiz.answer(conn, pid, '10', student, quiz_id) is True
        assert quiz.answer(conn, pid, '9', student, quiz_id) is False
        progress = {r['topic_id']: r for r in quiz.progress(conn, student)}
        assert progress['procenta']['correct'] == 1 and progress['zlomky']['attempts'] == 2
        with pytest.raises(LookupError):
            quiz.answer(conn, 'not-an-id', '1')


def test_import_old_quiz_file(pg_url, tmp_path):
    path = tmp_path / 'procenta-20261128-200712.json'
    path.write_text(json.dumps([problem(1), problem(2)]), encoding='utf-8')
    with db.connect(pg_url) as conn:
        q = quiz.get_quiz(conn, quiz.import_file(conn, path))
        assert q['kind'] == 'generated' and len(q['problems']) == 2
        assert q['created_at'].strftime('%Y-%m-%d') == '2026-11-28'
