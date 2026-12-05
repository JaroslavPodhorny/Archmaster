"""answers_equal and the calculation recomputation (generator/checks/maths.py)."""
import pytest

from backend.core.generator.checks.maths import answers_equal, calculations


@pytest.mark.parametrize('a, b, kind', [
    ('2,4', '2,4 m', 'number'),
    ('1 200 Kč', '1200', 'number'),
    ('1 200 korun', '1 200', 'number'),
    ('x = 2, y = 3', 'y = 3; x = 2', 'number'),
    ('4 a 6', '6, 4', 'number'),
    ('3/4', '0,75', 'number'),
    ('2 1/3', '7/3', 'number'),
    ('25 %', '25', 'number'),
    ('2,4 m', '240 cm', 'number'),
    ('o 42 cm', '42', 'number'),
    ('4 000krát', '4000', 'number'),
    ('73°45′', '73,75°', 'number'),
    ('500π cm³', '500π', 'number'),
    ('x = −2,5', '-5/2', 'number'),
    ('11 bílých polí', '11', 'number'),
    ('na 33. místě', '33', 'number'),
    ('2 ∶ 5', '12 : 30', 'number'),
    ('B', 'b)', 'choice'),
    ('(C)', 'C', 'choice'),
    ('3y·(y − 3 + 2x)', '3y² − 9y + 6xy', 'expression'),
    ('x² + 3x + 9/4', '(x + 3/2)²', 'expression'),
    ('4*x*/5', '4/5 · x', 'expression'),
    ('ano', 'Ano.', 'text'),
    ('A, N, A', 'A,N,A', 'text'),
])
def test_equal(a, b, kind):
    assert answers_equal(a, b, kind)
    assert answers_equal(b, a, kind)


@pytest.mark.parametrize('a, b, kind', [
    ('0,33', '1/3', 'number'),          # strict: a rounded value is not the fraction
    ('25π', '78,5', 'number'),
    ('2,4', '240 cm', 'number'),        # a bare number against a unit compares the numbers
    ('12 cm²', '12 cm', 'number'),
    ('2,5', '25', 'number'),
    ('x = 2, y = 3', 'x = 3, y = 2', 'number'),
    ('o 4 % nižší', 'o 4 % vyšší', 'number'),
    ('menší než 5', '5', 'number'),
    ('√2', '1,41', 'number'),
    ('B', 'C', 'choice'),
    ('B', '', 'choice'),
    ('2x + 1', '2x − 1', 'expression'),
    ('', '', 'text'),
])
def test_different(a, b, kind):
    assert not answers_equal(a, b, kind)
    assert not answers_equal(b, a, kind)


def _pairs(text):
    return [ok for c in calculations(text) for _, _, ok in c['pairs']]


@pytest.mark.parametrize('line', [
    '1. Celkem za pět dnů: 5 · 47 = 235 knih.',
    '5 z 50 je 5/50 = 10/100 = 10 %.',
    '360° − (144° + 90° + 72°) = 360° − 306° = 54°.',
    '3 · 35′ = 105′ = 1°45′',
    '106°15′ − 73°45′ = 105°75′ − 73°45′ = 32°30′',
    'Převod: 70 cm = 0,7 m.',
    'h = √5,76 = 2,4 m',
    '1,2 dm³ = 1 200 000 mm³; 1 200 000 : 300 = 4 000krát',
    '1/12 : 2/3 = 1/8',
    '11 h 17 min − 9 h 45 min = 1 h 32 min = 92 minut',
    '1 cm : 200 m = 1 : 20 000',
    '(4 + 3n) · n − 5n² + 5n = 4n + 3n² − 5n² + 5n = −2n² + 9n',
    'S = (20 + 11) · 12 : 2 = 31 · 6 = 186 cm².',
    'Ověření: √20 ≈ 4,47 a √40 ≈ 6,32.',
])
def test_correct_lines_hold(line):
    oks = _pairs(line)
    assert True in oks and False not in oks


@pytest.mark.parametrize('line', [
    'Dohromady 3 · 4 = 13 jablek.',
    'S = (20 + 11) · 12 : 2 = 31 · 6 = 196 cm².',
    '|AC|² = (15x)² + (8x)² = 226x² + 64x² = 289x²',
    'Počet hráčů: 2 + 3 + x + 6 = 12 + x.',
    '70 cm = 7 m',
])
def test_wrong_lines_fail(line):
    assert False in _pairs(line)


@pytest.mark.parametrize('line', [
    'Po slevě zbývá 85 % = 6 120 Kč.',           # a correspondence
    '20 % ze 120 = 24',                           # the left side is cut by a word
    '2,5x + 5 = 2,5x + 7,5; 5 = 7,5 neplatí, rovnice nemá řešení',
    '2 − 1,5x = 0,5x + 7; −2x = 5; x = −2,5',     # equations are not identities
    'BK = DN = s; 48a = 4ab = 40b',
    'Beáta 20 = 10 dílků',
    'v Plzni 5/8 = 45 let',
    'Krok 2: 3 · 4 = 12',
])
def test_prose_and_equations_never_fail(line):
    assert False not in _pairs(line)
