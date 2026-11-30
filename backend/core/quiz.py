"""Quiz generator: ask an AI for CERMAT-style problems on a topic of the M9 map.

Deliberately simple, as a baseline to improve on: the AI gets the short map of what the
exam tests (analysis/data/m9_mapa.md), the topic and how many problems to write, and it
returns problems with a short explanation and a worked solution. No checks yet.

The AI is called through `ask(system, prompt, schema) -> dict`. `claude_cli` uses the
Claude Code command line, signed in with the owner's plan: fine for development by
the owner, not for serving students (that needs an API key).
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Callable

from backend.core import figures

ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = ROOT / 'analysis' / 'data' / 'm9_mapa.md'
MODEL = 'claude-opus-5-5'

Ask = Callable[[str, str, dict], dict]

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

SYSTEM = (
    'Jsi zkušený autor úloh pro jednotnou přijímací zkoušku z matematiky po 9. třídě (CERMAT). '
    'Píšeš nové úlohy, které by mohly být v příštím testu: stejný styl, formát a obtížnost, ale ne kopie '
    'zveřejněných úloh. Matematiku piš obyčejným textem s Unicode znaky (x², √, ·, :, −, ≤, π, zlomky '
    'jako 3/4), ne LaTeXem. Pracuješ v hranicích této mapy toho, co zkouška testuje:\n\n'
)


# When and how the real tests use figures (counted on the 20 tests 2022-2026: analysis/05_obrazky_M9.md).
FIGURE_GUIDE = '''
Obrázky. Skoro polovina úloh skutečného testu má obrázek. Obrázek přidej (pole figure), kde by ho měla
skutečná úloha:
- Geometrie (úhly, útvary, obvody a obsahy, Pythagorova věta, kruh, tělesa, souměrnost) má obrázek skoro vždy,
  hlavně když z něj žák čte, co kde je (který úhel u kterého vrcholu, z čeho je útvar složený). Bez obrázku
  jen jeden obyčejný útvar nebo těleso úplně popsané slovy (válec s r a v, krychle s hranou).
- Úhly: zadání končí „Velikosti úhlů neměřte, ale vypočtěte.“ a obrázek bývá jen ilustrační (illustrative: true).
- Data: sloupcový nebo kruhový graf, nebo tabulka; často s chybějícím údajem, který se má dopočítat (null, „?“).
- Zákonitosti: první dva až tři obrazce řady vedle sebe (panely s popisky „1. obrazec“ …), pravidlo je i v textu.
- Číselná osa u čísel a poměrů; plánek nebo schéma u slovních úloh jen výjimečně.
- Bez obrázku: počítání, výrazy, rovnice, procenta a slovní úlohy (kromě dat).
Obrázek popiš daty, program ho nakreslí. Souřadnice a rozměry volej tak, aby přesně odpovídaly číslům
v zadání a popiskům (úsečka s popiskem 8 cm má délku 8, úhel s popiskem 40° má 40°), pokud obrázek není
označen jako ilustrační. Do obrázku dej jen to, co má žák vidět: ne výsledek, ne pomocné konstrukce řešení.
Konstrukční úlohy (narýsuj) nepiš, kvíz je neumí opravit.
'''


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


def prompt_for(topic: dict, count: int, note: str = '') -> str:
    lines = [
        f'Napiš {count} úloh na téma „{topic["name"]}“ (`{topic["id"]}`).',
        'Ať každá zkouší jinou stránku tématu a dohromady pokryjí jeho šíři; '
        'kde je to přirozené, spoj téma s jiným tématem mapy, jako to dělají skutečné testy.',
        'Střídej formáty úloh jako v testu a obtížnost od snazší po náročnou.',
        'Úloha musí jít vyřešit bez kalkulačky a mít jednoznačnou odpověď.',
        'Každá úloha má jedinou odpověď: číslo, výraz, krátký text, nebo písmeno možnosti. '
        'Úlohu ano/ne s více tvrzeními proto nepiš; zeptej se raději, které tvrzení platí, s možnostmi A–E.',
    ]
    if note:
        lines.append(note)
    return '\n'.join(lines) + '\n' + FIGURE_GUIDE


def generate_quiz(topic_id: str, count: int = 5, ask: Ask | None = None, note: str = '') -> list[dict]:
    """Ask the AI for `count` problems on one topic of the map."""
    map_text = load_map()
    by_id = {t['id']: t for t in topics(map_text)}
    if topic_id not in by_id:
        raise ValueError(f'unknown topic {topic_id!r}; known: {", ".join(by_id)}')
    ask = ask or claude_cli
    result = ask(SYSTEM + map_text, prompt_for(by_id[topic_id], count, note), PROBLEM_SCHEMA)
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


def repair_figures(problems: list[dict], ask: Ask, rounds: int = 1) -> None:
    """Check every figure against its own labels; send the ones that disagree back to the AI once
    with what is wrong. What is still wrong afterwards is kept on the problem as `figure_issues`."""
    for _ in range(rounds):
        issues = figures.all_issues(problems)
        if not issues:
            break
        report = []
        for n, found in issues.items():
            p = problems[n - 1]
            report.append(f'Úloha {n}: {p["statement"]}\nObrázek: {json.dumps(p["figure"], ensure_ascii=False)}\n'
                          'Chyby: ' + '; '.join(found))
        prompt = ('Program, který kreslí obrázky k úlohám, našel v těchto obrázcích rozpor mezi souřadnicemi '
                  'a popisky. Oprav obrázky tak, aby odpovídaly zadání (zadání neměň). Vrať opravený obrázek '
                  'každé uvedené úlohy s jejím číslem.\n\n' + '\n\n'.join(report))
        try:
            fixed = ask(SYSTEM, prompt, FIX_SCHEMA)
        except RuntimeError:
            break
        for f in fixed.get('fixes', []):
            if f.get('number') in issues and f.get('figure'):
                problems[f['number'] - 1]['figure'] = f['figure']
    for n, found in figures.all_issues(problems).items():
        problems[n - 1]['figure_issues'] = found


def claude_cli(system: str, prompt: str, schema: dict, model: str = MODEL, timeout: int = 600) -> dict:
    """Run one structured request through the Claude Code CLI (`claude -p`)."""
    cmd = ['claude', '-p', '--output-format', 'json', '--json-schema', json.dumps(schema),
           '--model', model, '--tools', '', '--no-session-persistence', '--system-prompt', system]
    run = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout)
    try:
        reply = json.loads(run.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f'claude CLI failed: {run.stderr or run.stdout}') from None
    if reply.get('is_error'):
        raise RuntimeError(f'claude CLI error: {reply.get("result")}')
    output = reply.get('structured_output')
    if output is None:
        output = json.loads(reply['result'])
    return output


# ---- quizzes kept as files (backend/data/quizzes), so they can be taken again without the database ----

def save_local(quiz_dir: Path, topic_id: str, problems: list[dict], created: str) -> str:
    """Write a quiz to <quiz_dir>/<topic>-<created>.json; returns its id (the file name without .json)."""
    quiz_dir.mkdir(parents=True, exist_ok=True)
    quiz_id = f'{topic_id}-{created}'
    (quiz_dir / f'{quiz_id}.json').write_text(json.dumps(problems, ensure_ascii=False, indent=1), encoding='utf-8')
    return quiz_id


def list_local(quiz_dir: Path) -> list[dict]:
    """The saved quizzes, newest first: id, topic, when, how many problems."""
    names = {t['id']: t['name'] for t in topics()}
    out = []
    for path in sorted(quiz_dir.glob('*.json'), reverse=True) if quiz_dir.exists() else []:
        m = re.match(r'(.+)-(\d{8}-\d{6})$', path.stem)
        if not m:
            continue
        try:
            count = len(json.loads(path.read_text(encoding='utf-8')))
        except (json.JSONDecodeError, OSError):
            continue
        out.append({'id': path.stem, 'topic_id': m.group(1), 'topic': names.get(m.group(1), m.group(1)),
                    'created': m.group(2), 'count': count})
    return sorted(out, key=lambda q: q['created'], reverse=True)


def load_local(quiz_dir: Path, quiz_id: str) -> list[dict]:
    if not re.fullmatch(r'[a-z0-9-]+-\d{8}-\d{6}', quiz_id):
        raise ValueError('bad quiz id')
    return json.loads((quiz_dir / f'{quiz_id}.json').read_text(encoding='utf-8'))
