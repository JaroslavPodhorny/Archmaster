"""Data figures: bar charts, pie charts, tables, number lines and square grids. Their sizes follow the
style's text size; 'exam' marks outline bars, slices and cells in ink as the tests do, 'modern' sets
them off with gaps and rounded corners instead."""
from __future__ import annotations

import math

from .canvas import Canvas, text_size


def scale(cv: Canvas) -> float:
    """The chart layouts below are written for 14-unit labels; this scales them to the label size, so a
    chart, like everything else, is measured in em."""
    return cv.tk.label / 14


def nice_step(top: float) -> float:
    raw = top / 6
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def fmt(v: float) -> str:
    return f'{v:.10g}'.replace('.', ',')


def bar_fills(cv: Canvas) -> list[str]:
    return ['dark', 'light', 'hatch', 'white'] if cv.tk.outline_data else ['muted', 'mid', 'hatch', 'faint']


def pie_fills(cv: Canvas) -> list[str]:
    if cv.tk.outline_data:
        return ['light', 'hatch', 'mid', 'white', 'dots', 'black', 'dark']
    return ['muted', 'mid', 'hatch', 'light', 'dots', 'faint', 'black']


def _legend_items(p: dict) -> list[str]:
    if p['kind'] == 'kruhovy-graf':
        return [s['label'] for s in p.get('slices', []) if s.get('value', 0) > 0]
    return [s.get('name') for s in p.get('series', []) if s.get('name')]


def _legend_width(cv: Canvas, p: dict) -> float:
    items = _legend_items(p)
    return max(text_size(n, cv.tk.small)[0] for n in items) + 2.6 * cv.tk.label if items else 0


def legend_below(cv: Canvas, p: dict, w: float) -> bool:
    """A legend goes under the chart when beside it it would leave the chart less than 16 em."""
    return bool(_legend_items(p)) and w - _legend_width(cv, p) < 16 * cv.tk.label


def _legend_rows(cv: Canvas, p: dict, w: float) -> list[list[tuple[str, float]]]:
    """The legend laid out in rows under the chart: each item with its width."""
    rows, row, used = [], [], 0.0
    for n in _legend_items(p):
        iw = text_size(n, cv.tk.small)[0] + 2.2 * cv.tk.label
        if row and used + iw > w:
            rows.append(row); row, used = [], 0.0
        row.append((n, iw)); used += iw
    return rows + ([row] if row else [])


def legend_height(cv: Canvas, p: dict, w: float) -> float:
    return len(_legend_rows(cv, p, w)) * 1.5 * cv.tk.label + 0.5 * cv.tk.label


def _legend_under(cv: Canvas, p: dict, ox, y, w, fills) -> None:
    tk = cv.tk
    for r, row in enumerate(_legend_rows(cv, p, w)):
        x = ox + (w - sum(iw for _, iw in row)) / 2
        yy = y + r * 1.5 * tk.label
        for name, iw in row:
            i = _legend_items(p).index(name)
            _swatch(cv, x, yy, fills[i % len(fills)])
            cv.text(x + tk.label * 0.82 + 0.4 * tk.label, yy, name, role='small', anchor='start', halo=False)
            x += iw


def _swatch(cv: Canvas, x, y, fill) -> None:
    s = cv.tk.label * 0.82
    if cv.tk.outline_data:
        cv.rect(x, y - s / 2, s, s, fill=fill, width='thin')
    else:
        cv.rect(x, y - s / 2, s, s, r=s * 0.25, fill=fill,
                stroke='faint' if fill in ('white', 'page', 'light', 'none') else None, width='hair')


