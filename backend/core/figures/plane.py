"""Plane geometry (kind 'geometrie'): points, segments, lines, polygons, circles, arcs, angle marks."""
from __future__ import annotations

import math
import re

from .canvas import Canvas, Point
from .design import fit_to_arms, mark_sizes

LINE_RUN = 0.18     # lines run on past the outermost points by this share of the figure


def italic(label: str) -> bool:
    """Single-letter names (points, variables, angles) are set as names: italic."""
    return bool(re.fullmatch(r"[A-Za-z]'?|[A-Za-z]_?\d|[α-ωΑ-Ω]", label))


def extent(p: dict):
    """The points by name and the panel's extent in cm (x0, x1, y0, y1), or None if it is empty."""
    pts = {q['name']: (float(q['x']), float(q['y'])) for q in p.get('points', [])}
    xs = [x for x, _ in pts.values()]
    ys = [y for _, y in pts.values()]
    for c in p.get('circles', []) + p.get('arcs', []):
        if c.get('center') in pts:
            cx, cy = pts[c['center']]
            xs += [cx - c['radius'], cx + c['radius']]
            ys += [cy - c['radius'], cy + c['radius']]
    for t in p.get('texts', []):
        xs.append(t['x']); ys.append(t['y'])
    if not xs:
        return pts, None
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if p.get('lines'):      # lines run on past the outermost points, in the directions they go
        m = LINE_RUN * max(x1 - x0, y1 - y0, 1e-6)
        run_x = run_y = False
        for ln in p['lines']:
            a, b = (ln.get('through') or [None, None])[:2]
            if a in pts and b in pts:
                ddx, ddy = abs(pts[b][0] - pts[a][0]), abs(pts[b][1] - pts[a][1])
                run_x |= ddx > 0.2 * ddy
                run_y |= ddy > 0.2 * ddx
        x0, x1 = (x0 - m, x1 + m) if run_x else (x0, x1)
        y0, y1 = (y0 - m, y1 + m) if run_y else (y0, y1)
    return pts, (x0, x1, y0, y1)


