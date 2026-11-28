"""Answer checking runs everywhere; the database round trip only when TEST_DATABASE_URL is set
(a throwaway Postgres or Supabase project: the test creates and deletes its own rows)."""
import os

import pytest

from backend.core import quiz, quiz_store
from backend.core.quiz_store import check_answer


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
])
def test_check_answer(given, expected, kind, ok):
    assert check_answer(given, expected, kind) is ok


@pytest.mark.skipif(not os.environ.get('TEST_DATABASE_URL'), reason='TEST_DATABASE_URL not set')
def test_round_trip():
    conn = quiz_store.connect(os.environ['TEST_DATABASE_URL'])
    try:
        quiz_store.migrate(conn)
        quiz_store.sync_topics(conn, quiz.topics())
        [pid] = quiz_store.save_quiz(conn, 'procenta', [{
            'statement': 'Kolik je 20 % z 50?', 'answer_type': 'number', 'answer': '10',
            'short_explanation': '20 % je pětina.', 'worked_solution': '50 : 5 = 10',
            'topics': ['procenta', 'zlomky']}], model='test')
        student = quiz_store.create_student(conn, 'test-student')
        assert pid in [str(p['id']) for p in quiz_store.next_problems(conn, student, 'procenta', limit=1000)]
        assert quiz_store.record_attempt(conn, student, pid, '10 ') is True
        assert pid not in [str(p['id']) for p in quiz_store.next_problems(conn, student, 'procenta')]
        progress = {r['topic_id']: r for r in quiz_store.progress(conn, student)}
        assert progress['procenta']['correct'] == 1 and progress['zlomky']['attempts'] == 1
    finally:
        conn.rollback()
        conn.execute("delete from students where display_name = 'test-student'")
        conn.execute("delete from problems where model = 'test'")
        conn.commit()
        conn.close()
