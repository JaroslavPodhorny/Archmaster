"""Problem generator: ask an AI for CERMAT-style problems on a topic of the M9 map.

It only writes problems; where they go is up to the caller: the problem bank
(problem_bank.py) or a quiz generated on the spot (quiz.py).

Deliberately simple, as a baseline to improve on: the AI gets the short map of what the
exam tests (analysis/data/m9_mapa.md), the topic and how many problems to write, and it
returns problems with a short explanation and a worked solution. Only the figures are checked.

The AI is called through `ask(system, prompt, schema) -> dict`. `claude_cli` uses the
Claude Code command line, signed in with the owner's plan: fine for development by
the owner, not for serving students (that needs an API key).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from backend.core import figures
from backend.core.generator import prompts
from backend.core.generator.ai import MODEL, Ask, claude_cli

ROOT = Path(__file__).resolve().parents[3]
MAP_PATH = ROOT / 'analysis' / 'data' / 'm9_mapa.md'
PROBLEM_SCHEMA = {
    'type': 'object',
    'properties': {
        'problems': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'statement': {'type': 'string', 'description': 'Zadání úlohy česky.'},
                    'answer_type': {'type': 'string', 'enum': ['number', 'expression', 'text', 'choice']},
                    'options': {
                        'type': 'array',
                        'description': 'Jen u answer_type choice: možnosti A–E v tomto pořadí.',
                        'items': {'type': 'object', 'properties': {
                            'text': {'type': 'string'},
                            'why': {'type': 'string', 'description': 'Jedna věta: proč je tato možnost správná, nebo kde je v ní chyba.'},
                        }, 'required': ['text', 'why']},
                    },
                    'answer': {'type': 'string', 'description': 'Správná odpověď; u choice písmeno A–E.'},
                    'hint': {'type': 'string', 'description': 'Nápověda, která nasměruje, ale neprozradí výsledek.'},
                    'short_explanation': {'type': 'string', 'description': 'Klíčová myšlenka řešení v jedné krátké větě.'},
                    'worked_solution': {'type': 'string',
                                        'description': 'Podrobné řešení: co je potřeba pochopit, kroky s vysvětlením, ověření, častá chyba.'},
                    'topics': {'type': 'array', 'items': {'type': 'string'},
                               'description': 'Identifikátory témat mapy, která úloha procvičuje, hlavní první.'},
                    'figure': figures.FIGURE_SCHEMA,
                },
                'required': ['statement', 'answer_type', 'answer', 'hint', 'short_explanation', 'worked_solution', 'topics'],
            },
        },
    },
    'required': ['problems'],
}

# The prompts are files in prompts/ (writer_system, writer, figure_guide, repair_figures); the
# constants below are their baseline renderings, kept for callers that import them.
SYSTEM = prompts.render('writer_system', map='')[0]

# When and how the real tests use figures (counted on the 20 tests 2022-2026: analysis/05_obrazky_M9.md).
FIGURE_GUIDE = '\n' + prompts.render('figure_guide')[0]


def load_map(path: Path = MAP_PATH) -> str:
    return path.read_text(encoding='utf-8')


def topics(map_text: str | None = None) -> list[dict]:
    """The topics of the map: id, name, area number and what it covers."""
    text = map_text if map_text is not None else load_map()
    out, area = [], 0
    for line in text.splitlines():
        if m := re.match(r'## (\d)\. ', line):
            area = int(m.group(1))
        elif m := re.match(r'- \*\*(.+?)\*\* \(`([a-z0-9-]+)`\): (.+)', line):
            out.append({'id': m.group(2), 'name': m.group(1), 'area': area, 'covers': m.group(3)})
    return out


def writer_inputs(topic: dict, count: int, note: str = '') -> dict:
    """The values prompts/writer.md is rendered with (stored on a traced step for replay)."""
    return {'count': count, 'topic_name': topic['name'], 'topic_id': topic['id'],
            'note_line': f'\n{note}' if note else '', 'figure_guide': prompts.render('figure_guide')[0]}


def prompt_for(topic: dict, count: int, note: str = '') -> str:
    return prompts.render('writer', **writer_inputs(topic, count, note))[0]


def generate_problems(topic_id: str, count: int = 5, ask: Ask | None = None, note: str = '') -> list[dict]:
    """Ask the AI for `count` problems on one topic of the map."""
    map_text = load_map()
    by_id = {t['id']: t for t in topics(map_text)}
    if topic_id not in by_id:
        raise ValueError(f'unknown topic {topic_id!r}; known: {", ".join(by_id)}')
    ask = ask or claude_cli
    result = ask(prompts.render('writer_system', map=map_text)[0], prompt_for(by_id[topic_id], count, note), PROBLEM_SCHEMA)
    problems = result['problems']
    for p in problems:
        p['topics'] = [t for t in p.get('topics', []) if t in by_id] or [topic_id]
    repair_figures(problems, ask)
    return problems


FIX_SCHEMA = {
    'type': 'object',
    'properties': {'fixes': {'type': 'array', 'items': {'type': 'object', 'properties': {
        'number': {'type': 'integer'}, 'figure': figures.FIGURE_SCHEMA}, 'required': ['number', 'figure']}}},
    'required': ['fixes'],
}


def repair_inputs(problems: list[dict], issues: dict[int, list[str]]) -> dict:
    """The values prompts/repair_figures.md is rendered with: each problem whose figure disagrees
    with its labels, with its figure and what is wrong."""
    report = []
    for n, found in issues.items():
        p = problems[n - 1]
        report.append(f'Úloha {n}: {p["statement"]}\nObrázek: {json.dumps(p["figure"], ensure_ascii=False)}\n'
                      'Chyby: ' + '; '.join(found))
    return {'report': '\n\n'.join(report)}


def repair_figures(problems: list[dict], ask: Ask, rounds: int = 1) -> None:
    """Check every figure against its own labels; send the ones that disagree back to the AI once
    with what is wrong. What is still wrong afterwards is kept on the problem as `figure_issues`."""
    for _ in range(rounds):
        issues = figures.all_issues(problems)
        if not issues:
            break
        prompt = prompts.render('repair_figures', **repair_inputs(problems, issues))[0]
        try:
            fixed = ask(SYSTEM, prompt, FIX_SCHEMA)
        except RuntimeError:
            break
        for f in fixed.get('fixes', []):
            if f.get('number') in issues and f.get('figure'):
                problems[f['number'] - 1]['figure'] = f['figure']
    for n, found in figures.all_issues(problems).items():
        problems[n - 1]['figure_issues'] = found
