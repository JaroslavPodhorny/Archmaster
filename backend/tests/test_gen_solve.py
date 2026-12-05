"""Blind solve check (generator/checks/solve.py) with a fake `ask`; no network."""
import json
from pathlib import Path

import pytest

from backend.core.generator.checks import maths, solve

FIXTURE = Path(__file__).parent / 'data' / 'solve_validation.json'
SECRETS = ('TAJNA-NAPOVEDA', 'TAJNE-VYSVETLENI', 'TAJNE-RESENI', 'TAJNE-PROC', 'TAJNA-CHYBA')


def _simple_equal(a, b, answer_type):
    norm = lambda s: s.replace(' ', '').replace('cm', '').replace(',', '.').upper()  # noqa: E731
    return norm(a)[:1] == norm(b)[:1] if answer_type == 'choice' else norm(a) == norm(b)


@pytest.fixture(autouse=True)
def equal(monkeypatch):
    """Use the real answers_equal once it exists, a plain comparison until then."""
    try:
        maths.answers_equal('1', '1', 'number')
    except NotImplementedError:
        monkeypatch.setattr(solve, 'answers_equal', _simple_equal)


def problem(**over):
    p = {'statement': 'Kolik je *x*, když 2*x* = 10?', 'answer_type': 'choice', 'answer': 'B',
         'options': [{'text': '4', 'why': 'TAJNE-PROC'}, {'text': '5', 'why': 'TAJNE-PROC'}, {'text': '6', 'why': 'x'},
                     {'text': '10', 'why': 'x'}, {'text': 'jiné číslo', 'why': 'x'}],
         'hint': 'TAJNA-NAPOVEDA', 'short_explanation': 'TAJNE-VYSVETLENI', 'worked_solution': 'TAJNE-RESENI',
         'topics': ['rovnice'], 'figure_issues': ['TAJNA-CHYBA'],
         'figure': {'text': ['Úsečka *AB* má délku **10 cm**.'], 'panels': [{'kind': 'geometrie',
                    'points': [{'name': 'A', 'x': 0, 'y': 0}, {'name': 'B', 'x': 10, 'y': 0}],
                    'segments': [{'from': 'A', 'to': 'B', 'label': '10 cm'}]}]}}
    p.update(over)
    return p


def fake(reply, seen=None):
    def ask(system, prompt, schema, **kw):
        if seen is not None:
            seen.update(system=system, prompt=prompt, schema=schema, **kw)
        return reply
    return ask


def test_the_solver_sees_only_what_the_student_sees():
    seen = {}
    solve.check_solve(problem(), fake({'answer': 'B', 'solution': '', 'issue': 'none', 'issue_reason': ''}, seen))
    text = seen['system'] + seen['prompt']
    for s in SECRETS:
        assert s not in text
    assert 'Úsečka AB má délku 10 cm.' in seen['prompt']          # starting text, markup removed
    assert 'AB s popiskem „10 cm“' in seen['prompt']               # figure described
    assert 'B) 5' in seen['prompt'] and 'Kolik je x, když 2x = 10?' in seen['prompt']
    assert seen['model'] == solve.MODEL


def test_pass_when_the_answers_agree():
    r = solve.check_solve(problem(), fake({'answer': 'B', 'solution': '2x = 10, x = 5', 'issue': 'none',
                                           'issue_reason': ''}))
    assert r['verdict'] == 'pass' and r['check'] == 'solve'
    assert r['output']['reply']['solution'] == '2x = 10, x = 5' and r['output']['view']


def test_disagreement_is_a_fixable_failure_with_both_answers():
    r = solve.check_solve(problem(), fake({'answer': 'C', 'solution': 'x = 6', 'issue': 'none', 'issue_reason': ''}))
    assert r['verdict'] == 'fail' and r['fixable']
    d = r['reasons'][0]
    assert d['code'] == 'answer-mismatch'
    assert d['detail'] == {'solver_answer': 'C', 'stored_answer': 'B', 'solution': 'x = 6'}


@pytest.mark.parametrize('issue', ['ambiguous', 'unsolvable', 'several_answers', 'needs_calculator'])
def test_a_flagged_problem_fails_with_the_reason(issue):
    r = solve.check_solve(problem(), fake({'answer': 'B', 'solution': '…', 'issue': issue,
                                           'issue_reason': 'Chybí údaj.'}))
    assert r['verdict'] == 'fail' and r['reasons'][0]['code'] == issue
    assert 'Chybí údaj.' in r['reasons'][0]['message']


def test_an_ai_error_is_an_error_not_a_failure():
    def broken(*a, **kw):
        raise RuntimeError('claude CLI error')
    r = solve.check_solve(problem(), broken)
    assert r['verdict'] == 'error' and 'claude CLI error' in r['reasons'][0]['message']


def test_model_none_calls_ask_without_a_model():
    r = solve.check_solve(problem(answer_type='number', answer='5', options=None),
                          lambda system, prompt, schema: {'answer': '5', 'solution': '', 'issue': 'none',
                                                          'issue_reason': ''}, model=None)
    assert r['verdict'] == 'pass'


def test_every_figure_kind_is_described():
    fig = {'illustrative': True, 'panels': [
        {'kind': 'teleso', 'bodies': [{'shape': 'kvadr', 'a': 4, 'b': 3, 'c': 2, 'labels': {'a': '4 cm'}},
                                      {'shape': 'valec', 'r': 1.5, 'h': 5}, {'shape': 'krychle', 'cubes': [[0, 0, 0], [1, 0, 0]]}]},
        {'kind': 'sloupcovy-graf', 'categories': ['Po', 'Út'], 'series': [{'values': [3, None]}], 'axis_values': False},
        {'kind': 'kruhovy-graf', 'slices': [{'label': 'A', 'value': 3, 'text': '75 %'}, {'label': 'B', 'value': 1}]},
        {'kind': 'tabulka', 'rows': [['x', '1', '2'], ['y', '?', '4']], 'header_rows': 1},
        {'kind': 'ciselna-osa', 'min': 0, 'max': 2, 'step': 0.5, 'numbers': [0, 1], 'marks': [{'name': 'K', 'value': 1.5}]},
        {'kind': 'sit', 'cols': 3, 'rows_count': 2, 'cells': [{'x': 1, 'y': 0, 'fill': 'dark'}], 'caption': '1. obrazec'}]}
    text = solve.describe_figure(fig)
    for part in ('Kvádr', 'popisek „4 cm“', 'Válec', 'poloměr podstavy 1,5', 'z 2 stejných krychliček',
                 'sloupec zakrytý', 'bez čísel', '„A“ zabírá 75 % kruhu', '| y | ? | 4 |', 'K na 1,5',
                 '3 × 2 polí', '[1; 0] tmavě šedá', '„1. obrazec“', 'ilustrační'):
        assert part in text, part


def test_the_validation_fixture_renders():
    items = json.loads(FIXTURE.read_text(encoding='utf-8'))
    assert {i['group'] for i in items} == {'real', 'broken', 'quiz'}
    for i in items:
        view = solve.student_view(i['problem'])
        assert 'Zadání:' in view
        for key in ('hint', 'worked_solution', 'short_explanation'):
            if i['problem'].get(key):
                assert i['problem'][key] not in view