def draw(cv: Canvas, p: dict, ox: float, oy: float, w: float, h: float, pad: float) -> None:
    tk = cv.tk
    pts, box = extent(p)
    if not box:
        return
    x0, x1, y0, y1 = box
    k = min((w - 2 * pad[0]) / max(x1 - x0, 1e-6), (h - 2 * pad[1]) / max(y1 - y0, 1e-6))
    dx = ox + (w - k * (x1 - x0)) / 2
    dy = oy + (h - k * (y1 - y0)) / 2

    def P(x, y) -> Point:
        return dx + (x - x0) * k, dy + (y1 - y) * k

    S = {n: P(*v) for n, v in pts.items()}
    # the drawing's own size (without the run-on of lines): the marks grow with it
    xs = [v[0] for v in S.values()] or [0]
    ys = [v[1] for v in S.values()] or [0]
    ms = mark_sizes(tk, math.sqrt(max(max(xs) - min(xs), 1) * max(max(ys) - min(ys), 1)))
    cx = sum(v[0] for v in S.values()) / len(S)
    cy = sum(v[1] for v in S.values()) / len(S)
    # A figure with emphasised parts tones the rest down, for explanations.
    focus = any(e.get('emphasis') for key in ('segments', 'polygons', 'circles', 'angles') for e in p.get(key, []))

    def ink(e: dict) -> str:
        return 'ink' if not focus or e.get('emphasis') else 'faint'

    def weight(e: dict, base='line'):
        return 'strong' if focus and e.get('emphasis') and base == 'line' else base

    if p.get('grid'):
        for gx in range(math.floor(x0), math.ceil(x1) + 1):
            cv.line(P(gx, y0), P(gx, y1), stroke='grid', width='hair')
        for gy in range(math.floor(y0), math.ceil(y1) + 1):
            cv.line(P(x0, gy), P(x1, gy), stroke='grid', width='hair')

    # 1. areas, below everything
    for g in p.get('polygons', []):
        if g.get('fill', 'none') != 'none':
            cv.path('M' + 'L'.join(f'{S[n][0]:.2f} {S[n][1]:.2f}' for n in g['points']) + 'Z', stroke=None, fill=g['fill'])
    for c in p.get('circles', []):
        if c.get('fill', 'none') != 'none' and c['radius'] * k >= 6:
            r = c['radius'] * k
            q = S[c['center']]
            cv.path(f'M{q[0] - r:.2f} {q[1]:.2f}a{r:.2f} {r:.2f} 0 1 0 {2 * r:.2f} 0a{r:.2f} {r:.2f} 0 1 0 {-2 * r:.2f} 0Z',
                    stroke=None, fill=c['fill'])
    for a in p.get('arcs', []):
        c, r = S[a['center']], a['radius'] * k
        st, en = math.radians(a['start']), math.radians(a['end'])
        if en <= st:
            en += 2 * math.pi
        if a.get('fill', 'none') != 'none':
            p1 = (c[0] + r * math.cos(st), c[1] - r * math.sin(st))
            p2 = (c[0] + r * math.cos(en), c[1] - r * math.sin(en))
            cv.path(f'M{c[0]:.2f} {c[1]:.2f}L{p1[0]:.2f} {p1[1]:.2f}A{r:.2f} {r:.2f} 0 {1 if en - st > math.pi else 0} 0 '
                    f'{p2[0]:.2f} {p2[1]:.2f}Z', stroke=None, fill=a['fill'])

    # 2. angle wedges (modern only)
    marks = []
    for an in p.get('angles', []):
        v, f, t = S[an['at']], S[an['from']], S[an['to']]
        a1 = math.atan2(-(f[1] - v[1]), f[0] - v[0])
        a2 = math.atan2(-(t[1] - v[1]), t[0] - v[0])
        if a2 <= a1:
            a2 += 2 * math.pi
        if a2 - a1 > math.pi:      # always the angle under 180° between the two arms
            a1, a2 = a2, a1 + 2 * math.pi
        sweep = a2 - a1
        arm = min(math.dist(v, f), math.dist(v, t))
        if an.get('right'):
            r = fit_to_arms(ms.right, arm, tk.label)
        else:   # narrow angles get a wider arc, so the label fits inside
            r = fit_to_arms(ms.arc * (1 if sweep > 0.9 else 1.3 if sweep > 0.45 else 1.7), arm * 1.4, tk.label)
        marks.append((an, v, a1, a2, r))
        if tk.wedge:
            if an.get('right') and tk.right_mark == 'square':
                u1 = (math.cos(a1), -math.sin(a1)); u2 = (math.cos(a2), -math.sin(a2))
                q1 = (v[0] + u1[0] * r, v[1] + u1[1] * r); q2 = (v[0] + u2[0] * r, v[1] + u2[1] * r)
                cv.path(f'M{v[0]:.2f} {v[1]:.2f}L{q1[0]:.2f} {q1[1]:.2f}L{q1[0] + u2[0] * r:.2f} {q1[1] + u2[1] * r:.2f}'
                        f'L{q2[0]:.2f} {q2[1]:.2f}Z', stroke=None, fill='light' if not focus or an.get('emphasis') else 'none')
            else:
                p1 = (v[0] + r * math.cos(a1), v[1] - r * math.sin(a1))
                p2 = (v[0] + r * math.cos(a2), v[1] - r * math.sin(a2))
                cv.path(f'M{v[0]:.2f} {v[1]:.2f}L{p1[0]:.2f} {p1[1]:.2f}A{r:.2f} {r:.2f} 0 0 0 {p2[0]:.2f} {p2[1]:.2f}Z',
                        stroke=None, fill='mid' if focus and an.get('emphasis') else 'light' if not focus else 'none')

    # 3. lines and outlines
    for ln in p.get('lines', []):
        a, b = (S[n] for n in ln['through'][:2])
        L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        ts = []     # run on to the panel edges
        for i, lo, hi in ((0, ox + 2, ox + w - 2), (1, oy + 2, oy + h - 2)):
            if abs(u[i]) > 1e-9:
                ts += [(lo - a[i]) / u[i], (hi - a[i]) / u[i]]
        inside = sorted(t for t in ts if ox + 1 <= a[0] + t * u[0] <= ox + w - 1 and oy + 1 <= a[1] + t * u[1] <= oy + h - 1)
        if len(inside) >= 2:
            e1 = (a[0] + inside[0] * u[0], a[1] + inside[0] * u[1])
            e2 = (a[0] + inside[-1] * u[0], a[1] + inside[-1] * u[1])
            cv.line(e1, e2, stroke=ink(ln), width=weight(ln))
            if ln.get('name'):
                d = tk.gap + tk.label * 0.6
                back = tk.label * 0.9
                cands = [(e2[0] - u[0] * back + s * u[1] * d, e2[1] - u[1] * back - s * u[0] * d) for s in (1, -1)]
                cands += [(e1[0] + u[0] * back + s * u[1] * d, e1[1] + u[1] * back - s * u[0] * d) for s in (1, -1)]
                cv.label(ln['name'], cands, role='name', color=ink(ln))
    for g in p.get('polygons', []):
        cv.poly([S[n] for n in g['points']], stroke=ink(g), width=weight(g))
    for c in p.get('circles', []):
        q, r = S[c['center']], c['radius'] * k
        if r < 6:   # a tiny circle is meant as a point
            cv.dot(q, color=ink(c))
            continue
        cv.circle(q, r, stroke=ink(c), width=weight(c, 'thin' if c.get('dashed') else 'line'), dashed=c.get('dashed', False))
        if c.get('name'):
            d = r + tk.gap + tk.label * 0.5
            cv.label(c['name'], [(q[0] + d * math.cos(t), q[1] - d * math.sin(t)) for t in
                                 (math.radians(a) for a in (-40, 40, 140, -140, -90, 90))], role='name', color=ink(c))
    for a in p.get('arcs', []):
        c, r = S[a['center']], a['radius'] * k
        st, en = math.radians(a['start']), math.radians(a['end'])
        if en <= st:
            en += 2 * math.pi
        if a.get('sector'):
            p1 = (c[0] + r * math.cos(st), c[1] - r * math.sin(st))
            p2 = (c[0] + r * math.cos(en), c[1] - r * math.sin(en))
            cv.line(c, p1); cv.line(c, p2)
        cv.arc(c, r, st, en)
    for sg in p.get('segments', []):
        a, b = S[sg['from']], S[sg['to']]
        dashed = sg.get('dashed', False) and not (focus and sg.get('emphasis'))   # what is pointed at is drawn solid
        cv.line(a, b, dashed=dashed, stroke=ink(sg), width=weight(sg, 'thin' if dashed else 'line'))
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = -uy, ux
        if (mx - cx) * nx + (my - cy) * ny < 0:     # outer side first
            nx, ny = -nx, -ny
        n_ticks = sg.get('ticks', 0) or 0
        for i in range(n_ticks):    # equal segments
            s = ms.tick
            off = (i - (n_ticks - 1) / 2) * s * 0.7
            tx, ty = mx + ux * off, my + uy * off
            lean = 0.45 if tk.ticks == 'slanted' else 0.0
            ex, ey = nx * s + ux * s * lean, ny * s + uy * s * lean
            cv.line((tx - ex, ty - ey), (tx + ex, ty + ey), stroke=ink(sg), width='thin')
        if sg.get('label'):
            text = sg['label']
            role = 'name' if italic(text) else 'label'
            tw, th = cv.size_of(text, role)
            cands = []
            for side in (1, -1):
                d = tk.gap + abs(nx * side) * tw / 2 + abs(ny * side) * th / 2 + (ms.tick if n_ticks else 0)
                for along in (0.0, -0.2, 0.2):
                    cands.append((mx + ux * along * L + nx * side * d, my + uy * along * L + ny * side * d))
            cv.label(text, cands, role=role, color=ink(sg))

    # 4. angle arcs and their labels
    for an, v, a1, a2, r in marks:
        color = ink(an)
        sweep, m = a2 - a1, (a1 + a2) / 2
        if an.get('right') and tk.right_mark == 'square':
            u1 = (math.cos(a1), -math.sin(a1)); u2 = (math.cos(a2), -math.sin(a2))
            q1 = (v[0] + u1[0] * r, v[1] + u1[1] * r); q2 = (v[0] + u2[0] * r, v[1] + u2[1] * r)
            cv.polyline([q1, (q1[0] + u2[0] * r, q1[1] + u2[1] * r), q2], stroke=color, width='thin')
        else:
            cv.arc(v, r, a1, a2, stroke=color, width=weight(an, 'thin'))
            if an.get('right'):
                cv.dot((v[0] + r * 0.5 * math.cos(m), v[1] - r * 0.5 * math.sin(m)), r=max(tk.thin * 1.2, r * 0.08), color=color)
        label = an.get('label') or ''
        if label:
            role = 'name' if italic(label) else 'small'
            tw, th = cv.size_of(label, role)
            inner = r * 0.6
            fits = 2 * inner * math.sin(min(sweep, math.pi) / 2) > tw + 2 and inner > max(tw, th) * 0.7
            outer = r + tk.gap + abs(math.cos(m)) * tw / 2 + abs(math.sin(m)) * th / 2
            cands = ([(v[0] + inner * math.cos(m), v[1] - inner * math.sin(m))] if fits else []) + \
                    [(v[0] + rr * math.cos(m + dm), v[1] - rr * math.sin(m + dm))
                     for rr in (outer, outer + th) for dm in (0, -0.2 * sweep, 0.2 * sweep)]
            cv.label(label, cands, role=role, color=color)

    # 5. points and their names
    for q in p.get('points', []):
        x, y = S[q['name']]
        show = q.get('show', 'label')
        if show == 'hidden':
            continue
        if show == 'cross':
            cv.cross((x, y))
        elif show == 'dot':
            cv.dot((x, y))
        best = _free_direction(q['name'], S, p, (cx, cy), k)
        tw, th = cv.size_of(q['name'], 'name')
        cands = []
        for far in (1.0, 1.7, 2.6):     # the widest gap first, then ever further round, then further out
            for i in range(12):
                t = best + (i + 1) // 2 * (1 if i % 2 else -1) * math.pi / 6
                ux, uy = math.cos(t), math.sin(t)
                d = tk.gap * far + (tk.cross if show == 'cross' else tk.point if show == 'dot' else 0) \
                    + abs(ux) * tw / 2 + abs(uy) * th / 2
                cands.append((x + ux * d, y + uy * d))
        cv.label(q['name'], cands, role='name')
    for t in p.get('texts', []):
        cv.label(t['text'], [P(t['x'], t['y'])])


