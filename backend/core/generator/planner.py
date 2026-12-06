"""The planner: designs a set of problems before the writer writes (generator_design/08).

Variety is chosen before writing, not filtered after it: throwing out four of five similar problems
still leaves a dull set. The work is split between code and the AI, because the AI has the same
habits as the writer:

1. CODE sets the limits (`limits`). Which skills the set must contain: the topic's 2027 skills that
   the bank has least of, measured against how often CERMAT tests them (each skill's target share is
   its share of the real items, plus one so a skill in scope but never tested still turns up). Which
   kinds of situation are used up: the most frequent ones among the bank's briefs.
2. The AI PLANS the set (`plan`, prompts/planner.md). It sees the topic profile (profiles.describe:
   how CERMAT tests the topic, never a real task's wording), the bank's problems of the topic and the
   limits, and returns one brief per problem: skill, an optional second skill, kind of situation, the
   situation in one sentence, direction of the question, format, the move the student has to make.
3. CODE checks the plan (`check_plan`). A broken rule goes back to the AI once with the reasons;
   briefs still breaking a rule are dropped.

The writer then writes one problem per brief (prompts/writer_briefs.md) and never sees the profile.
Each problem keeps its brief (`problem['brief']`), stored with the candidate in the trace; the bank
reads it back from there, so the next plan knows what the bank holds.
"""
from __future__ import annotations

import math
import random
from collections import Counter

from backend.core.generator import ai, baseline, profiles, prompts

DIRECTIONS = ('dopředu', 'zpětně', 'posouzení')
FORMATS = ('otevřená', 'výběr A–E')
REQUIRED_SHARE = 0.6            # this share of the set's problems get a skill chosen by code
AVOID_SITUATIONS = 3            # the most used kinds of situation in the bank, left out this time
BANK_SHOWN = 40                 # the newest bank problems the planner sees
STATEMENT_CHARS = 180

BRIEF_SCHEMA = {
    'type': 'object',
    'properties': {
        'skill': {'type': 'string'},
        'second_skill': {'type': 'string'},
        'situation_kind': {'type': 'string'},
        'situation': {'type': 'string'},
        'direction': {'type': 'string', 'enum': list(DIRECTIONS)},
        'format': {'type': 'string', 'enum': list(FORMATS)},
        'move': {'type': 'string'},
        'why_new': {'type': 'string'},
    },
    'required': ['skill', 'second_skill', 'situation_kind', 'situation', 'direction', 'format', 'move', 'why_new'],
}
PLAN_SCHEMA = {'type': 'object', 'properties': {'briefs': {'type': 'array', 'items': BRIEF_SCHEMA}},
               'required': ['briefs']}


def _kind(text: str) -> str:
    return ' '.join((text or '').lower().split())


def usage(bank_problems) -> dict:
    """What the bank's problems used, from their briefs: skills (main), kinds of situation, and how
    many problems have no brief (written before the planner)."""
    briefs = [p.get('brief') for p in bank_problems]
    return {'skills': Counter(b['skill'] for b in briefs if b),
            'situations': Counter(_kind(b['situation_kind']) for b in briefs if b and b.get('situation_kind')),
            'without_brief': sum(1 for b in briefs if not b)}


def limits(topic_id: str, count: int, bank_problems=(), rng: random.Random | None = None) -> dict:
    """The rules code sets for one plan: required skills, allowed main skills, kinds of situation to avoid."""
    rng = rng or random.Random()
    profile = profiles.profile(topic_id)
    skills = [s for s in profile['skills'] if s['status_2027'] == 'in']
    if not skills:
        raise ValueError(f'topic {topic_id!r} has no skill on the 2027 list')
    used = usage(bank_problems)
    weight = {s['id']: s['items'] + 1 for s in skills}
    total = sum(weight.values())
    planned = sum(used['skills'][s] for s in weight) + count
    deficit = {s: weight[s] / total * planned - used['skills'][s] for s in weight}
    order = sorted(weight, key=lambda s: (-deficit[s], rng.random()))
    need = min(len(order), max(1, math.ceil(count * REQUIRED_SHARE)))
    avoid = [k for k, n in used['situations'].most_common(AVOID_SITUATIONS) if n >= 2]
    return {'count': count, 'required': order[:need], 'allowed': [s['id'] for s in skills],
            'avoid_situations': avoid, 'usage': {'skills': dict(used['skills']),
                                                 'situations': dict(used['situations']),
                                                 'without_brief': used['without_brief']}}


