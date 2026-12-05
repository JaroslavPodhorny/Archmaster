"""The trace of a generation run: every step, its prompt as sent, its output and verdict.

Why: to see why a problem landed in review, compare variants and replay one step with a changed
prompt or model without rerunning the pipeline (generator_design.md §4.9, generator_design/02 §A5–A6).

The pipeline gets a `Trace` and passes it along:

- `trace.run(request, config)` (or `start` / `finish`): one run, with what was asked for, the
  configuration (`config()`: prompt files with their sha, models), the git commit and the summed
  tokens, cost and time.
- `trace.candidate(problem, position=…)` / `update_candidate(id, …)`: every problem the run
  produced, drafts and rewrites included, with its verdict and the id it was saved under.
- `with trace.step(kind, candidate) as s:` times one step (a code check or an AI call) and
  records what `s.set(...)` / `s.check(result)` give it; an exception is recorded and re-raised.
- `traced(ask, trace, prompt_name, inputs)` wraps an ask so each call records the system and
  prompt text exactly as sent, the inputs the prompt was rendered with, the model, the whole
  reply, tokens and cost. Called inside an open step, it records into that step.

Two sinks: `DbTrace(conn)` writes the gen_* tables (backend/db/005_gen_trace.sql);
`MemoryTrace()` keeps lists in memory, for tests and offline runs.
`replay_step(conn, step_id, ask)` sends a stored AI step again and stores the new step.
"""
from __future__ import annotations

import contextlib
import contextvars
import functools
import hashlib
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.core.generator import ai, prompts

ROOT = Path(__file__).resolve().parents[3]

STEP_COLUMNS = (
    'prompt_name', 'prompt_sha', 'inputs', 'system_text', 'prompt_text', 'schema', 'schema_sha', 'model', 'effort',
    'raw_output', 'input_tokens', 'output_tokens', 'thinking_tokens', 'cache_read_tokens', 'cache_write_tokens',
    'cost_usd',
    'output', 'verdict', 'reasons', 'error', 'replay_of')
CANDIDATE_COLUMNS = ('problem', 'verdict', 'reasons', 'problem_id')
JSON_COLUMNS = {'inputs', 'schema', 'raw_output', 'output', 'reasons', 'problem', 'request', 'config'}
# input_tokens is the uncached part only: the prompt's size is input + cache_read + cache_write.
SUMS = ('input_tokens', 'output_tokens', 'cache_read_tokens', 'cache_write_tokens', 'cost_usd')

# The step open in this thread or task, so a traced ask called inside it records into it.
_open_step: contextvars.ContextVar[Step | None] = contextvars.ContextVar('open_step', default=None)


def git_commit() -> str | None:
    """`git rev-parse HEAD`, with '-dirty' when the working tree has changes."""
    try:
        head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=True)
        status = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return head.stdout.strip() + ('-dirty' if status.stdout.strip() else '')


def config(prompt_names: list[str], models: dict[str, str], **extra) -> dict:
    """A run's configuration: each prompt file with its sha, the model per step, anything else."""
    return {'prompts': {name: prompts.load(name)[1] for name in prompt_names}, 'models': models, **extra}


def usage(reply: dict | None) -> dict:
    """Tokens and cost from a whole claude CLI reply."""
    if not reply:
        return {}
    u = reply.get('usage') or {}
    return {'input_tokens': u.get('input_tokens'), 'output_tokens': u.get('output_tokens'),
            'thinking_tokens': (u.get('output_tokens_details') or {}).get('thinking_tokens'),
            'cache_read_tokens': u.get('cache_read_input_tokens'),
            'cache_write_tokens': u.get('cache_creation_input_tokens'), 'cost_usd': reply.get('total_cost_usd')}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Step:
    """One step being recorded; `set` any column of gen_steps, `check` a checks.result()."""

    def __init__(self, trace: Trace, kind: str, candidate_id: str | None, seq: int):
        self.trace, self.kind, self.candidate_id, self.seq = trace, kind, candidate_id, seq
        self.id = str(uuid.uuid4())
        self.fields: dict = {}

    def set(self, **fields) -> None:
        unknown = set(fields) - set(STEP_COLUMNS)
        if unknown:
            raise KeyError(f'not a step column: {", ".join(sorted(unknown))}')
        self.fields.update(fields)

    def check(self, result: dict) -> None:
        """Record a check result (verdict, reasons, output) as this step's outcome."""
        self.set(verdict=result['verdict'], reasons=result['reasons'], output=result['output'])


