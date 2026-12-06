"""The generation pipeline (generator/pipeline.py) with a fake ask that answers by schema:
writer, figure repair, blind solver, scope audit, copy/repeat judge, rewrite."""
import pytest

from backend.core import db, problem_bank, quiz
from backend.core.generator import baseline, pipeline
from backend.core.generator.checks import copy, scope, solve
from backend.core.generator.trace import DbTrace, MemoryTrace

GOOD = {'statement': 'Cena knihy byla 500 korun. Kolik korun ušetříme, když ji koupíme se slevou 20 %?',
        'answer_type': 'number', 'answer': '100', 'hint': 'Sleva je pětina ceny.',
        'short_explanation': '20 % je pětina, pětina z 500 je 100.',
        'worked_solution': '20 % je pětina celku. Pětina z 500 korun: 500 : 5 = 100. Ušetříme 100 korun.',
        'topics': ['procenta']}
NO_CHECKS_NEEDING_SQLITE = ('code', 'figure', 'solve', 'scope', 'repeat')


class Fake:
    """Answers each AI call by its schema. `solver` gives the blind solver's answers in turn (the last
    one repeats); `rewrite` is what the rewrite returns (or an exception to raise); `copy` makes the
    copy judge call every real candidate a copy; `fail_scope` makes the scope audit raise."""

    def __init__(self, problems, solver=('100',), rewrite=None, copy=False, fail_scope=False):
        self.problems, self.solver, self.rewrite = problems, list(solver), rewrite
        self.copy, self.fail_scope = copy, fail_scope
        self.calls = []

    def __call__(self, system, prompt, schema):
        if schema is baseline.PROBLEM_SCHEMA:
            self.calls.append('write')
            return {'problems': [dict(p) for p in self.problems]}
        if schema is baseline.FIX_SCHEMA:
            self.calls.append('repair')
            return {'fixes': []}
        if schema is solve.SCHEMA:
            self.calls.append('solve')
            answer = self.solver.pop(0) if len(self.solver) > 1 else self.solver[0]
            return {'answer': answer, 'solution': 'postup řešitele', 'issue': 'none', 'issue_reason': ''}
        if schema is scope.AUDIT_SCHEMA:
            self.calls.append('scope')
            if self.fail_scope:
                raise RuntimeError('claude CLI error: overloaded')
            return {'steps': [], 'verdict': 'in', 'reason': '', 'in_scope_alternative': '', 'unsure': []}
        if schema is copy.JUDGE_SCHEMA:
            self.calls.append('copy' if 'real tasks of published' in prompt else 'judge')
            ids = [line[1:line.index(']')] for line in prompt.splitlines() if line.startswith('[')]
            same = self.copy and not any(i.startswith('run-') for i in ids)
            layers = ({'situation': 'same', 'structure': 'same', 'numbers': 'same', 'verdict': 'copy'} if same else
                      {'situation': 'different', 'structure': 'similar', 'numbers': 'different', 'verdict': 'fine'})
            return {'pairs': [dict(layers, candidate=i, item='', question='similar', chain=False, reason='test')
                              for i in ids]}
        if schema is pipeline.ITEM_SCHEMA:
            self.calls.append('rewrite')
            if isinstance(self.rewrite, Exception):
                raise self.rewrite
            self.rewrite_prompt = prompt
            return dict(self.rewrite)
        raise AssertionError(f'unexpected schema {list(schema.get("properties", {}))}')


def run(fake, count=1, checks=NO_CHECKS_NEEDING_SQLITE, **kw):
    trace = MemoryTrace()
    return pipeline.generate('procenta', count, ask=fake, trace=trace, checks=checks, **{'plan': False, **kw}), trace


def test_all_checks_pass_is_ok():
    fake = Fake([GOOD])
    [c], trace = run(fake)
    assert c['status'] == 'ok' and not c['rewritten']
    assert [r['check'] for r in c['results']] == ['code', 'figure', 'solve', 'scope', 'repeat']
    assert sorted(fake.calls) == ['scope', 'solve', 'write']    # no bank problems: the repeat judge is not called
    assert trace.run_row['status'] == 'done' and trace.run_row['variant'] == 'checked'
    assert trace.candidates[0]['verdict'] == 'ok'
    kinds = [s['kind'] for s in trace.steps]
    assert kinds[0] == 'write' and sorted(kinds[1:]) == ['code', 'figure', 'repeat', 'scope', 'solve']
    solve_step = next(s for s in trace.steps if s['kind'] == 'solve')
    assert solve_step['prompt_name'] == 'solver' and solve_step['verdict'] == 'pass' and solve_step['inputs']


def test_wrong_answer_is_rewritten_and_then_ok():
    wrong = dict(GOOD, answer='120', worked_solution=GOOD['worked_solution'].replace('100', '120'))
    fake = Fake([wrong], rewrite=GOOD)
    [c], trace = run(fake)
    assert c['status'] == 'ok' and c['rewritten'] and c['problem']['answer'] == '100'
    assert 'Nezávislý řešitel došel k odpovědi „100“' in fake.rewrite_prompt
    assert 'postup řešitele' in fake.rewrite_prompt
    draft, rewrite = trace.candidates
    assert draft['attempt'] == 0 and draft['verdict'] == 'review' and draft['reasons']
    assert rewrite['attempt'] == 1 and rewrite['parent_id'] == draft['id'] and rewrite['verdict'] == 'ok'
    # after any rewrite every check runs again (a stale pass must not approve a changed answer)
    redone = [s['kind'] for s in trace.steps if s['candidate_id'] == rewrite['id']]
    assert sorted(redone) == ['code', 'figure', 'repeat', 'scope', 'solve']


