"""The evaluation harness: run a generator variant on a fixed test set and measure its writer
(generator_design.md §4.10, §6 step 3; the spec is analysis/generator_design/01_evaluation.md).

    result = run_variant('baseline', VARIANTS['baseline'], claude_cli)
    json_path, md_path = save(result)
    print(format_compare(compare(load(a), load(b))))

What it measures, and why so:
- Every request of the test set (topic × run × problems per run, `test_set`) is one traced pipeline run
  (`pipeline.generate` with every check). Eval problems are never saved to the bank.
- The metrics are computed on the FIRST DRAFT of every problem: the checks' verdicts on what the writer
  wrote, before any rewrite, so that a rewrite cannot hide the writer's errors. They are read back from
  the trace (the draft candidate and its check steps). The status after the rewrite is reported beside.
- Repetition across runs: the runs of one topic go in order, and each run gets the drafts of the earlier
  runs as its "bank", so the pipeline's repeat check judges every problem against them (ids 'r<run>-<n>';
  the problems earlier in the same run keep the pipeline's ids 'run-<n>'). This is how the bank fills in
  practice. A cheap code measure sits beside it: character 3-gram Jaccard of statements and answers.
- `compare(a, b)` applies 01 §4: gates as counts; any other score counts as a difference only when it
  points the same way in at least 5 of 6 topics (the same share of fewer topics); else "no difference".
  Style statistics are information, never a score (01 §2.4a).

A variant is a name and a config; the config says which writer to use: 'baseline' (one writer call
for the topic) or 'planned' (the planner's briefs, then one problem per brief; generator_design/08).
"""
from __future__ import annotations

import functools
import json
import math
import re
import statistics
import time
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Callable

from backend.core.generator import ai, pipeline
from backend.core.generator.checks import copy
from backend.core.generator.trace import DbTrace, MemoryTrace, Trace

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / 'analysis' / 'generator_eval'
TOPICS = ('procenta', 'zlomky', 'slovni-ulohy', 'telesa', 'data', 'usudek')   # 01 §1
RUNS, PER_RUN = 2, 5
VARIANTS = {'baseline': {'writer': 'baseline'}, 'planned': {'writer': 'planned'}}
# the seam for writers: same signature as pipeline.generate
WRITERS = {'baseline': functools.partial(pipeline.generate, plan=False),
           'planned': functools.partial(pipeline.generate, plan=True)}

# code-check reasons that mean the stored answer or a calculation is wrong (the correctness gate)
WRONG_CODE = ('calculation-wrong', 'key-mismatch')
# the worked solution does not end at the answer: often a closing remark, not a wrong answer (the first
# small run: 'final-value-mismatch' on a right answer the solver confirmed), so counted apart
LOOSE_CODE = ('answer-not-in-solution', 'final-value-mismatch')
ILL_POSED = ('ambiguous', 'unsolvable', 'several_answers', 'needs_calculator')
STEP_GROUPS = {'write': ('plan', 'write', 'figure-repair'), 'check': pipeline.ALL, 'rewrite': ('rewrite',)}


# ---------------------------------------------------------------- the test set

def test_set(topics=TOPICS, runs: int = RUNS, per_run: int = PER_RUN) -> list[dict]:
    """The requests: one per topic and run, in run order within a topic."""
    return [{'topic': t, 'run': r, 'count': per_run} for t in topics for r in range(1, runs + 1)]


# ---------------------------------------------------------------- running a variant

