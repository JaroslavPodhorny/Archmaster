"""Running text in a figure: the starting text in its frame, notes, and any later text block.

A paragraph is a string with a light markup, as the AI writes it:

    *ABC*, *x*      a name (point, line, variable): italic, in the name font
    **uvnitř**      emphasis: semibold, as the tests set the word a student must not miss
    a line break    a forced break (\\n)

`paragraph(text)` turns it into words of styled runs, joined by the Czech rules for non-breaking spaces
(a one-letter preposition stays with the next word, a number with its unit and its thousands);
`wrap(words, width, sizes)` breaks them into lines no wider than the width; `draw_lines` writes them.
Widths are estimated from the advance widths of a common sans-serif, with a margin, because the
browser's font is not known here: a line must never run past its column into the figure.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from html import escape

# Advance widths of Helvetica/Arial in thousandths of an em; letters with accents take their base letter.
_W = dict(zip('abcdefghijklmnopqrstuvwxyz',
              (556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278,
               556, 500, 722, 500, 500, 500)))
_W.update(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ',
              (667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611,
               722, 667, 944, 667, 667, 611)))
_W.update({c: 556 for c in '0123456789'})
_W.update({' ': 278, '\u00a0': 278, '\u202f': 200, '.': 278, ',': 278, ':': 278, ';': 278, '!': 278, '?': 556,
           '(': 333, ')': 333, '[': 278, ']': 278, '-': 333, '–': 556, '—': 1000, '/': 278, '°': 400, '%': 889,
           '+': 584, '=': 584, '<': 584, '>': 584, '·': 278, '×': 584, '„': 333, '“': 333, '"': 355, "'": 191,
           '’': 222, '…': 1000, '|': 260, '^': 469, '³': 333, '²': 333})
_SAFETY = 1.07      # system fonts run a little wider than Helvetica; better a line too short than one too long


def advance(s: str, size: float, bold: bool = False) -> float:
    """Estimated width of s set at this size."""
    total = 0
    for c in s:
        w = _W.get(c)
        if w is None:
            base = unicodedata.normalize('NFD', c)[0]
            w = _W.get(base, 556 if c.isalpha() else 600)
        total += w
    return total / 1000 * size * (1.06 if bold else 1.0) * _SAFETY


@dataclass(frozen=True)
class Run:
    text: str
    name: bool = False      # italic, in the name font
    bold: bool = False


Word = list[Run]            # what may not be broken; words are separated by one space
BREAK: Word = []            # a forced line break


_ONE_LETTER = re.compile(r'(?<![\w*])([kKsSvVzZoOuUaAiI]) ')
_NUMBER_UNIT = re.compile(r'(\d) (?=(\d{3}\b|mm|cm|dm|km|m\b|m²|m³|cm²|cm³|l\b|ml|hl|kg|g\b|t\b|h\b|min|s\b|%|°|Kč|‰))')


def tie(text: str) -> str:
    """Czech typesetting: no line ends with a one-letter word, and a number keeps its unit and thousands."""
    text = _ONE_LETTER.sub('\\1\u00a0', text)
    return _NUMBER_UNIT.sub('\\1\u00a0', text)


_MARKUP = re.compile(r'\*\*(.+?)\*\*|\*(.+?)\*')


def runs(text: str) -> list[Run]:
    """The styled runs of a paragraph's markup."""
    out, at = [], 0
    for m in _MARKUP.finditer(text):
        if m.start() > at:
            out.append(Run(text[at:m.start()]))
        out.append(Run(m.group(1), bold=True) if m.group(1) is not None else Run(m.group(2), name=True))
        at = m.end()
    if at < len(text):
        out.append(Run(text[at:]))
    return [r for r in out if r.text]


def plain(text: str) -> str:
    """The paragraph without its markup, for a screen reader."""
    return ''.join(r.text for r in runs(text)).replace('\u00a0', ' ')


def paragraph(text: str) -> list[Word]:
    """A paragraph as words of runs, ready to be wrapped."""
    words: list[Word] = []
    for i, line in enumerate(str(text).split('\n')):
        if i:
            words.append(BREAK)
        word: Word = []
        for run in runs(tie(line.strip())):
            parts = run.text.split(' ')
            for j, part in enumerate(parts):
                if j:
                    if word:
                        words.append(word)
                    word = []
                if part:
                    word.append(Run(part, run.name, run.bold))
        if word:
            words.append(word)
    return words


@dataclass(frozen=True)
class Sizes:
    """How a text block is set: its sizes in output units, from the design tokens."""
    size: float             # the text size
    name_size: float        # names (a serif runs small and is set larger)
    space: float            # the width of a word space

    def width(self, word: Word) -> float:
        return sum(advance(r.text, self.name_size if r.name else self.size, r.bold) for r in word)


def wrap(words: list[Word], width: float, sizes: Sizes) -> list[list[Word]]:
    """Greedy line breaking: as many words on a line as fit the width. A word wider than the width gets a
    line of its own (it overflows rather than being cut)."""
    lines: list[list[Word]] = [[]]
    used = 0.0
    for word in words:
        if word is BREAK:
            lines.append([])
            used = 0.0
            continue
        w = sizes.width(word)
        if lines[-1] and used + sizes.space + w > width:
            lines.append([])
            used = 0.0
        used += (sizes.space if lines[-1] else 0) + w
        lines[-1].append(word)
    return lines


def line_width(line: list[Word], sizes: Sizes) -> float:
    return sum(sizes.width(w) for w in line) + sizes.space * max(len(line) - 1, 0)


def tspans(line: list[Word], fonts: dict) -> str:
    """One line as SVG tspans; consecutive runs of one style are merged. fonts maps 'text', 'name' and
    'bold' to their style attributes."""
    merged: list[tuple[str, str]] = []
    for i, word in enumerate(line):
        for j, r in enumerate(word):
            kind = 'name' if r.name else 'bold' if r.bold else 'text'
            s = (' ' if i and j == 0 else '') + r.text
            if merged and merged[-1][0] == kind:
                merged[-1] = (kind, merged[-1][1] + s)
            else:
                merged.append((kind, s))
    return ''.join(s if kind == 'text' else f'<tspan style="{fonts[kind]}">{s}</tspan>'
                   for kind, s in ((k, escape(v)) for k, v in merged))
