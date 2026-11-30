"""Writes SVG for the drawing code, in the units and colours of a style's Tokens.

The drawing code says what a mark is (an outline, a thin arc, a grid line, a label, a point name), not
how it looks; the canvas turns that into attributes. It also remembers every stroke drawn in a panel, so
labels can be placed where they hit nothing: a label is given a few candidate positions in order of
preference, and `place_labels` picks for each the first that clears the strokes, the other labels and
the panel's edge, or else the least bad.
"""
from __future__ import annotations

import math
from html import escape

from .design import Tokens

Point = tuple[float, float]


def text_size(s: str, size: float) -> tuple[float, float]:
    """Rough width and height of a label: enough to keep it clear of what is around it."""
    w = sum(0.68 if c.isupper() else 0.3 if c in ' ,.:;' else 0.6 if c.isdigit() else 0.57 for c in s) * size
    return w, 0.78 * size


class Canvas:
    def __init__(self, tk: Tokens, fig_id: str):
        self.tk = tk
        self.id = fig_id
        self.parts: list[str] = []
        self._pending: list[tuple] = []
        self._strokes: list[tuple[Point, Point]] = []
        self._boxes: list[tuple[float, float, float, float]] = []
        self._bounds = (0.0, 0.0, 1e9, 1e9)
        self.uses_pattern = False

    # ---- panels

    def begin_panel(self, x: float, y: float, w: float, h: float) -> None:
        """Strokes and labels of one panel are placed against each other only."""
        self.place_labels()
        self._strokes, self._boxes = [], []
        self._bounds = (x, y, x + w, y + h)

    # ---- paint

    def color(self, name: str | None) -> str:
        if not name or name == 'none':
            return 'none'
        if name in ('hatch', 'dots'):
            self.uses_pattern = True
            return f'url(#{self.id}-{name})'
        if name == 'white':
            name = 'page'
        if name == 'black':
            name = 'ink'
        return self.tk.colors.get(name, name)

    def width(self, w) -> float:
        tk = self.tk
        return {'line': tk.line, 'thin': tk.thin, 'hair': tk.hair, 'strong': round(tk.line * 1.7, 2)}.get(w, w)

    def path(self, d: str, stroke: str | None = 'ink', fill: str | None = None, width='line', dashed=False,
             opacity: float | None = None, record: list[tuple[Point, Point]] | None = None) -> None:
        st = [f'fill:{self.color(fill)}']
        if opacity is not None:
            st.append(f'fill-opacity:{opacity:.3f}')
        if stroke:
            st.append(f'stroke:{self.color(stroke)};stroke-width:{self.width(width)}')
            st.append('stroke-linecap:butt' if dashed else 'stroke-linecap:round')
            st.append('stroke-linejoin:round')
            if dashed:
                st.append(f'stroke-dasharray:{self.tk.dash}')
            if record:
                self._strokes += record
        self.parts.append(f'<path d="{d}" style="{";".join(st)}"/>')

    def line(self, a: Point, b: Point, **kw) -> None:
        self.path(f'M{a[0]:.2f} {a[1]:.2f}L{b[0]:.2f} {b[1]:.2f}', record=[(a, b)], **kw)

    def poly(self, pts: list[Point], **kw) -> None:
        edges = [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
        self.path('M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in pts) + 'Z', record=edges, **kw)

    def polyline(self, pts: list[Point], **kw) -> None:
        edges = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        self.path('M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in pts), record=edges, **kw)

    def circle(self, c: Point, r: float, **kw) -> None:
        ring = [(c[0] + r * math.cos(t * math.pi / 18), c[1] + r * math.sin(t * math.pi / 18)) for t in range(37)]
        self.path(f'M{c[0] - r:.2f} {c[1]:.2f}a{r:.2f} {r:.2f} 0 1 0 {2 * r:.2f} 0a{r:.2f} {r:.2f} 0 1 0 {-2 * r:.2f} 0Z',
                  record=[(ring[i], ring[i + 1]) for i in range(36)], **kw)

    def arc(self, c: Point, r: float, a1: float, a2: float, **kw) -> None:
        """An arc from angle a1 to a2 (radians, counter-clockwise as seen, y up)."""
        p1 = (c[0] + r * math.cos(a1), c[1] - r * math.sin(a1))
        p2 = (c[0] + r * math.cos(a2), c[1] - r * math.sin(a2))
        n = max(2, int(abs(a2 - a1) / 0.2))
        ring = [(c[0] + r * math.cos(a1 + (a2 - a1) * i / n), c[1] - r * math.sin(a1 + (a2 - a1) * i / n)) for i in range(n + 1)]
        self.path(f'M{p1[0]:.2f} {p1[1]:.2f}A{r:.2f} {r:.2f} 0 {1 if a2 - a1 > math.pi else 0} 0 {p2[0]:.2f} {p2[1]:.2f}',
                  record=[(ring[i], ring[i + 1]) for i in range(n)], **kw)

    def rect(self, x, y, w, h, r: float = 0.0, top_only=False, **kw) -> None:
        """A rectangle; r rounds its corners (only the top two when top_only, for a bar on an axis)."""
        rr = min(r, w / 2, h / 2) if w > 0 and h > 0 else 0
        if rr <= 0:
            self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], **kw)
            return
        if top_only:
            d = (f'M{x:.2f} {y + h:.2f}V{y + rr:.2f}Q{x:.2f} {y:.2f} {x + rr:.2f} {y:.2f}H{x + w - rr:.2f}'
                 f'Q{x + w:.2f} {y:.2f} {x + w:.2f} {y + rr:.2f}V{y + h:.2f}Z')
        else:
            d = (f'M{x + rr:.2f} {y:.2f}H{x + w - rr:.2f}Q{x + w:.2f} {y:.2f} {x + w:.2f} {y + rr:.2f}V{y + h - rr:.2f}'
                 f'Q{x + w:.2f} {y + h:.2f} {x + w - rr:.2f} {y + h:.2f}H{x + rr:.2f}Q{x:.2f} {y + h:.2f} {x:.2f} {y + h - rr:.2f}'
                 f'V{y + rr:.2f}Q{x:.2f} {y:.2f} {x + rr:.2f} {y:.2f}Z')
        self.path(d, record=[((x, y), (x + w, y)), ((x + w, y), (x + w, y + h)), ((x, y + h), (x + w, y + h)),
                             ((x, y), (x, y + h))], **kw)

    def dot(self, c: Point, r: float | None = None, color='ink') -> None:
        r = r or self.tk.point
        self.parts.append(f'<circle cx="{c[0]:.2f}" cy="{c[1]:.2f}" r="{r:.2f}" style="fill:{self.color(color)}"/>')
        self._boxes.append((c[0] - r, c[1] - r, c[0] + r, c[1] + r))

    def cross(self, c: Point, color='ink') -> None:
        s = self.tk.cross
        self.line((c[0] - s, c[1] - s), (c[0] + s, c[1] + s), stroke=color, width='thin')
        self.line((c[0] - s, c[1] + s), (c[0] + s, c[1] - s), stroke=color, width='thin')

    # ---- text

    def _font(self, role: str) -> tuple[str, float, str, int]:
        tk = self.tk
        if role == 'name':
            return tk.name_font, tk.name, 'italic', tk.name_weight
        if role == 'small-name':
            return tk.name_font, tk.small, 'italic', tk.name_weight
        if role == 'small':
            return tk.font, tk.small, 'normal', 400
        return tk.font, tk.label, 'normal', tk.label_weight

    def size_of(self, s: str, role: str = 'label') -> tuple[float, float]:
        return text_size(s, self._font(role)[1])

    def text(self, x: float, y: float, s: str, role='label', anchor='middle', color='ink', weight: int | None = None,
             halo: bool = True) -> None:
        family, size, style, w = self._font(role)
        st = [f'font-family:{family}', f'font-size:{size:.2f}px', f'font-weight:{weight or w}',
              f'fill:{self.color(color)}']
        if style == 'italic':
            st.append('font-style:italic')
        if halo and self.tk.halo:
            st.append(f'stroke:{self.color("page")};stroke-width:{self.tk.halo};stroke-linejoin:round;paint-order:stroke')
        self.parts.append(f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" dominant-baseline="central" '
                          f'style="{";".join(st)}">{escape(s)}</text>')
        tw, th = text_size(s, size)
        x0 = x - tw / 2 if anchor == 'middle' else x - tw if anchor == 'end' else x
        self._boxes.append((x0, y - th / 2, x0 + tw, y + th / 2))

    def label(self, s: str, candidates: list[Point], role='label', color='ink') -> None:
        """A label to be placed later at the first of its candidate centres that is free."""
        if s:
            self._pending.append((s, candidates, role, color))

    def place_labels(self) -> None:
        for s, candidates, role, color in self._pending:
            w, h = self.size_of(s, role)
            best, best_cost = candidates[0], float('inf')
            for i, (x, y) in enumerate(candidates):
                box = (x - w / 2 - 1, y - h / 2 - 1, x + w / 2 + 1, y + h / 2 + 1)
                # a label that touches a line, another label or the edge is worse than any free place
                cost = i * 0.6 + 60 * sum(_overlap(box, b) for b in self._boxes) \
                    + 30 * min(3, sum(_hits(box, a, b) for a, b in self._strokes)) + 80 * _outside(box, self._bounds)
                if cost < best_cost:
                    best, best_cost = (x, y), cost
                if cost < 0.6 * (i + 1):    # free already: take it
                    break
            self.text(best[0], best[1], s, role=role, color=color)
        self._pending = []

    # ---- output

    def defs(self) -> str:
        if not self.uses_pattern:
            return ''
        i, ink, page, tk = self.id, self.color('muted' if not self.tk.outline_data else 'ink'), self.color('page'), self.tk
        step = round(tk.label * 0.42, 2)
        return (f'<defs><pattern id="{i}-hatch" width="{step}" height="{step}" patternUnits="userSpaceOnUse" '
                f'patternTransform="rotate(45)"><rect width="{step}" height="{step}" style="fill:{page}"/>'
                f'<line x1="0" y1="0" x2="0" y2="{step}" style="stroke:{ink};stroke-width:{tk.thin}"/></pattern>'
                f'<pattern id="{i}-dots" width="{step * 0.8:.2f}" height="{step * 0.8:.2f}" patternUnits="userSpaceOnUse">'
                f'<rect width="{step}" height="{step}" style="fill:{page}"/>'
                f'<circle cx="{step * 0.4:.2f}" cy="{step * 0.4:.2f}" r="{tk.thin * 0.75:.2f}" style="fill:{ink}"/></pattern></defs>')


def _overlap(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return 1.0 if w > 0 and h > 0 else 0.0


def _outside(box, bounds) -> float:
    return 1.0 if box[0] < bounds[0] or box[1] < bounds[1] or box[2] > bounds[2] or box[3] > bounds[3] else 0.0


def _hits(box, a: Point, b: Point) -> int:
    """1 if the segment ab crosses the box (Liang-Barsky clipping)."""
    x0, y0, x1, y1 = box
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if p == 0:
            if q < 0:
                return 0
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return 0
    return 1