def run_variant(name: str, config: dict, ask: ai.Ask, trace_factory: Callable[[], Trace] = MemoryTrace, *,
                requests: list[dict] | None = None, solve_ask: ai.Ask | None = None,
                db_path: str | Path = copy.DB_PATH, checks=pipeline.ALL, year: int = 2027,
                experiment_id: str | None = None, log: Callable[[str], None] | None = None) -> dict:
    """Run the variant on every request (default `test_set()`) and measure it. Each request is one run
    with a fresh trace from `trace_factory`, tagged with the variant and the experiment; with a DbTrace
    the experiment is a gen_experiments row (created unless `experiment_id` is given). A run whose writer
    fails is recorded with its error and the others go on. Returns {meta, runs, problems, metrics}."""
    writer = WRITERS.get(config.get('writer'))
    if writer is None:
        raise ValueError(f'unknown writer {config.get("writer")!r}; known: {", ".join(WRITERS)}')
    requests = requests or test_set()
    meta = {'variant': name, 'config': config, 'date': date.today().isoformat(), 'requests': requests,
            'checks': list(checks), 'year': year, 'experiment_id': experiment_id}
    runs, problems, earlier = [], [], {}
    for req in requests:
        trace = trace_factory()
        if isinstance(trace, DbTrace) and meta['experiment_id'] is None:
            meta['experiment_id'] = start_experiment(trace.conn, f'eval {name} {meta["date"]}', requests,
                                                     [{'name': name, 'config': config}])
        record = _tee(trace, name, meta['experiment_id'])
        bank = earlier.setdefault(req['topic'], [])
        started = time.monotonic()
        error, candidates = None, []
        try:
            candidates = writer(req['topic'], req['count'], ask=ask, trace=trace, solve_ask=solve_ask,
                                bank_problems=list(bank), db_path=db_path, checks=checks, year=year,
                                trigger='experiment')
        except Exception as e:  # noqa: BLE001 - one failed run must not stop the experiment
            error = f'{type(e).__name__}: {e}'
        run_row = record.runs[0] if record.runs else {}
        found = [_problem(req, record, c) for c in candidates]
        bank += [dict(p['draft'], id=f'r{req["run"]}-{p["position"]}') for p in found]
        problems += found
        runs.append({'topic': req['topic'], 'run': req['run'], 'count': req['count'], 'run_id': trace.run_id,
                     'error': error, 'problems': len(found), 'seconds': round(time.monotonic() - started, 1),
                     **{k: run_row.get(k) for k in ('cost_usd', 'input_tokens', 'output_tokens',
                                                    'cache_read_tokens', 'cache_write_tokens')},
                     'cost_by_step': _cost_by_group(record.steps)})
        if 'run_config' not in meta and run_row.get('config'):     # prompt shas and models, as the trace has them
            meta['run_config'], meta['git_commit'] = run_row['config'], run_row.get('git_commit')
        if log:
            statuses = Counter(p['status'] for p in found)
            log(f'{req["topic"]} run {req["run"]}: {len(found)} problems, '
                f'{", ".join(f"{k} {v}" for k, v in sorted(statuses.items()))}, '
                f'{runs[-1]["seconds"]:.0f} s, ${float(run_row.get("cost_usd") or 0):.2f}' + (f'  ERROR {error}' if error else ''))
    return {'meta': meta, 'runs': runs, 'problems': problems, 'metrics': metrics(problems, runs)}


def start_experiment(conn, name: str, requests: list[dict], variants: list[dict], notes: str | None = None) -> str:
    """Insert a gen_experiments row; returns its id."""
    from psycopg.types.json import Jsonb
    row = conn.execute('insert into gen_experiments (name, requests, variants, notes) values (%s, %s, %s, %s) '
                       'returning id', (name, Jsonb(requests), Jsonb(variants), notes)).fetchone()
    conn.commit()
    return str(row['id'] if isinstance(row, dict) else row[0])


def _tee(trace: Trace, variant: str, experiment_id: str | None) -> MemoryTrace:
    """Copy everything `trace` writes into a MemoryTrace (whatever its own sink), and tag its run with
    the variant and the experiment (the pipeline names its own variant). Returns the copy."""
    record = MemoryTrace()
    for name in ('_write_run', '_write_candidate', '_write_step', '_update'):
        sink, mirror = getattr(trace, name), getattr(record, name)
        setattr(trace, name, lambda *a, _s=sink, _m=mirror: (_s(*a), _m(*a))[0])
    start = trace.start
    trace.start = lambda request, config, **kw: start(request, config, **{**kw, 'variant': variant,
                                                                        'experiment_id': experiment_id})
    return record


