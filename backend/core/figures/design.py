"""The parameters a figure is drawn with, and the design rules that turn them into every size and colour.

The renderer does not know where a figure is shown. Whoever shows it (a quiz page, a course, a printed
test) passes `Params`: how large the labels are, how much room there is, the units, how heavy the
drawing is, the fonts, the colours (`Palette`) and the conventions of the marks (`Marks`). Everything
else follows from those through the rules in `derive`, so a figure stays in proportion at any size.

The rules (one place, so the look is consistent and can be argued about):

1. Everything is measured in the label size, `em`. A figure drawn with 10 pt labels for print and one
   with 17 px labels on a screen are the same drawing, scaled.
2. Spacing comes in quarters of an em (the module, `u`): the gap between a mark and its label is 1.5 u,
   the room around a panel 8 u, between panels 9 u. Nothing is spaced by eye.
3. Three line weights, no more: outlines are as dark as the letters (a regular letter's stem is about
   0.08 em, so 0.075 em light ... 0.13 em heavy); marks and helper lines (angle arcs, right angles,
   ticks, dashed and hidden lines) are 0.8 of that, still clearly part of the drawing; grids are 0.5 and
   grey. A drawing whose lines outweigh its text looks heavy, one with much lighter lines looks faded,
   and lines of many slightly different weights look careless.
4. Hierarchy by tone before weight: what a student reads (outlines, labels) is in ink; what helps
   (hidden edges, grids, captions) steps back in grey. Bold is never used to rank.
5. Two text sizes only: labels (1 em) and secondary text (0.86 em: axes, legends, captions). Names of
   points and variables are italic, as in print; a serif runs small, so it is set 10 % larger.
6. Three fill tones with clear steps between them (light, mid, dark), plus hatching and dots, so fills
   stay apart in greyscale and in print.
7. Marks belong to the figure, not the text: a right-angle mark, an angle arc and the ticks on equal
   sides grow with the size of the drawing (`mark_sizes`), between limits set in em so they stay legible
   when it is small and quiet when it is large, and never take more than a third of the side they sit on.
   A fixed-size mark looks lost on a large figure and crowds a small one.
8. Points and labels stay with the text: a point is 0.1 em plus a little of the line; a label sits 1.5 u
   from what it labels, where it touches nothing (canvas.place_labels).
9. Fluid scale: a figure is drawn as large as its room allows, between a minimum and a maximum scale
   (FIGURE_SCALE), so it never shrinks to a stamp nor swells across a wide page. Its labels follow it only
   partly (the scale to the power LABEL_DAMPING, within LABEL_RANGE of the page's text size): a figure
   squeezed to 60 % keeps labels at about 86 % instead of shrinking them to an unreadable 60 %, and one
   given lots of room gets labels only a little larger, not huge ones. Lines and marks follow the labels
   and the figure as the rules above say, so the proportions hold at every size.
10. Text in a figure (the starting text in its frame, a note) is set like the labels: the same size, 1.4 em
   line height, 2 u between paragraphs, names italic, never wider than 34 em a line. A frame keeps 3 u
   of room inside; the text (at least 16 em wide) sits beside the drawing when both fit without shrinking the drawing below
   0.75 of its ideal size, otherwise above it (layout.Beside).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

SANS = "ui-sans-serif, -apple-system, system-ui, 'Segoe UI', sans-serif"
# The CERMAT booklets are set in Myriad Pro; Source Sans is its closest free relative.
SANS_EXAM = "'Myriad Pro', 'Source Sans 3', 'Source Sans Pro', 'Segoe UI', Arial, sans-serif"
SERIF_MATH = "'STIX Two Text', 'STIX Two Math', 'Cambria Math', 'Times New Roman', serif"


@dataclass(frozen=True)
class Palette:
    """The colours, as any CSS colour: hex for print, `var(--…)` to follow a page's theme."""
    ink: str = '#000'       # outlines, labels
    muted: str = '#555'     # secondary text
    faint: str = '#999'     # hidden edges, de-emphasised parts
    grid: str = '#c4c4c4'   # grids, gridlines
    page: str = '#fff'      # the background (label halos, white fills)
    light: str = '#e6e6e6'  # the three fill tones
    mid: str = '#b3b3b3'
    dark: str = '#595959'


