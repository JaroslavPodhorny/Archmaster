"""Blind solve (generator_design.md §4.5): a fresh AI call solves the problem from exactly what the
student sees, and code compares its answer with the stored one.

Why blind: a judge that reads the worked solution tends to agree with it (generator_design/01 §2.1), so the
solver gets only the statement, the figure and the options. It does not see the answer, hint, short
explanation, worked solution, the options' `why` or `figure_issues`. A figure is data, which the solver
cannot see drawn, so `describe_figure` writes it out as plain Czech text: what is labelled, what lies where,
and whether it is illustrative.

The solver also flags a problem that is ambiguous, unsolvable, has several answers or needs a calculator.
"""
from __future__ import annotations

from backend.core.figures.text import plain
from backend.core.generator import prompts
from backend.core.generator.checks import reason, result
from backend.core.generator.checks.maths import answers_equal

MODEL = 'claude-sonnet-5-5'
ISSUES = ('none', 'ambiguous', 'unsolvable', 'several_answers', 'needs_calculator')
SCHEMA = {
    'type': 'object',
    'properties': {
        'answer': {'type': 'string'},
        'solution': {'type': 'string'},
        'issue': {'type': 'string', 'enum': list(ISSUES)},
        'issue_reason': {'type': 'string'},
    },
    'required': ['answer', 'solution', 'issue', 'issue_reason'],
}
LETTERS = 'ABCDE'
_ISSUE_TEXT = {'ambiguous': 'Řešitel považuje zadání za nejednoznačné',
               'unsolvable': 'Řešitel považuje úlohu za neřešitelnou',
               'several_answers': 'Řešitel našel více správných odpovědí',
               'needs_calculator': 'Řešitel soudí, že úloha potřebuje kalkulačku'}


def check_solve(problem: dict, ask, model: str | None = MODEL) -> dict:
    """Solve the problem blind and compare. `ask` is ai.Ask; `model` is passed to it as a keyword
    (ai.claude_cli takes one), or not at all when None."""
    try:
        view = student_view(problem)
        system, _ = prompts.render('solver_system')
        prompt, sha = prompts.render('solver', problem=view)
        reply = ask(system, prompt, SCHEMA, model=model) if model else ask(system, prompt, SCHEMA)
        output = {'model': model, 'prompt_sha': sha, 'view': view, 'reply': reply}
        answer = str(reply.get('answer', '')).strip()
        issue = reply.get('issue') or 'none'
        if issue != 'none':
            return result('solve', [reason(issue, f'{_ISSUE_TEXT.get(issue, issue)}: {reply.get("issue_reason", "")}',
                                           {'solver_answer': answer, 'solution': reply.get('solution', '')})],
                          output=output)
        if answers_equal(answer, problem['answer'], problem['answer_type']):
            return result('solve', output=output)
        return result('solve', [reason(
            'answer-mismatch',
            f'Nezávislý řešitel došel k odpovědi „{answer}“, uložená odpověď je „{problem["answer"]}“.',
            {'solver_answer': answer, 'stored_answer': problem['answer'], 'solution': reply.get('solution', '')})],
            output=output)
    except Exception as e:  # noqa: BLE001 - the contract: a check never raises
        return result('solve', [reason('error', f'{type(e).__name__}: {e}')], verdict='error')


# ---------------------------------------------------------------- what the student sees

def student_view(problem: dict) -> str:
    """The problem as plain text, with nothing the student does not see. Not checks.seen: the solver
    needs labelled sections without markup and the figure's panels written out as text."""
    parts = []
    fig = problem.get('figure') or {}
    if fig.get('text'):
        parts.append('Výchozí text:\n' + '\n'.join(plain(t) for t in fig['text']))
    if fig.get('panels'):
        parts.append(describe_figure(fig))
    parts.append('Zadání:\n' + plain(problem['statement']))
    if problem.get('answer_type') == 'choice':
        parts.append('Možnosti:\n' + '\n'.join(f'{LETTERS[i]}) {plain(o["text"])}'
                                               for i, o in enumerate(problem.get('options') or [])))
    return '\n\n'.join(parts)


def describe_figure(figure: dict) -> str:
    """A figure's data as plain Czech text, panel by panel (without its starting text)."""
    panels = figure.get('panels') or []
    lines = []
    for i, p in enumerate(panels, 1):
        head = f'Obrázek {i} z {len(panels)}' if len(panels) > 1 else 'Obrázek'
        if p.get('caption'):
            head += f' (popisek „{plain(p["caption"])}“)'
        lines.append(head + ': ' + _PANEL.get(p.get('kind'), _unknown)(p))
    if figure.get('illustrative'):
        lines.append('Obrázek je ilustrační: rozměry a úhly v kresbě neodpovídají popiskům.')
    return 'Popis obrázku:\n' + '\n'.join(lines)


