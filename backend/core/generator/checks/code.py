"""Code checks: the cheap deterministic checks that run first on a written problem, no AI.

generator_design.md §4.5, first row. Each failure is a reason with a stable code (listed in CODES) and a
Czech message the rewrite step can show the writer. Every reason also carries `fixable`: all code-check
failures can be repaired by one rewrite except `schema-empty`, a problem with no statement, which leaves
nothing to rewrite. The result is fixable when all its reasons are.

Hard reasons are things the real tests never do; soft notes (output['notes'], not reasons) are things the
real tests do rarely or that are style preferences. The thresholds come from measurements on the 20 M9
tests 2022–2026 (std = 2022, 2023, 2025, 2026), cited at each rule:
  03 = analysis/generator_design/03_scope.md §2.2 and §3.3, 04 = 04_style.md §3–5, §7, §9.3.

Not here: the figure against its labels (figures.check, run by the generator), scope (the scope audit).
"""
from __future__ import annotations

import re

import sympy

from backend.core.generator import checks
from backend.core.generator.checks import maths, seen

# code -> what it means (one line each; the report and the tests use this list)
CODES = {
    'schema-empty': 'no statement (or not a problem at all): nothing to rewrite',
    'schema-missing': 'a required text (answer, hint, short explanation, worked solution) is missing or empty',
    'schema-answer-type': 'answer_type is not number / expression / text / choice',
    'choice-options': 'a choice problem without exactly five options A–E, each with a text and a why',
    'choice-answer': 'a choice answer that is not one letter A–E',
    'options-unexpected': 'options on a problem that is not a choice',
    'answer-not-value': 'a number answer that does not read as a number (so no answer can be checked against it)',
    'number-too-large': 'a number over 10 000 that is not an amount of money or a quantity with a unit',
    'too-many-decimals': 'a number with more than two decimal places',
    'root-not-square': 'a square root of a number that is not a square (of an integer or a decimal)',
    'big-denominator': 'a fraction with a denominator over 100',
    'answer-not-nice': 'a number answer that is not an integer, a simple fraction, a ≤ 2-place decimal or a multiple of π',
    'calculation-wrong': 'a calculation `a = b` in the solution texts that does not hold',
    'answer-not-in-solution': 'the answer value appears nowhere in the worked solution',
    'final-value-mismatch': 'the end of the worked solution states values, none of them the answer',
    'key-mismatch': 'the worked solution ends at the value of another option than the key',
    'key-is-other': 'the key is the „jiný …“ option',
    'options-duplicate': 'two options with the same value',
    'latex': 'LaTeX in a text',
    'markdown': 'Markdown other than the *name* / **word** markup',
    'ascii-maths': 'maths written in ASCII (^, *, sqrt, <=) instead of Unicode (², ·, √, ≤)',
    'decimal-point': 'a decimal point instead of the decimal comma',
    'thousands-separator': 'a number of four or more digits without the space between thousands',
    'statement-too-long': 'longer than any real task (more than 160 words)',
}

# notes (soft): kc, imperative, length, options-unsorted, hard-multiplication, inexact-division,
# denominator-over-40, number-over-million, calculations-skipped

MAX_PLAIN = 10_000        # 03 §2.2: 17 items reach ≥ 10 000, all unit conversions or money
MAX_ANY = 1_000_000       # 03 §2.2: 3 items reach 1 000 000 (all units / money): above it only a note
MAX_DECIMALS = 2          # 03 §2.2: 1 place 166×, 2 places 41×, 3 places once in 610 items
MAX_DENOMINATOR = 100     # 03 §2.2: denominators 2–30 nearly all, 100 for percentages, 300 once
NOTE_DENOMINATOR = 40     # 03 §3.3: a reduced result with denominator > 40 is a soft warning
MAX_WORDS = 160           # 04 §4 (measured again): the longest std task has 151 words, sub-items included
# 04 §9.3: words incl. options within about Q1–Q3 × 1.3; MC 33–64; a one-question open problem ≤ Q3 75 × 1.3
CHOICE_WORDS = (25, 64)
OPEN_WORDS = (4, 98)

MONEY = {'Kč', 'korun', 'koruny', 'korunu', 'koruna', 'korunách', 'korunami', 'eur', 'EUR', '€', ',-'}
_MAIN_END = re.compile(r'^\s*(Ověření|Zkouška|Kontrola|Častá chyba|Typická chyba|Častou chybou|Pozor|Chyba|Jiný postup'
                       r'|Jinak|Druhý způsob|Jiné řešení)',
                       re.IGNORECASE)
