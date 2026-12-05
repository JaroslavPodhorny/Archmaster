"""Checks run on a generated problem after it is written (generator_design.md §4.5).

Every check is a function `check_<name>(problem, ...) -> dict` returning a result made by
`result()`:

    {'check': 'code' | 'solve' | 'scope' | 'copy' | 'repeat' | 'figure' | ...,
     'verdict': 'pass' | 'fail' | 'error' | 'skip',
     'fixable': bool,          # a failure one rewrite can repair (answer, figure, wording, style)
     'reasons': [{'code': 'short-id', 'message': 'Czech or English sentence', 'detail': ...}],
     'output': {...}}          # what the check produced (solver answer, candidates, audit steps)

`problem` is one item of generator.PROBLEM_SCHEMA. AI checks take `ask` (ai.Ask) and render
their prompt from prompts/<name>.md. A check never raises for a bad problem; an exception
inside it becomes verdict 'error'.
"""
from __future__ import annotations

VERDICTS = ('pass', 'fail', 'error', 'skip')


def reason(code: str, message: str, detail=None) -> dict:
    r = {'code': code, 'message': message}
    if detail is not None:
        r['detail'] = detail
    return r


def result(check: str, reasons: list[dict] | None = None, *, verdict: str | None = None,
           fixable: bool = True, output: dict | None = None) -> dict:
    """A check result; the verdict is 'fail' when there are reasons, else 'pass', unless given."""
    reasons = reasons or []
    verdict = verdict or ('fail' if reasons else 'pass')
    assert verdict in VERDICTS
    return {'check': check, 'verdict': verdict, 'fixable': fixable if verdict == 'fail' else False,
            'reasons': reasons, 'output': output or {}}


def seen(problem: dict) -> dict[str, str]:
    """What the student sees before answering, field by field: the statement, the figure's starting
    text and the options (tolerant of a malformed problem: the code check runs on any shape)."""
    out = {'statement': problem.get('statement') or ''}
    fig = problem.get('figure')
    if isinstance(fig, dict) and fig.get('text'):
        out['figure.text'] = fig['text'] if isinstance(fig['text'], str) else '\n'.join(map(str, fig['text']))
    for i, o in enumerate(problem.get('options') or []):
        if isinstance(o, dict):
            out[f'option {"ABCDE"[i] if i < 5 else i}'] = o.get('text') or ''
    return out


def seen_text(problem: dict) -> str:
    """`seen` as one text."""
    return '\n'.join(seen(problem).values())
