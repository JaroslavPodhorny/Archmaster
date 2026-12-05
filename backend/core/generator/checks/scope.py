"""Scope check: is a generated problem, and its worked solution, inside the M9 curriculum of the exam year?

generator_design.md §4.5 and generator_design/03_scope.md §3. Two parts, because neither is enough alone:
the 157 skills name the steps but carry no limits, and the scope sheet has the limits but names no steps.

1. One AI call (prompt `scope`) gets the scope sheet `analysis/data/m9_scope_<year>.md`, the skill names
   (no notes), and the problem with its answer and worked solution. It splits the solution into steps,
   maps each to skills or to a broken rule of the sheet, and returns `in`, `out` (the problem itself needs
   something outside) or `solution_out` (the problem is fine, this solution uses an outside method).
2. Code: tripwire words (`analysis/data/m9_scope_tripwires.tsv`) on the text, and the skills the audit
   used against the per-year allow-list (`analysis/data/m9_skills_<year>.tsv`).

A 'fail' tripwire or an `out_2027` skill fails the check; 'review' tripwires and partly/unsure skills are
only recorded in `output['review_flags']`. A failure is fixable (rewrite the solution) unless the audit
says `out` or a 'fail' tripwire is in what the student sees.
"""
from __future__ import annotations

import csv
import json
import re
from functools import cache
from pathlib import Path

from backend.core.generator import prompts
from backend.core.generator.checks import reason, result, seen_text

DATA = Path(__file__).resolve().parents[4] / 'analysis' / 'data'
YEARS = (2027,)
VERDICTS = ('in', 'out', 'solution_out')

AUDIT_SCHEMA = {
    'type': 'object',
    'properties': {
        'steps': {'type': 'array', 'items': {'type': 'object', 'properties': {
            'text': {'type': 'string'},
            'skills': {'type': 'array', 'items': {'type': 'string'}},
            'out_of_scope': {'type': 'boolean'},
            'rule': {'type': 'string'},
        }, 'required': ['text', 'skills', 'out_of_scope', 'rule']}},
        'verdict': {'type': 'string', 'enum': list(VERDICTS)},
        'reason': {'type': 'string'},
        'in_scope_alternative': {'type': 'string'},
        'unsure': {'type': 'array', 'items': {'type': 'string'}},
    },
    'required': ['steps', 'verdict', 'reason', 'in_scope_alternative', 'unsure'],
}


@cache
def skills(year: int = 2027) -> dict[str, dict]:
    """Skill id -> {name, status (in / out_<year> / partly_<year> / unsure_<year>), note}, in tree order."""
    with open(DATA / f'm9_skills_{year}.tsv', encoding='utf-8') as f:
        return {r['skill']: {'name': r['name'], 'status': r['status'], 'note': r['note']}
                for r in csv.DictReader(f, delimiter='\t')}


@cache
def skill_list(year: int = 2027) -> str:
    """The skills for the prompt: topic headers, then `id: name`, with the year's status where it matters."""
    tree = json.loads((DATA / 'm9_topic_tree.json').read_text(encoding='utf-8'))
    table, lines = skills(year), []
    marks = {f'out_{year}': 'odstraněno', f'partly_{year}': 'jen částečně', f'unsure_{year}': 'nejisté'}
    for area in tree['areas']:
        for topic in area['children']:
            lines.append(f'{topic["id"]} {topic["name"]}')
            for s in topic['children']:
                row = table[s['id']]
                mark = marks.get(row['status'])
                lines.append(f'- {s["id"]}: {s["name"]}' + (f' ({mark}: {row["note"]})' if mark else ''))
    return '\n'.join(lines)


@cache
def tripwires(year: int = 2027) -> list[dict]:
    """The tripwire rows that apply to the year, with compiled patterns."""
    with open(DATA / 'm9_scope_tripwires.tsv', encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f, delimiter='\t') if r['years'] in ('all', str(year))]
    for r in rows:
        r['re'] = re.compile(r['pattern'], re.IGNORECASE)
        r['with_re'] = re.compile(r['with'], re.IGNORECASE) if r['with'] else None
    return rows


def scan(text: str, year: int = 2027) -> list[dict]:
    """Tripwire hits in a text: {strength, rule, note, match}."""
    hits = []
    for r in tripwires(year):
        m = r['re'].search(text)
        if m and (r['with_re'] is None or r['with_re'].search(text)):
            hits.append({'strength': r['strength'], 'rule': r['rule'], 'note': r['note'], 'match': m.group(0)})
    return hits


