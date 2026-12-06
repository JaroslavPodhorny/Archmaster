"""The generation pipeline: write, check, decide, rewrite once (generator_design.md §4.1, §4.5, §4.6).

    candidates = generate('procenta', 3, ask=claude_cli, trace=MemoryTrace())
    ids = save(conn, 'procenta', candidates, trace)

1. PLAN and WRITE (default): the planner (planner.py) designs the set within limits set by code and
   returns one brief per problem; the writer writes one problem per brief in one call, with its figure
   repair. With plan=False, the baseline writer instead (one call for `count` problems, no briefs).
2. CHECK each problem (problems in parallel): the code checks first, no AI: `code` (schema, numbers,
   calculations, style) and `figure` (the figure against its own labels). A problem that fails them
   unfixably (no statement) stops there. Then the AI checks in parallel threads, each traced into its
   own step: `copy` (against real CERMAT items) and `repeat` (against the bank's problems and the
   problems written earlier in this run); on request also `solve` (blind solve) and `scope`
   (curriculum of the exam year). No check sees another check's output. The default leaves solve and
   scope out: wrong or out-of-scope problems were not what went wrong in practice, sameness was, so
   the time goes to planning (generator_design/08); the evaluation still runs every check.
3. DECIDE in code (`decide`): all pass → 'ok'. An unfixable failure (a copy of a real item, scope
   `out`, an empty problem) → 'rejected', never rewritten. A fixable failure → ONE REWRITE: the AI
   gets the problem and only the failing reasons and returns the whole problem, which becomes a new
   candidate (attempt 1). A check that ended in an error (the AI call failed) → 'review', since a
   rewrite cannot repair it.
4. RE-CHECK the rewrite with every check: a new answer needs a new blind solve, and a new situation
   or new numbers can bring a copy or a step out of scope. Anything still failing or erred → 'review';
   an unfixable failure → 'rejected'. The draft keeps its own verdict
   in the trace ('review': it failed), its rewrite is a child row.

An exception while handling one problem (a trace write, a malformed problem) puts only that problem
into 'review' with the error as its reason; the other problems of the run go on.

The repeat check compares a problem with the bank and with the drafts written before it in this run,
whatever their verdict: the problems are checked in parallel, so those verdicts are not known yet.

`save` puts 'ok' and 'review' problems into the bank with their status and run; 'rejected' ones
stay only in the trace (gen_candidates). The bank serves students only 'ok' problems.
"""
from __future__ import annotations

import functools
import inspect
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from backend.core import figures, problem_bank
from backend.core.generator import ai, baseline, planner, prompts
from backend.core.generator.checks import copy, reason, result, solve
from backend.core.generator.checks.code import check_code
from backend.core.generator.checks.scope import check_scope
from backend.core.generator.trace import DbTrace, Trace, config, traced

ALL = ('code', 'figure', 'solve', 'scope', 'copy', 'repeat')
DEFAULT_CHECKS = ('code', 'figure', 'copy', 'repeat')
CODE_CHECKS = ('code', 'figure')
PROBLEMS_AT_ONCE = 3        # with 4 AI checks each: at most 12 AI calls at once
ITEM_SCHEMA = baseline.PROBLEM_SCHEMA['properties']['problems']['items']
PROMPTS = ['planner_system', 'planner', 'writer_briefs', 'writer_system', 'writer', 'figure_guide', 'repair_figures', 'solver_system', 'solver', 'scope',
           'copy_system', 'copy', 'rewrite']


def generate(topic_id: str, count: int, *, ask: ai.Ask, trace: Trace, solve_ask: ai.Ask | None = None,
             bank_problems=(), db_path: str | Path = copy.DB_PATH, checks=DEFAULT_CHECKS, year: int = 2027,
             note: str = '', trigger: str = 'script', plan: bool = True) -> list[dict]:
    """Write `count` problems on a topic and check them. Returns one candidate per problem written:
    {problem, status 'ok' | 'review' | 'rejected', results [check results], rewritten, cid}.

    `ask` writes, rewrites and runs the scope and copy judges; `solve_ask` solves blind (default: `ask`
    bound to the solver's model when it takes a `model` keyword). `bank_problems` are the bank's
    problems of the topic (problem_bank.list_problems rows, with their briefs) for the planner and
    the repeat check. `note` goes to the baseline writer only. Raises ValueError
    for an unknown topic or check and RuntimeError when the writer fails."""
    unknown = set(checks) - set(ALL)
    if unknown:
        raise ValueError(f'unknown checks: {", ".join(sorted(unknown))}; known: {", ".join(ALL)}')
    topic = {t['id']: t for t in baseline.topics()}.get(topic_id)
    if topic is None:
        raise ValueError(f'unknown topic {topic_id!r}')
    run = _Run(topic, trace, ask, solve_ask or _with_model(ask, solve.MODEL), list(bank_problems),
               str(db_path), [c for c in ALL if c in checks], year)
    request = {'topic': topic_id, 'count': count, 'note': note, 'checks': run.checks, 'year': year, 'plan': plan}
    models = {'write': ai.bound(ask, 'model'), 'solve': ai.bound(run.solve_ask, 'model'),
              'judges': ai.bound(ask, 'model'), 'rewrite': ai.bound(ask, 'model')}
    with trace.run(request, config(PROMPTS, models, checks=run.checks, year=year), topic_id=topic_id,
                   variant='planned' if plan else 'checked', trigger=trigger):
        if plan:
            briefs, _ = planner.plan(topic_id, count, ask, run.bank,
                                     traced_ask=lambda inputs: traced(ask, trace, 'planner', inputs, kind='plan'))
            drafts = planner.write(topic_id, briefs, _writer_ask(ask, trace, 'writer_briefs'))
        else:
            drafts = baseline.generate_problems(topic_id, count, ask=_writer_ask(ask, trace), note=note)
        earlier = [dict(p, id=f'run-{n}') for n, p in enumerate(drafts, 1)]
        with ThreadPoolExecutor(PROBLEMS_AT_ONCE) as pool:
            return list(pool.map(lambda n: run.candidate(drafts[n - 1], n, earlier[:n - 1]),
                                 range(1, len(drafts) + 1)))