def _problem(req: dict, record: MemoryTrace, candidate: dict) -> dict:
    """One problem as the evaluation keeps it: the first draft, the checks' verdicts on it (read from
    the trace), and what the pipeline finally decided."""
    rows = {c['id']: c for c in record.candidates}
    draft = rows[candidate['cid']]
    while draft['parent_id']:
        draft = rows[draft['parent_id']]
    steps = [s for s in record.steps if s['candidate_id'] == draft['id'] and s['kind'] in pipeline.ALL]
    checks = {s['kind']: _compact(s) for s in steps}
    problem = {k: v for k, v in draft['problem'].items() if k != 'figure_issues'}
    out = {'topic': req['topic'], 'run': req['run'], 'position': draft['position'], 'draft': problem,
           'checks': checks, 'status': candidate['status'], 'rewritten': candidate['rewritten']}
    if candidate['rewritten']:
        out['final_answer'] = candidate['problem'].get('answer')
    return out


def _compact(step: dict) -> dict:
    """A check step reduced to what the metrics and a reader need."""
    reasons = [{'code': r.get('code'), 'message': r.get('message', '')} for r in step.get('reasons') or []]
    if step.get('error'):
        reasons.append({'code': 'error', 'message': step['error']})
    c = {'verdict': step.get('verdict') or 'error', 'reasons': reasons}
    out = step.get('output') or {}
    kind = step['kind']
    if kind == 'code':
        c['notes'] = [n.get('code') for n in out.get('notes') or []]
    elif kind == 'solve' and isinstance(out.get('reply'), dict):
        c['solver_answer'] = out['reply'].get('answer')
    elif kind == 'scope':
        c['audit_verdict'] = out.get('audit_verdict')
    elif kind in ('copy', 'repeat'):
        c['close'] = out.get('close') or []
        c['matched'] = [p.get('candidate') for p in out.get('pairs') or [] if p.get('verdict') == 'copy']
    return c


def _cost_by_group(steps: list[dict]) -> dict:
    return {g: round(sum(float(s.get('cost_usd') or 0) for s in steps if s['kind'] in kinds), 4)
            for g, kinds in STEP_GROUPS.items()}


# ---------------------------------------------------------------- metrics

def metrics(problems: list[dict], runs: list[dict]) -> dict:
    """The metrics overall and per topic (01 §2)."""
    topics = list(dict.fromkeys([r['topic'] for r in runs] + [p['topic'] for p in problems]))
    return {'overall': group_metrics(problems, runs),
            'topics': {t: group_metrics([p for p in problems if p['topic'] == t], [r for r in runs if r['topic'] == t])
                       for t in topics}}


def _codes(p: dict, check: str) -> list[str]:
    return [r['code'] for r in p['checks'].get(check, {}).get('reasons', [])]


def _failed(p: dict, check: str) -> bool:
    return p['checks'].get(check, {}).get('verdict') == 'fail'