def _free_direction(name: str, S: dict, p: dict, center, k: float) -> float:
    """The direction (radians, screen) of the widest gap between everything drawn from a point."""
    x, y = S[name]
    dirs = []

    def toward(other, both=False):
        ox_, oy_ = S[other]
        if (ox_, oy_) != (x, y):
            a = math.atan2(oy_ - y, ox_ - x)
            dirs.append(a)
            if both:
                dirs.append(a + math.pi)
    for sg in p.get('segments', []):
        if name in (sg.get('from'), sg.get('to')):
            toward(sg['to'] if sg['from'] == name else sg['from'])
        elif sg.get('from') in S and sg.get('to') in S and _on(S[sg['from']], S[sg['to']], (x, y)):
            toward(sg['from']); toward(sg['to'])
    for g in p.get('polygons', []):
        ns = g.get('points', [])
        for i, n in enumerate(ns):
            if n == name:
                toward(ns[i - 1]); toward(ns[(i + 1) % len(ns)])
    for ln in p.get('lines', []):
        a, b = (ln.get('through') or [None, None])[:2]
        if name in (a, b):
            toward(b if a == name else a, both=True)
        elif a in S and b in S and _on(S[a], S[b], (x, y), bounded=False):
            d = math.atan2(S[b][1] - S[a][1], S[b][0] - S[a][0])
            dirs += [d, d + math.pi]
    for c in p.get('circles', []):     # a point on a circle: keep off the circle's tangent and its inside
        q = S.get(c.get('center'))
        if q and q != (x, y) and c.get('radius', 0) * k >= 6:
            if abs(math.hypot(x - q[0], y - q[1]) - c['radius'] * k) < 1.5:
                inward = math.atan2(q[1] - y, q[0] - x)
                dirs += [inward + math.pi / 2, inward - math.pi / 2, inward]
    for an in p.get('angles', []):
        if an.get('at') == name:
            f, t = S[an['from']], S[an['to']]
            a1, a2 = math.atan2(f[1] - y, f[0] - x), math.atan2(t[1] - y, t[0] - x)
            dirs.append(math.atan2(math.sin(a1) + math.sin(a2), math.cos(a1) + math.cos(a2)))
    if not dirs:
        return math.atan2(y - center[1], x - center[0]) if (x, y) != center else -math.pi / 4
    dirs = sorted(d % (2 * math.pi) for d in dirs)
    best, best_gap = 0.0, -1.0
    for i, d in enumerate(dirs):
        nxt = dirs[(i + 1) % len(dirs)] + (2 * math.pi if i == len(dirs) - 1 else 0)
        if nxt - d > best_gap:
            best_gap, best = nxt - d, (d + nxt) / 2
    return best


def _on(a: Point, b: Point, q: Point, bounded=True) -> bool:
    ux, uy = b[0] - a[0], b[1] - a[1]
    L2 = ux * ux + uy * uy
    if not L2:
        return False
    t = ((q[0] - a[0]) * ux + (q[1] - a[1]) * uy) / L2
    if bounded and not 0 < t < 1:
        return False
    return math.hypot(q[0] - a[0] - t * ux, q[1] - a[1] - t * uy) < 1.0