PAPER = Palette()           # black on white, the greys of the test booklets


@dataclass(frozen=True)
class Marks:
    """The conventions of the visual language: how a right angle, equal segments, data and bodies are drawn."""
    right_angle: str = 'square'     # 'square', or 'arc-dot' as in the Czech tests
    ticks: str = 'straight'         # equal segments: 'straight' or 'slanted' strokes
    wedge: bool = True              # a soft fill under angle arcs
    halo: bool = True               # a background-coloured band behind labels, so lines do not cut them
    rounded: bool = True            # rounded bars, tables and grids
    outline_data: bool = False      # bars, slices and cells outlined in ink (print), or set off by gaps (screen)
    shading: float = 0.8            # how much the faces of bodies are shaded (0 = flat)
    frame: str = 'soft'             # the box around a figure and its text: 'soft' (rounded, grey), 'rule'
                                    # (square, in ink, as in the tests) or 'none'


MODERN = Marks()
EXAM = Marks(right_angle='arc-dot', ticks='slanted', wedge=False, halo=False, rounded=False, outline_data=True,
             shading=0.0, frame='rule')           # the printed CERMAT tests
MARKS = {'modern': MODERN, 'exam': EXAM}


@dataclass(frozen=True)
class Params:
    """What a figure is drawn with. The caller decides all of it; nothing here knows where the figure goes."""
    text: float = 15.0              # label size, in output units
    width: float = 640.0            # the room the figure has
    unit: str = 'px'                # 'px', or 'pt' for print (the SVG is then sized in points)
    weight: float = 0.0             # 0 light ... 1 heavy
    font: str = SANS
    name_font: str | None = None    # points and variables; None = the label font
    palette: Palette = field(default_factory=Palette)
    marks: Marks = field(default_factory=Marks)

    def with_(self, **changes) -> 'Params':
        return replace(self, **changes)


@dataclass(frozen=True)
class Tokens:
    """Every size, colour and convention the drawing code uses: derived from Params, never set by hand."""
    unit: str
    text: float                     # the page's text size the figure was asked for (Params.text)
    font: str
    name_font: str
    label: float
    name: float
    small: float
    label_weight: int
    name_weight: int
    line: float
    thin: float
    hair: float
    dash: str
    point: float
    cross: float
    halo: float
    gap: float
    angle_r: float
    right: float
    tick: float
    corner: float
    shade: float
    wedge: bool
    right_mark: str
    ticks: str
    outline_data: bool
    colors: dict
    target: tuple[float, float]
    budget: float
    frame: str
    frame_pad: float
    frame_corner: float
    leading: float                  # line height of running text


def _r(v: float, step: float = 0.05) -> float:
    return round(round(v / step) * step, 3)


# Rule 9: the ideal lone figure is IDEAL_W x IDEAL_H labels; in the room it has it is drawn between
# FIGURE_SCALE times that; its labels change by the scale to the power LABEL_DAMPING, within LABEL_RANGE.
IDEAL_W, IDEAL_H = 24, 15
FIGURE_SCALE = (0.5, 1.25)
LABEL_DAMPING = 0.35
LABEL_RANGE = (0.86, 1.12)
SIDE_ROOM = 6.5         # em taken by the labels at the sides of a figure (2 x 13 u)


def fluid_scale(text: float, width: float) -> float:
    """How large a figure is drawn in this room, against its ideal size (rule 9)."""
    s = (width - SIDE_ROOM * text) / (IDEAL_W * text)
    return max(FIGURE_SCALE[0], min(FIGURE_SCALE[1], s))