def group_metrics(problems: list[dict], runs: list[dict]) -> dict:
    """All metrics of one group of problems (a topic, or everything) with the runs that made them."""
    n = len(problems)
    wrong_by = Counter()
    for p in problems:
        wrong_by.update(c for c in set(_codes(p, 'solve')) if c == 'answer-mismatch')
        wrong_by.update(c for c in set(_codes(p, 'code')) if c in WRONG_CODE)
    wrong = sum(1 for p in problems if 'answer-mismatch' in _codes(p, 'solve')
                or set(_codes(p, 'code')) & set(WRONG_CODE))
    ill = Counter(c for p in problems for c in set(_codes(p, 'solve')) if c in ILL_POSED)
    checks = pipeline.ALL
    not_run = {c: sum(1 for p in problems if c not in p['checks']) for c in checks}
    errors = {c: sum(1 for p in problems if p['checks'].get(c, {}).get('verdict') == 'error') for c in checks}
    scope = Counter(p['checks'].get('scope', {}).get('audit_verdict') or 'not_run' for p in problems)
    code_reasons = Counter(c for p in problems for c in set(_codes(p, 'code')))
    notes = Counter(c for p in problems for c in set(p['checks'].get('code', {}).get('notes', [])))
    words = [_words(p['draft']) for p in problems]
    seconds = sum(r['seconds'] or 0 for r in runs)
    cost = sum(float(r.get('cost_usd') or 0) for r in runs)
    tokens = sum((r.get(k) or 0) for r in runs for k in ('input_tokens', 'output_tokens', 'cache_read_tokens',
                                                         'cache_write_tokens'))
    status = Counter(p['status'] for p in problems)
    ok = status.get('ok', 0)
    return {
        'problems': n, 'runs': len(runs), 'runs_failed': sum(1 for r in runs if r['error']),
        'status_after_rewrite': {s: status.get(s, 0) for s in ('ok', 'review', 'rejected')},
        'rewritten': sum(1 for p in problems if p['rewritten']),
        'gates': {'wrong_answers': wrong, 'wrong_by': dict(wrong_by),
                  'copies': sum(1 for p in problems if _failed(p, 'copy')),
                  'close_to_real': sum(1 for p in problems if p['checks'].get('copy', {}).get('close'))},
        'solution_not_ending_at_answer': sum(1 for p in problems if set(_codes(p, 'code')) & set(LOOSE_CODE)),
        'ill_posed': dict(ill), 'ill_posed_problems': sum(1 for p in problems if set(_codes(p, 'solve')) & set(ILL_POSED)),
        'check_errors': {c: k for c, k in errors.items() if k}, 'checks_not_run': {c: k for c, k in not_run.items() if k},
        # a check is missing only when it was not asked for or a code check had already failed
        'drafts_passing_all': sum(1 for p in problems if p['checks']
                                  and all(c['verdict'] in ('pass', 'skip') for c in p['checks'].values())),
        'scope': {k: scope.get(k, 0) for k in ('in', 'solution_out', 'out', 'not_run')},
        'scope_reasons': dict(Counter(c for p in problems for c in set(_codes(p, 'scope')))),
        'code': {'failed': sum(1 for p in problems if _failed(p, 'code')), 'by_reason': dict(code_reasons.most_common())},
        'style': {'words_mean': round(statistics.mean(words), 1) if words else None,
                  'words_median': statistics.median(words) if words else None,
                  'answer_types': dict(Counter(p['draft'].get('answer_type') for p in problems)),
                  'notes': dict(notes.most_common())},
        'figures': {'with_figure': sum(1 for p in problems if p['draft'].get('figure')),
                    'with_issues': sum(1 for p in problems if _failed(p, 'figure'))},
        'diversity': diversity(problems),
        'cost': {'usd': round(cost, 4), 'tokens': tokens, 'seconds': round(seconds, 1),
                 'usd_per_problem': round(cost / n, 4) if n else None,
                 'seconds_per_problem': round(seconds / n, 1) if n else None,
                 'usd_per_ok': round(cost / ok, 4) if ok else None,
                 'by_step': {g: round(sum(r['cost_by_step'].get(g, 0) for r in runs), 4) for g in STEP_GROUPS}},
    }


def _words(p: dict) -> int:
    """Words a student reads (statement and options), counted as check_code counts them."""
    text = ' '.join([p.get('statement') or ''] + [o.get('text', '') for o in p.get('options') or []])
    return len(re.findall(r'[^\W\d_]{2,}', text))


def _grams(text: str, n: int = 3) -> set[str]:
    t = re.sub(r'\s+', ' ', (text or '').lower()).strip()
    return {t[i:i + n] for i in range(max(len(t) - n + 1, 1))} if t else set()


def jaccard(a: str, b: str) -> float:
    """Character 3-gram Jaccard similarity of two texts (0 = nothing shared, 1 = the same grams)."""
    ga, gb = _grams(a), _grams(b)
    return len(ga & gb) / len(ga | gb) if ga or gb else 1.0


def answer_text(p: dict) -> str:
    """The answer as a value: the key option's text for a choice problem, else the answer."""
    answer = str(p.get('answer') or '').strip()
    options = p.get('options') or []
    if p.get('answer_type') == 'choice' and len(answer) == 1 and 'A' <= answer <= 'E':
        i = ord(answer) - ord('A')
        if i < len(options):
            return str(options[i].get('text', '')).strip()
    return answer


def _mean(xs):
    return round(statistics.mean(xs), 3) if xs else None