class Trace:
    """What every sink shares: ids, order, timing, sums. Sinks implement the four writes."""

    def __init__(self):
        self.run_id: str | None = None
        self.last_step_id: str | None = None
        self._seq = 0
        self._lock = threading.Lock()
        self._started = 0.0
        self._sums = dict.fromkeys(SUMS)

    # --- the run

    def start(self, request: dict, config: dict, *, trigger: str = 'script', topic_id: str | None = None,
              variant: str | None = None, experiment_id: str | None = None) -> str:
        self.run_id = str(uuid.uuid4())
        self._started = time.monotonic()
        self._write_run({'id': self.run_id, 'created_at': _now(), 'trigger': trigger, 'topic_id': topic_id,
                         'variant': variant, 'experiment_id': experiment_id, 'request': request, 'config': config,
                         'git_commit': git_commit(), 'status': 'running'})
        return self.run_id

    def finish(self, error: str | None = None) -> None:
        self._update('run', self.run_id, {
            'finished_at': _now(), 'status': 'failed' if error else 'done', 'error': error,
            'duration_ms': round((time.monotonic() - self._started) * 1000), **self._sums})

    @contextlib.contextmanager
    def run(self, request: dict, config: dict, **kw):
        """start … finish; an exception marks the run failed and is re-raised."""
        run_id = self.start(request, config, **kw)
        try:
            yield run_id
        except BaseException as e:
            self.finish(error=f'{type(e).__name__}: {e}')
            raise
        self.finish()

    # --- candidates

    def candidate(self, problem: dict, *, position: int, attempt: int = 0, parent: str | None = None,
                  verdict: str | None = None, reasons: list | None = None) -> str:
        """Record a problem the run produced; returns its candidate id."""
        assert self.run_id, 'start the run first'
        cid = str(uuid.uuid4())
        self._write_candidate({'id': cid, 'run_id': self.run_id, 'position': position, 'attempt': attempt,
                               'parent_id': parent, 'problem': problem, 'verdict': verdict, 'reasons': reasons})
        return cid

    def update_candidate(self, candidate_id: str, **fields) -> None:
        """Set problem, verdict ('ok' | 'review' | 'rejected'), reasons or problem_id."""
        unknown = set(fields) - set(CANDIDATE_COLUMNS)
        if unknown:
            raise KeyError(f'not a candidate column: {", ".join(sorted(unknown))}')
        self._update('candidate', candidate_id, fields)

    # --- steps

    @contextlib.contextmanager
    def step(self, kind: str, candidate: str | None = None, **fields):
        """Time one step and record it when it ends; yields the Step to `set` on."""
        assert self.run_id, 'start the run first'
        with self._lock:
            self._seq += 1
            s = Step(self, kind, candidate, self._seq)
            self.last_step_id = s.id
        s.set(**fields)
        started_at, t0 = _now(), time.monotonic()
        token = _open_step.set(s)
        try:
            yield s
        except BaseException as e:
            s.fields.setdefault('verdict', 'error')
            s.fields['error'] = f'{type(e).__name__}: {e}'
            raise
        finally:
            _open_step.reset(token)
            row = {'id': s.id, 'run_id': self.run_id, 'candidate_id': candidate, 'seq': s.seq, 'kind': kind,
                   'started_at': started_at, 'duration_ms': round((time.monotonic() - t0) * 1000), **s.fields}
            with self._lock:
                for k in SUMS:
                    if row.get(k) is not None:
                        self._sums[k] = (self._sums[k] or 0) + row[k]
            self._write_step(row)

    # --- what a sink implements

    def _write_run(self, row: dict) -> None: raise NotImplementedError
    def _write_candidate(self, row: dict) -> None: raise NotImplementedError
    def _write_step(self, row: dict) -> None: raise NotImplementedError
    def _update(self, table: str, id: str, fields: dict) -> None: raise NotImplementedError


class MemoryTrace(Trace):
    """Keeps the run, candidates and steps in memory (tests, offline runs)."""

    def __init__(self):
        super().__init__()
        self.runs: list[dict] = []
        self.candidates: list[dict] = []
        self.steps: list[dict] = []

    @property
    def run_row(self) -> dict:
        return next(r for r in self.runs if r['id'] == self.run_id)

    def _write_run(self, row): self.runs.append(row)
    def _write_candidate(self, row): self.candidates.append(row)

    def _write_step(self, row):
        with self._lock:
            self.steps.append(row)

    def _update(self, table, id, fields):
        rows = {'run': self.runs, 'candidate': self.candidates}[table]
        next(r for r in rows if r['id'] == id).update(fields)


class DbTrace(Trace):
    """Writes gen_runs, gen_candidates and gen_steps through a psycopg connection, committing each
    write so a failed run still leaves its trace. `run_id` continues an existing run (replay)."""

    TABLES = {'run': 'gen_runs', 'candidate': 'gen_candidates', 'step': 'gen_steps'}

    def __init__(self, conn, run_id: str | None = None):
        super().__init__()
        self.conn = conn
        if run_id:
            self.run_id = str(run_id)
            row = conn.execute('select coalesce(max(seq), 0) as n from gen_steps where run_id = %s',
                               (self.run_id,)).fetchone()
            self._seq = row['n'] if isinstance(row, dict) else row[0]

    def _value(self, column, value):
        from psycopg.types.json import Jsonb
        return Jsonb(value) if column in JSON_COLUMNS and value is not None else value

    def _insert(self, table, row):
        cols = list(row)
        sql = f'insert into {self.TABLES[table]} ({", ".join(cols)}) values ({", ".join(["%s"] * len(cols))})'
        with self._lock:
            self.conn.execute(sql, [self._value(c, row[c]) for c in cols])
            self.conn.commit()

    def _write_run(self, row): self._insert('run', row)
    def _write_candidate(self, row): self._insert('candidate', row)
    def _write_step(self, row): self._insert('step', row)

    def _update(self, table, id, fields):
        if not fields:
            return
        cols = list(fields)
        sql = f'update {self.TABLES[table]} set {", ".join(f"{c} = %s" for c in cols)} where id = %s'
        with self._lock:
            self.conn.execute(sql, [self._value(c, fields[c]) for c in cols] + [id])
            self.conn.commit()


