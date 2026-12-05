"""Copy and repeat checks (generator/checks/copy.py) with a fake judge; candidates on the real
problem database built by conftest (db_path)."""
import json
import os

import pytest

from backend.core.generator.checks import copy

HERE = os.path.dirname(os.path.abspath(__file__))
ANALYSIS = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'analysis', 'data')
PAIRS = json.load(open(os.path.join(HERE, 'data', 'copy_pairs.json'), encoding='utf-8'))['pairs']


def judge(verdicts: dict, default=None):
    """A fake ask: every candidate gets the layers of verdicts[id] (or default), and the prompts are kept."""
    seen = []

    def ask(system, prompt, schema):
        seen.append(prompt)
        ids = [line[1:line.index(']')] for line in prompt.splitlines() if line.startswith('[')]
        pairs = []
        for cid in ids:
            layers = verdicts.get(cid, default)
            if layers:
                pairs.append(dict({'candidate': cid, 'item': '', 'question': 'similar', 'chain': False,
                                   'reason': 'test'}, **layers))
        return {'pairs': pairs}
    ask.seen = seen
    return ask


FINE = {'situation': 'different', 'structure': 'similar', 'numbers': 'different', 'verdict': 'fine'}


def test_numbers_and_tokens():
    assert copy.numbers('obsah 1 200 000 mm³, výška 2,50 m a 0,5x') == ['1200000', '2.5', '0.5']
    assert copy.clean('VÝCHOZÍ TEXT K ÚLOZE 7 Bazén (CZVV) max. 2 body 7 Jaký') == 'Bazén 7 Jaký'
    assert 'obdeln' in copy.tokens('Obdélník')


def test_real_tasks_have_items_topics_and_segments(db_path):
    tasks = {t['id']: t for t in copy.real_tasks(db_path, ANALYSIS)}
    assert len(tasks) == 320
    robots = tasks['M9-2026-A-16']
    assert [it['item'] for it in robots['items']] == ['16.1', '16.2', '16.3']
    assert 'usudek' in robots['topics']
    assert robots['items'][1]['segment'].startswith('16.2')
    assert all(t['items'] for t in tasks.values())


@pytest.mark.parametrize('pair', [p for p in PAIRS if p['label'] == 'copy'], ids=lambda p: p['name'])
def test_retrieval_finds_the_copied_item(db_path, pair):
    found = [c['id'] for c in copy.real_candidates(pair['problem'], db_path, ANALYSIS)]
    assert len(found) <= copy.MAX_CANDIDATES
    assert pair['real'] in found


def test_copy_fails_not_fixable(db_path):
    pair = next(p for p in PAIRS if p['name'] == 'roboti-retez')
    ask = judge({pair['real']: {'situation': 'same', 'structure': 'same', 'numbers': 'different',
                                'chain': True, 'verdict': 'copy'}}, FINE)
    r = copy.check_copy(pair['problem'], ask, db_path, ANALYSIS)
    assert r['verdict'] == 'fail' and r['fixable'] is False
    assert r['reasons'][0]['code'] == 'copy' and r['reasons'][0]['detail']['candidate'] == pair['real']
    assert len(ask.seen) == 1 and 'Jas' in ask.seen[0]       # the real text reaches the judge
    assert len(r['output']['candidates']) <= copy.MAX_CANDIDATES


def test_rule_overrides_a_lenient_judge(db_path):
    pair = next(p for p in PAIRS if p['name'] == 'divadlo-cisla')
    ask = judge({pair['real']: {'situation': 'different', 'structure': 'same', 'numbers': 'same', 'verdict': 'close'}}, FINE)
    r = copy.check_copy(pair['problem'], ask, db_path, ANALYSIS)
    assert r['verdict'] == 'fail'
    p = next(x for x in r['output']['pairs'] if x['candidate'] == pair['real'])
    assert p['judge_verdict'] == 'close' and p['verdict'] == 'copy'


