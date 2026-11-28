import json

import pytest
from fastapi.testclient import TestClient

from backend.api.main import create_app
from backend.core import quiz, quiz_store

PROBLEM = {'statement': 'Kolik je 20 % z 50?', 'answer_type': 'number', 'answer': '10', 'hint': 'Pětina.',
           'short_explanation': '20 % je pětina.', 'worked_solution': '50 : 5 = 10', 'topics': ['procenta']}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(quiz_store, 'configured', lambda: False)
    (tmp_path / 'quizzes').mkdir()
    (tmp_path / 'quizzes' / 'procenta-20261128-120000.json').write_text(json.dumps([PROBLEM]), encoding='utf-8')
    return TestClient(create_app(str(tmp_path)))


def test_topics_and_status(client):
    assert any(t['id'] == 'procenta' for t in client.get('/api/quiz/topics').json())
    assert client.get('/api/quiz/status').json() == {'database': False}


def test_saved_quizzes(client):
    [q] = client.get('/api/quiz/quizzes').json()
    assert q['topic'] == 'Procenta' and q['count'] == 1
    assert client.get(f'/api/quiz/quizzes/{q["id"]}').json()['problems'][0]['answer'] == '10'
    assert client.get('/api/quiz/quizzes/../secret').status_code == 404


def test_answer_without_database(client):
    r = client.post('/api/quiz/answer', json={'answer': '10 ', 'expected': '10', 'answer_type': 'number'})
    assert r.json() == {'correct': True, 'recorded': False}


def test_new_quiz_is_kept_as_a_file(client, monkeypatch):
    monkeypatch.setattr(quiz, 'generate_quiz', lambda topic, count: [dict(PROBLEM)] * count)
    r = client.post('/api/quiz/quizzes', json={'topic': 'procenta', 'count': 2}).json()
    assert len(r['problems']) == 2
    assert len(client.get('/api/quiz/quizzes').json()) == 2