_OTHER_OPTION = re.compile(r'^\s*(jiný|jiná|jiné|jinou|žádn)', re.IGNORECASE)
_YEAR = re.compile(r'^(1[89]\d\d|20\d\d)$')


def _r(code: str, message: str, detail=None, fixable: bool = True) -> dict:
    r = checks.reason(code, message, detail)
    r['fixable'] = fixable
    return r


def check_code(problem: dict) -> dict:
    """All code checks on one problem of generator.PROBLEM_SCHEMA."""
    try:
        if not isinstance(problem, dict) or not str(problem.get('statement') or '').strip():
            r = _r('schema-empty', 'Úloha nemá zadání.', fixable=False)
            return checks.result('code', [r], fixable=False, output={'notes': []})
        reasons, notes = [], []
        reasons += _schema(problem)
        reasons += _numbers(problem, notes)
        reasons += _solution(problem, notes)
        reasons += _options(problem, notes)
        reasons += _style(problem, notes)
        return checks.result('code', reasons, fixable=all(r['fixable'] for r in reasons),
                             output={'notes': notes})
    except Exception as e:  # noqa: BLE001 - a check never raises for a bad problem
        return checks.result('code', [checks.reason('internal-error', repr(e))], verdict='error')


# ---------------------------------------------------------------- texts of a problem

def _help(p: dict) -> dict[str, str]:
    """The help texts: hint, short explanation, worked solution, the why of each option."""
    out = {k: p.get(k) or '' for k in ('hint', 'short_explanation', 'worked_solution')}
    for i, o in enumerate(p.get('options') or []):
        if isinstance(o, dict) and o.get('why'):
            out[f'why {"ABCDE"[i] if i < 5 else i}'] = o['why']
    return out


# ---------------------------------------------------------------- schema

def _schema(p: dict) -> list[dict]:
    out = []
    missing = [k for k in ('answer', 'hint', 'short_explanation', 'worked_solution') if not str(p.get(k) or '').strip()]
    if missing:
        out.append(_r('schema-missing', f'Chybí nebo je prázdné: {", ".join(missing)}.', missing))
    t = p.get('answer_type')
    if t not in ('number', 'expression', 'text', 'choice'):
        out.append(_r('schema-answer-type', f'Neznámý typ odpovědi {t!r}.', t))
        return out
    options = p.get('options') or []
    if t == 'choice':
        bad = [i for i, o in enumerate(options)
               if not isinstance(o, dict) or not str(o.get('text') or '').strip() or not str(o.get('why') or '').strip()]
        if len(options) != 5 or bad:
            out.append(_r('choice-options', 'Úloha s výběrem odpovědi musí mít právě pět možností A–E, každou s textem '
                          'a vysvětlením (why).', {'count': len(options), 'incomplete': ['ABCDE'[i] for i in bad if i < 5]}))
        if not re.fullmatch(r'\s*[A-E]\s*', str(p.get('answer') or '')):
            out.append(_r('choice-answer', 'Odpověď úlohy s výběrem musí být jedno písmeno A–E.', p.get('answer')))
    elif options:
        out.append(_r('options-unexpected', 'Možnosti má jen úloha s výběrem odpovědi (answer_type choice).'))
    if t == 'number' and str(p.get('answer') or '').strip() and maths.parse_values(p['answer']) is None:
        out.append(_r('answer-not-value', f'Odpověď „{p["answer"]}“ není číslo (číslo s jednotkou, zlomek, '
                      'x = …); takovou odpověď nejde zkontrolovat.', p['answer']))
    return out


# ---------------------------------------------------------------- numbers a student can handle without a calculator

