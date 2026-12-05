import pytest
from fastapi.testclient import TestClient

from backend.api.main import create_app
from backend.core import db, problem_bank
from backend.core.generator import pipeline
from backend.core.generator.trace import DbTrace

PROBLEM = {'statement': 'Kolik je 20 % z 50?', 'answer_type': 'number', 'answer': '10', 'hint': 'Pětina.',
           'short_explanation': '20 % je pětina.', 'worked_solution': '50 : 5 = 10', 'topics': ['procenta']}


@pytest.fixture
def client(tmp_path, pg_url):
    with db.connect(pg_url) as conn:
        problem_bank.save_problems(conn, 'procenta', [PROBLEM])
        problem_bank.save_problems(conn, 'procenta', [PROBLEM], origin='quiz')
    return TestClient(create_app(str(tmp_path)))


def test_topics_and_problems(client):
    topics = {t['id']: t for t in client.get('/api/bank/topics').json()}
    assert topics['procenta']['count'] == 1 and topics['zlomky']['count'] == 0
    [p] = client.get('/api/bank/problems', params={'topic': 'procenta'}).json()
    assert p['origin'] == 'bank' and p['worked_solution'] == '50 : 5 = 10'
    assert client.get('/api/bank/problems', params={'topic': 'zlomky'}).json() == []


def test_generate_into_bank(client, monkeypatch):
    issue = dict(PROBLEM, figure={'kind': 'geometrie'}, figure_issues=['AB má 8 cm, nakresleno 6 cm'])

    def fake_pipeline(topic, count, *, ask, trace, bank_problems, trigger):
        assert trigger == 'page' and len(bank_problems) == 1
        return [{'problem': dict(PROBLEM), 'status': 'ok', 'cid': None},
                {'problem': issue, 'status': 'review', 'cid': None},
                {'problem': dict(PROBLEM), 'status': 'rejected', 'cid': None}][:count]
    monkeypatch.setattr(pipeline, 'generate', fake_pipeline)
    monkeypatch.setattr(DbTrace, 'update_candidate', lambda self, cid, **fields: None)
    new = client.post('/api/bank/generate', json={'topic': 'procenta', 'count': 3}).json()
    assert [p['status'] for p in new] == ['ok', 'review'] and new[1]['figure_issues'] == ['AB má 8 cm, nakresleno 6 cm']
    listed = client.get('/api/bank/problems', params={'topic': 'procenta'}).json()
    assert sorted(p['status'] for p in listed) == ['ok', 'ok', 'review']
    assert {t['id']: t for t in client.get('/api/bank/topics').json()}['procenta']['count'] == 2


def test_errors(client, monkeypatch):
    assert client.post('/api/bank/generate', json={'topic': 'neexistuje'}).status_code == 400
    monkeypatch.setattr(db, 'configured', lambda: False)
    assert client.get('/api/bank/problems').status_code == 503
    assert client.get('/api/bank/topics').json()[0]['count'] == 0
