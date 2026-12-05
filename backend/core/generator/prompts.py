"""Prompt templates kept as files in prompts/<name>.md, versioned by git.

`render(name, **values)` fills `{placeholders}` (str.format_map; write literal braces as {{ }})
and returns the text with the sha256 of the template file, which the trace stores.

It also remembers, per thread, which template and values produced each recent text
(`rendered_from`), so trace.traced can store the inputs of a check's AI call and the step
can later be re-rendered with another prompt file, though the check rendered the prompt itself.
"""
from __future__ import annotations

import hashlib
import threading
from pathlib import Path

DIR = Path(__file__).resolve().parent / 'prompts'
_recent = threading.local()


def load(name: str) -> tuple[str, str]:
    """The template text and its sha256."""
    text = (DIR / f'{name}.md').read_text(encoding='utf-8')
    return text, hashlib.sha256(text.encode('utf-8')).hexdigest()


def render(name: str, **values) -> tuple[str, str]:
    text, sha = load(name)
    out = text.format_map(values) if values else text
    recent = getattr(_recent, 'renders', None)
    if recent is None:
        recent = _recent.renders = {}
    recent[out] = (name, dict(values), sha)
    while len(recent) > 32:
        recent.pop(next(iter(recent)))
    return out, sha


def rendered_from(text: str) -> tuple[str, dict, str] | None:
    """(name, values, sha) of the recent render in this thread that produced exactly this text."""
    return getattr(_recent, 'renders', {}).get(text)