def decide(results: list[dict], can_rewrite: bool) -> str:
    """'rejected' for an unfixable failure, 'rewrite' (or 'review' when the rewrite was used) for a
    fixable one, 'review' when a check erred, else 'ok'."""
    failed = [r for r in results if r['verdict'] == 'fail']
    if any(not r['fixable'] for r in failed):
        return 'rejected'
    if failed:
        return 'rewrite' if can_rewrite else 'review'
    if any(r['verdict'] == 'error' for r in results):
        return 'review'
    return 'ok'


def save(conn, topic_id: str, candidates: list[dict], trace: Trace, model: str | None = ai.MODEL) -> list[str]:
    """Store the 'ok' and 'review' candidates in the bank with their status and run (the run only when
    the trace is in the database), and record the problem id on each candidate. Returns the ids."""
    keep = [c for c in candidates if c['status'] in ('ok', 'review')]
    run_id = trace.run_id if isinstance(trace, DbTrace) else None
    ids = problem_bank.save_problems(conn, topic_id, [c['problem'] for c in keep], origin='bank', model=model,
                                     statuses=[c['status'] for c in keep], run_id=run_id)
    for c, pid in zip(keep, ids):
        c['problem_id'] = pid
        if c['cid']:                    # None when the problem failed before its trace row was written
            trace.update_candidate(c['cid'], problem_id=pid)
    return ids


def check_figure(problem: dict) -> dict:
    """The figure against its own labels (figures.check); every issue is a fixable reason."""
    try:
        found = figures.all_issues([problem]).get(1, [])
    except Exception as e:  # noqa: BLE001 - a check never raises
        return result('figure', [reason('error', f'{type(e).__name__}: {e}')], verdict='error')
    return result('figure', [reason('figure', issue) for issue in found])


def failing_reasons(results: list[dict]) -> list[dict]:
    """The reasons of the checks that failed or erred, each with its check's name."""
    return [{'check': r['check'], **x} for r in results if r['verdict'] in ('fail', 'error') for x in r['reasons']]


