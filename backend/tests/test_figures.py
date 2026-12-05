"""Tests for backend/core/figures.py: every kind draws, and the check catches figures that contradict their labels."""
import pytest

from backend.core import figures

RIGHT_TRIANGLE = {'kind': 'geometrie', 'points': [
    {'name': 'A', 'x': 0, 'y': 0}, {'name': 'B', 'x': 4, 'y': 0}, {'name': 'C', 'x': 0, 'y': 3}],
    'polygons': [{'points': ['A', 'B', 'C']}],
    'segments': [{'from': 'A', 'to': 'B', 'label': '8 cm'}, {'from': 'A', 'to': 'C', 'label': '6 cm'},
                 {'from': 'B', 'to': 'C', 'label': '10 cm'}],
    'angles': [{'at': 'A', 'from': 'B', 'to': 'C', 'right': True}]}

PANELS = [
    RIGHT_TRIANGLE,
    {'kind': 'teleso', 'bodies': [{'shape': 'kvadr', 'a': 6, 'b': 4, 'c': 5, 'labels': {'a': '6 cm', 'c': '5 cm'}},
                                  {'shape': 'hranol', 'base': [[8, 0], [12, 0], [8, 3]], 'height': 5},
                                  {'shape': 'valec', 'r': 2, 'h': 5, 'at': [15, 0, 0]},
                                  {'shape': 'krychle', 'cubes': [[0, 0, 0], [1, 0, 0], [0, 0, 1]], 'at': [0, 8, 0]}]},
    {'kind': 'sloupcovy-graf', 'categories': ['A', 'B'], 'series': [{'name': 'x', 'values': [3, None]}]},
    {'kind': 'kruhovy-graf', 'slices': [{'label': 'a', 'value': 1, 'text': '25 %'}, {'label': 'b', 'value': 3, 'text': '75 %'}]},
    {'kind': 'tabulka', 'rows': [['x', '1', '2'], ['y', '?', '4']]},
    {'kind': 'ciselna-osa', 'min': 0, 'max': 10, 'step': 1, 'numbers': [0, 10], 'marks': [{'name': 'A', 'value': 3}]},
    {'kind': 'sit', 'cols': 4, 'rows_count': 3, 'cells': [{'x': 1, 'y': 1, 'fill': 'dark'}]},
]


@pytest.mark.parametrize('panel', PANELS, ids=[p['kind'] + str(i) for i, p in enumerate(PANELS)])
def test_every_kind_draws_and_passes(panel):
    figure = {'panels': [panel]}
    assert figures.check(figure) == []
    svg = figures.render(figure)
    assert svg.startswith('<svg') and svg.endswith('</svg>')


def test_labels_are_escaped():
    svg = figures.render({'panels': [{'kind': 'tabulka', 'rows': [['<script>']]}]})
    assert '<script>' not in svg and '&lt;script&gt;' in svg


def test_a_length_that_disagrees_with_the_scale_is_caught():
    bad = {**RIGHT_TRIANGLE, 'segments': [{'from': 'A', 'to': 'B', 'label': '8 cm'}, {'from': 'A', 'to': 'C', 'label': '9 cm'}]}
    assert any('AC' in i for i in figures.check({'panels': [bad]}))
    assert figures.check({'panels': [bad], 'illustrative': True}) == []


def test_a_wrong_angle_and_a_false_right_angle_are_caught():
    p = {'kind': 'geometrie', 'points': [{'name': 'V', 'x': 0, 'y': 0}, {'name': 'P', 'x': 5, 'y': 0},
                                         {'name': 'Q', 'x': 5, 'y': 5}],
         'angles': [{'at': 'V', 'from': 'Q', 'to': 'P', 'label': '60°'}, {'at': 'V', 'from': 'P', 'to': 'Q', 'right': True}]}
    issues = figures.check({'panels': [p]})
    assert len(issues) == 2
    # the arms may be given in either order: the angle under 180° is meant
    p['angles'] = [{'at': 'V', 'from': 'Q', 'to': 'P', 'label': '45°'}]
    assert figures.check({'panels': [p]}) == []


def test_missing_points_and_mismatched_data_are_caught():
    assert figures.check({'panels': [{'kind': 'geometrie', 'points': [], 'segments': [{'from': 'A', 'to': 'B'}]}]})
    assert figures.check({'panels': [{'kind': 'sloupcovy-graf', 'categories': ['a', 'b'], 'series': [{'values': [1]}]}]})
    assert figures.check({'panels': [{'kind': 'kruhovy-graf', 'slices': [
        {'label': 'a', 'value': 1, 'text': '50 %'}, {'label': 'b', 'value': 3}]}]})