def _numbers(p: dict, notes: list) -> list[dict]:
    out = []
    shown_texts = seen(p)
    every = {**shown_texts, 'answer': str(p.get('answer') or ''), **_help(p)}

    large = []
    for where, text in shown_texts.items():
        for written, value, unit in maths.numbers_in(text):
            v = abs(value)
            if v > MAX_ANY:
                notes.append({'code': 'number-over-million', 'detail': f'{where}: {written}'})
            if v > MAX_PLAIN and not (unit and (unit in MONEY or unit in maths._UNITS)) and not _money_context(text):
                large.append(f'{where}: {written}')
    if large:
        out.append(_r('number-too-large', 'Číslo větší než 10 000, které není částkou ani veličinou s jednotkou; '
                      'skutečné testy taková čísla nemají.', large))

    shown = {**shown_texts, 'answer': str(p.get('answer') or '')}
    help_ = _help(p)
    decimals = [f'{w}: {n}' for w, t in shown.items() for n, _, _ in maths.numbers_in(t)
                if re.fullmatch(r'-?[\d ]+,\d{3,}', n)]
    notes += [{'code': 'decimals-in-solution', 'detail': f'{w}: {n}'} for w, t in help_.items()
              for n, _, _ in maths.numbers_in(t) if re.fullmatch(r'-?[\d ]+,\d{3,}', n)]
    if decimals:
        out.append(_r('too-many-decimals', 'Číslo s více než dvěma desetinnými místy; v testech je nejvýše '
                      'jedno, výjimečně dvě.', decimals))

    roots = sorted({f'{w}: {r}' for w, t in every.items() for r in _bad_roots(t)})
    if roots:
        out.append(_r('root-not-square', 'Odmocnina z čísla, které není druhou mocninou; v testech jsou jen '
                      'odmocniny ze čtverců a Pythagorova věta jen s celočíselnými trojicemi.', roots))

    def big(text):
        return [w for w, _, _ in maths.numbers_in(text) if '/' in w and int(w.split('/')[1].replace(' ', '')) > MAX_DENOMINATOR]
    dens = [f'{w}: {n}' for w, t in shown.items() for n in big(t)]
    notes += [{'code': 'denominator-in-solution', 'detail': f'{w}: {n}'} for w, t in help_.items() for n in big(t)]
    if dens:
        out.append(_r('big-denominator', 'Zlomek se jmenovatelem větším než 100.', dens))

    out += _answer_nice(p, notes)
    notes += _hard_arithmetic(p)
    return out


def _bad_roots(text: str) -> list[str]:
    """Square roots of a number (or a numeric bracket such as √(26² − 10²)) whose root is not rational."""
    toks = maths._classify(maths.tokenize(maths.normalize(text)))
    out = []
    for i, t in enumerate(toks):
        if t.text != '√' or i + 1 >= len(toks):
            continue
        nxt = toks[i + 1]
        if nxt.kind == 'num':
            radicand, written = sympy.Rational(nxt.value), nxt.text
        elif nxt.text in '([':
            depth, j = 0, i + 1
            while j < len(toks):
                depth += toks[j].text in '([' and 1 or (-1 if toks[j].text in ')]' else 0)
                if depth == 0:
                    break
                j += 1
            side = maths._side(toks[i + 2:j])
            if side is None or side.exact.free_symbols:
                continue
            radicand, written = side.exact, '(' + ' '.join(x.text for x in toks[i + 2:j]) + ')'
        else:
            continue
        if radicand >= 0 and not sympy.sqrt(radicand).is_rational:
            out.append('√' + written)
    return out


def _money_context(text: str) -> bool:
    return bool(re.search(r'\b(Kč|korun\w*|cen[auy]|stojí|zaplatil\w*|uspořil\w*|vklad\w*|úrok\w*)\b', text))


def _answer_nice(p: dict, notes: list) -> list[dict]:
    if p.get('answer_type') != 'number':
        return []
    vals = maths.parse_values(str(p.get('answer') or ''))
    if not vals or re.search(r'zaokrouhl', p.get('statement') or '', re.IGNORECASE):
        return []
    bad = []
    for v in vals:
        e = v.side.exact
        coeff = sympy.simplify(e / sympy.pi) if e.has(sympy.pi) else e
        if not coeff.is_rational:
            bad.append(str(e))
            continue
        q = sympy.Rational(coeff)
        if q.q == 1:
            continue
        if v.side.decimals and v.side.decimals <= MAX_DECIMALS:
            continue
        if q.q > MAX_DENOMINATOR or v.side.decimals > MAX_DECIMALS:
            bad.append(str(e))
        elif q.q > NOTE_DENOMINATOR:
            notes.append({'code': 'denominator-over-40', 'detail': str(q)})
    if bad:
        return [_r('answer-not-nice', 'Výsledek má být celé číslo, jednoduchý zlomek, desetinné číslo s nejvýše '
                   'dvěma místy nebo násobek π (jinak zadání řekne, jak zaokrouhlit).', bad)]
    return []


