# Figures in the M9 test: which tasks have one, of what kind, and when

Written 30 November 2026, for the quiz generator. Evidence: all 320 tasks of the 20 tests 2022–2026
(`References/Matematika/`), each checked on its page image (`backend/data/screenshots/`). For the 18 booklets
with text, the box above a task also names what it holds („VÝCHOZÍ TEXT A OBRÁZEK / GRAF / TABULKA /
DIAGRAM K ÚLOZE n“), and that agreed with the images. 2024 A and B have no text, so only the images were used there. Per task:
[data/m9_figures.tsv](data/m9_figures.tsv) (empty = no figure). The kind of each figure is my classification.

## 1. How many

153 of the 320 tasks (48 %) have a figure; every test has 5–9, usually 7 or 8.

| Kind | Tasks | What it looks like |
|---|---:|---|
| konstrukce | 40 | a frame „V rovině leží body … a přímka …“ with the given points (crosses), lines or a circle, at exact positions; the student constructs in it |
| rovinný útvar | 45 | a labelled plane figure: composed shapes, angles at lines and triangles, circles and sectors, plans |
| těleso | 27 | cuboids, prisms, cylinders, bodies glued from cubes or cut from a cube; oblique projection, hidden edges dashed; sometimes a net |
| graf | 16 | bar charts (often two or three series, sometimes stacked or below the axis) and pie charts, usually with a value hidden or the axis unlabelled |
| řada obrazců | 11 | the 1st, 2nd and 3rd member of a sequence of figures (squares, triangles, dots, grids), the rule also in words |
| tabulka | 6 | a small table of values, often with a gap |
| čtvercová síť | 3 | shapes made of squares on a grid (symmetry), a half circle on a grid |
| číselná osa | 2 | a number line with named points |
| schéma | 3 | stairs, a cycle path, a diagram of circles |

## 2. When: it is mostly the position in the test

| Task | Figure |
|---|---|
| 1, 3, 4 | never (calculations, fractions, expressions) |
| 2, 5 | almost never (2 number lines, 2 solids, 1 plane figure in 40) |
| 6–8 | about half: plane figures and solids for areas, volumes and Pythagoras, now and then a graph or table |
| 9–10 | always: the construction frame (40 of 40) |
| 11–14 | about three quarters: graphs at 11 (A/N), angles and plane figures at 12–13, solids at 13–14 |
| 15 | rarely (the percentage block; 2 graphs, 2 tables, 1 solid in 20) |
| 16 | half: the sequence of figures (10 of 20) |

By topic:

- **Geometry has a figure almost always.** Of the tasks whose main principle is geometric, only three have none
  (2023 A 13, 2025 A 6, 2025 D 12). All three are a single cylinder or cube fully described in words. A figure is
  there whenever the student must read something from it: which angle sits where, what a shape is composed of,
  which faces are grey.
- **Data comes as a graph or table** with something missing or unlabelled, to be worked out from the text
  („Dva údaje však chybí“, „Graf neobsahuje popis svislé osy“).
- **Sequences (task 16)** show their first members. Half of the task-16 sequences are numbers only.
- **Arithmetic, algebra, equations, percentages and word problems have no figure**, apart from the rare scheme.

## 3. Conventions worth copying

- **Angle tasks are not to scale.** The question ends „Velikosti úhlů neměřte, ale vypočtěte“, and since
  2024 the figure is often marked „(obrázek je ilustrační)“. Lengths in plane figures are given as labels,
  not to be measured.
- **Construction frames are exact.** The positions are the data.
- **Solids** are drawn in the oblique projection taught in Czech schools: depth at 45°, shortened, with hidden edges dashed.
- **Tones are grey only**: white, light grey, grey, dark, and hatching in graphs. There are no colours.
- **Two panels side by side are common**: left/right pictures, a body and its net, a cube and the new body, and the members of a sequence with captions „1. obrazec“.

## 4. What this means for the generator

`backend/core/figures.py` lets the AI describe a figure as data (points with coordinates, bodies with
dimensions, graph values), draws it with our own code and checks it against its own labels. The rules above
are given to the AI in short form (`FIGURE_GUIDE` in `backend/core/quiz.py`). Not covered yet:

- constructions, which a quiz cannot mark;
- stacked or negative bar charts;
- hatching;
- arbitrary polyhedra other than prisms.