def _n(x) -> str:
    """A number the Czech way: 3,5 and 12, not 3.5 and 12.0."""
    if x is None:
        return '?'
    x = round(float(x), 3)
    return (str(int(x)) if x == int(x) else f'{x:g}').replace('.', ',')


def _label(item: dict, key: str = 'label') -> str:
    return f' s popiskem „{plain(item[key])}“' if item.get(key) else ''


_FILLS = {'white': 'bílá', 'light': 'světle šedá', 'mid': 'šedá', 'dark': 'tmavě šedá', 'black': 'černá',
          'hatch': 'šrafovaná', 'dots': 'tečkovaná'}


def _fill(item: dict) -> str:
    f = _FILLS.get(item.get('fill') or 'none')
    return f', výplň {f}' if f else ''


def _geometry(p: dict) -> str:
    out = ['geometrický obrázek, souřadnice v cm, osa y nahoru' + (', pod obrázkem čtvercová síť s krokem 1 cm'
                                                                 if p.get('grid') else '') + '.']
    shown = {'label': 'písmeno', 'cross': 'křížek s písmenem', 'dot': 'tečka s písmenem', 'hidden': 'bez popisu'}
    pts = [f'{q["name"]} [{_n(q["x"])}; {_n(q["y"])}]' + (f' ({shown[q["show"]]})' if q.get('show') in
                                                         ('cross', 'dot', 'hidden') else '')
           for q in p.get('points', [])]
    if pts:
        out.append('Body: ' + ', '.join(pts) + '.')
    segs = []
    for s in p.get('segments', []):
        t = f'{s["from"]}{s["to"]}' + _label(s)
        if s.get('dashed'):
            t += ', čárkovaně'
        if s.get('ticks'):
            t += f', označena {s["ticks"]} čárkou' if s['ticks'] == 1 else f', označena {s["ticks"]} čárkami'
        segs.append(t)
    if segs:
        out.append('Úsečky: ' + '; '.join(segs) + '.')
    lines = [(f'{plain(l["name"])} ' if l.get('name') else '') + 'přes body ' + ', '.join(l['through'])
             for l in p.get('lines', [])]
    if lines:
        out.append('Přímky (prodloužené k okraji obrázku): ' + '; '.join(lines) + '.')
    polys = [''.join(g['points']) + _fill(g) for g in p.get('polygons', [])]
    if polys:
        out.append('Mnohoúhelníky: ' + '; '.join(polys) + '.')
    circles = [f'se středem {c["center"]} a poloměrem {_n(c["radius"])}' + (f' (název {plain(c["name"])})'
               if c.get('name') else '') + (', čárkovaně' if c.get('dashed') else '') + _fill(c)
               for c in p.get('circles', [])]
    if circles:
        out.append('Kružnice: ' + '; '.join(circles) + '.')
    arcs = [('výseč' if a.get('sector') else 'oblouk') + f' se středem {a["center"]}, poloměr {_n(a["radius"])}, '
            f'od {_n(a["start"])}° do {_n(a["end"])}° (proti směru hodinových ručiček od osy x)' + _fill(a)
            for a in p.get('arcs', [])]
    if arcs:
        out.append('Oblouky: ' + '; '.join(arcs) + '.')
    angles = [f'∠{a["from"]}{a["at"]}{a["to"]} (vrchol {a["at"]})' + (' pravý' if a.get('right') else '') + _label(a)
              for a in p.get('angles', [])]
    if angles:
        out.append('Vyznačené úhly: ' + '; '.join(angles) + '.')
    texts = [f'„{plain(t["text"])}“ u [{_n(t["x"])}; {_n(t["y"])}]' for t in p.get('texts', [])]
    if texts:
        out.append('Texty v obrázku: ' + '; '.join(texts) + '.')
    return ' '.join(out)


