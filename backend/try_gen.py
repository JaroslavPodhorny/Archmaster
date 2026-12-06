"""Throwaway script: run the checking generator (generator/pipeline.py) and look at its trace.

    uv run --project backend python backend/try_gen.py run procenta --count 3 [--checks code,solve] [--no-plan] [--db]
    uv run --project backend python backend/try_gen.py show <run_id>
    uv run --project backend python backend/try_gen.py replay <step_id> [--prompt-file F] [--model M]
    uv run --project backend python backend/try_gen.py eval --variant baseline [--runs 2] [--per-run 5] [--topics a,b]
    uv run --project backend python backend/try_gen.py eval --compare A.json B.json

`run` prints each candidate with its status and failing reasons, then time and cost. The trace is
kept in memory unless --db: then it is written to the gen_* tables of the database in DATABASE_URL
(backend/.env; that is the hosted Supabase unless you point it at a local Postgres) and the 'ok' and
'review' problems are saved to the bank. `show` and `replay` read that database.
`eval` runs a variant on the evaluation test set (generator/evaluate.py; trace in memory, nothing saved to
the bank) and writes analysis/generator_eval/<date>_<variant>.json and .md; `eval --compare` prints the
comparison of two such files by the rules of generator_design/01 §4.
Needs the `claude` command line signed in (`claude auth login`).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.core import db, generator, problem_bank  # noqa: E402
from backend.core.generator import evaluate, pipeline, trace  # noqa: E402


def print_candidate(n: int, c: dict) -> None:
    p = c['problem']
    print(f'\n=== {n}. {c["status"].upper()}{" (po přepsání)" if c["rewritten"] else ""}  '
          f'[{", ".join(p.get("topics") or [])}] {p.get("answer_type")}')
    print(p.get('statement', ''))
    for letter, o in zip('ABCDE', p.get('options') or []):
        print(f'  {letter}) {o["text"]}')
    print(f'Odpověď: {p.get("answer")}')
    if b := p.get('brief'):
        print(f'Brief: {b["skill"]}{" + " + b["second_skill"] if b.get("second_skill") else ""}; '
              f'{b["situation_kind"]}; {b["direction"]}; {b["format"]}')
    print('Kontroly: ' + ', '.join(f'{r["check"]} {r["verdict"]}' for r in c['results']))
    for r in pipeline.failing_reasons(c['results']):
        print(f'  - [{r["check"]}] {r["code"]}: {r["message"]}')


def cmd_run(args) -> None:
    checks = tuple(args.checks.split(',')) if args.checks else pipeline.DEFAULT_CHECKS
    started = time.time()
    conn = db.connect() if args.db else None
    t = trace.DbTrace(conn) if conn else trace.MemoryTrace()
    bank = problem_bank.list_problems(conn, args.topic) if conn else []
    candidates = pipeline.generate(args.topic, args.count, ask=generator.claude_cli, trace=t, bank_problems=bank,
                                   checks=checks, note=args.note, plan=not args.no_plan)
    for n, c in enumerate(candidates, 1):
        print_candidate(n, c)
    if conn:
        ids = pipeline.save(conn, args.topic, candidates, t, model=generator.MODEL)
        print(f'\n{len(ids)} problems saved to the bank; run {t.run_id}')
        run = conn.execute('select cost_usd, duration_ms from gen_runs where id = %s', (t.run_id,)).fetchone()
        conn.close()
    else:
        run = t.run_row
    statuses = [c['status'] for c in candidates]
    print(f'\n{", ".join(f"{s} {statuses.count(s)}" for s in ("ok", "review", "rejected"))}; '
          f'{time.time() - started:.0f} s, cost ${float(run["cost_usd"] or 0):.2f}')


def cmd_show(args) -> None:
    with db.connect() as conn:
        run = conn.execute('select * from gen_runs where id = %s', (args.run_id,)).fetchone()
        if run is None:
            sys.exit(f'no run {args.run_id}')
        print(f'{run["created_at"]:%d. %m. %Y %H:%M}  {run["trigger"]}  {run["variant"]}  {run["request"]}  '
              f'{run["status"]}  {(run["duration_ms"] or 0) / 1000:.0f} s  ${float(run["cost_usd"] or 0):.2f}')
        cands = {r['id']: r for r in conn.execute('select * from gen_candidates where run_id = %s', (args.run_id,))}
        for s in conn.execute('select * from gen_steps where run_id = %s order by seq', (args.run_id,)):
            c = cands.get(s['candidate_id'])
            who = f'{c["position"]}{"′" if c["attempt"] else ""}' if c else '-'
            cost = f'${float(s["cost_usd"]):.3f}' if s['cost_usd'] is not None else ''
            print(f'{s["seq"]:>3}  {who:<3} {s["kind"]:<14} {s["verdict"] or "":<6} {(s["duration_ms"] or 0) / 1000:>5.1f} s '
                  f'{cost:>7}  {s["id"]}')
            for r in s['reasons'] or []:
                print(f'          - {r.get("code")}: {r.get("message", "")[:150]}')
            if s['error']:
                print(f'          ! {s["error"][:150]}')
        for c in sorted(cands.values(), key=lambda c: (c['position'], c['attempt'])):
            print(f'candidate {c["position"]}{"′" if c["attempt"] else ""}: {c["verdict"] or "přepsán"}'
                  + (f' → problem {c["problem_id"]}' if c['problem_id'] else ''))


def cmd_replay(args) -> None:
    with db.connect() as conn:
        new = trace.replay_step(conn, args.step_id, prompt_file=args.prompt_file, model=args.model)
        step = conn.execute('select output, cost_usd from gen_steps where id = %s', (new,)).fetchone()
    print(f'new step {new} (${float(step["cost_usd"] or 0):.3f})')
    print(step['output'])


def cmd_eval(args) -> None:
    if args.compare:
        print(evaluate.format_compare(evaluate.compare(*(evaluate.load(p) for p in args.compare))))
        return
    topics = args.topics.split(',') if args.topics else evaluate.TOPICS
    requests = evaluate.test_set(topics, runs=args.runs, per_run=args.per_run)
    print(f'{args.variant}: {len(requests)} runs, {sum(r["count"] for r in requests)} problems')
    result = evaluate.run_variant(args.variant, evaluate.VARIANTS[args.variant], generator.claude_cli,
                                  requests=requests, log=print)
    json_path, md_path = evaluate.save(result)
    print(f'\n{md_path.read_text(encoding="utf-8")}\nwritten {json_path} and {md_path}')


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='cmd', required=True)
    run = sub.add_parser('run', help='write and check problems on a topic')
    run.add_argument('topic')
    run.add_argument('--count', type=int, default=3)
    run.add_argument('--checks', default='', help=f'comma-separated, from {",".join(pipeline.ALL)} (default {",".join(pipeline.DEFAULT_CHECKS)})')
    run.add_argument('--no-plan', action='store_true', help='the baseline writer instead of planner + briefs')
    run.add_argument('--note', default='', help='an extra instruction for the baseline writer')
    run.add_argument('--db', action='store_true', help='trace into DATABASE_URL and save to the bank')
    show = sub.add_parser('show', help='the timeline of a run stored in the database')
    show.add_argument('run_id')
    replay = sub.add_parser('replay', help='send a stored AI step again (with another prompt file or model)')
    replay.add_argument('step_id')
    replay.add_argument('--prompt-file')
    replay.add_argument('--model')
    ev = sub.add_parser('eval', help='run a variant on the evaluation test set, or compare two results')
    ev.add_argument('--variant', default='baseline', choices=list(evaluate.VARIANTS))
    ev.add_argument('--runs', type=int, default=evaluate.RUNS)
    ev.add_argument('--per-run', type=int, default=evaluate.PER_RUN)
    ev.add_argument('--topics', default='', help=f'comma-separated (default {",".join(evaluate.TOPICS)})')
    ev.add_argument('--compare', nargs=2, metavar=('A', 'B'), help='two result files: B against A')
    args = parser.parse_args()
    {'run': cmd_run, 'show': cmd_show, 'replay': cmd_replay, 'eval': cmd_eval}[args.cmd](args)


if __name__ == '__main__':
    main()