def traced(ask: ai.Ask, trace: Trace, prompt_name: str, inputs: dict | None = None, *, kind: str | None = None,
           candidate: str | None = None, prompt_sha: str | None = None, model: str | None = None,
           effort: str | None = None, **fields) -> ai.Ask:
    """An ask that records each call: in the step open on `trace` in this thread if it has no AI call
    yet (a check that calls the AI), else in a step of its own (`kind`, default the prompt name).

    `inputs` are the values the prompt template was rendered with; without them the step cannot be
    re-rendered with another prompt file (only re-sent). `prompt_sha` defaults to the sha of the
    current prompts/<prompt_name>.md; `model` and `effort` to what the ask is bound to."""
    if prompt_sha is None:
        try:
            prompt_sha = prompts.load(prompt_name)[1]
        except FileNotFoundError:
            prompt_sha = None

    def call(system: str, prompt: str, schema: dict) -> dict:
        name, values, sha = prompt_name, inputs, prompt_sha
        if values is None and (found := prompts.rendered_from(prompt)) and found[0] == prompt_name:
            name, values, sha = found   # a check rendered its own prompt: keep its inputs for replay
        record = {'prompt_name': name, 'prompt_sha': sha, 'inputs': values, 'system_text': system,
                  'prompt_text': prompt, 'schema': schema, 'schema_sha': ai.schema_sha(schema),
                  'model': model or ai.bound(ask, 'model'), 'effort': effort or ai.bound(ask, 'effort'), **fields}
        open_step = _open_step.get()
        if open_step is not None and open_step.trace is trace and 'system_text' not in open_step.fields:
            return _call(open_step, record, system, prompt, schema, own=False)
        with trace.step(kind or prompt_name, candidate) as s:
            return _call(s, record, system, prompt, schema, own=True)

    def _call(s: Step, record: dict, system, prompt, schema, own: bool) -> dict:
        s.set(**record)
        ai.clear_reply()
        try:
            out = ask(system, prompt, schema)
        finally:
            reply = ai.reply()
            s.set(raw_output=reply, **usage(reply))
            if not s.fields.get('model') and reply and reply.get('modelUsage'):
                s.set(model=next(iter(reply['modelUsage'])))
        if own:
            s.set(output=out)
        return out

    return call


def replay_step(conn, step_id: str, ask: ai.Ask | None = None, prompt_file: str | Path | None = None,
                model: str | None = None) -> str:
    """Send a stored AI step again and store the result as a new step of the same run and candidate,
    with replay_of set. The prompt is re-rendered from the step's stored inputs with `prompt_file`
    (default: the current prompts/<name>.md); a step stored without inputs can only be re-sent as it
    was. The system text is sent as stored. `model` (default: the step's) is passed to `ask`
    (default claude_cli) as a keyword. Returns the new step's id."""
    step = conn.execute('select * from gen_steps where id = %s', (step_id,)).fetchone()
    if step is None:
        raise LookupError(f'no step {step_id}')
    if step['system_text'] is None or step['schema'] is None:
        raise ValueError(f'step {step_id} is not a recorded AI call')
    inputs, name = step['inputs'], step['prompt_name']
    if inputs is not None:
        if prompt_file:
            template = Path(prompt_file).read_text(encoding='utf-8')
            prompt, sha = template.format_map(inputs), hashlib.sha256(template.encode('utf-8')).hexdigest()
        else:
            prompt, sha = prompts.render(name, **inputs)
    elif prompt_file:
        raise ValueError(f'step {step_id} has no stored inputs, so it cannot be rendered with another prompt file')
    else:
        prompt, sha = step['prompt_text'], step['prompt_sha']
    model = model or step['model']
    ask = functools.partial(ask or ai.claude_cli, model=model) if model else (ask or ai.claude_cli)
    trace = DbTrace(conn, run_id=step['run_id'])
    call = traced(ask, trace, name, inputs, kind=step['kind'], candidate=step['candidate_id'] and str(step['candidate_id']),
                  prompt_sha=sha, model=model, effort=step['effort'], replay_of=str(step['id']))
    call(step['system_text'], prompt, step['schema'])
    return trace.last_step_id
