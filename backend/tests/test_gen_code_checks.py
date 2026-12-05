"""The code checks (generator/checks/code.py) on hand-made problems; no AI, no database."""
import copy

from backend.core.generator.checks.code import CODES, check_code

GOOD = {
    'statement': 'Po slevě 15 % stojí jízdní kolo 6 120 korun.\n\nKolik korun stálo kolo před slevou?',
    'answer_type': 'number',
    'answer': '7 200',
    'hint': 'Cena po slevě je 85 % původní ceny.',
    'short_explanation': '85 % je 6 120 korun, 1 % je 72 korun, 100 % je 7 200 korun.',
    'worked_solution': ('Co je potřeba pochopit: základ (100 %) je původní cena.\n\n'
                        '1. Po slevě zbývá 100 % − 15 % = 85 % původní ceny.\n'
                        '2. 1 % je 6 120 : 85 = 72 korun.\n'
                        '3. Původní cena je 100 · 72 = 7 200 korun.\n\n'
                        'Ověření: 15 % ze 7 200 je 1 080 a 7 200 − 1 080 = 6 120.\n\n'
                        'Častá chyba: přičíst 15 % z ceny po slevě (6 120 + 918 = 7 038).'),
    'topics': ['procenta'],
}

CHOICE = {
    'statement': 'Kvádr má rozměry 3 cm, 4 cm a 5 cm.\n\nJaký je objem kvádru?',
    'answer_type': 'choice',
    'options': [{'text': '12 cm³', 'why': 'Jen obsah podstavy 3 · 4 = 12.'},
                {'text': '47 cm³', 'why': 'Součet obsahů tří stěn 12 + 15 + 20 = 47.'},
                {'text': '60 cm³', 'why': 'Správně: 3 · 4 · 5 = 60.'},
                {'text': '94 cm³', 'why': 'To je povrch 2 · 47 = 94.'},
                {'text': 'jiný objem', 'why': 'Objem vyšel 60 cm³.'}],
    'answer': 'C',
    'hint': 'Objem kvádru je součin tří rozměrů.',
    'short_explanation': 'V = a · b · c.',
    'worked_solution': 'Objem kvádru: V = 3 · 4 · 5 = 60 cm³.',
    'topics': ['telesa'],
}


def codes(problem):
    return {r['code'] for r in check_code(problem)['reasons']}


def with_(base, **changes):
    p = copy.deepcopy(base)
    p.update(changes)
    return p


def test_good_problems_pass():
    for p in (GOOD, CHOICE):
        r = check_code(p)
        assert r['check'] == 'code' and r['verdict'] == 'pass', r['reasons']
        assert any(n['code'] == 'calculations' and n['detail']['checked'] > 0 for n in r['output']['notes'])


def test_every_reason_has_a_known_code_and_fixable_flag():
    bad = with_(GOOD, answer='7 300', worked_solution=GOOD['worked_solution'].replace('= 72 korun', '= 73 korun'))
    r = check_code(bad)
    assert r['verdict'] == 'fail' and r['fixable']
    for reason in r['reasons']:
        assert reason['code'] in CODES and reason['fixable'] is True and reason['message']


def test_empty_problem_is_not_fixable():
    for p in (None, {}, with_(GOOD, statement='  ')):
        r = check_code(p)
        assert r['verdict'] == 'fail' and not r['fixable']
        assert r['reasons'][0]['code'] == 'schema-empty'


def test_schema():
    assert 'schema-missing' in codes(with_(GOOD, worked_solution=''))
    assert 'schema-answer-type' in codes(with_(GOOD, answer_type='essay'))
    assert 'options-unexpected' in codes(with_(GOOD, options=[{'text': '1', 'why': 'x'}]))
    assert 'choice-options' in codes(with_(CHOICE, options=CHOICE['options'][:4]))
    assert 'choice-answer' in codes(with_(CHOICE, answer='60 cm³'))
    assert 'answer-not-value' in codes(with_(GOOD, answer='hodně'))


def test_answer_against_solution():
    assert 'answer-not-in-solution' in codes(with_(GOOD, answer='7 300'))
    ends_elsewhere = with_(GOOD, answer='72', statement='Kolik korun je 1 % ceny?')
    assert codes(ends_elsewhere) == {'final-value-mismatch'}
    wrong_key = with_(CHOICE, answer='D')
    assert {'answer-not-in-solution', 'key-mismatch'} <= codes(wrong_key)


