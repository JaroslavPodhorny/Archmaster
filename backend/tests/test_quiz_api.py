import pytest
from fastapi.testclient import TestClient

from backend.api.main import create_app
from backend.core import db, generator, problem_bank

PROBLEM = {'statement': 'Kolik je 20 % z 50?', 'answer_type': 'number', 'answer': '10', 'hint': 'Pětina.',
           'short_explanation': '20 % je pětina.', 'worked_solution': '50 : 5 = 10', 'topics': ['procenta']}


@pytest.fixture
def client(tmp_path, pg_url):
    with db.connect(pg_url) as conn:
        problem_bank.save_problems(conn, 'procenta', [PROBLEM, PROBLEM])
    return TestClient(create_app(str(tmp_path)))


def test_topics_carry_bank_counts(client):
    topics = {t['id']: t for t in client.get('/api/quiz/topics').json()}
    assert topics['procenta']['bank'] == 2 and topics['zlomky']['bank'] == 0
    assert client.get('/api/quiz/status').json() == {'database': True}


def test_quiz_from_bank_and_answer(client):
    q = client.post('/api/quiz/quizzes', json={'topic': 'procenta', 'count': 5, 'student': 'Test'}).json()
    assert q['kind'] == 'bank' and len(q['problems']) == 2
    assert client.get(f'/api/quiz/quizzes/{q["id"]}').json()['problems'][0]['answer'] == '10'
    assert client.get('/api/quiz/quizzes').json()[0]['count'] == 2
    pid = q['problems'][0]['id']
    r = client.post('/api/quiz/answer', json={'problem_id': pid, 'answer': '10 ', 'quiz_id': q['id'], 'student': 'Test'})
    assert r.json() == {'correct': True, 'recorded': True}
    assert client.post('/api/quiz/answer', json={'problem_id': pid, 'answer': '9'}).json() == \
        {'correct': False, 'recorded': False}
    assert client.get('/api/quiz/progress', params={'student': 'Test'}).json()[0]['attempts'] == 1


def test_empty_topic_and_unknown_ids(client):
    assert client.post('/api/quiz/quizzes', json={'topic': 'zlomky'}).status_code == 409
    assert client.get('/api/quiz/quizzes/nonsense').status_code == 404
    assert client.post('/api/quiz/answer', json={'problem_id': 'x', 'answer': '1'}).status_code == 404


def test_generated_quiz(client, monkeypatch):
    monkeypatch.setattr(generator, 'generate_problems', lambda topic, count, ask=None, note='': [dict(PROBLEM)] * count)
    q = client.post('/api/quiz/quizzes', json={'topic': 'procenta', 'count': 3, 'kind': 'generated'}).json()
    assert q['kind'] == 'generated' and len(q['problems']) == 3
    assert client.get('/api/quiz/topics').json()[0]['bank'] >= 0


def test_without_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, 'configured', lambda: False)
    c = TestClient(create_app(str(tmp_path)))
    assert c.get('/api/quiz/topics').json()[0]['bank'] == 0
    assert c.get('/api/quiz/quizzes').status_code == 503