def check_plan(briefs: list[dict], lim: dict) -> tuple[list[dict], list[str]]:
    """The briefs that keep the rules, and the reasons (Czech) for the rules broken."""
    second_ok = {s for s, r in profiles.skills_2027().items() if r['status'] == 'in'}
    reasons, good, kinds, pairs = [], [], set(), set()
    for n, b in enumerate(briefs, 1):
        bad = []
        if b.get('skill') not in lim['allowed']:
            bad.append(f'hlavní dovednost {b.get("skill")!r} není mezi povolenými')
        second = (b.get('second_skill') or '').strip()
        if second and (second not in second_ok or second == b.get('skill')):
            bad.append(f'druhá dovednost {second!r} není jiná dovednost ze seznamu 2027')
        kind = _kind(b.get('situation_kind'))
        if not kind or kind in lim['avoid_situations']:
            bad.append(f'druh situace {b.get("situation_kind")!r} je prázdný nebo vyloučený')
        elif kind in kinds:
            bad.append(f'druh situace {b.get("situation_kind")!r} už má jiný brief')
        if (b.get('skill'), b.get('direction')) in pairs:
            bad.append('stejnou hlavní dovednost i směr otázky už má jiný brief')
        if bad:
            reasons += [f'brief {n}: {x}' for x in bad]
            continue
        kinds.add(kind)
        pairs.add((b['skill'], b['direction']))
        good.append(dict(b, second_skill=second))
    main = {b['skill'] for b in good}
    reasons += [f'chybí brief s hlavní dovedností {s}' for s in lim['required'] if s not in main]
    if len(briefs) != lim['count']:
        reasons.append(f'briefů je {len(briefs)}, mají být {lim["count"]}')
    return good, reasons


def bank_text(bank_problems, limit: int = BANK_SHOWN) -> str:
    """The bank's problems as the planner reads them: brief tags where known, the statement's start."""
    lines = []
    for p in list(bank_problems)[:limit]:
        b = p.get('brief')
        tag = f'[{b["skill"]}; {b.get("situation_kind", "")}; {b.get("direction", "")}] ' if b else ''
        text = ' '.join((p.get('statement') or '').split())
        lines.append(f'- {tag}{text[:STATEMENT_CHARS]}{"…" if len(text) > STATEMENT_CHARS else ""}')
    rest = len(list(bank_problems)) - len(lines)
    if rest > 0:
        lines.append(f'(a {rest} starších)')
    return '\n'.join(lines) or '(zatím žádné)'


def planner_inputs(topic: dict, lim: dict, bank_problems, retry: list[str] | None = None) -> dict:
    """The values prompts/planner.md is rendered with (stored on the traced step for replay)."""
    retry_line = ''
    if retry:
        retry_line = ('\n\nMinulý návrh porušil pravidla, oprav to:\n' + '\n'.join(f'- {r}' for r in retry))
    return {'count': lim['count'], 'topic_name': topic['name'], 'topic_id': topic['id'],
            'profile': profiles.describe(topic['id']), 'bank_count': len(list(bank_problems)),
            'bank': bank_text(bank_problems), 'required': ', '.join(lim['required']),
            'allowed': ', '.join(lim['allowed']), 'avoid': ', '.join(lim['avoid_situations']) or '(žádné)',
            'retry': retry_line}


def plan(topic_id: str, count: int, ask: ai.Ask, bank_problems=(), rng: random.Random | None = None,
         traced_ask=None) -> tuple[list[dict], dict]:
    """The briefs for `count` problems and the limits they were planned under. `traced_ask(inputs)`,
    when given, returns the ask to use for a call rendered with those inputs (the pipeline traces it).
    Raises RuntimeError when no brief keeps the rules."""
    topic = {t['id']: t for t in baseline.topics()}.get(topic_id)
    if topic is None:
        raise ValueError(f'unknown topic {topic_id!r}')
    bank_problems = list(bank_problems)
    lim = limits(topic_id, count, bank_problems, rng)
    system = prompts.render('planner_system')[0]
    retry, good = None, []
    for _ in range(2):
        inputs = planner_inputs(topic, lim, bank_problems, retry)
        call = traced_ask(inputs) if traced_ask else ask
        out = call(system, prompts.render('planner', **inputs)[0], PLAN_SCHEMA)
        good, retry = check_plan(out.get('briefs') or [], lim)
        if not retry:
            break
    if not good:
        raise RuntimeError(f'the planner gave no brief that keeps the rules: {"; ".join(retry or [])}')
    return good[:count], dict(lim, broken=retry or [])


def briefs_text(briefs: list[dict]) -> str:
    """The briefs as the writer reads them."""
    out = []
    for n, b in enumerate(briefs, 1):
        skill = b['skill'] + (f' + {b["second_skill"]}' if b.get('second_skill') else '')
        out.append(f'{n}. Dovednost: {skill}\n   Situace: {b["situation"]}\n   Směr otázky: {b["direction"]}; '
                   f'formát: {b["format"]}\n   Co má žák udělat: {b["move"]}')
    return '\n'.join(out)


def writer_inputs(topic: dict, briefs: list[dict]) -> dict:
    return {'count': len(briefs), 'topic_name': topic['name'], 'topic_id': topic['id'],
            'briefs': briefs_text(briefs), 'figure_guide': prompts.render('figure_guide')[0]}


def write(topic_id: str, briefs: list[dict], ask: ai.Ask) -> list[dict]:
    """One problem per brief, in one writer call, each with its brief attached; then the figure repair.
    A brief the writer left out has no problem; extra problems are dropped."""
    by_id = {t['id']: t for t in baseline.topics()}
    topic = by_id[topic_id]
    system = prompts.render('writer_system', map=baseline.load_map())[0]
    out = ask(system, prompts.render('writer_briefs', **writer_inputs(topic, briefs))[0], baseline.PROBLEM_SCHEMA)
    problems = (out.get('problems') or [])[:len(briefs)]
    for p, b in zip(problems, briefs):
        p['topics'] = [t for t in p.get('topics', []) if t in by_id] or [topic_id]
        p['brief'] = b
    baseline.repair_figures(problems, ask)
    return problems