def bars(cv: Canvas, p: dict, ox, oy, w, h) -> None:
    tk, f = cv.tk, scale(cv)
    cats, series = p.get('categories', []), p.get('series', [])
    vals = [v for s in series for v in s['values'] if v is not None]
    top = max(vals + [1])
    step = p.get('axis_step') or nice_step(top)
    top = math.ceil(top / step) * step
    legend = [s.get('name') for s in series if s.get('name')]
    fills = bar_fills(cv)
    below = legend_below(cv, p, w)
    if below:   # the legend goes under the chart: the chart keeps the full width
        h -= legend_height(cv, p, w)
    legend_w = 12 * f if below or not legend else max(text_size(n, tk.small)[0] for n in legend) + 40 * f
    label_w = 26 * f if p.get('axis_label') else 0
    numbers = p.get('axis_values', True)
    left = ox + label_w + (max(text_size(fmt(top), tk.small)[0], 8) + 12 * f if numbers else 8 * f)
    right = ox + w - legend_w
    bottom, upper = oy + h - 28 * f, oy + 12 * f
    ky = (bottom - upper) / top
    t = 0.0
    while t <= top + 1e-9:
        y = bottom - t * ky
        if t > 0:
            cv.line((left, y), (right, y), stroke='grid', width='hair')
        if numbers:
            cv.text(left - 7 * f, y, fmt(t), role='small', anchor='end', color='ink' if tk.outline_data else 'muted', halo=False)
        t += step
    if tk.outline_data:
        cv.line((left, upper), (left, bottom), width='thin')
    if p.get('axis_label'):
        x, y = ox + 9 * f, (upper + bottom) / 2
        cv.parts.append(f'<g transform="rotate(-90 {x:.2f} {y:.2f})">')
        cv.text(x, y, p['axis_label'], role='small', color='ink' if tk.outline_data else 'muted', halo=False)
        cv.parts.append('</g>')
    group = (right - left) / max(len(cats), 1)
    inner = group * 0.72
    gap = 0 if tk.outline_data else (3 * f if len(series) > 1 else 0)
    bw = (inner - gap * (len(series) - 1)) / max(len(series), 1)
    for i, c in enumerate(cats):
        gx = left + group * i + (group - inner) / 2
        hidden = False
        for j, s in enumerate(series):
            v = s['values'][i] if i < len(s['values']) else None
            if v is None:
                hidden = True
                continue
            if v > 0:
                if tk.outline_data:
                    cv.rect(gx + j * bw, bottom - v * ky, bw, v * ky, fill=fills[j % 4], width='thin')
                else:
                    cv.rect(gx + j * (bw + gap), bottom - v * ky, bw, v * ky, r=min(tk.corner * 0.8, bw / 3), top_only=True,
                            stroke=None, fill=fills[j % 4])
        if hidden:      # missing data: the column is covered, as in the tests
            cv.rect(gx - 3 * f, upper, inner + 6 * f, bottom - upper, r=tk.corner, fill='page',
                    stroke='ink' if tk.outline_data else 'faint',
                    width='thin', dashed=True)
            cv.text(gx + inner / 2, (upper + bottom) / 2, '?', color='muted', weight=600, halo=False)
        cv.text(left + group * (i + 0.5), bottom + 14 * f, c, role='small', halo=False)
    cv.line((left, bottom), (right, bottom), width='thin')
    if below:
        _legend_under(cv, p, ox, oy + h + 0.75 * tk.label, w, fills)
        return
    for j, name in enumerate(legend):
        y = upper + 8 * f + j * 21 * f
        _swatch(cv, right + 14 * f, y, fills[j % 4])
        cv.text(right + 14 * f + tk.label * 0.82 + 7 * f, y, name, role='small', anchor='start', halo=False)