def _sig(written: str) -> int:
    digits = re.sub(r'\D', '', written).lstrip('0').rstrip('0')
    return len(digits)


def _hard_arithmetic(p: dict) -> list[dict]:
    """03 §3.3: both factors with ≥ 3 significant digits, or a division by such a number that is not exact."""
    out = []
    num = r'(\d{1,3}(?: \d{3})+(?:,\d+)?|\d+(?:,\d+)?)'
    for where, text in _help(p).items():
        s = maths.normalize(text)
        for m in re.finditer(num + r'\s*·\s*' + num, s):
            if _sig(m.group(1)) >= 3 and _sig(m.group(2)) >= 3:
                out.append({'code': 'hard-multiplication', 'detail': f'{where}: {m.group()}'})
        for m in re.finditer(num + r'\s*:\s*' + num, s):
            if _sig(m.group(2)) >= 3:
                a, b = maths._number(m.group(1)), maths._number(m.group(2))
                if b and not (a / b * 100).is_integer:              # exact to two decimal places is fine
                    out.append({'code': 'inexact-division', 'detail': f'{where}: {m.group()}'})
    return out


# ---------------------------------------------------------------- the answer against the worked solution

def _main_part(solution: str) -> list[str]:
    """The paragraphs of the worked solution before the check and the common-mistake paragraphs."""
    paras = [x for x in re.split(r'\n\s*\n|\n(?=\s*(?:Ověření|Zkouška|Kontrola|Častá chyba|Pozor|Jiný postup))', solution)
             if x.strip()]
    main = []
    for para in paras:
        if _MAIN_END.match(para) and main:
            break
        main.append(para)
    return main


_MISTAKE = re.compile(r'\b(neplatí|chybn\w*|chyb[auy]\b|omyl\w*|nesprávn\w*|špatn\w*|místo)\b', re.IGNORECASE)


def _without_mistakes(text: str) -> str:
    """The text without the common-mistake paragraphs and sentences that state a wrong step on purpose."""
    paras = re.split(r'\n(?=\s*(?:Častá chyba|Typická chyba|Častou chybou|Chyba|Pozor))', text)
    kept = [x for x in paras if not re.match(r'\s*(Častá chyba|Typická chyba|Častou chybou|Chyba|Pozor)', x)]
    sentences = re.split(r'(?<=[.!?])\s+(?=[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ])', '\n'.join(kept))
    return ' '.join(x for x in sentences if not _MISTAKE.search(x))


def _values_in(text: str) -> list:
    """Every value written in a text: numbers (with a sign), sides of calculations, ratios a : b."""
    vals = [v for _, v, _ in maths.numbers_in(text)]
    for c in maths.calculations(text):
        for side in re.split(r' = ', c['expr']):
            sd = maths._side(maths._classify(maths.tokenize(side)))
            if sd is not None and not sd.exact.free_symbols:
                vals.append(sd.exact)
    for m in re.finditer(r'(\d+)\s*:\s*(\d+)', maths.normalize(text)):
        if int(m.group(2)):
            vals.append(sympy.Rational(int(m.group(1)), int(m.group(2))))
    return vals


def _results_in(sentence: str) -> list:
    """The values a sentence arrives at: its numbers except the operands of its calculations
    („100 · 72 = 7 200“ arrives at 7 200, not at 72), plus the last side of each calculation."""
    operands, finals = [], []
    for c in maths.calculations(sentence):
        sides = c['expr'].split(' = ')
        for side in sides[:-1]:
            operands += [v for _, v, _ in maths.numbers_in(side)]
        sd = maths._side(maths._classify(maths.tokenize(sides[-1])))
        if sd is not None and not sd.exact.free_symbols:
            finals.append(sd.exact)
    numbers = [v for _, v, _ in maths.numbers_in(sentence) if not _contains(operands, v)]
    ratios = [sympy.Rational(int(m.group(1)), int(m.group(2)))
              for m in re.finditer(r'(\d+)\s*:\s*(\d+)', maths.normalize(sentence)) if int(m.group(2))]
    return numbers + finals + ratios


def _contains(vals: list, value) -> bool:
    for v in vals:
        try:
            if sympy.simplify(v - value) == 0:
                return True
            if value.has(sympy.pi) and sympy.simplify(v - value / sympy.pi) == 0:
                return True        # „500π“ written as „500 · π“ or „500π“
        except Exception:  # noqa: BLE001
            continue
    return False