def test_close_passes_with_a_note(db_path):
    pair = next(p for p in PAIRS if p['name'] == 'parkoviste-struktura')
    ask = judge({pair['real']: {'situation': 'different', 'structure': 'same', 'numbers': 'different', 'verdict': 'close'}}, FINE)
    r = copy.check_copy(pair['problem'], ask, db_path, ANALYSIS)
    assert r['verdict'] == 'pass' and r['output']['close'] == [pair['real']]


def test_unknown_candidate_ids_are_ignored_and_errors_do_not_raise(db_path):
    problem = PAIRS[0]['problem']
    ids = [c['id'] for c in copy.real_candidates(problem, db_path, ANALYSIS)]
    fine = [{'candidate': i, 'verdict': 'fine', 'structure': 'different', 'situation': 'different'} for i in ids]
    r = copy.check_copy(problem, lambda s, p, sc: {'pairs': fine + [{'candidate': 'M9-1999-A-01', 'verdict': 'copy',
                                                                      'structure': 'same', 'situation': 'same'}]},
                        db_path, ANALYSIS)
    assert r['verdict'] == 'pass'
    # a candidate the judge leaves out may be the copied one: no pass
    r = copy.check_copy(problem, lambda s, p, sc: {'pairs': fine[1:]}, db_path, ANALYSIS)
    assert r['verdict'] == 'error' and ids[0] in r['reasons'][0]['message']

    def broken(system, prompt, schema):
        raise RuntimeError('no network')
    r = copy.check_copy(problem, broken, db_path, ANALYSIS)
    assert r['verdict'] == 'error' and 'no network' in r['reasons'][0]['message']


def bank_problem(i, statement, solution=''):
    return {'id': f'00000000-0000-0000-0000-{i:012d}', 'statement': statement, 'answer_type': 'number',
            'options': None, 'answer': '1', 'figure': None, 'worked_solution': solution}


def test_bank_prefilter_keeps_the_closest():
    problem = {'id': 'new', 'statement': 'Cena kola se snížila o 20 % na 9 600 Kč. Jaká byla původní cena kola?',
               'worked_solution': '9 600 : 0,8 = 12 000 Kč'}
    near = bank_problem(1, 'Cena kola po slevě 20 % je 9 600 Kč. Kolik stálo kolo před slevou?', '9 600 : 0,8 = 12 000')
    others = [bank_problem(i, f'Ve třídě je {i + 10} žáků, dívek je o {i} více než chlapců. Kolik je dívek?')
              for i in range(2, 30)]
    found = copy.bank_candidates(problem, others + [near, dict(near, id='new')])
    assert len(found) == copy.MAX_BANK_CANDIDATES
    assert found[0] is near and all(b['id'] != 'new' for b in found)


def test_repeat_fails_fixable_and_passes_on_an_empty_bank():
    problem = {'statement': 'Cena kola se snížila o 20 % na 9 600 Kč. Jaká byla původní cena?', 'answer': '12 000 Kč'}
    assert copy.check_repeat(problem, [], judge({}))['verdict'] == 'pass'
    bank = [bank_problem(1, 'Cena kola po slevě 20 % je 9 600 Kč. Kolik stálo kolo před slevou?')]
    ask = judge({bank[0]['id']: {'situation': 'same', 'structure': 'same', 'numbers': 'different', 'verdict': 'close'}})
    r = copy.check_repeat(problem, bank, ask)
    assert r['verdict'] == 'fail' and r['fixable'] is True and r['reasons'][0]['code'] == 'repeat'
    assert 'Kolik stálo kolo' in ask.seen[0]


def test_figure_starting_text_as_list_of_paragraphs_is_read():
    from backend.core.generator.checks.copy import _problem_text
    p = {'statement': 'Kolik?', 'answer': '5', 'figure': {'kind': 'tabulka', 'text': ['První odstavec.', 'Druhý 4 270.']}}
    assert 'Druhý 4 270.' in _problem_text(p)