def test_still_wrong_after_the_rewrite_goes_to_review():
    wrong = dict(GOOD, answer='120', worked_solution=GOOD['worked_solution'].replace('100', '120'))
    fake = Fake([wrong], solver=['100'], rewrite=wrong)
    [c], _ = run(fake)
    assert c['status'] == 'review' and c['rewritten']
    assert fake.calls.count('rewrite') == 1 and fake.calls.count('solve') == 2


def test_a_rewrite_that_changes_the_statement_runs_every_check_again():
    wrong = dict(GOOD, answer='120', worked_solution=GOOD['worked_solution'].replace('100', '120'))
    new = dict(GOOD, statement=GOOD['statement'].replace('knihy', 'kola'))
    fake = Fake([wrong], rewrite=new)
    [c], trace = run(fake)
    assert c['status'] == 'ok'
    redone = [s['kind'] for s in trace.steps if s['candidate_id'] == c['cid']]
    assert sorted(redone) == ['code', 'figure', 'repeat', 'scope', 'solve']


def test_a_copy_is_rejected_without_a_rewrite(db_path):
    fake = Fake([GOOD], copy=True)
    [c], trace = run(fake, checks=pipeline.ALL, db_path=db_path)
    assert c['status'] == 'rejected' and not c['rewritten'] and 'rewrite' not in fake.calls
    assert next(r for r in c['results'] if r['check'] == 'copy')['verdict'] == 'fail'
    assert trace.candidates[0]['verdict'] == 'rejected' and trace.candidates[0]['reasons'][0]['check'] == 'copy'


def test_an_ai_error_goes_to_review_not_ok():
    [c], trace = run(Fake([GOOD], fail_scope=True))
    assert c['status'] == 'review' and not c['rewritten']
    step = next(s for s in trace.steps if s['kind'] == 'scope')
    assert step['verdict'] == 'error' and step['system_text']


def test_a_failed_rewrite_goes_to_review():
    wrong = dict(GOOD, answer='120', worked_solution=GOOD['worked_solution'].replace('100', '120'))
    [c], trace = run(Fake([wrong], rewrite=RuntimeError('claude CLI error')))
    assert c['status'] == 'review' and not c['rewritten']
    assert next(s for s in trace.steps if s['kind'] == 'rewrite')['error']


def test_an_empty_problem_stops_after_the_code_checks():
    fake = Fake([dict(GOOD, statement='')])
    [c], _ = run(fake)
    assert c['status'] == 'rejected' and [r['check'] for r in c['results']] == ['code', 'figure']
    assert fake.calls == ['write']


def test_problems_of_one_run_are_compared_with_the_earlier_ones():
    other = dict(GOOD, statement=GOOD['statement'].replace('knihy', 'kola'))
    fake = Fake([GOOD, other])
    candidates, _ = run(fake, count=2)
    assert [c['status'] for c in candidates] == ['ok', 'ok']
    assert fake.calls.count('judge') == 1        # only the second problem has an earlier one to compare with
    repeat = next(r for r in candidates[1]['results'] if r['check'] == 'repeat')
    assert repeat['output']['candidates'] == ['run-1']


def test_unknown_topic_or_check():
    with pytest.raises(ValueError):
        pipeline.generate('neexistuje', 1, ask=Fake([GOOD]), trace=MemoryTrace())
    with pytest.raises(ValueError):
        pipeline.generate('procenta', 1, ask=Fake([GOOD]), trace=MemoryTrace(), checks=('code', 'nic'))


def test_decide():
    ok = {'verdict': 'pass', 'fixable': False}
    fix = {'verdict': 'fail', 'fixable': True}
    hard = {'verdict': 'fail', 'fixable': False}
    err = {'verdict': 'error', 'fixable': False}
    assert pipeline.decide([ok, {'verdict': 'skip', 'fixable': False}], True) == 'ok'
    assert pipeline.decide([ok, fix], True) == 'rewrite' and pipeline.decide([fix], False) == 'review'
    assert pipeline.decide([fix, hard], True) == 'rejected'
    assert pipeline.decide([ok, err], True) == 'review'


def test_save_stores_status_and_run_and_students_get_only_ok(pg_url):
    wrong = dict(GOOD, answer='120', worked_solution=GOOD['worked_solution'].replace('100', '120'))
    with db.connect(pg_url) as conn:
        trace = DbTrace(conn)
        fake = Fake([GOOD, wrong, dict(GOOD, statement='')], solver=['100'], rewrite=wrong)
        candidates = pipeline.generate('procenta', 3, ask=fake, trace=trace, checks=NO_CHECKS_NEEDING_SQLITE, plan=False)
        assert [c['status'] for c in candidates] == ['ok', 'review', 'rejected']
        ids = pipeline.save(conn, 'procenta', candidates, trace)
        assert len(ids) == 2 and candidates[2].get('problem_id') is None
        saved = problem_bank.problems_by_id(conn, ids)
        assert [p['status'] for p in saved] == ['ok', 'review'] and {p['run_id'] for p in saved} == {trace.run_id}
        assert saved[0]['review_reasons'] is None and 'solve' in {r['check'] for r in saved[1]['review_reasons']}
        rows = conn.execute('select problem_id::text as pid, verdict from gen_candidates where run_id = %s '
                            'and problem_id is not null order by position', (trace.run_id,)).fetchall()
        assert [(r['pid'], r['verdict']) for r in rows] == [(ids[0], 'ok'), (ids[1], 'review')]
        assert len(problem_bank.list_problems(conn, 'procenta')) == 2
        assert problem_bank.counts(conn) == {'procenta': 1}
        q = quiz.get_quiz(conn, quiz.from_bank(conn, 'procenta', 5))
        assert [p['id'] for p in q['problems']] == [ids[0]]
        conn.execute('delete from gen_runs where id = %s', (trace.run_id,))
        conn.commit()
