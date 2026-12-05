"""Figures for problems: the AI describes a figure as data, this package checks it and draws it.

Why not let the AI draw (SVG, an image model): a drawn picture can disagree with the numbers in the
statement, and nothing notices. Here the AI says only *what* is in a figure (points with coordinates,
bodies with their dimensions, the values of a graph: `spec`), `check` compares the figure with its own
labels, and `render(figure, params)` draws it.

The package does not know where a figure is shown. A quiz page, a course or a printed-test exporter each
pass their own `Params` (label size, room, units, weight, fonts, `Palette`, `Marks`); the design rules in
`design.derive` turn those into every size and colour. `MODERN` and `EXAM` are the two sets of mark
conventions (screen, and the printed CERMAT tests); `PAPER` is black on white.

A figure is drawn as a box like the tests' own: its starting text (`text`) beside or above the drawing,
in a frame whose look is a mark convention. The parts are blocks (`layout`) that measure themselves for
a width, so a new part is one more block.

Modules: spec (schema, normalize, emphasize), check, design (parameters and rules), canvas (SVG writer,
label placement), plane, solids, charts (the kinds), text (running text), layout (blocks), render.
"""
from .check import all_issues, check
from .design import EXAM, MARKS, MODERN, PAPER, SANS, SANS_EXAM, SERIF_MATH, Marks, Palette, Params, derive, params_from
from .render import render
from .spec import FIGURE_SCHEMA, KINDS, emphasize, has_figure, normalize

__all__ = ['FIGURE_SCHEMA', 'KINDS', 'EXAM', 'MARKS', 'MODERN', 'PAPER', 'SANS', 'SANS_EXAM', 'SERIF_MATH', 'Marks',
           'Palette', 'Params', 'all_issues', 'check', 'derive', 'emphasize', 'has_figure', 'normalize', 'params_from',
           'render']
