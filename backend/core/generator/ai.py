"""The AI call every generator step goes through: `ask(system, prompt, schema) -> dict`.

`claude_cli` runs the Claude Code command line signed in with the owner's plan (development
only; serving students needs an API key). It runs from an empty working directory with no
setting sources, MCP servers or slash commands, so the request carries only our prompt: run
from the repository, the CLI loaded CLAUDE.md and the owner's memory into every call
(about 97,000 input tokens for a one-line prompt; generator_design/02 §0).

`RecordingAsk` keeps AI answers as files keyed by model, system, prompt and schema
("cassettes"), so pipeline tests run offline; a changed prompt changes the key and fails loudly.
"""
from __future__ import annotations

import functools
import hashlib
import json
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Callable

MODEL = 'claude-opus-5-5'

Ask = Callable[[str, str, dict], dict]

# The whole reply of the last claude_cli call (usage, cost, duration), per thread (calls may run in
# parallel); trace.py reads it with `reply()`.
_local = threading.local()


def reply() -> dict | None:
    """The whole reply of the last AI call in this thread (claude_cli or a replayed cassette)."""
    return getattr(_local, 'reply', None)


def clear_reply() -> None:
    _local.reply = None


def _set_reply(value: dict | None) -> None:
    _local.reply = value


def claude_cli(system: str, prompt: str, schema: dict, model: str = MODEL, timeout: int = 600,
               effort: str | None = None) -> dict:
    """Run one structured request through `claude -p` in a clean context."""
    cmd = ['claude', '-p', '--output-format', 'json', '--json-schema', json.dumps(schema),
           '--model', model, '--tools', '', '--no-session-persistence',
           '--setting-sources', '', '--strict-mcp-config', '--disable-slash-commands',
           '--system-prompt', system]
    if effort:
        cmd += ['--effort', effort]
    with tempfile.TemporaryDirectory(prefix='gen-') as empty:
        run = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=empty)
    try:
        reply = json.loads(run.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f'claude CLI failed: {run.stderr or run.stdout}') from None
    _set_reply(reply)
    if reply.get('is_error'):
        raise RuntimeError(f'claude CLI error: {reply.get("result")}')
    output = reply.get('structured_output')
    if output is None:
        output = json.loads(reply['result'])
    return output


def bound(ask: Ask, name: str):
    """A keyword an ask was bound to with functools.partial (model, effort), or its own attribute."""
    if (value := getattr(ask, name, None)) is not None:
        return value
    while isinstance(ask, functools.partial):
        if name in ask.keywords:
            return ask.keywords[name]
        ask = ask.func
    return MODEL if name == 'model' and ask is claude_cli else None


def schema_sha(schema: dict) -> str:
    return hashlib.sha256(json.dumps(schema, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def cassette_key(model: str, system: str, prompt: str, schema: dict) -> str:
    data = json.dumps([model, system, prompt, schema], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


class MissingCassette(LookupError):
    """A replayed request that was never recorded (or whose prompt, schema or model changed)."""


class RecordingAsk:
    """An ask that records answers to `<dir>/<key>.json` (mode 'record': calls `ask`) or plays
    them back (mode 'replay': never calls, raises MissingCassette for an unknown request).
    The key is the sha256 of (model, system, prompt, schema). A replay also restores the
    recorded whole reply, so usage and cost show in a trace as they were."""

    def __init__(self, ask: Ask | None, dir: str | Path, mode: str = 'record', model: str | None = None):
        assert mode in ('record', 'replay')
        if mode == 'record' and ask is None:
            raise ValueError('recording needs an ask to call')
        self.ask, self.dir, self.mode = ask, Path(dir), mode
        self.model = model or (bound(ask, 'model') if ask else None) or MODEL
        self.effort = bound(ask, 'effort') if ask else None

    def __call__(self, system: str, prompt: str, schema: dict) -> dict:
        key = cassette_key(self.model, system, prompt, schema)
        path = self.dir / f'{key}.json'
        if self.mode == 'replay':
            if not path.exists():
                raise MissingCassette(f'no recorded answer {key[:12]} in {self.dir} for model {self.model}, '
                                      f'prompt {prompt[:80]!r}')
            saved = json.loads(path.read_text(encoding='utf-8'))
            _set_reply(saved.get('reply'))
            return saved['output']
        clear_reply()
        output = self.ask(system, prompt, schema)
        self.dir.mkdir(parents=True, exist_ok=True)
        saved = {'model': self.model, 'system': system, 'prompt': prompt, 'schema_sha': schema_sha(schema),
                 'output': output, 'reply': reply()}
        path.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding='utf-8')
        return output