def pie(cv: Canvas, p: dict, ox, oy, w, h) -> None:
    tk, f = cv.tk, scale(cv)
    slices = [s for s in p.get('slices', []) if s.get('value', 0) > 0]
    total = sum(s['value'] for s in slices) or 1
    fills = pie_fills(cv)
    below = legend_below(cv, p, w)
    if below:
        h -= legend_height(cv, p, w)
    legend_w = 0 if below else max([text_size(s['label'], tk.small)[0] for s in slices] + [40 * f]) + 36 * f
    r = min((w - legend_w) / 2 - 12 * f, h / 2 - 12 * f - tk.small * 1.2)    # room for a label outside a narrow slice
    c = (ox + (w / 2 if below else 12 * f + r), oy + h / 2)
    a = 90.0
    texts = []
    for i, s in enumerate(slices):
        fill = fills[i % len(fills)]
        sweep = 360 * s['value'] / total
        a2 = a - sweep
        p1 = (c[0] + r * math.cos(math.radians(a)), c[1] - r * math.sin(math.radians(a)))
        p2 = (c[0] + r * math.cos(math.radians(a2)), c[1] - r * math.sin(math.radians(a2)))
        stroke, width = ('ink', 'thin') if tk.outline_data else ('page', 2 * f)
        if sweep >= 359.99:
            cv.circle(c, r, stroke=stroke, width=width, fill=fill)
        else:
            cv.path(f'M{c[0]:.2f} {c[1]:.2f}L{p1[0]:.2f} {p1[1]:.2f}A{r:.2f} {r:.2f} 0 {1 if sweep > 180 else 0} 1 '
                    f'{p2[0]:.2f} {p2[1]:.2f}Z', stroke=stroke, width=width, fill=fill)
        if s.get('text'):
            m = math.radians((a + a2) / 2)
            dark = fill in ('black', 'dark') or (fill in ('muted', 'faint') and not tk.outline_data)
            tw, th = text_size(s['text'], tk.small)
            room = 2 * r * 0.64 * math.sin(math.radians(min(sweep, 180)) / 2)
            if room > tw + 4 * f:
                texts.append((c[0] + r * 0.64 * math.cos(m), c[1] - r * 0.64 * math.sin(m), s['text'], dark))
            else:   # a narrow slice: its text goes just outside the circle
                d = r + 6 * f + abs(math.cos(m)) * tw / 2 + abs(math.sin(m)) * th / 2
                texts.append((c[0] + d * math.cos(m), c[1] - d * math.sin(m), s['text'], False))
        if not below:
            y = oy + h / 2 - (len(slices) - 1) * 10.5 * f + i * 21 * f
            lx = ox + w - legend_w + 8 * f
            _swatch(cv, lx, y, fill)
            cv.text(lx + tk.label * 0.82 + 7 * f, y, s['label'], role='small', anchor='start', halo=False)
        a = a2
    if below:
        _legend_under(cv, p, ox, oy + h + 0.75 * tk.label, w, fills)
    if tk.outline_data:
        cv.circle(c, r, width='thin')
    for x, y, text, dark in texts:
        cv.text(x, y, text, role='small', color='page' if dark else 'ink', weight=None if tk.outline_data else 600,
                halo=not dark)


def table_widths(cv: Canvas, rows) -> list[float]:
    ncol = max(len(r) for r in rows)
    return [max(text_size(r[j] if j < len(r) else '', cv.tk.small)[0] for r in rows) + 22 * scale(cv) for j in range(ncol)]


def row_height(cv: Canvas) -> float:
    return 28 * scale(cv)


def table(cv: Canvas, p: dict, ox, oy, w, h) -> None:
    rows = p.get('rows', [])
    if not rows:
        return
    tk = cv.tk
    widths, rh = table_widths(cv, rows), row_height(cv)
    total = sum(widths)
    x0, y0 = ox + (w - total) / 2, oy + (h - rh * len(rows)) / 2
    hr, hc = p.get('header_rows', 1), p.get('header_cols', 0)
    r = tk.corner * 0.8
    if r:
        clip = f'{cv.id}-t{int(ox)}'
        cv.parts.append(f'<clipPath id="{clip}"><rect x="{x0:.2f}" y="{y0:.2f}" width="{total:.2f}" '
                        f'height="{rh * len(rows):.2f}" rx="{r:.2f}"/></clipPath><g clip-path="url(#{clip})">')
    for i in range(len(rows)):
        x = x0
        for j, wd in enumerate(widths):
            if i < hr or j < hc:
                cv.rect(x, y0 + i * rh, wd, rh, stroke=None, fill='light')
            x += wd
    rule = ('ink', 'thin') if tk.outline_data else ('mid', 'hair')
    for i in range(1, len(rows)):
        cv.line((x0, y0 + i * rh), (x0 + total, y0 + i * rh), stroke=rule[0], width=rule[1])
    x = x0
    for wd in widths[:-1]:
        x += wd
        cv.line((x, y0), (x, y0 + rh * len(rows)), stroke=rule[0], width=rule[1])
    if r:
        cv.parts.append('</g>')
    cv.rect(x0, y0, total, rh * len(rows), r=r, stroke='ink' if tk.outline_data else 'faint',
            width='thin' if tk.outline_data else 'hair')
    for i, row in enumerate(rows):
        x = x0
        for j, wd in enumerate(widths):
            cell = row[j] if j < len(row) else ''
            head = (i < hr or j < hc) and not tk.outline_data
            cv.text(x + wd / 2, y0 + (i + 0.5) * rh, cell, role='small', halo=False, weight=600 if head else None,
                    color='muted' if cell == '?' and not tk.outline_data else 'ink')
            x += wd


