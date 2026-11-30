"""Bodies (kind 'teleso'): cuboids, prisms on a convex base, cylinders and bodies of unit cubes, in the
oblique projection Czech schools use: depth at 45°, halved, the front, top and right faces in view."""
from __future__ import annotations

import math

from .canvas import Canvas
from .plane import italic

_OBL = (0.5 * math.cos(math.radians(45)), 0.5 * math.sin(math.radians(45)))
_VIEW = (_OBL[0], -1.0, _OBL[1])     # towards the viewer
_LIGHT = (-0.35, -0.55, 0.76)        # from above, front left


def proj(v):
    x, y, z = v
    return x + y * _OBL[0], z + y * _OBL[1]


def _polyhedron(base, height, at):
    """Vertices and outward faces (vertex index lists) of a prism on a convex base."""
    n = len(base)
    area = sum(base[i][0] * base[(i + 1) % n][1] - base[(i + 1) % n][0] * base[i][1] for i in range(n))
    order = list(range(n)) if area > 0 else list(range(n))[::-1]
    ax, ay, az = at
    verts = [(base[i][0] + ax, base[i][1] + ay, az) for i in range(n)] + \
            [(base[i][0] + ax, base[i][1] + ay, az + height) for i in range(n)]
    faces = [order[::-1], [i + n for i in order]]
    for j in range(n):
        i, k = order[j], order[(j + 1) % n]
        faces.append([i, k, k + n, i + n])
    return verts, faces


def _normal(verts, face):
    a, b, c = (verts[face[i]] for i in range(3))
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def _visible(verts, face) -> bool:
    nx, ny, nz = _normal(verts, face)
    return nx * _VIEW[0] + ny * _VIEW[1] + nz * _VIEW[2] > 1e-9


def shapes(p: dict):
    out = []
    for b in p.get('bodies', []):
        at = tuple((list(b.get('at') or []) + [0, 0, 0])[:3])
        if b['shape'] == 'kvadr':
            out.append(('poly',) + _polyhedron([(0, 0), (b.get('a', 1), 0), (b.get('a', 1), b.get('b', 1)), (0, b.get('b', 1))],
                                               b.get('c', 1), at))
        elif b['shape'] == 'hranol':
            out.append(('poly',) + _polyhedron([tuple(q) for q in b['base']], b['height'], at))
        elif b['shape'] == 'valec':
            out.append(('cyl', at, b['r'], b['h']))
        else:
            out.append(('cubes', [tuple(c) for c in b.get('cubes', [])], at))
    return out


def extent(p: dict):
    pts = []
    for s in shapes(p):
        if s[0] == 'poly':
            pts += [proj(v) for v in s[1]]
        elif s[0] == 'cyl':
            (x, y, z), r, h = s[1], s[2], s[3]
            pts += [(x - r, z - 0.32 * r), (x + r, z + h + 0.32 * r)]
        else:
            cubes, (ax, ay, az) = s[1], s[2]
            for cx, cy, cz in cubes:
                for c in ((0, 0, 0), (1, 1, 1), (0, 1, 1), (1, 0, 0)):
                    pts.append(proj((cx + ax + c[0], cy + ay + c[1], cz + az + c[2])))
    if not pts:
        return None
    return min(x for x, _ in pts), max(x for x, _ in pts), min(y for _, y in pts), max(y for _, y in pts)


def has_cubes(p: dict) -> bool:
    return any(b.get('shape') == 'krychle' for b in p.get('bodies', []))


