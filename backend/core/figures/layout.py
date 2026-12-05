"""How the parts of a figure are arranged: a few blocks that measure themselves for a width and draw.

Every block answers two questions, so blocks nest and new parts need no change to the others:

    size(cv, width) -> (w, h)       how much room it takes when it may use `width` (w <= width)
    draw(cv, x, y, width)           draw itself with its top left at (x, y) in that room

The blocks:

    Art         the drawn panels (geometry, bodies, charts…), wrapped into rows when narrow
    Paragraphs  running text (the starting text, a note), wrapped to the width
    Column      blocks one under another
    Beside      text and a drawing: side by side when both fit, else the text above (rule 10)
    Frame       a box around a block, as the tests put one around their figures

`render` composes them from the figure's data; another part (a legend, a scale bar, a question
number) is one more block, placed in that composition.
"""
from __future__ import annotations

from contextlib import contextmanager

from . import charts, plane, solids
from .canvas import Canvas
from .design import IDEAL_W, SIDE_ROOM, within
from .text import Sizes, line_width, paragraph, tspans, wrap

MIN_PANEL = 5       # em: the least room a panel of a several-panel figure gets before the panels wrap
MEASURE = 34        # em: the longest line of running text
MIN_TEXT = 16       # em: the narrowest text column beside a drawing
BESIDE_SCALE = 0.75     # a drawing beside text keeps at least this share of its ideal size


class Block:
    def size(self, cv: Canvas, width: float) -> tuple[float, float]:
        raise NotImplementedError

    def draw(self, cv: Canvas, x: float, y: float, width: float) -> None:
        raise NotImplementedError

    def empty(self) -> bool:
        return False


@contextmanager
def _room(cv: Canvas, width: float):
    """Within this, the drawing code sees only `width` of room (rule 9 for that room)."""
    saved = cv.tk
    cv.tk = within(saved, width)
    try:
        yield
    finally:
        cv.tk = saved


# ---------------------------------------------------------------- the drawing

_DRAW = {'geometrie': plane.draw, 'teleso': solids.draw, 'sloupcovy-graf': charts.bars, 'kruhovy-graf': charts.pie,
         'tabulka': charts.table, 'ciselna-osa': charts.number_line, 'sit': charts.grid}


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


def _panel_size(cv: Canvas, p: dict, target) -> tuple[float, float]:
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


class Art(Block):
    """The panels of a figure. They share the width; when each would get less than MIN_PANEL em they wrap
    into rows instead of shrinking into stamps. A panel of a several-panel figure is a part of it: at most
    60 % of a lone figure, whatever the room."""

    def __init__(self, panels: list[dict]):
        self.panels = [p for p in panels if p.get('kind') in _DRAW]

    def empty(self) -> bool:
        return not self.panels

    def _plan(self, cv: Canvas):
        tk, pad, em = cv.tk, _pad(cv), cv.tk.label
        gap, cap = em * 2.25, em * 1.75     # 9 u between panels, captions 7 u high
        n = max(len(self.panels), 1)
        cols = n
        while cols > 1 and (tk.budget - gap * (cols - 1)) / cols - 2 * pad[0] < MIN_PANEL * em:
            cols -= 1
        each = (tk.budget - gap * (cols - 1)) / cols - 2 * pad[0]
        share = 1.0 if n == 1 else 0.6
        target = (min(tk.target[0] * share, each), tk.target[1] * share)
        sizes = [_panel_size(cv, p, target) for p in self.panels]
        # rows by the panels' real widths (a chart or table keeps its own), at most `cols` to a row
        rows: list[list[int]] = []
        used = 0.0
        for i, (w, _) in enumerate(sizes):
            if rows and len(rows[-1]) < cols and used + gap + w <= tk.budget + 0.5:
                rows[-1].append(i)
                used += gap + w
            else:
                rows.append([i])
                used = w
        row_h = [max(sizes[i][1] for i in r) for r in rows]
        row_w = [sum(sizes[i][0] for i in r) + gap * (len(r) - 1) for r in rows]
        cap_h = cap if any(p.get('caption') for p in self.panels) else 0
        height = sum(row_h) + cap_h * len(rows) + em * (len(rows) - 1)
        return sizes, rows, row_h, row_w, gap, cap_h, max(row_w + [0]), height

    def size(self, cv, width):
        with _room(cv, width):
            *_, w, h = self._plan(cv)
        return w, h

    def draw(self, cv, x, y, width):
        with _room(cv, width):
            sizes, rows, row_h, row_w, gap, cap_h, w_all, _ = self._plan(cv)
            pad, tk = _pad(cv), cv.tk
            x0 = x + (width - w_all) / 2
            y0 = y
            for r, rh, rw in zip(rows, row_h, row_w):
                px = x0 + (w_all - rw) / 2
                for i in r:
                    p, (w, h) = self.panels[i], sizes[i]
                    py = y0 + (rh - h) / 2
                    cv.begin_panel(px, py, w, h)
                    if p['kind'] in ('geometrie', 'teleso'):
                        _DRAW[p['kind']](cv, p, px, py, w, h, pad)
                    else:
                        _DRAW[p['kind']](cv, p, px, py, w, h)
                    cv.place_labels()
                    if p.get('caption'):
                        cv.text(px + w / 2, y0 + rh + cap_h / 2, p['caption'], role='small',
                                color='ink' if tk.outline_data else 'muted', halo=False)
                    px += w + gap
                y0 += rh + cap_h + tk.label