class _Run:
    """One run's settings, and the work done per problem."""

    def __init__(self, topic, trace, ask, solve_ask, bank, db_path, checks, year):
        self.topic, self.trace, self.ask, self.solve_ask = topic, trace, ask, solve_ask
        self.bank, self.db_path, self.checks, self.year = bank, db_path, checks, year

    def candidate(self, problem: dict, position: int, earlier: list[dict]) -> dict:
        """One problem through check, decide and at most one rewrite. An exception (a trace write, a
        malformed problem) ends only this problem, in 'review' with the error as its reason."""
        cid = None
        try:
            cid = self.trace.candidate(problem, position=position)
            results = self.check(problem, cid, self.checks, earlier)
            status = decide(results, can_rewrite=True)
            rewritten = False
            if status == 'rewrite':
                new = self.rewrite(problem, results, cid)
                # The draft's own verdict, as if it had not been rewritten; its rewrite is its child row.
                self.trace.update_candidate(cid, verdict=decide(results, can_rewrite=False),
                                            reasons=failing_reasons(results))
                if new is None:
                    status = 'review'
                else:
                    # Every check again: a changed answer or solution needs a new blind solve as much as
                    # a changed statement does (a stale pass must not approve it).
                    cid = self.trace.candidate(new, position=position, attempt=1, parent=cid)
                    results = self.check(new, cid, self.checks, earlier)
                    problem, rewritten = new, True
                    status = decide(results, can_rewrite=False)
            self.trace.update_candidate(cid, verdict=status, reasons=failing_reasons(results))
        except Exception as e:  # noqa: BLE001 - one problem's failure must not end the others
            results = [result('pipeline', [reason('error', f'{type(e).__name__}: {e}')], verdict='error')]
            status, rewritten = 'review', False
        return {'problem': problem, 'status': status, 'results': results, 'rewritten': rewritten, 'cid': cid}

    def check(self, problem: dict, cid: str, names: list[str], earlier: list[dict]) -> list[dict]:
        """The code checks in order, then (unless they failed unfixably) the AI checks in parallel."""
        done = [self.one(name, problem, cid, earlier) for name in names if name in CODE_CHECKS]
        if 'figure' in names:
            issues = next(r for r in done if r['check'] == 'figure')['reasons']
            problem.pop('figure_issues', None)
            if found := [r['message'] for r in issues if r['code'] == 'figure']:
                problem['figure_issues'] = found
        if decide(done, can_rewrite=True) == 'rejected':
            return done
        rest = [name for name in names if name not in CODE_CHECKS]
        if rest:
            with ThreadPoolExecutor(len(rest)) as pool:
                done += pool.map(lambda name: self.one(name, problem, cid, earlier), rest)
        return done

    def one(self, name: str, problem: dict, cid: str, earlier: list[dict]) -> dict:
        """One check in its own traced step (the AI checks record their call into it)."""
        with self.trace.step(name, cid) as s:
            if name == 'code':
                r = check_code(problem)
            elif name == 'figure':
                r = check_figure(problem)
            elif name == 'solve':
                r = solve.check_solve(problem, traced(self.solve_ask, self.trace, 'solver'), model=None)
            elif name == 'scope':
                r = check_scope(problem, traced(self.ask, self.trace, 'scope'), year=self.year)
            elif name == 'copy':
                r = copy.check_copy(problem, traced(self.ask, self.trace, 'copy'), db_path=self.db_path)
            else:
                r = copy.check_repeat(problem, self.bank + earlier, traced(self.ask, self.trace, 'copy'))
            s.check(r)
        return r

    def rewrite(self, problem: dict, results: list[dict], cid: str) -> dict | None:
        """One AI call that gets the problem and the failing reasons; the whole corrected problem, or
        None when the call fails."""
        shown = {k: v for k, v in problem.items() if k not in ('figure_issues', 'id', 'brief')}
        inputs = {'topic_name': self.topic['name'], 'topic_id': self.topic['id'],
                  'reasons': _reasons_text(results), 'problem': json.dumps(shown, ensure_ascii=False, indent=1)}
        system = prompts.render('writer_system', map=baseline.load_map())[0]
        prompt = prompts.render('rewrite', **inputs)[0]
        try:
            new = traced(self.ask, self.trace, 'rewrite', inputs, kind='rewrite', candidate=cid)(
                system, prompt, ITEM_SCHEMA)
        except Exception:  # noqa: BLE001 - recorded on the step; the problem goes to review
            return None
        known = {t['id'] for t in baseline.topics()}
        new['topics'] = [t for t in new.get('topics') or [] if t in known] or problem.get('topics') or [self.topic['id']]
        if problem.get('brief'):
            new['brief'] = problem['brief']
        return new


def _reasons_text(results: list[dict]) -> str:
    """The failing reasons as the rewrite reads them: the message, and the solver's or the scope
    audit's own working where the reason carries it."""
    lines = []
    for r in results:
        if r['verdict'] != 'fail':
            continue
        for x in r['reasons']:
            line = f'- {x["message"]}'
            detail = x.get('detail') if isinstance(x.get('detail'), dict) else {}
            if detail.get('solution'):
                line += f'\n  Postup nezávislého řešitele: {detail["solution"]}'
            if detail.get('alternative'):
                line += f'\n  Postup v rámci učiva: {detail["alternative"]}'
            lines.append(line)
    return '\n'.join(lines)


def _writer_ask(ask: ai.Ask, trace: Trace, prompt: str = 'writer') -> ai.Ask:
    """The writer's ask, traced: the writer call as step 'write', the figure repair as 'figure-repair'."""
    write = traced(ask, trace, prompt, kind='write')
    repair = traced(ask, trace, 'repair_figures', kind='figure-repair')
    return lambda system, prompt, schema: (repair if schema is baseline.FIX_SCHEMA else write)(system, prompt, schema)


def _with_model(ask: ai.Ask, model: str) -> ai.Ask:
    """`ask` bound to `model` if it takes a model keyword (claude_cli does), else `ask` itself."""
    try:
        params = inspect.signature(ask).parameters.values()
    except (TypeError, ValueError):
        return ask
    if any(p.name == 'model' or p.kind is p.VAR_KEYWORD for p in params):
        return functools.partial(ask, model=model)
    return ask