def _solid(p: dict) -> str:
    out = ['těleso ve volném rovnoběžném promítání (x doprava, y dozadu, z nahoru, v cm).']
    for b in p.get('bodies', []):
        shape, labels = b.get('shape'), b.get('labels') or {}
        at = f' umístěné v [{"; ".join(_n(v) for v in b["at"])}]' if b.get('at') else ''
        lab = lambda k: f' (popisek „{plain(labels[k])}“)' if labels.get(k) else ''  # noqa: E731
        if shape == 'kvadr':
            t = f'Kvádr{at}: délka {_n(b.get("a"))}{lab("a")}, hloubka {_n(b.get("b"))}{lab("b")}, výška {_n(b.get("c"))}{lab("c")}'
        elif shape == 'valec':
            t = f'Válec{at}: poloměr podstavy {_n(b.get("r"))}{lab("r")}, výška {_n(b.get("h"))}{lab("h")}'
        elif shape == 'hranol':
            base = ', '.join(f'[{_n(x)}; {_n(y)}]' for x, y in b.get('base', []))
            t = f'Hranol{at}: podstava s vrcholy {base} v rovině země, výška {_n(b.get("height"))}'
        elif shape == 'krychle':
            cubes = b.get('cubes', [])
            t = (f'Těleso z {len(cubes)} stejných krychliček{at}, polohy [x; y; z] počítané v krychličkách: '
                 + ', '.join(f'[{"; ".join(str(v) for v in c)}]' for c in cubes))
        else:
            t = f'Těleso {shape}{at}'
        if b.get('names'):
            t += ', vrcholy ' + ', '.join(b['names'])
        if b.get('edge_labels'):
            t += ', popisky hran: ' + '; '.join(f'{e["from"]}{e["to"]} „{plain(e["text"])}“' for e in b['edge_labels'])
        out.append(t + _fill(b) + '.')
    return ' '.join(out)


def _bars(p: dict) -> str:
    cats = p.get('categories', [])
    numbered = p.get('axis_values', True) is not False
    out = ['sloupcový graf' + (f', svislá osa „{plain(p["axis_label"])}“' if p.get('axis_label') else '')
           + (f', popis osy po {_n(p["axis_step"])}' if numbered and p.get('axis_step') else '')
           + ('' if numbered else ', svislá osa bez čísel (výšky sloupců jsou v jednotkách, které osa nepopisuje)')
           + '.']
    for s in p.get('series', []):
        vals = s.get('values', [])
        items = [f'{plain(cats[i]) if i < len(cats) else i + 1}: '
                 + ('sloupec zakrytý, údaj chybí' if v is None else _n(v)) for i, v in enumerate(vals)]
        out.append((f'Řada „{plain(s["name"])}“: ' if s.get('name') else 'Výšky sloupců: ') + '; '.join(items) + '.')
    return ' '.join(out)


def _pie(p: dict) -> str:
    slices = p.get('slices', [])
    total = sum(s.get('value', 0) for s in slices) or 1
    items = [f'„{plain(s["label"])}“ zabírá {_n(100 * s.get("value", 0) / total)} % kruhu'
             + (f', ve výseči text „{plain(s["text"])}“' if s.get('text') else ', ve výseči bez textu')
             for s in slices]
    return 'kruhový graf, výseče ve směru hodinových ručiček od 12 hodin: ' + '; '.join(items) + '.'


def _table(p: dict) -> str:
    rows = p.get('rows', [])
    h = p.get('header_rows', 0)
    body = '\n'.join('| ' + ' | '.join(plain(c) if c else ' ' for c in r) + ' |' for r in rows)
    note = f' (první {h} řádek je záhlaví)' if h == 1 else (f' (první {h} řádky jsou záhlaví)' if h else '')
    return f'tabulka{note}; „?“ nebo prázdná buňka je chybějící údaj:\n{body}'


def _axis(p: dict) -> str:
    out = [f'číselná osa od {_n(p.get("min"))} do {_n(p.get("max"))}'
           + (f' s dílky po {_n(p["step"])}' if p.get('step') else '') + '.']
    if p.get('numbers'):
        out.append('Pod osou popsaná čísla: ' + ', '.join(_n(v) for v in p['numbers']) + '.')
    if p.get('marks'):
        out.append('Nad osou body (žák čte jejich polohu z dílků): '
                   + ', '.join(f'{plain(m["name"])} na {_n(m["value"])}' for m in p['marks']) + '.')
    return ' '.join(out)


def _grid(p: dict) -> str:
    cells = [f'[{c["x"]}; {c["y"]}]' + (f' {_FILLS.get(c.get("fill"), "")}'.rstrip() if c.get('fill') else '')
             + (f' s textem „{plain(c["text"])}“' if c.get('text') else '') for c in p.get('cells', [])]
    return (f'čtvercová síť {p.get("cols", "?")} × {p.get("rows_count", "?")} polí (x zleva, y shora, od 0); '
            'vybarvená pole: ' + (', '.join(cells) or 'žádná') + '.')


def _unknown(p: dict) -> str:
    return f'obrázek druhu {p.get("kind")!r}.'


_PANEL = {'geometrie': _geometry, 'teleso': _solid, 'sloupcovy-graf': _bars, 'kruhovy-graf': _pie,
          'tabulka': _table, 'ciselna-osa': _axis, 'sit': _grid}
