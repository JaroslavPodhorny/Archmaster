"""Draws a figure: composes its blocks (layout.py) and writes one SVG with the given parameters."""
from __future__ import annotations

import hashlib
import json
from html import escape

from .canvas import Canvas
from .design import Params, derive
from .layout import Art, Beside, Column, Frame, Paragraphs
from .spec import normalize
from .text import plain

ILLUSTRATIVE = '(obrázek je ilustrační)'


def compose(fig: dict, frame: str):
    """The blocks of a figure: its text beside or above the drawing, the note under the drawing, all in a
    frame unless the marks say none. A new part of a figure is a new block placed here."""
    drawing = Column([Art(fig.get('panels') or []),
                      Paragraphs([{'text': ILLUSTRATIVE, 'style': 'note'}] if fig.get('illustrative') else [],
                                 align='center')], gap=0.25)
    body = Beside(Paragraphs(fig.get('text') or []), drawing)
    return body if frame == 'none' else Frame(body)


def render(figure: dict, params: Params | None = None) -> str:
    """One SVG of the figure, drawn with the given parameters (design.Params): label size, room, units,
    weight, fonts, colours, conventions. The SVG is meant to be shown at its own size, never scaled."""
    params = params or Params()
    tk = derive(params)
    fig = normalize(figure)
    key = json.dumps([figure, repr(params)], sort_keys=True, ensure_ascii=False, default=str)
    cv = Canvas(tk, 'f' + hashlib.md5(key.encode()).hexdigest()[:8])
    root = compose(fig, tk.frame)
    width, height = root.size(cv, tk.budget)
    root.draw(cv, 0, 0, width)
    u = 'pt' if tk.unit == 'pt' else ''
    texts = [plain(t if isinstance(t, str) else t.get('text', '')) for t in fig.get('text') or []]
    label = escape(' '.join(['Obrázek k úloze.'] + texts), quote=True)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.1f} {height:.1f}" '
            f'width="{width:.1f}{u}" height="{height:.1f}{u}" role="img" aria-label="{label}" overflow="visible">'
            + cv.defs() + ''.join(cv.parts) + '</svg>')