def diversity(problems: list[dict]) -> dict:
    """Repetition within a run and across the runs of a topic (01 §2.5). `later` are the problems of
    runs after the first; each is compared with the earlier runs of its topic."""
    within, cross_st, cross_ans, same_answer = [], [], [], 0
    later = []
    for p in problems:
        same_run = [q for q in problems if q['topic'] == p['topic'] and q['run'] == p['run'] and q['position'] < p['position']]
        within += [jaccard(p['draft'].get('statement'), q['draft'].get('statement')) for q in same_run]
        before = [q for q in problems if q['topic'] == p['topic'] and q['run'] < p['run']]
        if not before:
            continue
        later.append(p)
        cross_st.append(max(jaccard(p['draft'].get('statement'), q['draft'].get('statement')) for q in before))
        cross_ans.append(max(jaccard(answer_text(p['draft']), answer_text(q['draft'])) for q in before))
        mine = _norm_answer(answer_text(p['draft']))
        same_answer += any(mine and mine == _norm_answer(answer_text(q['draft'])) for q in before)
    matched = [m for p in problems for m in p['checks'].get('repeat', {}).get('matched', [])]
    repeat_cross = sum(1 for p in later if any(not m.startswith('run-') for m in p['checks'].get('repeat', {}).get('matched', [])))
    return {
        'repeat_within_run': sum(1 for p in problems if any(m.startswith('run-') for m in p['checks'].get('repeat', {}).get('matched', []))),
        'repeat_across_runs': repeat_cross, 'later_problems': len(later),
        'repeat_rate_across_runs': round(repeat_cross / len(later), 3) if later else None,
        'repeat_pairs': len(matched),
        'statement_similarity_within_run': _mean(within),
        'statement_similarity_across_runs': _mean(cross_st),
        'answer_similarity_across_runs': _mean(cross_ans),
        'same_answer_across_runs': same_answer,
    }


def _norm_answer(text: str) -> str:
    return re.sub(r'\s+', '', text.lower()).replace('.', ',')


# ---------------------------------------------------------------- comparing two variants

def _rate(count_key: Callable[[dict], float | None]) -> Callable[[dict], float | None]:
    return lambda m: (count_key(m) / m['problems']) if m['problems'] and count_key(m) is not None else None


# (name, value from a group's metrics, which direction is better)
SCORES = [
    ('scope in (share)', _rate(lambda m: m['scope']['in']), 'higher'),
    ('ill-posed (share)', _rate(lambda m: m['ill_posed_problems']), 'lower'),
    ('code check failed (share)', _rate(lambda m: m['code']['failed']), 'lower'),
    ('solution not ending at the answer (share)', _rate(lambda m: m['solution_not_ending_at_answer']), 'lower'),
    ('figure issues (share)', _rate(lambda m: m['figures']['with_issues']), 'lower'),
    ('drafts passing all checks (share)', _rate(lambda m: m['drafts_passing_all']), 'higher'),
    ('ok after rewrite (share)', _rate(lambda m: m['status_after_rewrite']['ok']), 'higher'),
    ('repeat across runs (share)', lambda m: m['diversity']['repeat_rate_across_runs'], 'lower'),
    ('statement similarity across runs', lambda m: m['diversity']['statement_similarity_across_runs'], 'lower'),
    ('statement similarity within run', lambda m: m['diversity']['statement_similarity_within_run'], 'lower'),
    ('cost per ok problem ($)', lambda m: m['cost']['usd_per_ok'], 'lower'),
]
GATES = [('wrong answers', lambda m: m['gates']['wrong_answers']), ('copies of real tasks', lambda m: m['gates']['copies'])]
SHARE = 5 / 6       # 01 §4: the same direction in at least 5 of the 6 topics


