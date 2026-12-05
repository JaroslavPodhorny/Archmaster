import json
from pathlib import Path

from backend.core.generator.checks import scope

CASES = json.loads((Path(__file__).parent / 'data' / 'scope_cases.json').read_text(encoding='utf-8'))


def audit(verdict='in', steps=None, **kw):
    return {'steps': steps or [{'text': 'výpočet', 'skills': ['VZT.PROC.cast'], 'out_of_scope': False, 'rule': ''}],
            'verdict': verdict, 'reason': kw.get('reason', ''), 'in_scope_alternative': kw.get('alt', ''),
            'unsure': kw.get('unsure', [])}


def run(problem, reply):
    seen = {}

    def fake_ask(system, prompt, schema):
        seen.update(system=system, prompt=prompt, schema=schema)
        return reply

    return scope.check_scope(problem, fake_ask), seen


def case(cid):
    return next(c['problem'] for c in CASES if c['id'] == cid)


def test_allow_list_covers_the_tree_and_marks_the_2027_removals():
    table = scope.skills(2027)
    assert len(table) == 157
    out = {k for k, v in table.items() if v['status'] == 'out_2027'}
    assert out == {'ALG.VYR.rozdil', 'ALG.VYR.rozklad', 'GEO.TEL.valec-objem', 'GEO.TEL.valec-povrch',
                   'GEO.TEL.koule', 'KON.ZAKL.tecna', 'KON.ZAKL.opsana'}
    assert table['ALG.VYR.umocneni']['status'] == 'in'


def test_prompt_carries_sheet_skills_and_problem_with_solution():
    result, seen = run(case('in-procenta-dve-zmeny'), audit())
    assert result['verdict'] == 'pass' and result['check'] == 'scope'
    assert 'OUT-27' in seen['system'] and 'VZT.PROC.postupne: Dvě změny po sobě' in seen['system']
    assert 'GEO.TEL.valec-objem: Objem válce (odstraněno' in seen['system']
    assert 'Vzorové řešení:' in seen['prompt'] and 'Zadání:' in seen['prompt']
    assert result['output']['steps'] and result['output']['prompt_sha']


def test_out_verdict_fails_and_is_not_fixable():
    steps = [{'text': 'kvadratická rovnice', 'skills': ['ALG.ROV.upravy'], 'out_of_scope': True,
              'rule': '1d: kvadratická rovnice'}]
    result, _ = run(case('out-kvadraticka-rovnice'), audit('out', steps, reason='Kvadratická rovnice.'))
    assert result['verdict'] == 'fail' and not result['fixable']
    assert result['reasons'][0]['code'] == 'out' and result['reasons'][0]['detail'] == ['1d: kvadratická rovnice']


def test_solution_out_is_fixable_even_with_a_tripwire_in_the_solution():
    result, _ = run(case('solout-kombinacni-cislo'), audit('solution_out', alt='Vypsat dvojice.'))
    codes = {r['code'] for r in result['reasons']}
    assert result['verdict'] == 'fail' and result['fixable']
    assert codes == {'solution-out', 'tripwire'}


def test_removed_skill_fails_even_when_the_audit_says_in():
    steps = [{'text': 'rozklad', 'skills': ['ALG.VYR.rozdil'], 'out_of_scope': False, 'rule': ''}]
    result, _ = run({'statement': 'Upravte výraz.', 'answer': '(x+3)(x−3)', 'worked_solution': '…'},
                    audit('in', steps))
    assert result['verdict'] == 'fail'
    assert [r['code'] for r in result['reasons']] == ['skill-out']


def test_fail_tripwire_in_the_statement_is_not_fixable_and_review_words_only_flag():
    result, _ = run(case('out-valec-objem'), audit('in'))
    assert result['verdict'] == 'fail' and not result['fixable']
    assert result['reasons'][0]['detail']['where'] == 'statement'

    result, _ = run(case('in-kruhovy-diagram'), audit('in'))
    assert result['verdict'] == 'pass'
    assert any(f['kind'] == 'tripwire' for f in result['output']['review_flags'])


def test_tripwires_spare_in_scope_wording():
    assert all(h['strength'] == 'review' for h in scope.scan('Objem krychle je a³ = 27 cm³ = 0,027 l.'))
    assert not [h for h in scope.scan('Tečna kružnice je kolmá k poloměru v bodě dotyku.') if h['strength'] == 'fail']
    assert not [h for h in scope.scan('Odhalte funkční vztah: cena roste s počtem kusů.') if h['strength'] == 'fail']
    assert [h['strength'] for h in scope.scan('Vypočtěte objem válce s poloměrem 3 cm.')] == ['fail', 'review']
    assert scope.scan('Pravděpodobnost, že padne šestka')[0]['strength'] == 'fail'


def test_unknown_skills_and_partly_skills_are_recorded_not_failed():
    steps = [{'text': 'NSN', 'skills': ['POC.DEL.nasobek', 'NEEXISTUJE'], 'out_of_scope': False, 'rule': ''}]
    result, _ = run(case('in-nsn-dvou-cisel'), audit('in', steps))
    assert result['verdict'] == 'pass'
    assert result['output']['unknown_skills'] == ['NEEXISTUJE']
    assert result['output']['review_flags'][0]['skill'] == 'POC.DEL.nasobek'


def test_ai_failure_is_an_error_verdict():
    def broken(*a):
        raise RuntimeError('no network')
    result = scope.check_scope(case('in-nsn-dvou-cisel'), broken)
    assert result['verdict'] == 'error' and 'no network' in result['reasons'][0]['message']
    assert scope.check_scope(case('in-nsn-dvou-cisel'), lambda *a: {'verdict': 'maybe'})['verdict'] == 'error'


def test_labelled_cases_are_well_formed():
    assert len(CASES) >= 24 and len({c['id'] for c in CASES}) == len(CASES)
    assert {c['expected'] for c in CASES} == {'in', 'out', 'solution_out'}
    for c in CASES:
        assert {'statement', 'answer', 'worked_solution'} <= set(c['problem'])
