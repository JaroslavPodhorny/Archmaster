"""Tests for backend/api/figures.py: a page sends a figure as data with its own parameters and gets it drawn."""
from fastapi.testclient import TestClient

from backend.api.main import create_app

FIG = {'panels': [{'kind': 'geometrie', 'points': [{'name': 'A', 'x': 0, 'y': 0}, {'name': 'B', 'x': 4, 'y': 0},
                                                   {'name': 'C', 'x': 0, 'y': 3}],
                   'polygons': [{'points': ['A', 'B', 'C']}], 'segments': [{'from': 'A', 'to': 'B', 'label': '4 cm'}]}]}


def client(tmp_path):
    return TestClient(create_app(str(tmp_path)))


def width(svg: str) -> float:
    return float(svg.split('width="')[1].split('"')[0].rstrip('pt'))


def test_a_figure_is_drawn_with_the_pages_parameters(tmp_path):
    c = client(tmp_path)
    small = c.post('/api/figures/render', json={'figure': FIG, 'params': {'text': 13, 'width': 300}}).json()['svg']
    large = c.post('/api/figures/render', json={'figure': FIG, 'params': {'text': 18, 'width': 700}}).json()['svg']
    assert width(small) <= 300 and width(large) > width(small)
    label = lambda svg: float(svg.split('font-size:')[1].split('px')[0])
    assert 13 * 0.86 - 0.01 <= label(small) <= 13 and 18 <= label(large) <= 18 * 1.12 + 0.01   # fluid, within limits
    themed = c.post('/api/figures/render', json={'figure': FIG, 'params': {'palette': {'ink': 'var(--color-ink)'}}}).json()['svg']
    assert 'var(--color-ink)' in themed


def test_print_parameters_and_emphasis(tmp_path):
    c = client(tmp_path)
    printed = c.post('/api/figures/render', json={'figure': FIG, 'params': {'unit': 'pt', 'text': 10.5, 'marks': 'exam'}}).json()['svg']
    assert 'pt"' in printed.split('>')[0]
    focused = c.post('/api/figures/render', json={'figure': FIG, 'emphasis': ['AB']}).json()['svg']
    assert 'stroke:#999' in focused     # the rest of the figure steps back


def test_bad_requests_are_refused(tmp_path):
    c = client(tmp_path)
    assert c.post('/api/figures/render', json={'figure': FIG, 'params': {'unit': 'cm'}}).status_code == 400
    assert c.post('/api/figures/render', json={'figure': FIG, 'params': {'text': 200}}).status_code == 400
    assert c.post('/api/figures/render', json={'figure': {'panels': []}}).status_code == 400