def compare(a: dict, b: dict) -> dict:
    """Variant b against variant a (each a run_variant result or a loaded file) by the rules of 01 §4.
    Gates: the counts; fewer is better, equal is no difference, and any copy in b blocks it.
    Scores: per topic both have; a difference only if it points the same way in ≥ 5/6 of them."""
    ma, mb = a['metrics'], b['metrics']
    topics = [t for t in ma['topics'] if t in mb['topics']]
    need = math.ceil(SHARE * len(topics)) if topics else 0
    rows = []
    for name, get in GATES:
        va, vb = get(ma['overall']), get(mb['overall'])
        verdict = 'no difference' if va == vb else (f'{b["meta"]["variant"]} fewer' if vb < va else f'{b["meta"]["variant"]} more')
        if name.startswith('copies') and vb:
            verdict += f'; {b["meta"]["variant"]} blocked until fixed'
        rows.append({'metric': name, 'kind': 'gate', 'a': va, 'b': vb, 'verdict': verdict})
    for name, get, better in SCORES:
        signs = []
        for t in topics:
            va, vb = get(ma['topics'][t]), get(mb['topics'][t])
            if va is None or vb is None:
                continue
            d = (vb - va) if better == 'higher' else (va - vb)
            signs.append((d > 1e-9) - (d < -1e-9))
        up, down = signs.count(1), signs.count(-1)
        if len(signs) == len(topics) and topics and up >= need:
            verdict = f'{b["meta"]["variant"]} better ({up} of {len(topics)} topics)'
        elif len(signs) == len(topics) and topics and down >= need:
            verdict = f'{b["meta"]["variant"]} worse ({down} of {len(topics)} topics)'
        else:
            verdict = 'no difference'
        rows.append({'metric': name, 'kind': 'score', 'a': get(ma['overall']), 'b': get(mb['overall']),
                     'verdict': verdict, 'topics_better': up, 'topics_worse': down, 'topics': len(topics)})
    return {'a': a['meta']['variant'], 'b': b['meta']['variant'], 'a_date': a['meta']['date'],
            'b_date': b['meta']['date'], 'topics': topics, 'rows': rows,
            'same_requests': a['meta']['requests'] == b['meta']['requests']}


def _fmt(v) -> str:
    if v is None:
        return '–'
    if isinstance(v, float):
        return f'{v:.3f}' if abs(v) < 1 else f'{v:.2f}'
    return str(v)


def format_compare(c: dict) -> str:
    """The comparison as a short plain-text table."""
    head = f'{c["a"]} ({c["a_date"]}) vs {c["b"]} ({c["b_date"]}), topics: {", ".join(c["topics"])}'
    lines = [head] + ([] if c['same_requests'] else ['WARNING: the two ran on different requests']) + ['']
    w = max(len(r['metric']) for r in c['rows'])
    lines.append(f'{"metric":<{w}}  {c["a"]:>10}  {c["b"]:>10}  verdict')
    for r in c['rows']:
        lines.append(f'{r["metric"]:<{w}}  {_fmt(r["a"]):>10}  {_fmt(r["b"]):>10}  {r["verdict"]}')
    return '\n'.join(lines)


# ---------------------------------------------------------------- files

