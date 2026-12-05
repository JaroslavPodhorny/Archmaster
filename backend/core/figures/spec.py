"""The data a figure is made of: the JSON schema the AI fills in, and `normalize`, which tidies a figure
before it is drawn (points meant to lie on a circle or a line are put exactly on it).

A figure is one or more panels side by side. Every panel has a `kind`:

- geometrie: points (in cm, y up), segments, lines, polygons, circles, arcs and sectors, angle marks,
  optionally on a square grid. Plane figures, angle tasks, plans and nets.
- teleso: cuboids, prisms on a polygon base, cylinders and bodies of unit cubes (oblique projection).
- sloupcovy-graf, kruhovy-graf, tabulka, ciselna-osa: data, drawn exactly from the values.
- sit: a square grid with shaded cells.

Any segment, polygon, circle or angle may carry `emphasis`; a figure that has some is drawn with the rest
toned down, which is how an explanation points at one part of a figure (see `emphasize`).
"""
from __future__ import annotations

import copy
import math
import re

KINDS = ('geometrie', 'teleso', 'sloupcovy-graf', 'kruhovy-graf', 'tabulka', 'ciselna-osa', 'sit')


_NAME = {'type': 'string'}
_NUM = {'type': 'number'}
_FILL = {'type': 'string', 'enum': ['none', 'white', 'light', 'mid', 'dark', 'black', 'hatch', 'dots'],
         'description': 'Výplň jako v testech, jen odstíny šedi: none (průhledná), white, light (světle šedá), '
                        'mid (šedá), dark (tmavě šedá), black, hatch (šrafování), dots (tečkování).'}

