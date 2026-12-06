"""How CERMAT tests one map topic, described for the planner (generator_design/08).

A profile describes the exam, it does not show it: which skills of the topic the 20 tests
2022–2026 used and how often, in which format and position, how well students did, and which
skills of other topics they were combined with. It never carries a real task's wording,
situation or numbers, because examples pull the writer towards copies and narrow the variety.

The counted part comes from analysis/data (item skills, catalog, success rates, 2027 skill list).
A topic may also have hand-written notes, `analysis/data/m9_profiles/<topic>.md`, with what CERMAT
habitually does there; each claim in them cites the items it was checked on in the official PDFs.

An item belongs to a map topic when its main skill (first) or second skill falls under one of the
topic's tree ids (analysis/data/m9_map_topics_tree.tsv), the same rule the copy check uses.
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from ..catalog import FORMATS, load_catalog
from ..topic_tree import load_item_skills, load_tree, walk

ROOT = Path(__file__).resolve().parents[3]
ANALYSIS_DATA = ROOT / 'analysis' / 'data'
NOTES_DIR = ANALYSIS_DATA / 'm9_profiles'

# Short Czech names of the formats, for the planner.
FORMAT_NAMES = {
    'PR': 'přiřazovací (tři podúlohy, společné možnosti A–F)',
    'OV': 'otevřená, jen výsledek',
    'OP': 'otevřená s postupem',
    'OV+OP': 'otevřená, část s postupem',
    'MC': 'výběr z pěti možností A–E',
    'AN': 'tvrzení ano/ne',
    'K': 'konstrukční',
}
assert set(FORMAT_NAMES) == set(FORMATS)


def map_topics(analysis_dir: Path = ANALYSIS_DATA) -> dict[str, list[str]]:
    """Map topic id -> the tree ids it covers (each stands for itself and everything under it)."""
    rows = [line.rstrip('\n').split('\t') for line in
            (Path(analysis_dir) / 'm9_map_topics_tree.tsv').read_text(encoding='utf-8').splitlines()
            if line and not line.startswith('#')]
    return {topic: ids.split() for topic, ids in rows[1:]}


def under(skill: str, ids: list[str]) -> bool:
    return any(skill == i or skill.startswith(i + '.') for i in ids)


def skills_2027(analysis_dir: Path = ANALYSIS_DATA) -> dict[str, dict]:
    """Skill id -> {name, status ('in', 'unsure_2027', 'out'...), note} from the 2027 list."""
    with open(Path(analysis_dir) / 'm9_skills_2027.tsv', encoding='utf-8') as f:
        return {r['skill']: r for r in csv.DictReader(f, delimiter='\t')}


@lru_cache(maxsize=4)
def _names(analysis_dir: str) -> dict[str, str]:
    return {node['id']: node['name'] for node, _ in walk(load_tree(analysis_dir))}


def topic_of(skill: str) -> str:
    """The tree topic a skill belongs to: VZT.PROC.cast -> VZT.PROC."""
    return '.'.join(skill.split('.')[:2])


def items(topic_id: str, analysis_dir: Path = ANALYSIS_DATA) -> list[dict]:
    """The scored items of the 20 tests that belong to the map topic:
    {test, item, task, format, success_pct, skills} (skills in the analysis' order, main first)."""
    ids = map_topics(analysis_dir).get(topic_id)
    if ids is None:
        raise ValueError(f'unknown map topic {topic_id!r}')
    by_item = {}
    for t in load_catalog(str(analysis_dir)):
        for it in t.items:
            by_item[(f'{t.year} {t.term}', it.name)] = (t, it)
    out = []
    for test, skills in load_item_skills(str(analysis_dir)).items():
        for item, principy in skills.items():
            if not any(under(s, ids) for s in principy[:2]):
                continue
            task, part = by_item.get((test, item), (None, None))
            out.append({'test': test, 'item': item, 'task': int(item.split('.')[0]),
                        'format': task.format if task else '?',
                        'success_pct': part.success_pct if part else None, 'skills': list(principy)})
    return out


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def profile(topic_id: str, analysis_dir: Path = ANALYSIS_DATA) -> dict:
    """The counted profile of a map topic."""
    ids = map_topics(analysis_dir)[topic_id]
    names = _names(str(analysis_dir))
    allowed = skills_2027(analysis_dir)
    its = items(topic_id, analysis_dir)
    tests = sorted({i['test'] for i in its})
    per_test = Counter(i['test'] for i in its)
    all_tests = sorted(load_item_skills(str(analysis_dir)))

    own: dict[str, list[dict]] = defaultdict(list)
    partners: Counter = Counter()
    pairs: Counter = Counter()
    for i in its:
        inside = [s for s in i['skills'] if under(s, ids)]
        for s in dict.fromkeys(inside):
            own[s].append(i)
        partners.update({topic_of(s) for s in i['skills'] if not under(s, ids)})
        main = i['skills'][0]
        for s in dict.fromkeys(i['skills'][1:]):
            if s != main:
                pairs[tuple(sorted((main, s)))] += 1

    # Every 2027 skill of the topic, used or not, then skills the tests used that the list lacks.
    skill_ids = [s for s in allowed if under(s, ids)] + sorted(s for s in own if s not in allowed)
    skills = []
    for s in skill_ids:
        used = own.get(s, [])
        rates = [i['success_pct'] for i in used if i['success_pct'] is not None]
        skills.append({
            'id': s, 'name': allowed.get(s, {}).get('name') or names.get(s, s),
            'status_2027': allowed.get(s, {}).get('status', 'missing'),
            'items': len(used), 'main': sum(1 for i in used if i['skills'][0] == s),
            'tests': len({i['test'] for i in used}),
            'success_pct': _mean(rates), 'success_n': len(rates),
            'formats': dict(Counter(i['format'] for i in used).most_common()),
        })
    skills.sort(key=lambda k: (-k['items'], k['id']))

    rates = [i['success_pct'] for i in its if i['success_pct'] is not None]
    return {
        'topic': topic_id, 'tests_total': len(all_tests), 'tests_with_topic': len(tests),
        'items': len(its),
        'items_per_test': {'min': min((per_test.get(t, 0) for t in all_tests), default=0),
                           'max': max(per_test.values(), default=0),
                           'mean': round(len(its) / len(all_tests), 1) if all_tests else 0},
        'formats': dict(Counter(i['format'] for i in its).most_common()),
        'positions': dict(sorted(Counter(i['task'] for i in its).items())),
        'success_pct': _mean(rates), 'success_n': len(rates),
        'success_range': [min(rates), max(rates)] if rates else None,
        'skills': skills,
        'partners': [{'id': t, 'name': names.get(t, t), 'items': n} for t, n in partners.most_common()],
        'pairs': [{'skills': list(p), 'items': n} for p, n in pairs.most_common() if n >= 2],
    }


def notes(topic_id: str, notes_dir: Path = NOTES_DIR) -> str:
    """The hand-written notes of a topic, '' if it has none."""
    path = Path(notes_dir) / f'{topic_id}.md'
    return path.read_text(encoding='utf-8').strip() if path.exists() else ''


def _pct(x) -> str:
    return '–' if x is None else f'{x:.0f} %'.replace('.', ',')


def describe(topic_id: str, analysis_dir: Path = ANALYSIS_DATA, notes_dir: Path = NOTES_DIR) -> str:
    """The profile as Czech text for the planner's prompt: the counted part, then the notes."""
    p = profile(topic_id, analysis_dir)
    names = _names(str(analysis_dir))
    ipt = p['items_per_test']
    lines = [
        f'Spočítáno z {p["tests_total"]} testů M9 2022–2026. Položka (podúloha) patří do tématu, když do něj '
        'patří její hlavní nebo druhá dovednost.',
        '',
        f'Položek: {p["items"]} v {p["tests_with_topic"]} z {p["tests_total"]} testů '
        f'(na test {ipt["min"]}–{ipt["max"]}, průměrně {str(ipt["mean"]).replace(".", ",")}).',
        'Formát: ' + ', '.join(f'{FORMAT_NAMES.get(f, f)} {n}' for f, n in p['formats'].items()) + '.',
        'Pozice v testu (číslo úlohy: položek): ' + ', '.join(f'{t}: {n}' for t, n in p['positions'].items()) + '.',
        f'Průměrná úspěšnost: {_pct(p["success_pct"])} (z {p["success_n"]} položek s výsledky, '
        f'rozpětí {_pct(p["success_range"][0])}–{_pct(p["success_range"][1])}).' if p['success_range'] else
        'Úspěšnost: CERMAT k těmto položkám výsledky nezveřejnil.',
        '',
        'Dovednosti tématu (položky, z toho jako hlavní dovednost; průměrná úspěšnost; formáty):',
    ]
    for s in p['skills']:
        if s['status_2027'] not in ('in', 'missing'):
            status = f' [rozsah 2027: {s["status_2027"]}]'
        elif s['status_2027'] == 'missing':
            status = ' [chybí v seznamu dovedností 2027]'
        else:
            status = ''
        if s['items']:
            fmts = ', '.join(f'{f} {n}' for f, n in s['formats'].items())
            lines.append(f'- {s["id"]} – {s["name"]}: {s["items"]} ({s["main"]}); {_pct(s["success_pct"])}; '
                         f'{fmts}{status}')
        else:
            lines.append(f'- {s["id"]} – {s["name"]}: v testech 2022–2026 nebyla{status}')
    if p['partners']:
        lines += ['', 'Spojení s jinými tématy (dovednosti mimo téma ve stejné položce: počet položek):']
        lines += [f'- {t["id"]} – {t["name"]}: {t["items"]}' for t in p['partners'] if t['items'] >= 2]
    if p['pairs']:
        lines += ['', 'Časté dvojice dovedností v jedné položce (aspoň dvakrát):']
        lines += [f'- {a} ({names.get(a, a)}) + {b} ({names.get(b, b)}): {n}'
                  for (a, b), n in ((q['skills'], q['items']) for q in p['pairs'])]
    text = notes(topic_id, notes_dir)
    if text:
        lines += ['', text]
    return '\n'.join(lines)