# ---------------------------------------------------------------- text

class Paragraphs(Block):
    """Running text. Each item is a string in the markup of `text.paragraph`, or {'text', 'style'} with
    style 'body' (the default) or 'note' (smaller, grey: a remark such as „obrázek je ilustrační“)."""

    def __init__(self, items: list, align: str = 'start'):
        self.items = [i if isinstance(i, dict) else {'text': i} for i in items or []]
        self.items = [i for i in self.items if str(i.get('text') or '').strip()]
        self.align = align

    def empty(self) -> bool:
        return not self.items

    @staticmethod
    def _style(cv: Canvas, style: str):
        tk = cv.tk
        size = tk.small if style == 'note' else tk.label
        name = size * tk.name / tk.label
        color = cv.color('ink' if style != 'note' or tk.outline_data else 'muted')
        return Sizes(size, name, size * 0.278 * 1.07), color

    def _lines(self, cv: Canvas, width: float):
        width = min(width, MEASURE * cv.tk.label)
        out = []
        for item in self.items:
            sizes, color = self._style(cv, item.get('style', 'body'))
            out.append((sizes, color, wrap(paragraph(item['text']), width, sizes)))
        return out

    def _height(self, cv, lines) -> float:
        tk = cv.tk
        gap = tk.label * 0.5    # 2 u between paragraphs
        return sum(len(ls) * tk.leading * s.size / tk.label for s, _, ls in lines) + gap * (len(lines) - 1)

    def size(self, cv, width):
        lines = self._lines(cv, width)
        w = max((line_width(line, s) for s, _, ls in lines for line in ls), default=0)
        return min(w, width), self._height(cv, lines)

    def draw(self, cv, x, y, width):
        tk = cv.tk
        for sizes, color, lines in self._lines(cv, width):
            lead = tk.leading * sizes.size / tk.label
            fonts = {'name': f'font-family:{tk.name_font};font-style:italic;font-size:{sizes.name_size:.2f}px',
                     'bold': 'font-weight:600', 'text': ''}
            for line in lines:
                if self.align == 'center':
                    lx, anchor = x + width / 2, 'middle'
                else:
                    lx, anchor = x, 'start'
                cv.parts.append(
                    f'<text x="{lx:.2f}" y="{y + lead / 2:.2f}" text-anchor="{anchor}" dominant-baseline="central" '
                    f'style="font-family:{tk.font};font-size:{sizes.size:.2f}px;font-weight:400;fill:{color}">'
                    f'{tspans(line, fonts)}</text>')
                y += lead
            y += tk.label * 0.5


# ---------------------------------------------------------------- arrangement