def test_the_generator_repairs_a_figure_once():
    from backend.core import generator
    wrong = {'panels': [{**RIGHT_TRIANGLE, 'segments': [{'from': 'A', 'to': 'B', 'label': '8 cm'},
                                                        {'from': 'A', 'to': 'C', 'label': '9 cm'}]}]}
    calls = []

    def ask(system, prompt, schema):
        calls.append(prompt)
        if 'problems' in schema['properties']:
            return {'problems': [{'statement': 's', 'answer_type': 'number', 'answer': '1', 'hint': 'h',
                                  'short_explanation': 'e', 'worked_solution': 'w', 'topics': ['pythagoras'],
                                  'figure': wrong}]}
        return {'fixes': [{'number': 1, 'figure': {'panels': [RIGHT_TRIANGLE]}}]}

    problems = generator.generate_problems('pythagoras', 1, ask=ask)
    assert len(calls) == 2 and 'AC' in calls[1]
    assert problems[0]['figure'] == {'panels': [RIGHT_TRIANGLE]} and 'figure_issues' not in problems[0]


def test_points_meant_to_be_on_a_circle_or_line_are_put_exactly_on_it():
    fig = {'panels': [{'kind': 'geometrie', 'points': [
        {'name': 'S', 'x': 0, 'y': 0}, {'name': 'P', 'x': 2.598, 'y': 1.5}, {'name': 'A', 'x': 0, 'y': 0},
        {'name': 'B', 'x': 10, 'y': 0}, {'name': 'M', 'x': 5, 'y': 0.04}],
        'circles': [{'center': 'S', 'radius': 3}], 'segments': [{'from': 'A', 'to': 'B'}]}]}
    pts = {q['name']: q for q in figures.normalize(fig)['panels'][0]['points']}
    assert abs((pts['P']['x'] ** 2 + pts['P']['y'] ** 2) ** 0.5 - 3) < 1e-9
    assert pts['M']['y'] == 0
    assert fig['panels'][0]['points'][1]['x'] == 2.598     # the original is left alone


def test_emphasis_marks_the_named_parts():
    fig = figures.emphasize({'panels': [RIGHT_TRIANGLE]}, ['AB', '∠A'])
    seg = fig['panels'][0]['segments'][0]
    assert seg['emphasis'] and fig['panels'][0]['angles'][0]['emphasis']
    assert 'emphasis' not in fig['panels'][0]['segments'][1]


PRINT = figures.Params(text=10.5, width=460, unit='pt', weight=0.3, font=figures.SANS_EXAM, marks=figures.EXAM)


@pytest.mark.parametrize('params', [figures.Params(), figures.Params(weight=1, text=18, width=360),
                                    figures.Params(name_font=figures.SERIF_MATH), PRINT])
def test_every_kind_draws_with_any_parameters(params):
    svg = figures.render({'panels': PANELS}, params)
    assert svg.startswith('<svg')
    assert ('pt"' in svg.split('>')[0]) == (params.unit == 'pt')


def test_sizes_follow_from_the_parameters_by_the_design_rules():
    light, heavy = figures.derive(figures.Params()), figures.derive(figures.Params(weight=1))
    assert heavy.line > light.line and heavy.point > light.point
    big = figures.derive(figures.Params(text=30, width=1280))    # twice the text in twice the room
    assert big.line == pytest.approx(2 * light.line, rel=0.05) and big.gap == pytest.approx(2 * light.gap)    # all in em
    exam = figures.derive(PRINT)
    assert exam.halo == 0 and exam.right_mark == 'arc-dot' and exam.corner == 0 and exam.unit == 'pt'


def test_params_from_plain_data():
    p = figures.params_from({'text': 18, 'marks': 'exam', 'palette': {'ink': 'var(--color-ink)'}, 'junk': 1})
    assert p.text == 18 and p.marks == figures.EXAM and p.palette.ink == 'var(--color-ink)' and p.palette.page == '#fff'
    with pytest.raises(ValueError):
        figures.params_from({'unit': 'cm'})


def test_labels_follow_the_room_only_partly_and_within_limits():
    from backend.core.figures.design import FIGURE_SCALE, LABEL_RANGE
    sizes = {w: figures.derive(figures.Params(text=16, width=w)) for w in (240, 400, 600, 900, 2000)}
    labels = [t.label for t in sizes.values()]
    assert labels == sorted(labels)                                     # more room, never smaller labels
    assert min(labels) >= 16 * LABEL_RANGE[0] - 1e-9 and max(labels) <= 16 * LABEL_RANGE[1] + 1e-9
    assert sizes[900].target == sizes[2000].target                      # the figure stops growing
    assert sizes[2000].target[0] == pytest.approx(24 * 16 * FIGURE_SCALE[1])


