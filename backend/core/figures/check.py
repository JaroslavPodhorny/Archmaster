"""Checks a figure against itself: names that point nowhere, data that do not fit, and, unless the figure
is marked illustrative, labels the drawing contradicts (a side labelled 8 cm drawn to another scale than
its neighbours, an angle labelled 40° that is not, a right-angle mark on an angle that is not right)."""
from __future__ import annotations

import math
import re
from typing import Iterable

from .spec import KINDS, has_figure

_LEN = re.compile(r'^\s*(\d+(?:[.,]\d+)?)\s*(mm|cm|dm|m|km)?\s*$')
_DEG = re.compile(r'^\s*(\d+(?:[.,]\d+)?)\s*°\s*$')
_UNIT = {'mm': 0.1, 'cm': 1, 'dm': 10, 'm': 100, 'km': 100000, None: 1}


def _angle_at(v, f, t) -> float:
    a1 = math.atan2(f[1] - v[1], f[0] - v[0])
    a2 = math.atan2(t[1] - v[1], t[0] - v[0])
    d = math.degrees(a2 - a1) % 360
    return min(d, 360 - d)


def check(figure: dict) -> list[str]:
    """What is wrong with a figure: names that point nowhere, data that do not fit, and, unless it is
    marked illustrative, labels the drawing contradicts. An empty list means it is fine."""
    issues: list[str] = []
    strict = not figure.get('illustrative')
    for n, p in enumerate(figure.get('panels', []), 1):
        where = f'panel {n} ({p.get("kind")})'
        kind = p.get('kind')
        if kind not in KINDS:
            issues.append(f'{where}: neznámý druh obrázku')
            continue
        if kind == 'geometrie':
            pts = {q['name']: (q['x'], q['y']) for q in p.get('points', [])}
            used = [(s.get('from'), s.get('to')) for s in p.get('segments', [])]
            refs = [x for s in used for x in s] + [x for l in p.get('lines', []) for x in l.get('through', [])] + \
                   [x for g in p.get('polygons', []) for x in g.get('points', [])] + \
                   [c.get('center') for c in p.get('circles', []) + p.get('arcs', [])] + \
                   [x for a in p.get('angles', []) for x in (a.get('at'), a.get('from'), a.get('to'))]
            missing = sorted({r for r in refs if r not in pts})
            if missing:
                issues.append(f'{where}: chybí body {", ".join(map(str, missing))}')
                continue
            for l in p.get('lines', []):
                if len(l.get('through', [])) < 2:
                    issues.append(f'{where}: přímka potřebuje dva body')
            if not strict:
                continue
            ratios = []
            for s in p.get('segments', []):
                m = _LEN.match(s.get('label') or '')
                if m:
                    value = float(m.group(1).replace(',', '.')) * _UNIT[m.group(2)]
                    length = math.dist(pts[s['from']], pts[s['to']])
                    if length > 0:
                        ratios.append((value / length, f'{s["from"]}{s["to"]} = {s["label"]}', length))
            if ratios:
                base = ratios[0][0]
                for r, what, length in ratios[1:]:
                    if abs(r / base - 1) > 0.06:
                        issues.append(f'{where}: úsečka {what} má v obrázku délku {length:.2f}, '
                                      f'což nesedí s měřítkem ostatních popisků')
            for a in p.get('angles', []):
                actual = _angle_at(pts[a['at']], pts[a['from']], pts[a['to']])
                if a.get('right') and abs(actual - 90) > 1.5:
                    issues.append(f'{where}: úhel {a["from"]}{a["at"]}{a["to"]} je označen jako pravý, ale má {actual:.1f}°')
                m = _DEG.match(a.get('label') or '')
                if m and abs(actual - float(m.group(1).replace(',', '.'))) > 3:
                    issues.append(f'{where}: úhel {a["from"]}{a["at"]}{a["to"]} má popisek {a["label"]}, '
                                  f'ale v obrázku má {actual:.1f}°')
        elif kind == 'teleso':
            for b in p.get('bodies', []):
                lab = b.get('labels') or {}
                pairs = []
                if b.get('shape') == 'kvadr':
                    pairs = [(lab.get(k), b.get(k)) for k in 'abc']
                elif b.get('shape') == 'valec':
                    pairs = [(lab.get('r'), b.get('r')), (lab.get('h'), b.get('h'))]
                if b.get('shape') == 'hranol' and len(b.get('base') or []) < 3:
                    issues.append(f'{where}: hranol potřebuje podstavu aspoň se třemi vrcholy')
                ratios = []
                for text, size in pairs:
                    m = _LEN.match(text or '')
                    if m and size:
                        ratios.append(float(m.group(1).replace(',', '.')) * _UNIT[m.group(2)] / size)
                if strict and ratios and max(ratios) / min(ratios) > 1.06:
                    issues.append(f'{where}: rozměry tělesa v obrázku nesedí s jeho popisky')
        elif kind == 'sloupcovy-graf':
            n_cat = len(p.get('categories', []))
            for s in p.get('series', []):
                if len(s.get('values', [])) != n_cat:
                    issues.append(f'{where}: řada {s.get("name", "")} má {len(s.get("values", []))} hodnot, sloupců je {n_cat}')
        elif kind == 'kruhovy-graf':
            if sum(s.get('value', 0) for s in p.get('slices', [])) <= 0:
                issues.append(f'{where}: výseče nemají kladné hodnoty')
            if strict:
                total = sum(s.get('value', 0) for s in p.get('slices', []))
                for s in p.get('slices', []):
                    m = re.match(r'^\s*(\d+(?:[.,]\d+)?)\s*%\s*$', s.get('text') or '')
                    if m and total and abs(float(m.group(1).replace(',', '.')) - 100 * s['value'] / total) > 0.6:
                        issues.append(f'{where}: výseč {s["label"]} má popisek {s["text"]}, ale je to '
                                      f'{100 * s["value"] / total:.1f} % kruhu')
        elif kind == 'ciselna-osa':
            if p.get('step', 1) <= 0 or p.get('max', 1) <= p.get('min', 0):
                issues.append(f'{where}: osa potřebuje min < max a kladný krok')
    return issues


def all_issues(problems: Iterable[dict]) -> dict[int, list[str]]:
    """Issues per problem number (from 1), only problems that have some."""
    out = {}
    for i, p in enumerate(problems, 1):
        if has_figure(p):
            found = check(p['figure'])
            if found:
                out[i] = found
    return out