def _answer_values(p: dict):
    """The answer as values: for a choice, the key option's text when it is a value."""
    if p.get('answer_type') == 'choice':
        letter = maths.choice_letter(str(p.get('answer') or ''))
        options = p.get('options') or []
        if letter is None or 'ABCDE'.index(letter) >= len(options):
            return None
        text = options['ABCDE'.index(letter)].get('text') or ''
        return maths.parse_values(text)
    if p.get('answer_type') == 'number':
        return maths.parse_values(str(p.get('answer') or ''))
    return None


def _solution(p: dict, notes: list) -> list[dict]:
    out = []
    wrong, skipped, checked = [], 0, 0
    for where, text in _help(p).items():
        for c in maths.calculations(_without_mistakes(text)):
            for left, right, ok in c['pairs']:
                if ok is False:
                    wrong.append({'where': where, 'line': c['line'], 'left': left, 'right': right})
                elif ok is None:
                    skipped += 1
                else:
                    checked += 1
    if wrong:
        out.append(_r('calculation-wrong', 'Výpočet v řešení nesouhlasí: ' + '; '.join(
            f'{w["left"]} ≠ {w["right"]}' for w in wrong[:5]) + '.', wrong))
    notes.append({'code': 'calculations', 'detail': {'checked': checked, 'wrong': len(wrong), 'skipped': skipped}})

    solution = p.get('worked_solution') or ''
    answer = _answer_values(p)
    if not solution.strip() or not answer:
        return out
    every = _values_in(solution)
    missing = [str(v.side.exact) for v in answer if not _contains(every, v.side.exact)]
    if missing:
        out.append(_r('answer-not-in-solution', f'Hodnota odpovědi ({", ".join(missing)}) se v podrobném řešení '
                      'vůbec neobjevuje; řešení k odpovědi nevede.', missing))
        if p.get('answer_type') == 'choice':
            out += _key_mismatch(p, solution)
        return out
    main = _main_part(solution)
    last = next((para for para in reversed(main) if maths.numbers_in(para)), None)
    if last is not None:
        end = [s for s in re.split(r'(?<=[.!?])\s+(?=[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ])|\n', last.strip()) if maths.numbers_in(s)][-1]
        end = [c for c in end.split(';') if maths.numbers_in(c)][-1]
        vals = _results_in(end)
        if not all(_contains(vals, v.side.exact) for v in answer):
            out.append(_r('final-value-mismatch', f'Podrobné řešení končí větou „{end.strip()}“, ve které není hodnota '
                          'odpovědi; řešení má skončit výsledkem, který je v odpovědi.', end.strip()))
    return out


def _key_mismatch(p: dict, solution: str) -> list[dict]:
    """The solution ends at another option's value."""
    main = _main_part(solution)
    end_vals = _values_in(main[-1]) if main else []
    letter = maths.choice_letter(str(p.get('answer') or ''))
    hits = []
    for i, o in enumerate(p.get('options') or []):
        vals = maths.parse_values(o.get('text') or '') if isinstance(o, dict) else None
        if vals and 'ABCDE'[i] != letter and all(_contains(end_vals, v.side.exact) for v in vals):
            hits.append('ABCDE'[i])
    if hits:
        return [_r('key-mismatch', f'Řešení končí hodnotou možnosti {", ".join(hits)}, ale klíč je {letter}.', hits)]
    return []


# ---------------------------------------------------------------- closed formats

def _options(p: dict, notes: list) -> list[dict]:
    if p.get('answer_type') != 'choice':
        return []
    options = [o for o in (p.get('options') or []) if isinstance(o, dict)]
    out = []
    letter = maths.choice_letter(str(p.get('answer') or ''))
    if letter and 'ABCDE'.index(letter) < len(options) and _OTHER_OPTION.match(options['ABCDE'.index(letter)].get('text') or ''):
        # 04 §7.1 and baseline §4: „jiný …“ is never the key in 20 tests
        out.append(_r('key-is-other', 'Správnou odpovědí nesmí být možnost „jiný …“; v testech nikdy není.'))
    values = [maths.parse_values(o.get('text') or '') for o in options]
    dup = []
    for i in range(len(options)):
        for j in range(i + 1, len(options)):
            a, b = options[i].get('text') or '', options[j].get('text') or ''
            same_value = values[i] is not None and values[j] is not None and maths._match_all(values[i], values[j])
            if same_value or maths.plain(a) == maths.plain(b):
                dup.append('ABCDE'[i] + '=' + 'ABCDE'[j])
    if dup:
        out.append(_r('options-duplicate', f'Dvě možnosti mají stejnou hodnotu ({", ".join(dup)}).', dup))
    # 04 §7.1: numeric options ascending 33, descending 5, unordered 1 of 39: a note, CERMAT did it once
    nums = [float(v[0].side.exact) for v in values if v is not None and len(v) == 1 and v[0].side.exact.is_number]
    if len(nums) >= 4 and nums != sorted(nums) and nums != sorted(nums, reverse=True):
        notes.append({'code': 'options-unsorted', 'detail': nums})
    return out