def test_wrong_calculation_is_reported_with_its_line():
    bad = with_(GOOD, worked_solution=GOOD['worked_solution'].replace('100 · 72 = 7 200', '100 · 72 = 7 100'))
    r = check_code(bad)
    wrong = next(x for x in r['reasons'] if x['code'] == 'calculation-wrong')
    assert wrong['detail'][0]['left'] == '100 · 72'


def test_mistake_paragraph_may_hold_a_wrong_calculation():
    p = with_(GOOD, worked_solution=GOOD['worked_solution'] + '\n\nČastá chyba: myslet si, že √20 + √20 = √40.')
    assert 'calculation-wrong' not in codes(p)


def test_numbers_without_calculator():
    assert 'number-too-large' in codes(with_(GOOD, statement='Město má 23 400 obyvatel. Kolik je to procent?'))
    assert 'number-too-large' not in codes(with_(GOOD, statement='Auto stojí 240 000 korun. Kolik stojí po slevě?'))
    assert 'number-too-large' not in codes(with_(GOOD, statement='Nádrž má objem 1 200 000 cm³.'))
    assert 'too-many-decimals' in codes(with_(GOOD, statement='Kilogram stojí 12,345 korun.'))
    assert 'root-not-square' in codes(with_(GOOD, worked_solution=GOOD['worked_solution'] + '\nc = √32 cm'))
    assert 'root-not-square' not in codes(with_(GOOD, worked_solution=GOOD['worked_solution'] + '\nv = √(26² − 10²) = 24'))
    assert 'big-denominator' in codes(with_(GOOD, statement='Kolik je 7/120 z 6 120 korun?'))
    assert 'answer-not-nice' in codes(with_(GOOD, answer='17/301', worked_solution='17/301'))
    assert 'answer-not-nice' not in codes(with_(GOOD, answer='2,25', worked_solution='9 : 4 = 2,25'))


def test_closed_formats():
    assert 'key-is-other' in codes(with_(CHOICE, answer='E'))
    dup = copy.deepcopy(CHOICE)
    dup['options'][3]['text'] = '60 cm³'
    assert 'options-duplicate' in codes(dup)
    directions = copy.deepcopy(CHOICE)
    directions['options'][0]['text'], directions['options'][1]['text'] = 'Je o 4 % nižší.', 'Je o 4 % vyšší.'
    assert 'options-duplicate' not in codes(directions)
    unsorted = copy.deepcopy(CHOICE)
    unsorted['options'][0], unsorted['options'][3] = unsorted['options'][3], unsorted['options'][0]
    unsorted['answer'] = 'C'
    r = check_code(unsorted)
    assert r['verdict'] == 'pass' and any(n['code'] == 'options-unsorted' for n in r['output']['notes'])


def test_style():
    assert 'latex' in codes(with_(GOOD, statement=r'Vypočtěte $\frac{3}{4}$ z 6 120 korun.'))
    assert 'markdown' in codes(with_(GOOD, worked_solution='## Řešení\n' + GOOD['worked_solution']))
    assert 'markdown' not in codes(with_(GOOD, statement='Bod *A* leží na **kratší** straně. Kolik korun?'))
    assert 'ascii-maths' in codes(with_(GOOD, short_explanation='x^2 = 4'))
    assert 'decimal-point' in codes(with_(GOOD, statement='Litr stojí 2.5 korun.'))
    assert 'thousands-separator' in codes(with_(GOOD, worked_solution=GOOD['worked_solution'] + '\n1 m³ = 1000 l.'))
    assert 'thousands-separator' not in codes(with_(GOOD, statement='V roce 2025 stálo kolo 6 120 korun.'))
    assert 'statement-too-long' in codes(with_(GOOD, statement='slovo ' * 170))
    notes = {n['code'] for n in check_code(with_(GOOD, statement='Kolo stojí 6 120 Kč. Vypočítejte cenu.'))['output']['notes']}
    assert {'kc', 'imperative'} <= notes


def test_a_crash_inside_becomes_error(monkeypatch):
    from backend.core.generator.checks import code
    monkeypatch.setattr(code, '_schema', lambda p: 1 / 0)
    assert check_code(GOOD)['verdict'] == 'error'