def render(problem: dict) -> str:
    """The problem as the audit reads it: everything the student sees, the answer and the worked solution."""
    out = [f'Zadání:\n{problem.get("statement", "")}']
    if figure := problem.get('figure'):
        out.append('Obrázek (popis jako data):\n' + json.dumps(figure, ensure_ascii=False))
    if options := problem.get('options'):
        out.append('Možnosti:\n' + '\n'.join(f'{"ABCDE"[i]}) {o.get("text", "")}' for i, o in enumerate(options[:5])))
    out.append(f'Odpověď: {problem.get("answer", "")}')
    out.append(f'Vzorové řešení:\n{problem.get("worked_solution", "")}')
    return '\n\n'.join(out)


def check_scope(problem: dict, ask, year: int = 2027) -> dict:
    """Audit the problem against the curriculum of `year` (see the module docstring)."""
    if year not in YEARS:
        raise ValueError(f'no scope sheet for {year}')
    try:
        system, sha = prompts.render('scope', year=year, skills=skill_list(year),
                                     sheet=(DATA / f'm9_scope_{year}.md').read_text(encoding='utf-8'))
        audit = ask(system, render(problem), AUDIT_SCHEMA)
        return _judge(problem, audit, year, sha)
    except Exception as e:  # noqa: BLE001 - the contract: an exception inside a check is verdict 'error'
        return result('scope', [reason('error', f'{type(e).__name__}: {e}')], verdict='error')


_SKILL_ID = re.compile(r'\s*\(?`?\b[A-Z]{3}\.[A-Z]{2,6}(?:\.[\w-]+)?`?\)?')


def _no_ids(text) -> str:
    """An audit text without skill ids (ALG.VYR.rozdil): the rewrite reads it, and the writer never
    sees the skills (generator_design.md principle 2)."""
    return _SKILL_ID.sub('', text or '').strip()


def _judge(problem: dict, audit: dict, year: int, sha: str) -> dict:
    table = skills(year)
    verdict = audit.get('verdict')
    if verdict not in VERDICTS:
        raise ValueError(f'audit verdict {verdict!r}')
    steps = audit.get('steps') or []
    reasons, flags, unknown = [], [], []
    fixable = verdict != 'out'

    if verdict == 'out':
        reasons.append(reason('out', _no_ids(audit.get('reason')) or 'Úloha vyžaduje látku mimo učivo.',
                              [s['rule'] for s in steps if s.get('out_of_scope')]))
    elif verdict == 'solution_out':
        reasons.append(reason('solution-out', _no_ids(audit.get('reason')) or 'Řešení používá postup mimo učivo.',
                              {'alternative': _no_ids(audit.get('in_scope_alternative')),
                               'rules': [s['rule'] for s in steps if s.get('out_of_scope')]}))
    else:
        for i, s in enumerate(steps):
            if s.get('out_of_scope'):
                reasons.append(reason('step-out', f'Krok řešení je mimo učivo: {_no_ids(s.get("text") or s.get("rule"))}',
                                      {'step': i, 'rule': s.get('rule', '')}))

    for i, s in enumerate(steps):
        for sid in s.get('skills') or []:
            row = table.get(sid)
            if row is None:
                unknown.append(sid)
            elif row['status'] == f'out_{year}':
                # The writer reads the message and never sees the skills: the id stays in the detail.
                reasons.append(reason('skill-out', f'Krok řešení „{_no_ids(s.get("text"))}“ používá postup, který '
                                      f'v roce {year} není v učivu.', {'step': i, 'skill': sid}))
            elif row['status'] != 'in':
                flags.append({'kind': 'skill', 'skill': sid, 'status': row['status'], 'note': row['note']})

    for where, text in (('statement', seen_text(problem)),
                        ('solution', f'{problem.get("answer", "")}\n{problem.get("worked_solution", "")}')):
        for hit in scan(text, year):
            if hit['strength'] == 'fail':
                reasons.append(reason('tripwire', f'{"Zadání" if where == "statement" else "Řešení"} obsahuje '
                                      f'„{hit["match"]}“ ({hit["note"]}).', {'where': where, **hit}))
                fixable = fixable and where == 'solution'
            else:
                flags.append({'kind': 'tripwire', 'where': where, **hit})

    output = {'year': year, 'audit_verdict': verdict, 'steps': steps, 'reason': audit.get('reason', ''),
              'in_scope_alternative': audit.get('in_scope_alternative', ''), 'unsure': audit.get('unsure') or [],
              'review_flags': flags, 'unknown_skills': sorted(set(unknown)), 'prompt_sha': sha}
    return result('scope', reasons, fixable=fixable, output=output)