PANEL_SCHEMA = {
    'type': 'object',
    'properties': {
        'kind': {'type': 'string', 'enum': ['geometrie', 'teleso', 'sloupcovy-graf', 'kruhovy-graf',
                                            'tabulka', 'ciselna-osa', 'sit']},
        'caption': {'type': 'string', 'description': 'Popisek pod panelem, např. „1. obrazec“ nebo „síť hranolu“.'},
        # geometrie
        'grid': {'type': 'boolean', 'description': 'geometrie: nakreslit pod obrazec čtvercovou síť s krokem 1.'},
        'points': {'type': 'array', 'description': 'geometrie: body v centimetrech, osa y nahoru.',
                   'items': {'type': 'object', 'properties': {
                       'name': _NAME, 'x': _NUM, 'y': _NUM,
                       'show': {'type': 'string', 'enum': ['label', 'cross', 'dot', 'hidden'],
                                'description': 'label: jen písmeno (vrchol), cross: křížek s písmenem (bod v rovině), '
                                               'dot: tečka s písmenem, hidden: pomocný bod bez popisu.'}},
                       'required': ['name', 'x', 'y']}},
        'segments': {'type': 'array', 'items': {'type': 'object', 'properties': {
            'from': _NAME, 'to': _NAME, 'dashed': {'type': 'boolean'},
            'label': {'type': 'string', 'description': 'Popisek u úsečky, např. „8 cm“ nebo „x“.'},
            'ticks': {'type': 'integer', 'description': 'Počet čárek vyznačujících shodné úsečky.'}, 'emphasis': {'type': 'boolean', 'description': 'Zvýraznit (pro vysvětlení řešení); jinak vynechat.'}},
            'required': ['from', 'to']}},
        'lines': {'type': 'array', 'description': 'geometrie: přímky přes dva body, prodloužené k okraji.',
                  'items': {'type': 'object', 'properties': {'through': {'type': 'array', 'items': _NAME},
                                                             'name': _NAME}, 'required': ['through']}},
        'polygons': {'type': 'array', 'items': {'type': 'object', 'properties': {
            'points': {'type': 'array', 'items': _NAME}, 'fill': _FILL, 'emphasis': {'type': 'boolean', 'description': 'Zvýraznit (pro vysvětlení řešení); jinak vynechat.'}}, 'required': ['points']}},
        'circles': {'type': 'array', 'description': 'geometrie: kružnice a kruhy. Body (i body na kružnici) zakresli jako points se show dot, ne jako malé kružnice.',
                    'items': {'type': 'object', 'properties': {
            'center': _NAME, 'radius': _NUM, 'fill': _FILL, 'dashed': {'type': 'boolean'}, 'name': _NAME, 'emphasis': {'type': 'boolean', 'description': 'Zvýraznit (pro vysvětlení řešení); jinak vynechat.'}},
            'required': ['center', 'radius']}},
        'arcs': {'type': 'array', 'description': 'geometrie: oblouk nebo výseč, úhly ve stupních proti směru hodinových ručiček od osy x.',
                 'items': {'type': 'object', 'properties': {
                     'center': _NAME, 'radius': _NUM, 'start': _NUM, 'end': _NUM,
                     'sector': {'type': 'boolean', 'description': 'true: výseč i s rameny.'}, 'fill': _FILL},
                     'required': ['center', 'radius', 'start', 'end']}},
        'angles': {'type': 'array', 'description': 'geometrie: vyznačený úhel (menší než 180°) s vrcholem at mezi rameny k bodům from a to.',
                   'items': {'type': 'object', 'properties': {
                       'at': _NAME, 'from': _NAME, 'to': _NAME, 'label': {'type': 'string'},
                       'right': {'type': 'boolean', 'description': 'pravý úhel.'}, 'emphasis': {'type': 'boolean', 'description': 'Zvýraznit (pro vysvětlení řešení); jinak vynechat.'}},
                       'required': ['at', 'from', 'to']}},
        'texts': {'type': 'array', 'items': {'type': 'object', 'properties': {
            'x': _NUM, 'y': _NUM, 'text': {'type': 'string'}}, 'required': ['x', 'y', 'text']}},
        # teleso
        'bodies': {'type': 'array', 'description': 'teleso: x doprava, y dozadu, z nahoru, v centimetrech.',
                   'items': {'type': 'object', 'properties': {
                       'shape': {'type': 'string', 'enum': ['kvadr', 'hranol', 'valec', 'krychle']},
                       'at': {'type': 'array', 'items': _NUM, 'description': '[x, y, z] umístění, výchozí [0, 0, 0].'},
                       'a': {**_NUM, 'description': 'kvadr: délka (osa x).'},
                       'b': {**_NUM, 'description': 'kvadr: hloubka (osa y).'},
                       'c': {**_NUM, 'description': 'kvadr: výška (osa z).'},
                       'base': {'type': 'array', 'items': {'type': 'array', 'items': _NUM},
                                'description': 'hranol: konvexní podstava [[x, y], ...] v rovině země.'},
                       'height': _NUM,
                       'names': {'type': 'array', 'items': _NAME,
                                 'description': 'Jména vrcholů: kvadr ABCDEFGH (dolní ABCD zepředu vlevo proti směru, horní EFGH), '
                                                'hranol nejdřív dolní podstava, pak horní.'},
                       'r': _NUM, 'h': _NUM,
                       'cubes': {'type': 'array', 'items': {'type': 'array', 'items': {'type': 'integer'}},
                                 'description': 'krychle: polohy jednotkových krychliček [x, y, z].'},
                       'fill': _FILL,
                       'edge_labels': {'type': 'array', 'items': {'type': 'object', 'properties': {
                           'from': _NAME, 'to': _NAME, 'text': {'type': 'string'}}, 'required': ['from', 'to', 'text']}},
                       'labels': {'type': 'object', 'description': 'Popisky rozměrů: kvadr a, b, c; valec r, h.',
                                  'properties': {'a': {'type': 'string'}, 'b': {'type': 'string'}, 'c': {'type': 'string'},
                                                 'r': {'type': 'string'}, 'h': {'type': 'string'}}}},
                       'required': ['shape']}},
        # grafy, tabulka, osa, sit
        'categories': {'type': 'array', 'items': {'type': 'string'}, 'description': 'sloupcovy-graf: popisky sloupců.'},
        'series': {'type': 'array', 'description': 'sloupcovy-graf: řady; null = údaj chybí (zakrytý).',
                   'items': {'type': 'object', 'properties': {
                       'name': _NAME, 'values': {'type': 'array', 'items': {'type': ['number', 'null']}}},
                       'required': ['values']}},
        'axis_label': {'type': 'string'},
        'axis_step': {**_NUM, 'description': 'sloupcovy-graf: krok popisu svislé osy.'},
        'axis_values': {'type': 'boolean', 'description': 'sloupcovy-graf: false = osa bez čísel (údaje se musí vyvodit).'},
        'slices': {'type': 'array', 'description': 'kruhovy-graf: výseče ve směru hodinových ručiček od 12 hodin.',
                   'items': {'type': 'object', 'properties': {
                       'label': {'type': 'string', 'description': 'Položka legendy.'}, 'value': _NUM,
                       'text': {'type': 'string', 'description': 'Text ve výseči, např. „25 %“, „60°“, nebo prázdný.'}},
                       'required': ['label', 'value']}},
        'rows': {'type': 'array', 'items': {'type': 'array', 'items': {'type': 'string'}},
                 'description': 'tabulka: řádky buněk; „?“ nebo prázdná buňka pro chybějící údaj.'},
        'header_rows': {'type': 'integer'}, 'header_cols': {'type': 'integer'},
        'min': _NUM, 'max': _NUM, 'step': _NUM,
        'numbers': {'type': 'array', 'items': _NUM, 'description': 'ciselna-osa: čísla popsaná pod osou.'},
        'marks': {'type': 'array', 'description': 'ciselna-osa: pojmenované body nad osou.',
                  'items': {'type': 'object', 'properties': {'name': _NAME, 'value': _NUM}, 'required': ['name', 'value']}},
        'cols': {'type': 'integer'}, 'rows_count': {'type': 'integer'},
        'cells': {'type': 'array', 'description': 'sit: vybarvená pole, x zleva, y shora, od 0.',
                  'items': {'type': 'object', 'properties': {'x': {'type': 'integer'}, 'y': {'type': 'integer'},
                                                             'fill': _FILL, 'text': {'type': 'string'}},
                            'required': ['x', 'y']}},
    },
    'required': ['kind'],
}