def test_panels_wrap_into_rows_when_the_room_is_narrow():
    fig = {'panels': [{'kind': 'teleso', 'bodies': [{'shape': 'kvadr', 'a': 3, 'b': 2, 'c': 2}]}] * 3}
    wide = figures.render(fig, figures.Params(width=900))
    narrow = figures.render(fig, figures.Params(width=320))
    size = lambda svg: [float(v) for v in svg.split('viewBox="0 0 ')[1].split('"')[0].split()]
    assert size(narrow)[0] <= 340 and size(narrow)[1] > size(wide)[1]   # stacked, not squeezed


# ---------------------------------------------------------------- text in the frame

import re   # noqa: E402

from backend.core.figures import layout, text as ftext   # noqa: E402
from backend.core.figures.canvas import Canvas   # noqa: E402

STARTING_TEXT = ['Lichoběžník *ABCD* má u vrcholu *C* pravý úhel a strana *AB* měří 6 cm.',
                 'Úhlopříčka *AC* je **kolmá** k bodu <b>&</b>.']


def test_markup_gives_names_and_emphasis():
    runs = ftext.runs('Bod *A* leží **uvnitř** kruhu.')
    assert [(r.text, r.name, r.bold) for r in runs] == [
        ('Bod ', False, False), ('A', True, False), (' leží ', False, False), ('uvnitř', False, True),
        (' kruhu.', False, False)]
    assert ftext.plain('Bod *A* leží **uvnitř**.') == 'Bod A leží uvnitř.'


def test_czech_ties_keep_one_letter_words_and_units_with_what_follows():
    tied = ftext.tie('Bod leží v rovině a kruh má obvod 1 200 cm, tj. 25 % z k celku.')
    assert 'v rovině' in tied and 'a kruh' in tied and '1 200 cm' in tied
    assert '25 %' in tied and 'z k celku' in tied


@pytest.mark.parametrize('room', [300, 560, 900])
def test_text_lines_never_run_past_their_column(room):
    cv = Canvas(figures.derive(figures.Params(width=room)), 't')
    block = layout.Paragraphs(STARTING_TEXT * 3)
    width = room * 0.6
    for sizes, _, lines in block._lines(cv, width):
        for line in lines:
            assert len(line) == 1 or ftext.line_width(line, sizes) <= min(width, layout.MEASURE * cv.tk.label) + 1e-6


def test_a_framed_figure_fills_its_room_and_escapes_its_text():
    svg = figures.render({'panels': [RIGHT_TRIANGLE], 'text': STARTING_TEXT}, figures.Params(width=700))
    assert 'width="700.0"' in svg and '&lt;b&gt;&amp;&lt;/b&gt;' in svg and '<b>' not in svg
    assert 'font-style:italic' in svg and 'font-weight:600' in svg
    unframed = figures.render({'panels': [RIGHT_TRIANGLE]}, figures.Params(width=700, marks=figures.Marks(frame='none')))
    assert 'width="700.0"' not in unframed


def _text_and_art_x(svg: str) -> tuple[float, float]:
    text_x = float(re.search(r'<text x="([\d.]+)" y="[\d.]+" text-anchor="start"', svg).group(1))
    art_x = min(float(x) for x in re.findall(r'<path d="M([\d.]+) [\d.]+L', svg)[1:])   # [0] is the frame
    return text_x, art_x


def test_text_sits_beside_the_drawing_when_both_fit_and_above_it_when_not():
    fig = {'panels': [RIGHT_TRIANGLE], 'text': STARTING_TEXT[:1]}
    wide = figures.render(fig, figures.Params(text=16, width=820))
    tx, ax = _text_and_art_x(wide)
    assert ax > tx + 16 * layout.MIN_TEXT * 0.9      # the drawing to the right of a text column
    narrow = figures.render(fig, figures.Params(text=16, width=400))
    last_line_y = max(float(y) for y in re.findall(r'<text x="[\d.]+" y="([\d.]+)" text-anchor="start"', narrow))
    art_ys = [float(y) for y in re.findall(r'<path d="M[\d.]+ ([\d.]+)L', narrow)[1:]]
    assert min(art_ys) > last_line_y      # the drawing under the text


def test_marks_can_change_a_base_one_by_one():
    p = figures.params_from({'marks': {'base': 'exam', 'frame': 'none'}})
    assert p.marks.right_angle == 'arc-dot' and p.marks.frame == 'none'
    assert figures.params_from({'marks': {'frame': 'rule'}}).marks.right_angle == 'square'