def derive(p: Params) -> Tokens:
    """The design rules (see the module's docstring) applied to the parameters."""
    scale = fluid_scale(p.text, p.width)
    em = p.text * max(LABEL_RANGE[0], min(LABEL_RANGE[1], scale ** LABEL_DAMPING))
    u = em / 4
    w = max(0.0, min(1.0, p.weight))
    name_font = p.name_font or p.font
    serif_names = 'serif' in name_font and 'sans-serif' not in name_font
    line = em * (0.075 + 0.055 * w)
    return Tokens(
        unit=p.unit,
        text=p.text,
        font=p.font,
        name_font=name_font,
        label=em,
        name=em * (1.1 if serif_names else 1.0),
        small=em * 0.86,
        label_weight=400 if w < 0.6 else 500,
        name_weight=400 if w < 0.4 else 500,
        line=_r(line),
        thin=_r(line * 0.8),
        hair=_r(max(line * 0.5, 0.5)),
        dash=f'{_r(em * 0.42, 0.1)} {_r(em * 0.26, 0.1)}',
        point=_r(em * 0.1 + line * 0.9),
        cross=em * 0.27,
        halo=_r(em * 0.2) if p.marks.halo else 0,
        gap=1.5 * u,
        angle_r=em * 1.6,
        right=em * (0.85 if p.marks.right_angle == 'arc-dot' else 0.65),
        tick=em * 0.36,
        corner=u if p.marks.rounded else 0,
        shade=p.marks.shading * (0.75 + 0.5 * w),
        wedge=p.marks.wedge,
        right_mark=p.marks.right_angle,
        ticks=p.marks.ticks,
        outline_data=p.marks.outline_data,
        colors={k: getattr(p.palette, k) for k in ('ink', 'muted', 'faint', 'grid', 'page', 'light', 'mid', 'dark')},
        # a lone panel is sized in em, so shapes and labels keep their proportion; the room only caps it
        target=(IDEAL_W * p.text * scale, IDEAL_H * p.text * scale),
        budget=p.width,
        frame=p.marks.frame if p.marks.frame in ('soft', 'rule') else 'none',
        frame_pad=3 * u,
        frame_corner=3 * u if p.marks.frame == 'soft' else 0,
        leading=em * 1.4,
    )


def within(tk: Tokens, width: float) -> Tokens:
    """The tokens for a part of the figure that has only `width` of the room (a figure beside its text):
    the same text and lines, the figure's size by rule 9 for that room."""
    s = fluid_scale(tk.text, width)
    return replace(tk, target=(IDEAL_W * tk.text * s, IDEAL_H * tk.text * s), budget=width)


def params_from(data: dict | None) -> Params:
    """Params from plain data (an API request): unknown keys are ignored, marks may be 'modern', 'exam' or
    an object, palette an object with any of the colour names."""
    data = dict(data or {})
    out = {k: data[k] for k in ('text', 'width', 'unit', 'weight', 'font', 'name_font') if data.get(k) is not None}
    if isinstance(data.get('palette'), dict):
        out['palette'] = Palette(**{k: v for k, v in data['palette'].items() if k in Palette.__dataclass_fields__ and v})
    marks = data.get('marks')
    if isinstance(marks, str):
        out['marks'] = MARKS[marks]
    elif isinstance(marks, dict):     # changes to 'base' ('modern' when left out)
        base = MARKS.get(marks.get('base'), MODERN)
        out['marks'] = replace(base, **{k: v for k, v in marks.items() if k in Marks.__dataclass_fields__})
    if out.get('unit') not in (None, 'px', 'pt'):
        raise ValueError('unit must be px or pt')
    return Params(**out)


@dataclass(frozen=True)
class MarkSizes:
    right: float    # side of a right-angle square, or radius of the arc-dot mark
    arc: float      # radius of an angle arc
    tick: float     # half length of an equal-side tick


ARM_SHARE = 0.34    # a mark takes at most this share of the shorter side it sits on


def mark_sizes(tk: Tokens, figure_size: float) -> MarkSizes:
    """Rule 7: marks grow with the drawing (figure_size: the geometric mean of its width and height, in
    output units), between limits in em."""
    em = tk.label

    def clamp(v, lo, hi):
        return max(lo * em, min(hi * em, v))
    right = clamp(0.075 * figure_size, 0.6, 1.5)
    return MarkSizes(right=right * (1.25 if tk.right_mark == 'arc-dot' else 1),
                     arc=clamp(0.1 * figure_size, 1.3, 2.6),
                     tick=clamp(0.028 * figure_size, 0.3, 0.55))


def fit_to_arms(size: float, shorter_arm: float, em: float) -> float:
    """A mark no longer than ARM_SHARE of the side it sits on, but never under half an em."""
    return max(0.5 * em, min(size, ARM_SHARE * shorter_arm))