FIGURE_SCHEMA = {
    'type': 'object',
    'description': 'Obrázek k úloze, popsaný daty; nakreslí ho program.',
    'properties': {
        'text': {'type': 'array', 'items': {'type': 'string'},
                 'description': 'Výchozí text v rámečku s obrázkem, jako v testu: krátké odstavce o tom, co obrázek '
                                'ukazuje a co je dáno („Přímky *p* a *q* jsou rovnoběžné.“). Názvy bodů, přímek a '
                                'proměnných mezi hvězdičkami (*ABC*, *x*), slovo, které žák nesmí přehlédnout, '
                                '**tučně**. Bez otázky; ta patří do zadání. Prázdné, když obrázek mluví sám za sebe.'},
        'panels': {'type': 'array', 'items': PANEL_SCHEMA, 'description': 'Jeden nebo více obrázků vedle sebe.'},
        'illustrative': {'type': 'boolean',
                         'description': 'true: obrázek je jen ilustrační, rozměry a úhly v něm neodpovídají popiskům '
                                        '(pod obrázek se připíše „obrázek je ilustrační“). Jinak musí čísla v obrázku sedět.'},
    },
    'required': ['panels'],
}


def has_figure(problem: dict) -> bool:
    return bool((problem.get('figure') or {}).get('panels'))


# ---------------------------------------------------------------- normalize

def normalize(figure: dict) -> dict:
    """A copy of the figure, tidied for drawing: a point that lies on a circle or on a segment, line or side
    up to a small rounding error (the AI writes 2.598 for 3·sin 60°) is moved exactly onto it."""
    fig = copy.deepcopy(figure)
    for p in fig.get('panels', []):
        if p.get('kind') == 'geometrie':
            _snap(p)
    return fig


def _snap(p: dict) -> None:
    pts = {q['name']: q for q in p.get('points', []) if 'name' in q}
    circles = [(pts[c['center']], c['radius']) for c in p.get('circles', []) + p.get('arcs', [])
               if c.get('center') in pts and c.get('radius', 0) > 0]
    pairs = [(s.get('from'), s.get('to'), True) for s in p.get('segments', [])]
    pairs += [(l['through'][0], l['through'][1], False) for l in p.get('lines', []) if len(l.get('through', [])) >= 2]
    for g in p.get('polygons', []):
        ns = g.get('points', [])
        pairs += [(ns[i], ns[(i + 1) % len(ns)], True) for i in range(len(ns))]
    pairs = [(pts[a], pts[b], bounded) for a, b, bounded in pairs if a in pts and b in pts and a != b]
    for _ in range(2):
        for name, q in pts.items():
            for c, r in circles:
                if q is c:
                    continue
                dx, dy = q['x'] - c['x'], q['y'] - c['y']
                d = math.hypot(dx, dy)
                if d > 0 and abs(d - r) <= max(0.015 * r, 0.01):
                    q['x'], q['y'] = c['x'] + dx * r / d, c['y'] + dy * r / d
            for a, b, bounded in pairs:
                if q is a or q is b:
                    continue
                ux, uy = b['x'] - a['x'], b['y'] - a['y']
                L2 = ux * ux + uy * uy
                t = ((q['x'] - a['x']) * ux + (q['y'] - a['y']) * uy) / L2
                if bounded and not (0 < t < 1):
                    continue
                px, py = a['x'] + t * ux, a['y'] + t * uy
                if math.hypot(q['x'] - px, q['y'] - py) <= 0.01 * math.sqrt(L2):
                    q['x'], q['y'] = px, py


# ---------------------------------------------------------------- emphasis

def emphasize(figure: dict, refs: list[str]) -> dict:
    """A copy of the figure with some of its parts emphasised, for an explanation: 'AB' a segment (or a
    side of a polygon, drawn over it), 'ABC' a polygon, '∠ABC' or '∠B' the angle at B, 'k' a circle by name."""
    fig = copy.deepcopy(figure)
    for p in fig.get('panels', []):
        if p.get('kind') != 'geometrie':
            continue
        for ref in refs:
            ref = ref.strip()
            if ref.startswith('∠'):
                body = ref[1:]
                at = body[1] if len(body) == 3 else body
                for a in p.get('angles', []):
                    if a.get('at') == at and (len(body) != 3 or {a.get('from'), a.get('to')} == {body[0], body[2]}):
                        a['emphasis'] = True
                continue
            names = re.findall(r"[A-Z][0-9]*'?", ref)
            if len(names) == 2:
                hit = False
                for s in p.get('segments', []):
                    if {s.get('from'), s.get('to')} == set(names):
                        s['emphasis'] = hit = True
                if not hit:
                    p.setdefault('segments', []).append({'from': names[0], 'to': names[1], 'emphasis': True})
            elif len(names) >= 3:
                for g in p.get('polygons', []):
                    if set(g.get('points', [])) == set(names):
                        g['emphasis'] = True
            for c in p.get('circles', []):
                if c.get('name') == ref:
                    c['emphasis'] = True
    return fig
