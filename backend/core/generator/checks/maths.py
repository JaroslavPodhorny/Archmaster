"""Mathematical equality of answers and recomputation of written calculations, shared by the checks.

`answers_equal` decides whether two answers are the same value; the code checks use it for the answer
against the worked solution and the options, the blind solve for the solver against the writer. It accepts
what the writer and the solver write: Czech decimal comma, spaces in thousands („1 200“), units and currency
words („korun“, „cm²“), Unicode maths (x², √, ·, −, π, fractions 3/4, mixed numbers 2 1/3), angles in degrees
and minutes (24°35′), choice letters and several values in any order („x = 2, y = 3“).

It is strict: a false "equal" lets a wrong problem through, a false "different" only costs a rewrite. So
0,33 is not 1/3, 25π is not 78,5, a value with a unit is compared with one in another unit only after
converting (2,4 m = 240 cm), and a value with a unit against a bare number compares the bare numbers.

`calculations(text)` finds the lines of the form `expr = expr (= expr …)` in running text (a worked solution)
and recomputes every equality with SymPy. It never fails on prose: what does not parse is skipped.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

import sympy
from sympy import Rational as R
from sympy.parsing.sympy_parser import parse_expr, standard_transformations

# ---------------------------------------------------------------- units

# unit -> (dimension, factor to the base unit). Words are the forms the writer uses after a number.
_UNITS: dict[str, tuple[str, object]] = {}


def _units(dim: str, factor, *names: str) -> None:
    for n in names:
        _UNITS[n] = (dim, sympy.nsimplify(factor))


_units('L', R(1, 1000), 'mm', 'milimetrů', 'milimetry')
_units('L', R(1, 100), 'cm', 'centimetrů', 'centimetry', 'centimetr')
_units('L', R(1, 10), 'dm', 'decimetrů', 'decimetry')
_units('L', 1, 'm', 'metrů', 'metry', 'metr', 'metru')
_units('L', 1000, 'km', 'kilometrů', 'kilometry', 'kilometr')
_units('A', R(1, 10**6), 'mm²')
_units('A', R(1, 10**4), 'cm²')
_units('A', R(1, 100), 'dm²')
_units('A', 1, 'm²')
_units('A', 100, 'ar', 'arů')
_units('A', 10**4, 'ha', 'hektarů', 'hektary')
_units('A', 10**6, 'km²')
_units('V', R(1, 10**9), 'mm³')
_units('V', R(1, 10**6), 'cm³', 'ml')
_units('V', R(1, 10**5), 'cl')
_units('V', R(1, 10**4), 'dl')
_units('V', R(1, 1000), 'dm³', 'l', 'litrů', 'litry', 'litr', 'litru')
_units('V', R(1, 10), 'hl', 'hektolitrů')
_units('V', 1, 'm³')
_units('M', R(1, 1000), 'mg')
_units('M', 1, 'g', 'gramů', 'gramy', 'gram')
_units('M', 10, 'dag', 'dkg')
_units('M', 1000, 'kg', 'kilogramů', 'kilogramy', 'kilogram')
_units('M', 10**6, 't', 'tun', 'tuny', 'tuna')
_units('T', 1, 's', 'sekund', 'sekundy', 'sekundu')
_units('T', 60, 'min', 'minut', 'minuty', 'minutu', 'minutách')
_units('T', 3600, 'h', 'hod', 'hodin', 'hodiny', 'hodinu', 'hodinách')
_units('T', 86400, 'den', 'dní', 'dnů', 'dny', 'dnech', 'dne')
_units('T', 7 * 86400, 'týden', 'týdnů', 'týdny')
_units('S', R(1000, 3600), 'km/h')
_units('S', 1, 'm/s')
_units('K', 1, 'Kč', 'korun', 'koruny', 'korunu', 'koruna', 'korunách', 'korunami', 'Kč/kg', ',-')
_units('P', 1, '%', 'procent', 'procenta', 'procento')
_units('D', 1, '°', 'stupňů', 'stupně')

# letters that are units only right after a number with a space („5 h“); glued („5h“) they are variables
_LETTER_UNITS = {'m', 'l', 'g', 's', 'h', 't'}

# ---------------------------------------------------------------- normalising

_SUPER = str.maketrans({'⁰': '^0', '¹': '^1', '⁴': '^4', '⁵': '^5', '⁶': '^6', '⁷': '^7', '⁸': '^8', '⁹': '^9',
                        '⁻': '^-'})


def normalize(text) -> str:
    """One spelling for the many ways a maths text arrives (PDF math italic, nbsp, dot operators, markup)."""
    if not isinstance(text, str):
        text = '\n'.join(map(str, text)) if isinstance(text, (list, tuple)) else str(text or '')
    s = ''.join(unicodedata.normalize('NFKC', ch) if 0x1D400 <= ord(ch) <= 0x1D7FF else ch for ch in text)
    s = re.sub('[\u00a0\u2000-\u200a\u202f]', ' ', s)
    s = (s
         .replace('⋅', '·').replace('∙', '·').replace('×', '·').replace('∶', ':').replace('÷', ':')
         .replace('−', '-').replace('‒', '-').replace('ˆ', '^').replace('√ ', '√')
         .replace('\'', '′').replace('’', '′').replace('″', '″'))
    s = s.translate(_SUPER)
    s = re.sub(r'\*\*(.+?)\*\*', r'\1', s)                          # **word** markup
    s = re.sub(r'\*([^\W\d_]{1,4}[′\']?)\*', r'\1', s)               # *x*, *ABC* even glued: „3*x*“
    s = re.sub(r'(?<![\w)])\*([^*\s][^*]*?)\*(?![\w(])', r'\1', s)   # *name* markup (not 3*4)
    s = re.sub(r'(?<=\d) ?– ?(?=\d)', ' - ', s)                      # en dash between numbers
    s = re.sub(r'\b(mm|cm|dm|km|m)([23])\b', lambda m: m.group(1) + '²³'[int(m.group(2)) - 2], s)
    return s


# ---------------------------------------------------------------- tokens

@dataclass
class Tok:
    kind: str           # num, op, eq, var, unit, word, sep, label
    text: str
    value: object = None
    unit: str | None = None
    glued: bool = False  # no space before it


_TOKEN = re.compile(r'''
   (?P<angle>\d+\s?°\s?\d+\s?′(?:\s?\d+\s?″)?)
 | (?P<minutes>\d+\s?′)
 | (?P<num>\d{1,3}(?:\ \d{3})+(?!\d)(?:,\d+)?|\d+(?:[,.]\d+)?)
 | (?P<eq>=|≈|≐)
 | (?P<op>[-+·*/:^()\[\]²³√π%°|])
 | (?P<word>[^\W\d_²³]+)
 | (?P<sep>[;,…?!.])
 | (?P<space>\s+)
 | (?P<other>.)
''', re.VERBOSE)


def _number(text: str):
    t = text.replace(' ', '').replace(',', '.')
    return sympy.Rational(t)


def _angle(text: str):
    nums = [int(n) for n in re.findall(r'\d+', text)]
    return nums[0] + R(nums[1], 60) + (R(nums[2], 3600) if len(nums) > 2 else 0)


def tokenize(text: str) -> list[Tok]:
    out: list[Tok] = []
    glued = False
    for m in _TOKEN.finditer(text):
        kind, t = m.lastgroup, m.group()
        if kind == 'space':
            glued = False
            continue
        if kind == 'angle':
            out.append(Tok('num', t, _angle(t), 'deg', glued))
        elif kind == 'minutes':
            out.append(Tok('num', t, R(int(re.match(r'\d+', t).group()), 60), 'deg', glued))
        elif kind == 'num':
            if '.' in t and out and out[-1].kind == 'num' and glued:
                kind = 'other'
            out.append(Tok('num', t, _number(t), None, glued))
        elif kind == 'other':
            out.append(Tok('sep', t, glued=glued))
        else:
            out.append(Tok(kind, t, glued=glued))
        glued = True
    # merge „km / h“ style units and a colon used as a label („Krok 2: …“, „Ověření: …“)
    merged: list[Tok] = []
    for i, tok in enumerate(out):
        if (tok.kind == 'word' and merged and len(merged) >= 2 and merged[-1].text == '/' and merged[-2].kind == 'word'
                and f'{merged[-2].text}/{tok.text}' in _UNITS and tok.glued and merged[-1].glued):
            merged.pop()
            merged[-1] = Tok('word', f'{merged[-1].text}/{tok.text}', glued=merged[-1].glued)
            continue
        if (tok.kind == 'num' and tok.glued and tok.unit is None and len(merged) >= 2 and merged[-1].text == '/'
                and merged[-1].glued and merged[-2].kind == 'num' and merged[-2].unit is None
                and '/' not in merged[-2].text and tok.value != 0):
            merged.pop()
            num = merged.pop()
            merged.append(Tok('num', f'{num.text}/{tok.text}', sympy.Rational(num.value) / tok.value, None, num.glued))
            continue
        if (tok.text in '²³' and tok.glued and merged and merged[-1].kind == 'word'
                and merged[-1].text + tok.text in _UNITS):
            merged[-1] = Tok('word', merged[-1].text + tok.text, glued=merged[-1].glued)
            continue
        if tok.text == ':' and tok.glued and (i + 1 == len(out) or not out[i + 1].glued):
            prev = merged[-1] if merged else None
            if prev is None or prev.kind in ('word', 'num', 'sep'):
                merged.append(Tok('sep', ':'))
                continue
        merged.append(tok)
    return merged


# ---------------------------------------------------------------- classify words and split into runs

# words that join two calculations without being part of either („… = 18 a 30 · 0,6 = 18“)
_CONNECTORS = {'a', 'i', 'tedy', 'takže', 'proto', 'pak', 'potom', 'neboli', 'tj', 'což', 'nebo', 'resp', 'je',
               'jsou', 'platí', 'tak', 'protože', 'kde', 'když', 'ale', 'čili', 'dostaneme', 'vyjde',
               'odtud', 'tudíž', 'dohromady', 'celkem', 'zbývá', 'zbude'}
_OF = {'z', 'ze', 'krát', 'za', 'po', 'na', 'od'}
_NEGATIONS = {'neplatí', 'není', 'nerovná', 'nemá', 'nelze', 'ne'}
_CZECH_ONE_LETTER_WORDS = set('aiovszkuAIOVSZKU')
_OPS_BEFORE_VAR = {'+', '-', '·', '*', '/', ':', '(', '[', '^', '√', '='}


def _classify(toks: list[Tok]) -> list[Tok]:
    """Decide for every word whether it is a unit, a variable or prose."""
    out = []
    for i, t in enumerate(toks):
        if t.kind == 'op' and t.text in '%°':
            prev = out[-1] if out else None
            if prev is not None and prev.kind in ('num', 'unit') or (prev and prev.text == ')'):
                out.append(Tok('unit', t.text, glued=t.glued))
                continue
            if t.text == '%':
                out.append(Tok('word', t.text, glued=t.glued))
                continue
        if t.kind != 'word':
            out.append(t)
            continue
        prev = out[-1] if out else None
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        after_number = prev is not None and (prev.kind == 'num' or prev.kind == 'op' and prev.text in '²³)')
        if after_number and t.text in _UNITS and (len(t.text) > 1 or t.text in _LETTER_UNITS and not t.glued):
            out.append(Tok('unit', t.text, glued=t.glued))
            continue
        if len(t.text) > 1 and after_number and t.glued:
            if len(t.text) == 2 and prev.kind == 'num':      # „6xy“: a product of variables
                out.extend(Tok('var', ch, glued=True) for ch in t.text)
            else:                                            # „4 000krát“: a suffix with no dimension
                out.append(Tok('unit', t.text, glued=True))
            continue
        if (len(t.text) == 2 and t.text.isascii() and prev is not None
                and (prev.kind == 'eq' or prev.kind == 'op' and prev.text in _OPS_BEFORE_VAR)
                and (nxt is None or nxt.kind in ('eq', 'op'))):
            out.extend(Tok('var', ch, glued=True) for ch in t.text)   # „+ xy −“
            continue
        if len(t.text) == 1:
            in_maths = ((prev is not None and (prev.kind == 'eq' or prev.kind == 'op' and prev.text in _OPS_BEFORE_VAR
                                               or prev.kind == 'num' and t.glued))
                        or (nxt is not None and (nxt.kind == 'eq' or nxt.kind == 'op' and nxt.text in '+-·*/:^²³)')))
            if t.text not in _CZECH_ONE_LETTER_WORDS or in_maths:
                out.append(Tok('var', t.text, glued=t.glued))
                continue
        out.append(Tok('word', t.text, glued=t.glued))
    return out


@dataclass
class Run:
    toks: list[Tok]
    open_left: bool = False    # an expression may continue to the left of the run (cut by a word: „20 % ze 120“)
    open_right: bool = False   # … or to the right („= 60 členů + 3“)
    negated: bool = False      # the text says the equality does not hold


def _runs(toks: list[Tok]) -> list[Run]:
    """Split the tokens at prose into runs of maths, marking runs a word may have cut out of a longer expression."""
    def joins(i: int) -> bool:   # token i is a word that is not a plain connector
        return 0 <= i < len(toks) and toks[i].kind == 'word' and toks[i].text.lower() not in _CONNECTORS

    runs, start = [], None
    for i in range(len(toks) + 1):
        breaks = i == len(toks) or toks[i].kind in ('word', 'sep', 'label')
        if not breaks and start is None:
            start = i
        elif breaks and start is not None:
            first, last = toks[start], toks[i - 1]
            left = ((joins(start - 1) and start >= 2 and (toks[start - 2].kind in ('num', 'unit', 'var')
                                                          or toks[start - 2].text in ')²³'))
                    or (joins(start - 1) and toks[start - 1].text.lower() in _OF)         # „polovina ze 3 h“
                    or (first.kind == 'op' and first.text not in '(-√π[')                # starts mid-expression
                    or (first.text == '-' and start > 0 and toks[start - 1].kind == 'word'))
            right = ((joins(i) and i + 1 < len(toks) and toks[i + 1].kind == 'op' and toks[i + 1].text not in '(√')
                     or (last.kind == 'op' and last.text not in ')]²³π'))
            run = Run(toks[start:i], left, right)
            if i < len(toks) and toks[i].kind == 'word' and toks[i].text.lower() in _NEGATIONS:
                run.negated = True                                                  # „5 = 7,5 neplatí“
            runs.append(run)
            start = None
    return runs


# ---------------------------------------------------------------- evaluating one side

@dataclass
class Side:
    exact: object            # SymPy value, units stripped
    scaled: object | None    # value with units converted to base units (None when no unit or mixed dims)
    dims: frozenset          # dimensions of the units on this side
    percent: bool
    pi: bool
    decimals: int            # most decimal places of a number written on this side
    units: int = 0           # how many units are written on this side
    fraction: bool = False   # the side is one written fraction („5/8“)
    single: bool = False     # the side is one number (with its unit), no operation


_LOCAL = {'sqrt': sympy.sqrt, 'pi': sympy.pi}


def _quantity(toks: list[Tok], i: int, percent_as_fraction: bool):
    """A number with its unit, or a compound like „1 h 20 min“, starting at toks[i].

    Returns (exact, scaled, dim, next index, percent, decimals): exact is the value with units stripped,
    scaled the value in base units (None if a part has no known unit)."""
    exact, scaled, dim, percent, decimals = 0, 0, None, False, 0
    first = True
    while i < len(toks) and toks[i].kind == 'num':
        t = toks[i]
        v = sympy.Rational(t.value)
        if re.fullmatch(r'-?\d+[,.]\d+', t.text.replace(' ', '')):
            decimals = max(decimals, len(re.split(r'[,.]', t.text)[1]))
        unit = 'deg' if t.unit == 'deg' else None
        i += 1
        if unit is None and i < len(toks) and toks[i].kind == 'unit':
            unit = toks[i].text
            i += 1
        if unit == 'deg':
            d, f = 'D', 1
        elif unit in _UNITS:
            d, f = _UNITS[unit]
        else:
            d, f = None, None
        if d == 'P':
            percent = True
            if percent_as_fraction:
                v = v / 100
            d, f = None, None
        if not first and (d is None or d != dim):
            return None
        exact += v
        scaled = None if (f is None or scaled is None) else scaled + v * f
        dim = d
        first = False
        # a compound continues only with another number that carries a unit of the same dimension
        if not (dim and i + 1 < len(toks) and toks[i].kind == 'num' and toks[i].glued is False
                and (toks[i].unit == 'deg' or toks[i + 1].kind == 'unit')):
            break
    if first:
        return None
    return exact, (scaled if dim else None), dim, i, percent, decimals


def _side(toks: list[Tok], percent_as_fraction: bool = True) -> Side | None:
    """Evaluate the tokens of one side; None when they are not a well-formed expression."""
    if not toks:
        return None
    exact, scaled = [], []
    dims, percent, pi, decimals = set(), False, False, 0
    names = {}
    prev = None          # kind of the previous emitted atom: 'value', 'op', 'close', None
    i = 0

    def emit(e, sc=None):
        exact.append(e)
        scaled.append(e if sc is None else sc)

    while i < len(toks):
        t = toks[i]
        implicit = prev in ('value', 'close')
        if t.kind == 'num':
            if implicit:
                return None                                    # two numbers side by side
            q = _quantity(toks, i, percent_as_fraction)
            if q is None:
                return None
            ex, sc, dim, i, pc, dec = q
            percent |= pc
            decimals = max(decimals, dec)
            if dim:
                dims.add(dim)
            emit(f'({ex})', f'({sc if sc is not None else ex})')
            prev = 'value'
            continue
        if t.kind == 'unit':
            if t.text == '%' and percent_as_fraction:          # „(…) %“
                emit('/100')
                percent = True
            i += 1
            continue                                           # a suffix such as „krát“
        if t.kind == 'var':
            if implicit:
                emit('*')
            name = f'v_{t.text}'
            names[name] = sympy.Symbol(t.text)
            emit(name)
            prev = 'value'
        elif t.kind == 'op':
            s = t.text
            if s in '([':
                if implicit:
                    emit('*')
                emit('(')
                prev = 'op'
            elif s in ')]':
                emit(')')
                prev = 'close'
            elif s in '·*':
                emit('*'); prev = 'op'
            elif s in '/:':
                emit('/'); prev = 'op'
            elif s in '+-':
                emit(s); prev = 'op'
            elif s in '²³':
                if prev not in ('value', 'close'):
                    return None
                emit('**2' if s == '²' else '**3')
                prev = 'close'
            elif s == '^':
                emit('**'); prev = 'op'
            elif s == 'π':
                if implicit:
                    emit('*')
                emit('pi')
                pi = True
                prev = 'value'
            elif s == '√':
                if implicit:
                    emit('*')
                nxt = toks[i + 1] if i + 1 < len(toks) else None
                if nxt is not None and nxt.text in '([':
                    emit('sqrt')
                    prev = 'op'
                elif nxt is not None and nxt.kind == 'num':
                    emit('sqrt(' + f'({sympy.Rational(nxt.value)})' + ')')
                    if re.fullmatch(r'\d+[,.]\d+', nxt.text):
                        decimals = max(decimals, len(re.split(r'[,.]', nxt.text)[1]))
                    i += 2
                    prev = 'value'
                    continue
                elif nxt is not None and nxt.kind == 'var':
                    names[f'v_{nxt.text}'] = sympy.Symbol(nxt.text)
                    emit(f'sqrt(v_{nxt.text})')
                    i += 2
                    prev = 'value'
                    continue
                else:
                    return None
            else:
                return None                                    # |…| and anything else
        else:
            return None
        i += 1
    local = {**_LOCAL, **names}
    try:
        e = parse_expr(''.join(exact), local_dict=local, transformations=standard_transformations)
        sc = None
        if len(dims) == 1:
            sc = parse_expr(''.join(scaled), local_dict=local, transformations=standard_transformations)
    except Exception:  # noqa: BLE001 - anything SymPy cannot read is simply not a calculation
        return None
    if not isinstance(e, sympy.Expr) or e.has(sympy.zoo, sympy.nan):
        return None
    units = sum(1 for t in toks if t.kind == 'unit' and t.text in _UNITS and _UNITS[t.text][0] != 'P')
    return Side(e, sc, frozenset(dims), percent, pi, decimals, units,
                fraction=len(toks) == 1 and '/' in toks[0].text,
                single=all(t.kind in ('num', 'unit') for t in toks) and sum(t.kind == 'num' for t in toks) == 1)


def _same(a, b) -> bool:
    try:
        d = sympy.simplify(a - b)
    except Exception:  # noqa: BLE001
        return False
    return d == 0


def _close(a, b, decimals: int) -> bool:
    """Equal up to rounding: half a unit of the last written decimal place, or 1 %."""
    try:
        fa, fb = float(a), float(b)
    except (TypeError, ValueError):
        return False
    tol = max(0.5 * 10 ** (-decimals) * 1.0001, 0.01 * max(abs(fa), abs(fb)))
    return abs(fa - fb) <= tol


def compare_sides(a: Side, b: Side, approx: bool = False, identity: bool = False) -> bool | None:
    """True if the two sides are equal, False if they are not, None when it cannot be told.

    Two sides with letters are an identity or an equation; only with `identity` (a later link of a chain
    `a = b = c`, which is a rewrite, not an equation to solve) does a difference count as wrong."""
    free = a.exact.free_symbols | b.exact.free_symbols
    if free:
        if a.exact.free_symbols and b.exact.free_symbols:
            try:
                if sympy.expand(a.exact - b.exact) == 0:
                    return True
                same_letters = a.exact.free_symbols == b.exact.free_symbols   # „48a = 4ab = 40b“ is an equation
                return False if identity and same_letters and not approx else None
            except Exception:  # noqa: BLE001
                return None
        return None
    candidates = [(a.exact, b.exact)]
    if a.scaled is not None and b.scaled is not None and a.dims == b.dims:
        candidates.append((a.scaled, b.scaled))
    if any(_same(x, y) for x, y in candidates):
        return True
    if approx or a.pi != b.pi:
        dec = max(a.decimals, b.decimals) if not approx else min(a.decimals, b.decimals)
        if any(_close(x, y, dec) for x, y in candidates):
            return True
        if a.pi != b.pi:
            return None if approx else False
    if a.percent != b.percent:
        return None          # „85 % = 6 120 Kč“: a correspondence, not an equality
    if a.single and b.single and not (a.dims and a.dims == b.dims):
        return None          # „Beáta 20 = 10 dílků“: two bare numbers set side by side, not a calculation
    if a.fraction != b.fraction:
        return None          # „5/8 = 45 let“: a part and what it is, not an equality
    for x, y in ((a, b), (b, a)):
        if x.units >= 2 and not y.units and x.scaled is not None:
            return True if _same(x.scaled, y.exact) else None   # „1 cm : 200 m = 1 : 20 000“
    if a.dims and b.dims and a.dims != b.dims:
        return None          # e.g. a count against a length
    return False


# ---------------------------------------------------------------- calculations in running text

_STEP_NUMBER = re.compile(r'^\s*(?:\d+[.)]|[A-E][.):]|[-•])\s+')


def calculations(text: str) -> list[dict]:
    """Every chain `a = b (= c …)` in the text with each equality recomputed.

    Returns one item per chain: {'line', 'expr' (the chain as written), 'pairs': [(left, right, ok)]},
    where ok is True, False or None (could not be told: symbols, a correspondence, a cut expression).
    """
    out = []
    for line in normalize(text).splitlines():
        body = _STEP_NUMBER.sub('', line)
        toks = _classify(tokenize(body))
        for run in _runs(toks):
            sides, ops = [[]], []
            for t in run.toks:
                if t.kind == 'eq':
                    sides.append([])
                    ops.append(t.text)
                else:
                    sides[-1].append(t)
            if len(sides) < 2:
                continue
            pairs = []
            vals = [_side(s) for s in sides]
            for k in range(len(sides) - 1):
                left, right = sides[k], sides[k + 1]
                if run.negated or (k == 0 and run.open_left) or (k == len(sides) - 2 and run.open_right) or not left or not right:
                    ok = None
                elif vals[k] is None or vals[k + 1] is None:
                    ok = None
                else:
                    ok = compare_sides(vals[k], vals[k + 1], approx=ops[k] != '=', identity=k >= 1)
                    if ok is None and ops[k] == '=' and _constant_gap(vals[k], vals[k + 1]) and not _NO_SOLUTION.search(line):
                        ok = False       # „2 + 3 + x + 4 = 10 + x“: only an equation without a solution looks like this
                pairs.append((_text(left), _text(right), ok))
            out.append({'line': line.strip(), 'expr': ' = '.join(_text(s) for s in sides), 'pairs': pairs})
    return out


_NO_SOLUTION = re.compile(r'řešení|neplatí|nemá|nelze|spor', re.IGNORECASE)


def _constant_gap(a: Side, b: Side) -> bool:
    """Both sides have the same letters and differ by a nonzero number."""
    if not a.exact.free_symbols or a.exact.free_symbols != b.exact.free_symbols:
        return False
    try:
        d = sympy.expand(a.exact - b.exact)
    except Exception:  # noqa: BLE001
        return False
    return d.is_number and d != 0


def _text(toks: list[Tok]) -> str:
    return ' '.join(t.text for t in toks)


def numbers_in(text: str) -> list[tuple[str, object, str | None]]:
    """Every number written in a text with the unit right after it: (as written, value, unit or None)."""
    toks = _classify(tokenize(normalize(text)))
    out = []
    for i, t in enumerate(toks):
        if t.kind == 'num':
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            unit = t.unit or (nxt.text if nxt is not None and nxt.kind == 'unit' else None)
            prev = toks[i - 1] if i else None
            before = toks[i - 2] if i > 1 else None
            if prev is not None and prev.text == '-' and (before is None or before.kind in ('eq', 'sep', 'word')
                                                         or before.text in '(['):
                out.append(('-' + t.text, -t.value, unit))         # a negative number, not a subtraction
            else:
                out.append((t.text, t.value, unit))
    return out


# ---------------------------------------------------------------- answers

@dataclass
class Value:
    name: str | None
    side: Side


_LEADING = re.compile(r'^(?:o|za|po|asi|celkem|je|to je|na|v|ve|výsledek|odpověď|řešení|správně)\b[:\s]*',
                      re.IGNORECASE)
_MIXED = re.compile(r'(?<![\d/,])(\d+) (\d+)/(\d+)(?![\d/])')
# words that turn a number into a range or an estimate („menší než 5“, „5 a více“): never a plain value
_RANGE_WORDS = {'než', 'nejvýše', 'nejméně', 'alespoň', 'přibližně', 'asi', 'až', 'menší', 'větší',
                'nad', 'pod', 'mezi', 'jiný', 'jiná', 'jiné', 'zhruba', 'cca'}

_COMPARATIVE = re.compile(r'(ší|ejší|ější|eji|ěji)$|^(více|méně|víc|míň|dříve|později)$')


def parse_value(text: str) -> Value | None:
    """One value: „x = 2,5“, „1 200 Kč“, „o 42 cm“, „3/4“, „2 1/3“, „500π cm³“, „73°45′“, „11 bílých polí“."""
    s = normalize(text).strip().rstrip('.')
    while (m := _LEADING.match(s)) and m.end() > 0:
        s = s[m.end():]
    s = re.sub(r'(\d)\.(?=\s+[^\W\d])', r'\1', s)                  # ordinal „33. místo“
    s = _MIXED.sub(lambda m: f'({m.group(1)} + {m.group(2)}/{m.group(3)})'
                   if int(m.group(2)) < int(m.group(3)) else m.group(), s)
    name = None
    if m := re.match(r'^([^\W\d_]{1,2})\s*=\s*(.+)$', s):
        name, s = m.group(1), m.group(2)
    toks = _classify(tokenize(s))
    words = 0
    while toks and toks[-1].kind == 'word':                      # „60 pomlázek“, „11 bílých polí“
        w = toks[-1].text.lower()
        if w in _RANGE_WORDS or _COMPARATIVE.search(w):            # „o 4 % nižší“ is not „o 4 % vyšší“
            return None
        toks.pop()
        words += 1
    if words > 3 or not toks or any(t.kind in ('word', 'sep', 'eq', 'label') for t in toks):
        return None
    side = _side(toks, percent_as_fraction=False)
    if side is None or side.exact.free_symbols:
        return None
    return Value(name, side)


def parse_values(text: str) -> list[Value] | None:
    """Several values („x = 2, y = −5“, „4 a 6“); None if any part is not a value."""
    s = normalize(text).strip()
    parts = [p for p in re.split(r';|,\s+|\s+(?:a|nebo|i)\s+', s) if p.strip()]
    vals = [parse_value(p) for p in parts]
    return vals if vals and all(v is not None for v in vals) else None


def _values_equal(a: Value, b: Value) -> bool:
    x, y = a.side, b.side
    if x.dims and y.dims:
        if x.dims != y.dims or x.scaled is None or y.scaled is None:
            return False
        return _same(x.scaled, y.scaled)                          # 2,4 m = 240 cm
    return _same(x.exact, y.exact)


def _match_all(xs: list[Value], ys: list[Value]) -> bool:
    if len(xs) != len(ys):
        return False
    if all(v.name for v in xs + ys):
        nx, ny = {v.name: v for v in xs}, {v.name: v for v in ys}
        return nx.keys() == ny.keys() and all(_values_equal(nx[k], ny[k]) for k in nx)
    left = list(ys)
    for x in xs:
        hit = next((i for i, y in enumerate(left) if _values_equal(x, y)), None)
        if hit is None:
            return False
        left.pop(hit)
    return True


def choice_letter(text: str) -> str | None:
    """The option letter of a choice answer: „B“, „b)“, „(C)“, „možnost D“, „E: 42 cm“."""
    s = normalize(text).strip()
    m = re.match(r'^(?:možnost\s+|odpověď\s+)?\(?([A-Fa-f])(?:\)|\.|:|\s|$)', s)
    return m.group(1).upper() if m else None


def plain(text: str) -> str:
    """Normalised text for answers that are not values."""
    s = normalize(text).lower().strip()
    s = re.sub(r'[„“"‚‘]', '', s)
    s = re.sub(r'\s+', ' ', s).strip(' .;')
    s = re.sub(r'\s*([,;:])\s*', r'\1', s)
    return s


def parse_expression(text: str):
    """An expression or an equation as SymPy (an equation as lhs − rhs with a flag); None if it does not parse."""
    s = normalize(text).strip().rstrip('.')
    toks = _classify(tokenize(s))
    if any(t.kind in ('word', 'sep', 'label') for t in toks):
        return None
    sides, cur = [], []
    for t in toks:
        if t.kind == 'eq':
            sides.append(cur)
            cur = []
        else:
            cur.append(t)
    sides.append(cur)
    vals = [_side(x) for x in sides]
    if any(v is None for v in vals) or len(vals) > 2:
        return None
    if len(vals) == 1:
        return ('expr', vals[0].exact)
    left = vals[0].exact
    if isinstance(left, sympy.Symbol):
        return ('expr', vals[1].exact)                  # „y = 2x + 1“ answers 2x + 1
    return ('eq', left - vals[1].exact)


def _expressions_equal(a, b) -> bool:
    if a[0] == 'expr' and b[0] == 'expr':
        return _same(a[1], b[1])
    if a[0] == 'eq' and b[0] == 'eq':
        if a[1] == 0 or b[1] == 0:
            return False
        q = sympy.simplify(a[1] / b[1])
        return q.is_number and q != 0
    return False


def answers_equal(a: str, b: str, answer_type: str) -> bool:
    """Whether two answers are the same value (SymPy where they parse, normalised text otherwise)."""
    if a is None or b is None:
        return False
    if answer_type == 'choice':
        la, lb = choice_letter(a), choice_letter(b)
        return la is not None and la == lb
    if answer_type == 'expression':
        ea, eb = parse_expression(a), parse_expression(b)
        if ea is not None and eb is not None:
            return _expressions_equal(ea, eb)
    if answer_type in ('number', 'expression', 'text'):
        va, vb = parse_values(a), parse_values(b)
        if va is not None and vb is not None:
            return _match_all(va, vb)
        if answer_type == 'number' and (va is None) != (vb is None):
            return False
    return plain(a) == plain(b) and plain(a) != ''
