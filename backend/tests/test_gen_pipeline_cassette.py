"""One real pipeline run (2 problems on `procenta`, recorded again on 5 December 2026 after the 2027 edit
of the writer prompt), replayed offline from the recorded AI answers in cassettes/pipeline_procenta. A
changed prompt, schema, map or model changes a request's key: the replay then finds no answer and this
test fails; record again with RecordingAsk in 'record' mode.

In this recording problem 1 (a deposit at 2,5 % with 15 % tax on the interest) was judged a copy of
M9-2024-A-16 (same structure, same situation, only the deposit differs) and rejected; problem 2 passed."""
import os

from backend.core.generator import ai, pipeline
from backend.core.generator.checks import solve
from backend.core.generator.trace import MemoryTrace

CASSETTES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cassettes', 'pipeline_procenta')


def test_recorded_run_replays_offline(db_path):
    trace = MemoryTrace()
    candidates = pipeline.generate(
        'procenta', 2, trace=trace, db_path=db_path,
        ask=ai.RecordingAsk(None, CASSETTES, 'replay'),
        solve_ask=ai.RecordingAsk(None, CASSETTES, 'replay', model=solve.MODEL), checks=pipeline.ALL, plan=False)
    missing = [r['message'] for s in trace.steps for r in s.get('reasons') or [] if 'MissingCassette' in r['message']]
    assert not missing, f'a request was not recorded (prompt or code changed?): {missing}'
    assert [(c['status'], c['rewritten']) for c in candidates] == [('rejected', False), ('ok', False)]
    assert sum(1 for s in trace.steps if s.get('system_text')) == 8
    assert 0.5 < trace.run_row['cost_usd'] < 0.7          # the recorded replies keep their cost