def number_line(cv: Canvas, p: dict, ox, oy, w, h) -> None:
    tk, f = cv.tk, scale(cv)
    lo, hi, step = p.get('min', 0), p.get('max', 10), p.get('step', 1)
    left, right, y = ox + 18 * f, ox + w - 26 * f, oy + h / 2 + 4 * f
    kx = (right - left) / max(hi - lo, 1e-9)
    cv.line((left - 10 * f, y), (right + 14 * f, y))
    a = tk.label * 0.55
    cv.path(f'M{right + 16 * f:.2f} {y:.2f}l{-a:.2f} {-a * 0.5:.2f}v{a:.2f}Z', stroke='ink', width=tk.thin * 0.8, fill='ink')
    for i in range(int(round((hi - lo) / step)) + 1):
        x = left + i * step * kx
        cv.line((x, y - tk.tick * 0.8), (x, y + tk.tick * 0.8), width='thin')
    for v in p.get('numbers', []):
        cv.text(left + (v - lo) * kx, y + tk.label * 1.2, fmt(v), role='small', halo=False)
    for m in p.get('marks', []):
        x = left + (m['value'] - lo) * kx
        if tk.outline_data:
            cv.line((x, y - tk.tick * 1.4), (x, y + tk.tick * 1.4))
        else:
            cv.dot((x, y), r=tk.point * 1.25)
        cv.text(x, y - tk.label * 1.25, m['name'], role='name')


def grid_size(cv: Canvas, p: dict) -> tuple[float, float, float]:
    cols, rows = p.get('cols', 8), p.get('rows_count', 8)
    cell = min(26 * scale(cv), 200 * scale(cv) / max(cols, rows))
    return cell, cols * cell, rows * cell


def grid(cv: Canvas, p: dict, ox, oy, w, h) -> None:
    tk = cv.tk
    cols, rows = p.get('cols', 8), p.get('rows_count', 8)
    s, gw, gh = grid_size(cv, p)
    x0, y0 = ox + (w - gw) / 2, oy + (h - gh) / 2
    for c in p.get('cells', []):
        cv.rect(x0 + c['x'] * s, y0 + c['y'] * s, s, s, stroke=None, fill=c.get('fill', 'mid'))
    rule = ('ink', 'thin') if tk.outline_data else ('mid', 'hair')
    for i in range(1, cols):
        cv.line((x0 + i * s, y0), (x0 + i * s, y0 + gh), stroke=rule[0], width=rule[1])
    for j in range(1, rows):
        cv.line((x0, y0 + j * s), (x0 + gw, y0 + j * s), stroke=rule[0], width=rule[1])
    cv.rect(x0, y0, gw, gh, r=tk.corner * 0.5, stroke='ink' if tk.outline_data else 'faint',
            width='thin' if tk.outline_data else 'hair')
    for c in p.get('cells', []):
        if c.get('text'):
            dark = c.get('fill', 'mid') in ('dark', 'black')
            cv.text(x0 + (c['x'] + 0.5) * s, y0 + (c['y'] + 0.5) * s, c['text'], role='small', halo=False,
                    color='page' if dark else 'ink')
