"""Topic profiles: how CERMAT tests a map topic, counted from analysis/data (generator_design/08)."""
import json

import pytest

from backend.core.generator import profiles
from backend.core.generator.checks import copy

SOLUTIONS = json.loads((profiles.ANALYSIS_DATA / 'm9_item_solutions.json').read_text(encoding='utf-8'))


def test_percentages_items_follow_the_main_or_second_skill_rule():
    items = profiles.items('procenta')
    assert len(items) == 81
    assert all(any(s.startswith('VZT.PROC') for s in i['skills'][:2]) for i in items)
    assert {i['format'] for i in items} == {'PR', 'OV', 'MC', 'AN'}


def test_profile_lists_every_2027_skill_of_the_topic_used_or_not():
    p = profiles.profile('procenta')
    by_id = {s['id']: s for s in p['skills']}
    allowed = [s for s in profiles.skills_2027() if s.startswith('VZT.PROC')]
    assert set(allowed) <= set(by_id)
    assert by_id['VZT.PROC.finance-pojmy']['items'] == 0
    assert by_id['VZT.PROC.nasobitel']['items'] == 21
    assert by_id['VZT.PROC.promile']['status_2027'] == 'unsure_2027'
    assert sum(p['formats'].values()) == p['items']
    assert p['skills'][0]['items'] >= p['skills'][-1]['items']


def test_description_has_counts_and_notes_but_no_real_wording():
    text = profiles.describe('procenta')
    assert 'VZT.PROC.zaklad-po-zmene' in text and 'Přiřazovací úloha' in text
    tasks = profiles.load_catalog(str(profiles.ANALYSIS_DATA))
    assert not any(t.description in text for t in tasks)
    assert not any(v['reseni'] in text for test in SOLUTIONS.values() for v in test.values())


def test_every_map_topic_has_a_profile():
    for topic in profiles.map_topics():
        assert profiles.describe(topic)


def test_unknown_topic():
    with pytest.raises(ValueError):
        profiles.items('neexistuje')


def test_copy_check_uses_the_same_topic_rule():
    assert copy.map_topics is profiles.map_topics