class Column(Block):
    """Blocks one under another, `gap` em apart. Each child places itself in the column's width (a drawing
    centres itself, text starts at the left unless it is centred)."""

    def __init__(self, children: list[Block], gap: float = 0.0):
        self.children = [c for c in children if not c.empty()]
        self.gap = gap

    def empty(self) -> bool:
        return not self.children

    def size(self, cv, width):
        sizes = [c.size(cv, width) for c in self.children]
        gap = self.gap * cv.tk.label * max(len(sizes) - 1, 0)
        return max((w for w, _ in sizes), default=0), sum(h for _, h in sizes) + gap

    def draw(self, cv, x, y, width):
        for c in self.children:
            c.draw(cv, x, y, width)
            y += c.size(cv, width)[1] + self.gap * cv.tk.label


class Beside(Block):
    """Text and a drawing (rule 10). Side by side, the text on the left, when the drawing keeps at least
    BESIDE_SCALE of its ideal size next to a text column of MIN_TEXT em and the text is not much taller
    than the drawing; otherwise the text above, as the tests do with wide charts and tables."""

    def __init__(self, text: Block, art: Block):
        self.text, self.art = text, art

    def empty(self) -> bool:
        return self.text.empty() and self.art.empty()

    def _plan(self, cv: Canvas, width: float):
        em = cv.tk.label
        gap = em        # 4 u: the drawing's own margin adds the rest
        if self.text.empty() or self.art.empty():
            return 'alone', None
        # beside text a drawing gets at most the room of its ideal size: the rest goes to the text
        ideal = min(width, (IDEAL_W + SIDE_ROOM) * cv.tk.text)
        room = min(width - gap - MIN_TEXT * em, ideal)
        if room > 0:
            rw, rh = self.art.size(cv, ideal)
            aw, ah = self.art.size(cv, room)
            if aw <= room + 0.5 and aw * ah >= BESIDE_SCALE ** 2 * rw * rh:
                tw = width - gap - aw
                text_w, th = self.text.size(cv, tw)
                if th <= 1.6 * ah + 2 * em:
                    return 'side', (gap, room, text_w, aw, ah, th)
        return 'stack', None

    def size(self, cv, width):
        mode, plan = self._plan(cv, width)
        if mode == 'alone':
            only = self.art if self.text.empty() else self.text
            return only.size(cv, width)
        if mode == 'side':
            gap, room, text_w, aw, ah, th = plan
            return text_w + gap + aw, max(ah, th)
        tw, th = self.text.size(cv, width)
        aw, ah = self.art.size(cv, width)
        return max(tw, aw), th + ah + cv.tk.label * 0.5

    def draw(self, cv, x, y, width):
        mode, plan = self._plan(cv, width)
        if mode == 'alone':
            (self.art if self.text.empty() else self.text).draw(cv, x, y, width)
        elif mode == 'side':
            gap, room, text_w, aw, ah, th = plan
            self.text.draw(cv, x, y, width - gap - aw)     # the width it was wrapped to
            # The drawing keeps the room it was measured in (and centres itself there); that room is moved
            # so the drawing sits in the middle of what the text leaves, and level with a taller text.
            left = x + text_w + gap
            avail = x + width - left
            self.art.draw(cv, left + (avail - room) / 2, y + max(0.0, (th - ah) / 2), room)
        else:
            _, th = self.text.size(cv, width)
            self.text.draw(cv, x, y, width)
            self.art.draw(cv, x, y + th + cv.tk.label * 0.5, width)


class Frame(Block):
    """A box around a block, filling the room it is given, as the tests frame their figures and texts."""

    def __init__(self, child: Block):
        self.child = child

    def empty(self) -> bool:
        return self.child.empty()

    def size(self, cv, width):
        pad = cv.tk.frame_pad
        _, h = self.child.size(cv, width - 2 * pad)
        return width, h + 2 * pad

    def draw(self, cv, x, y, width):
        tk = cv.tk
        pad = tk.frame_pad
        _, h = self.size(cv, width)
        inset = tk.thin / 2     # the stroke stays inside the room
        cv.rect(x + inset, y + inset, width - 2 * inset, h - 2 * inset, r=tk.frame_corner,
                stroke='ink' if tk.frame == 'rule' else 'grid', width='thin', fill=None)
        self.child.draw(cv, x + pad, y + pad, width - 2 * pad)