# ---------------------------------------------------------------- style

def _style(p: dict, notes: list) -> list[dict]:
    out = []
    texts = {**seen(p), **_help(p)}
    latex = [w for w, t in texts.items() if re.search(r'\\[a-zA-Z]+|\$[^$\n]+\$|\\\(|\^\{|_\{', t)]
    if latex:
        out.append(_r('latex', 'Matematika se píše obyčejným textem s Unicode znaky (x², √, ·), ne LaTeXem.', latex))
    md = [w for w, t in texts.items()
          if re.search(r'(?m)^\s{0,3}#{1,6}\s|`|\[[^\]]+\]\([^)]+\)|^\s*\|.*\|\s*$|^\s*>\s|__\w', t)]
    if md:
        out.append(_r('markdown', 'Kromě *názvu* a **slova** se nepoužívá žádné formátování (nadpisy #, `kód`, '
                      'odkazy, tabulky).', md))
    ascii_ = [w for w, t in texts.items()
              if re.search(r'\d\s*\^\s*\d|[a-z]\^\d|\d\s*\*\s*\d|\bsqrt\b|<=|>=|!=', t)]
    if ascii_:
        out.append(_r('ascii-maths', 'Matematika se píše Unicode znaky: x² místo x^2, · místo *, √ místo sqrt, '
                      '≤ místo <=.', ascii_))
    points = []
    for w, t in texts.items():
        for m in re.finditer(r'(?<![\d.])\d+\.\d+(?![\d.])', maths.normalize(t)):
            after = t[m.end():m.end() + 6]
            if not re.match(r'\s*(h|hod)\b', after):          # 8.30 h is a time
                points.append(f'{w}: {m.group()}')
    if points:
        out.append(_r('decimal-point', 'Desetinná čísla se píšou s desetinnou čárkou (2,5), ne s tečkou.', points))
    # 04 §3.2 house style; measured: 37 numbers ≥ 1 000 written with a space, every unspaced one is a year
    unspaced = []
    for w, t in texts.items():
        for m in re.finditer(r'(?<![\d,./])(?<!\d )(?<!\d\u00a0)(\d{4,})(?![\d,])', t):
            if _YEAR.match(m.group(1)) and not re.match(r'\s*(Kč|korun|cm|m|km|g|kg|l)\b', t[m.end():]):
                continue
            unspaced.append(f'{w}: {m.group(1)}')
    if unspaced:
        out.append(_r('thousands-separator', 'Čísla od 1 000 se píšou s mezerou mezi tisíci (1 200, 60 000).',
                      unspaced))

    words = sum(len(re.findall(r'[^\W\d_]{2,}', t)) for t in seen(p).values())
    if words > MAX_WORDS:
        out.append(_r('statement-too-long', f'Zadání má {words} slov, víc než kterákoli úloha testu (nejvýše 151).',
                      words))
    lo, hi = CHOICE_WORDS if p.get('answer_type') == 'choice' else OPEN_WORDS
    if not lo <= words <= hi:
        notes.append({'code': 'length', 'detail': {'words': words, 'usual': [lo, hi]}})
    # 04 §3.2: std writes „korun“, only 2024 wrote „Kč“ (3 tasks); std uses „Vypočtěte“, 2024 „Vypočítejte“
    if re.search(r'\bKč\b', ' '.join(seen(p).values())):
        notes.append({'code': 'kc', 'detail': 'std tests write „korun“, „Kč“ only in 2024'})
    if re.search(r'\bVypočítejte\b', p.get('statement') or ''):
        notes.append({'code': 'imperative', 'detail': 'std tests write „Vypočtěte“'})
    return out
