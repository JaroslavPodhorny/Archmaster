from backend.core import generator


def test_map_has_topics_in_all_four_areas():
    ts = generator.topics()
    assert {t['area'] for t in ts} == {1, 2, 3, 4}
    ids = [t['id'] for t in ts]
    assert len(ids) == len(set(ids))
    assert 'procenta' in ids


def test_generate_problems_passes_map_and_topic_and_keeps_known_topics():
    seen = {}

    def fake_ask(system, prompt, schema):
        seen.update(system=system, prompt=prompt, schema=schema)
        return {'problems': [{'statement': 'x', 'answer_type': 'number', 'answer': '1',
                              'short_explanation': 's', 'worked_solution': 'w',
                              'topics': ['procenta', 'nonsense', 'zlomky']}]}

    problems = generator.generate_problems('procenta', 3, ask=fake_ask)
    assert '## 1. Číslo a proměnná' in seen['system']
    assert '3 úloh' in seen['prompt'] and 'Procenta' in seen['prompt']
    assert problems[0]['topics'] == ['procenta', 'zlomky']


def test_unknown_topic_is_rejected():
    try:
        generator.generate_problems('neexistuje', ask=lambda *a: {})
    except ValueError as e:
        assert 'neexistuje' in str(e)
    else:
        raise AssertionError('expected ValueError')