def draw(cv: Canvas, p: dict, ox, oy, w, h, pad) -> None:
    tk = cv.tk
    box = extent(p)
    if not box:
        return
    x0, x1, y0, y1 = box
    k = min((w - 2 * pad[0]) / max(x1 - x0, 1e-6), (h - 2 * pad[1]) / max(y1 - y0, 1e-6))
    dx = ox + (w - k * (x1 - x0)) / 2
    dy = oy + (h - k * (y1 - y0)) / 2
    hidden = 'ink' if tk.outline_data else 'faint'

    def P(v):
        x, y = proj(v)
        return dx + (x - x0) * k, dy + (y1 - y) * k

    def shade(pts, normal):
        if tk.shade <= 0:
            return
        nx, ny, nz = normal
        n = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
        lit = max(0.0, (nx * _LIGHT[0] + ny * _LIGHT[1] + nz * _LIGHT[2]) / n)
        opacity = 0.13 * tk.shade * (1 - lit)
        if opacity > 0.01:
            cv.path('M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in pts) + 'Z', stroke=None, fill='ink', opacity=opacity)

    for b, s in zip(p.get('bodies', []), shapes(p)):
        fill = b.get('fill', 'none')
        base = 'page' if fill == 'none' else fill
        if s[0] == 'poly':
            verts, faces = s[1], s[2]
            vis = [_visible(verts, f) for f in faces]
            edges: dict[tuple[int, int], bool] = {}
            for f, v in zip(faces, vis):
                for i in range(len(f)):
                    e = tuple(sorted((f[i], f[(i + 1) % len(f)])))
                    edges[e] = edges.get(e, False) or v
            for f, v in zip(faces, vis):
                if v:
                    pts = [P(verts[i]) for i in f]
                    cv.path('M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in pts) + 'Z', stroke=None, fill=base)
                    shade(pts, _normal(verts, f))
            for (i, j), v in edges.items():
                if not v:
                    cv.line(P(verts[i]), P(verts[j]), dashed=True, width='thin', stroke=hidden)
            for (i, j), v in edges.items():
                if v:
                    cv.line(P(verts[i]), P(verts[j]))
            center = P(tuple(sum(v[i] for v in verts) / len(verts) for i in range(3)))
            names = b.get('names') or []
            for n, v in zip(names, verts):
                q = P(v)
                ux, uy = q[0] - center[0], q[1] - center[1]
                L = math.hypot(ux, uy) or 1
                tw, th = cv.size_of(n, 'name')
                cands = []
                for dt in (0, 0.5, -0.5, 1, -1):
                    a = math.atan2(uy, ux) + dt
                    d = tk.gap + abs(math.cos(a)) * tw / 2 + abs(math.sin(a)) * th / 2
                    cands.append((q[0] + math.cos(a) * d, q[1] + math.sin(a) * d))
                cv.label(n, cands, role='name')
            by_name = dict(zip(names, verts))
            labels = list(b.get('edge_labels', []))
            if b['shape'] == 'kvadr':      # a, b, c on the front bottom, right bottom and back right edges
                lab = b.get('labels') or {}
                for key, (i, j) in (('a', (0, 1)), ('b', (1, 2)), ('c', (2, 6))):
                    if lab.get(key):
                        labels.append({'_i': i, '_j': j, 'text': lab[key]})
            for el in labels:
                if '_i' in el:
                    va, vb = verts[el['_i']], verts[el['_j']]
                elif el.get('from') in by_name and el.get('to') in by_name:
                    va, vb = by_name[el['from']], by_name[el['to']]
                else:
                    continue
                qa, qb = P(va), P(vb)
                mx, my = (qa[0] + qb[0]) / 2, (qa[1] + qb[1]) / 2
                L = math.hypot(qb[0] - qa[0], qb[1] - qa[1]) or 1
                nx, ny = -(qb[1] - qa[1]) / L, (qb[0] - qa[0]) / L
                if (mx - center[0]) * nx + (my - center[1]) * ny < 0:
                    nx, ny = -nx, -ny
                role = 'name' if italic(el['text']) else 'label'
                tw, th = cv.size_of(el['text'], role)
                d = tk.gap + abs(nx) * tw / 2 + abs(ny) * th / 2
                cv.label(el['text'], [(mx + nx * d, my + ny * d), (mx - nx * d, my - ny * d)], role=role)
        elif s[0] == 'cyl':
            (x, y, z), r, hh = s[1], s[2], s[3]
            c0, c1 = P((x, y, z)), P((x, y, z + hh))
            rx, ry = r * k, r * k * 0.32
            side = (f'M{c0[0] - rx:.2f} {c0[1]:.2f}L{c1[0] - rx:.2f} {c1[1]:.2f}L{c1[0] + rx:.2f} {c1[1]:.2f}'
                    f'L{c0[0] + rx:.2f} {c0[1]:.2f}A{rx:.2f} {ry:.2f} 0 0 1 {c0[0] - rx:.2f} {c0[1]:.2f}Z')
            cv.path(side, stroke=None, fill=base)
            if tk.shade > 0:
                cv.path(side, stroke=None, fill='ink', opacity=0.05 * tk.shade)
            cv.path(f'M{c0[0] - rx:.2f} {c0[1]:.2f}A{rx:.2f} {ry:.2f} 0 0 1 {c0[0] + rx:.2f} {c0[1]:.2f}',
                    dashed=True, width='thin', stroke=hidden)
            cv.path(f'M{c1[0] - rx:.2f} {c1[1]:.2f}A{rx:.2f} {ry:.2f} 0 0 0 {c1[0] + rx:.2f} {c1[1]:.2f}'
                    f'A{rx:.2f} {ry:.2f} 0 0 0 {c1[0] - rx:.2f} {c1[1]:.2f}Z', fill=base)
            cv.line((c0[0] - rx, c0[1]), (c1[0] - rx, c1[1]))
            cv.line((c0[0] + rx, c0[1]), (c1[0] + rx, c1[1]))
            cv.path(f'M{c0[0] - rx:.2f} {c0[1]:.2f}A{rx:.2f} {ry:.2f} 0 0 0 {c0[0] + rx:.2f} {c0[1]:.2f}')
            lab = b.get('labels') or {}
            if lab.get('r'):
                cv.line(c1, (c1[0] + rx, c1[1]), width='thin')
                cv.dot(c1)
                role = 'name' if italic(lab['r']) else 'label'
                cv.label(lab['r'], [(c1[0] + rx / 2, c1[1] - tk.gap - tk.label * 0.45),
                                    (c1[0] + rx / 2, c1[1] + tk.gap + tk.label * 0.45)], role=role)
            if lab.get('h'):
                role = 'name' if italic(lab['h']) else 'label'
                tw, _ = cv.size_of(lab['h'], role)
                cv.label(lab['h'], [(c0[0] + rx + tk.gap + tw / 2, (c0[1] + c1[1]) / 2),
                                    (c0[0] - rx - tk.gap - tw / 2, (c0[1] + c1[1]) / 2)], role=role)
        else:
            cubes, (ax, ay, az) = s[1], s[2]
            cell = set(cubes)
            for cx, cy, cz in sorted(cubes, key=lambda c: (-c[1], c[2], c[0])):     # far to near
                X, Y, Z = cx + ax, cy + ay, cz + az

                def V(a, b2, c):
                    return P((X + a, Y + b2, Z + c))
                for nb, quad, normal in (((cx, cy - 1, cz), [V(0, 0, 0), V(1, 0, 0), V(1, 0, 1), V(0, 0, 1)], (0, -1, 0)),
                                         ((cx, cy, cz + 1), [V(0, 0, 1), V(1, 0, 1), V(1, 1, 1), V(0, 1, 1)], (0, 0, 1)),
                                         ((cx + 1, cy, cz), [V(1, 0, 0), V(1, 1, 0), V(1, 1, 1), V(1, 0, 1)], (1, 0, 0))):
                    if nb not in cell:
                        cv.path('M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in quad) + 'Z', stroke=None, fill=base)
                        shade(quad, normal)
                        cv.poly(quad, width='thin')