def save(result: dict, folder: str | Path = OUT_DIR) -> tuple[Path, Path]:
    """Write <date>_<variant>.json (a suffix -2, -3 … if taken) and a markdown summary beside it."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stem = f'{result["meta"]["date"]}_{result["meta"]["variant"]}'
    n, name = 1, stem
    while (folder / f'{name}.json').exists():
        n += 1
        name = f'{stem}-{n}'
    json_path, md_path = folder / f'{name}.json', folder / f'{name}.md'
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
    md_path.write_text(summary_markdown(result), encoding='utf-8')
    return json_path, md_path


def load(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding='utf-8'))


def summary_markdown(result: dict) -> str:
    """A short readable summary: one table (topics × main metrics), then every problem a gate caught."""
    meta, m = result['meta'], result['metrics']
    per_run = sorted({r['count'] for r in meta['requests']})
    runs = max((r['run'] for r in meta['requests']), default=0)
    lines = [f'# Evaluation {meta["variant"]}, {meta["date"]}', '',
             f'Variant config `{json.dumps(meta["config"])}`, git `{meta.get("git_commit")}`, '
             f'{len(m["topics"])} topics × {runs} runs × {"/".join(map(str, per_run))} problems, checks on the first draft '
             f'(before any rewrite), scope year {meta["year"]}. Generated by `backend/core/generator/evaluate.py`.', '']
    cols = [('problems', lambda g: g['problems']),
            ('wrong answers', lambda g: g['gates']['wrong_answers']),
            ('copies', lambda g: g['gates']['copies']),
            ('ill-posed', lambda g: g['ill_posed_problems']),
            ('solution not ending at answer', lambda g: g['solution_not_ending_at_answer']),
            ('scope in / sol_out / out', lambda g: '{in} / {solution_out} / {out}'.format(**g['scope'])),
            ('code failed', lambda g: g['code']['failed']),
            ('figure issues', lambda g: f'{g["figures"]["with_issues"]} of {g["figures"]["with_figure"]}'),
            ('drafts passing all', lambda g: g['drafts_passing_all']),
            ('ok / review / rejected after rewrite', lambda g: '{ok} / {review} / {rejected}'.format(**g['status_after_rewrite'])),
            ('repeats within run / across runs', lambda g: f'{g["diversity"]["repeat_within_run"]} / '
                                                         f'{g["diversity"]["repeat_across_runs"]}'),
            ('similarity within / across runs', lambda g: f'{_fmt(g["diversity"]["statement_similarity_within_run"])} / '
                                                        f'{_fmt(g["diversity"]["statement_similarity_across_runs"])}'),
            ('words (median)', lambda g: _fmt(g['style']['words_median'])),
            ('cost $ / per problem / per ok', lambda g: f'{g["cost"]["usd"]:.2f} / {_fmt(g["cost"]["usd_per_problem"])} / '
                                                      f'{_fmt(g["cost"]["usd_per_ok"])}'),
            ('minutes', lambda g: f'{g["cost"]["seconds"] / 60:.1f}')]
    groups = list(m['topics'].items()) + [('all', m['overall'])]
    lines.append('| | ' + ' | '.join(t for t, _ in groups) + ' |')
    lines.append('|---|' + '---|' * len(groups))
    for label, get in cols:
        lines.append(f'| {label} | ' + ' | '.join(str(get(g)) for _, g in groups) + ' |')
    o = m['overall']
    lines += ['', f'Code-check reasons: {_counts(o["code"]["by_reason"])}. Style notes: {_counts(o["style"]["notes"])}. '
              f'Scope reasons: {_counts(o["scope_reasons"])}. Answer types: {_counts(o["style"]["answer_types"])}. '
              f'Check errors: {_counts(o["check_errors"])}. Cost by step: {_counts(o["cost"]["by_step"])}.']
    failed = [r for r in result['runs'] if r['error']]
    if failed:
        lines += ['', 'Failed runs: ' + '; '.join(f'{r["topic"]} run {r["run"]}: {r["error"]}' for r in failed)]
    caught = [p for p in result['problems'] if 'answer-mismatch' in _codes(p, 'solve')
              or set(_codes(p, 'code')) & set(WRONG_CODE + LOOSE_CODE) or _failed(p, 'copy') or set(_codes(p, 'solve')) & set(ILL_POSED)
              or _failed(p, 'repeat')]
    if caught:
        lines += ['', '## Problems a gate or the repeat check caught (first draft)', '']
        for p in caught:
            d = p['draft']
            why = [f'{c}: {r["code"]} – {r["message"][:200]}' for c in ('solve', 'code', 'copy', 'repeat')
                   for r in p['checks'].get(c, {}).get('reasons', [])
                   if c != 'code' or r['code'] in WRONG_CODE + LOOSE_CODE]
            lines.append(f'- **{p["topic"]} r{p["run"]}-{p["position"]}** ({p["status"]}'
                         f'{", rewritten" if p["rewritten"] else ""}): {_short(d.get("statement"))} '
                         f'Answer „{d.get("answer")}“.')
            lines += [f'  - {w}' for w in why]
    return '\n'.join(lines) + '\n'


def _counts(d: dict) -> str:
    return ', '.join(f'{k} {_fmt(v)}' for k, v in d.items()) or 'none'


def _short(text: str | None, n: int = 220) -> str:
    text = re.sub(r'\s+', ' ', text or '').strip()
    return text if len(text) <= n else text[:n] + ' …'
