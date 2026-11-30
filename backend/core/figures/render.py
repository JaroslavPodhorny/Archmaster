"""Draws a figure: lays out its panels for a context and writes one SVG in a style."""
from __future__ import annotations

import hashlib
import json

from . import charts, plane, solids
from .canvas import Canvas
from .spec import normalize
from .design import Params, derive

_DRAW = {'geometrie': plane.draw, 'teleso': solids.draw, 'sloupcovy-graf': charts.bars, 'kruhovy-graf': charts.pie,
         'tabulka': charts.table, 'ciselna-osa': charts.number_line, 'sit': charts.grid}


MIN_PANEL = 5     # em: the least room a panel of a several-panel figure gets before the panels wrap


def _pad(cv: Canvas) -> tuple[float, float]:
    """Room around a geometry or body panel for the labels outside it: wider at the sides, where a label
    like '12 cm' runs out horizontally."""
    return cv.tk.label * 3.25, cv.tk.label * 2.0     # 13 u at the sides, 8 u above and below


def _fit(box, pad, target, unit_max=1e9) -> tuple[float, float]:
    """Panel size for content of this extent: scaled to the target box whatever its units, so figures come
    out alike in size and their lines and labels in proportion."""
    x0, x1, y0, y1 = box
    px, py = pad
    k = min(target[0] / max(x1 - x0, 1e-6), target[1] / max(y1 - y0, 1e-6), unit_max)
    return max((x1 - x0) * k + 2 * px, 4 * px), max((y1 - y0) * k + 2 * py, 3 * py)


def _size(cv: Canvas, p: dict, target) -> tuple[float, float]:
    f, pad, kind = charts.scale(cv), _pad(cv), p['kind']
    if kind == 'geometrie':
        box = plane.extent(p)[1]
        return _fit(box, pad, target) if box else (4 * pad[0], 3 * pad[1])
    if kind == 'teleso':
        box = solids.extent(p)
        cube = cv.tk.label * 3.3 if solids.has_cubes(p) else 1e9     # a lone stack of cubes is not blown up
        return _fit(box, pad, target, cube) if box else (4 * pad[0], 3 * pad[1])
    if kind == 'tabulka':
        rows = p.get('rows') or [['']]
        return sum(charts.table_widths(cv, rows)) + 8 * f, charts.row_height(cv) * len(rows) + 8 * f
    if kind == 'sit':
        _, gw, gh = charts.grid_size(cv, p)
        return gw + 20 * f, gh + 20 * f
    w, h = {'sloupcovy-graf': (480 * f, 250 * f), 'kruhovy-graf': (380 * f, 220 * f), 'ciselna-osa': (480 * f, 84 * f)}[kind]
    w = min(w, cv.tk.budget)    # a chart narrows to the room it has; its text keeps its size
    if kind in ('sloupcovy-graf', 'kruhovy-graf') and charts.legend_below(cv, p, w):
        h += charts.legend_height(cv, p, w)
    return w, h


def render(figure: dict, params: Params | None = None) -> str:
    """One SVG of the figure, drawn with the given parameters (design.Params): label size, room, units,
    weight, fonts, colours, conventions. The SVG is meant to be shown at its own size, never scaled."""
    params = params or Params()
    tk = derive(params)
    fig = normalize(figure)
    panels = [p for p in fig.get('panels', []) if p.get('kind') in _DRAW]
    key = json.dumps([figure, repr(params)], sort_keys=True, ensure_ascii=False, default=str)
    cv = Canvas(tk, 'f' + hashlib.md5(key.encode()).hexdigest()[:8])
    f, pad = charts.scale(cv), _pad(cv)
    em = tk.label
    gap, cap = em * 2.25, em * 1.75     # 9 u between panels, captions 7 u high
    n = max(len(panels), 1)
    # Panels share the width; when each would get less than MIN_PANEL em, they wrap into rows instead
    # of shrinking into stamps.
    cols = n
    while cols > 1 and (tk.budget - gap * (cols - 1)) / cols - 2 * pad[0] < MIN_PANEL * em:
        cols -= 1
    each = (tk.budget - gap * (cols - 1)) / cols - 2 * pad[0]
    # a panel of a several-panel figure is a part of it: at most 60 % of a lone figure, whatever the room
    share = 1.0 if n == 1 else 0.6
    target = (min(tk.target[0] * share, each), tk.target[1] * share)
    sizes = [_size(cv, p, target) for p in panels]
    rows = [list(range(i, min(i + cols, len(panels)))) for i in range(0, len(panels), cols)]
    row_h = [max(sizes[i][1] for i in r) for r in rows]
    row_w = [sum(sizes[i][0] for i in r) + gap * (len(r) - 1) for r in rows]
    has_cap = any(p.get('caption') for p in panels)
    width = max(row_w + [0])
    y0 = 0.0
    for r, rh, rw in zip(rows, row_h, row_w):
        x = (width - rw) / 2
        for i in r:
            p, (w, h) = panels[i], sizes[i]
            y = y0 + (rh - h) / 2
            cv.begin_panel(x, y, w, h)
            if p['kind'] in ('geometrie', 'teleso'):
                _DRAW[p['kind']](cv, p, x, y, w, h, pad)
            else:
                _DRAW[p['kind']](cv, p, x, y, w, h)
            cv.place_labels()
            if p.get('caption'):
                cv.text(x + w / 2, y0 + rh + cap / 2, p['caption'], role='small',
                        color='ink' if tk.outline_data else 'muted', halo=False)
            x += w + gap
        y0 += rh + (cap if has_cap else 0) + (em if r is not rows[-1] else 0)
    height = y0 + (cap if fig.get('illustrative') else 0)
    if fig.get('illustrative'):
        cv.text(width / 2, height - cap / 2, '(obrázek je ilustrační)', role='small',
                color='ink' if tk.outline_data else 'muted', halo=False)
    u = 'pt' if tk.unit == 'pt' else ''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.1f} {height:.1f}" '
            f'width="{width:.1f}{u}" height="{height:.1f}{u}" role="img" aria-label="Obrázek k úloze" overflow="visible">'
            + cv.defs() + ''.join(cv.parts) + '</svg>')
