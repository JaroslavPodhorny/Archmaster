"""The evaluation harness (generator/evaluate.py): first-draft metrics, repeats across runs, compare rules,
files. A fake ask answers every AI call by its schema; no network."""
import json

import pytest

from backend.core import db
from backend.core.generator import baseline, evaluate, pipeline
from backend.core.generator.checks import copy, scope, solve
from backend.core.generator.trace import DbTrace, MemoryTrace

GOOD = {'statement': 'Cena knihy byla 500 korun. Kolik korun ušetříme, když ji koupíme se slevou 20 %?',
        'answer_type': 'number', 'answer': '100', 'hint': 'Sleva je pětina ceny.',
        'short_explanation': '20 % je pětina, pětina z 500 je 100.',
        'worked_solution': '20 % je pětina celku. Pětina z 500 korun: 500 : 5 = 100. Ušetříme 100 korun.',
        'topics': ['procenta']}
OTHER = dict(GOOD, statement='Bazén má objem 800 hektolitrů. Kolik hektolitrů je 20 % objemu bazénu?',
             answer='160', worked_solution='20 % je pětina. 800 : 5 = 160. Je to 160 hektolitrů.',
             short_explanation='Pětina z 800 je 160.')
WRONG = dict(GOOD, answer='120', worked_solution=GOOD['worked_solution'].replace('100', '120'))
CHECKS = ('code', 'figure', 'solve', 'scope', 'repeat')     # copy needs the problem database


class Fake:
    """Writes `problems` for every run; the solver answers with the problem's correct value (`truth`
    by statement); the scope audit says `scope_verdict`; the repeat judge calls a candidate a copy
    when its id starts with one of `repeats`; the rewrite returns GOOD."""

    def __init__(self, problems, truth=None, scope_verdict='in', repeats=()):
        self.problems, self.scope_verdict, self.repeats = problems, scope_verdict, repeats
        self.truth = truth or {}
        self.calls = []

    def __call__(self, system, prompt, schema):
        if schema is baseline.PROBLEM_SCHEMA:
            self.calls.append('write')
            return {'problems': [dict(p) for p in self.problems]}
        if schema is baseline.FIX_SCHEMA:
            return {'fixes': []}
        if schema is solve.SCHEMA:
            self.calls.append('solve')
            answer = next((v for k, v in self.truth.items() if k in prompt), '100')
            return {'answer': answer, 'solution': 'postup', 'issue': 'none', 'issue_reason': ''}
        if schema is scope.AUDIT_SCHEMA:
            return {'steps': [], 'verdict': self.scope_verdict, 'reason': 'test', 'in_scope_alternative': '',
                    'unsure': []}
        if schema is copy.JUDGE_SCHEMA:
            self.calls.append('judge')
            ids = [line[1:line.index(']')] for line in prompt.splitlines() if line.startswith('[')]
            pairs = []
            for i in ids:
                same = i.startswith(tuple(self.repeats)) if self.repeats else False
                layers = ({'situation': 'same', 'structure': 'same', 'numbers': 'same', 'verdict': 'copy'} if same else
                          {'situation': 'different', 'structure': 'similar', 'numbers': 'different', 'verdict': 'fine'})
                pairs.append(dict(layers, candidate=i, item='', question='similar', chain=False, reason='test'))
            return {'pairs': pairs}
        if schema is pipeline.ITEM_SCHEMA:
            self.calls.append('rewrite')
            return dict(GOOD)
        raise AssertionError(f'unexpected schema {list(schema.get("properties", {}))}')


def test_the_test_set_is_six_topics_two_runs_five_problems():
    requests = evaluate.test_set()
    assert len(requests) == 12 and sum(r['count'] for r in requests) == 60
    assert {r['topic'] for r in requests} == set(evaluate.TOPICS)
    assert requests[:2] == [{'topic': 'procenta', 'run': 1, 'count': 5}, {'topic': 'procenta', 'run': 2, 'count': 5}]


def test_a_wrong_draft_counts_even_when_the_rewrite_fixes_it():
    fake = Fake([WRONG, OTHER], truth={'Bazén': '160'})
    traces = []

    def factory():
        traces.append(MemoryTrace())
        return traces[-1]

    result = evaluate.run_variant('baseline', evaluate.VARIANTS['baseline'], fake, factory,
                                  requests=evaluate.test_set(['procenta'], runs=1, per_run=2), checks=CHECKS)
    m = result['metrics']['overall']
    assert m['problems'] == 2 and m['runs_failed'] == 0
    assert m['gates']['wrong_answers'] == 1 and m['gates']['wrong_by']['answer-mismatch'] == 1
    assert m['status_after_rewrite'] == {'ok': 2, 'review': 0, 'rejected': 0} and m['rewritten'] == 1
    assert m['drafts_passing_all'] == 1
    first = result['problems'][0]
    assert first['draft']['answer'] == '120' and first['final_answer'] == '100'
    assert first['checks']['solve']['solver_answer'] == '100'
    run = traces[0].run_row
    assert run['variant'] == 'baseline' and run['trigger'] == 'experiment'
    assert result['runs'][0]['run_id'] == run['id']
    assert result['metrics']['topics']['procenta']['problems'] == 2


def test_later_runs_are_judged_against_the_earlier_runs_drafts():
    fake = Fake([GOOD], repeats=('r1-',))
    result = evaluate.run_variant('baseline', evaluate.VARIANTS['baseline'], fake,
                                  requests=evaluate.test_set(['procenta'], runs=2, per_run=1), checks=CHECKS)
    d = result['metrics']['overall']['diversity']
    assert d['later_problems'] == 1 and d['repeat_across_runs'] == 1 and d['repeat_rate_across_runs'] == 1.0
    assert d['repeat_within_run'] == 0
    assert d['statement_similarity_across_runs'] == 1.0 and d['same_answer_across_runs'] == 1
    second = result['problems'][1]
    assert second['checks']['repeat']['matched'] == ['r1-1'] and second['rewritten']


def test_a_failed_run_is_recorded_and_the_others_go_on():
    class Broken(Fake):
        def __call__(self, system, prompt, schema):
            if schema is baseline.PROBLEM_SCHEMA and not self.calls:
                self.calls.append('write')
                raise RuntimeError('claude CLI error: overloaded')
            return super().__call__(system, prompt, schema)

    result = evaluate.run_variant('baseline', evaluate.VARIANTS['baseline'], Broken([GOOD]),
                                  requests=evaluate.test_set(['procenta', 'zlomky'], runs=1, per_run=1), checks=CHECKS)
    assert [r['error'] is not None for r in result['runs']] == [True, False]
    assert result['metrics']['overall']['runs_failed'] == 1 and result['metrics']['overall']['problems'] == 1


def test_unknown_writer():
    with pytest.raises(ValueError, match='unknown writer'):
        evaluate.run_variant('x', {'writer': 'nonsense'}, Fake([GOOD]))


def _p(topic='procenta', run=1, position=1, statement='Kolik je 20 % z 500?', answer='100', **checks):
    base = {'code': {'verdict': 'pass', 'reasons': [], 'notes': []}, 'figure': {'verdict': 'pass', 'reasons': []},
            'solve': {'verdict': 'pass', 'reasons': []}, 'scope': {'verdict': 'pass', 'reasons': [], 'audit_verdict': 'in'},
            'copy': {'verdict': 'pass', 'reasons': [], 'close': [], 'matched': []},
            'repeat': {'verdict': 'pass', 'reasons': [], 'close': [], 'matched': []}}
    base.update(checks)
    return {'topic': topic, 'run': run, 'position': position, 'status': 'ok', 'rewritten': False, 'checks': base,
            'draft': {'statement': statement, 'answer': answer, 'answer_type': 'number'}}


def _fail(*codes, **extra):
    return {'verdict': 'fail', 'reasons': [{'code': c, 'message': c} for c in codes], **extra}


def test_metrics_on_hand_made_results():
    problems = [
        _p(solve=_fail('answer-mismatch'), code=_fail('calculation-wrong', 'decimal-point', notes=['kc'])),
        _p(position=2, code=_fail('key-mismatch', notes=['kc', 'length'])),
        _p(position=3, solve=_fail('ambiguous'), scope=_fail('out', audit_verdict='out')),
        _p(position=4, copy=_fail('copy', close=['M9-2025-A-03'], matched=['M9-2025-A-03']),
           scope={'verdict': 'fail', 'reasons': [{'code': 'solution-out', 'message': ''}], 'audit_verdict': 'solution_out'}),
        _p(position=5, figure=_fail('figure'), code=_fail('final-value-mismatch', notes=[])),
    ]
    del problems[4]['checks']['repeat']           # a check that did not run
    runs = [{'topic': 'procenta', 'run': 1, 'count': 5, 'error': None, 'seconds': 100.0, 'cost_usd': 1.0,
             'input_tokens': 10, 'output_tokens': 20, 'cache_read_tokens': 0, 'cache_write_tokens': 0,
             'cost_by_step': {'write': 0.2, 'check': 0.8, 'rewrite': 0.0}}]
    m = evaluate.group_metrics(problems, runs)
    assert m['gates'] == {'wrong_answers': 2, 'wrong_by': {'answer-mismatch': 1, 'calculation-wrong': 1, 'key-mismatch': 1},
                          'copies': 1, 'close_to_real': 1}
    assert m['ill_posed'] == {'ambiguous': 1} and m['ill_posed_problems'] == 1
    assert m['scope'] == {'in': 3, 'solution_out': 1, 'out': 1, 'not_run': 0}
    assert m['solution_not_ending_at_answer'] == 1        # not a wrong answer
    assert m['code']['failed'] == 3 and m['code']['by_reason'] == {'calculation-wrong': 1, 'decimal-point': 1,
                                                                   'key-mismatch': 1, 'final-value-mismatch': 1}
    assert m['style']['notes'] == {'kc': 2, 'length': 1}
    assert m['figures']['with_issues'] == 1 and m['checks_not_run'] == {'repeat': 1}
    assert m['drafts_passing_all'] == 0
    assert m['cost']['usd_per_problem'] == 0.2 and m['cost']['usd_per_ok'] == 0.2 and m['cost']['tokens'] == 30


def test_code_similarity_across_runs():
    assert evaluate.jaccard('abcd', 'abcd') == 1.0 and evaluate.jaccard('abc', 'xyz') == 0.0
    assert evaluate.answer_text({'answer_type': 'choice', 'answer': 'B',
                                 'options': [{'text': '10'}, {'text': '25 %'}]}) == '25 %'
    problems = [_p(statement='Sleva 20 % na kolo za 5 000 korun.', answer='1 000'),
                _p(position=2, statement='Bazén se napouští dvěma čerpadly.', answer='6'),
                _p(run=2, statement='Sleva 20 % na kolo za 5 000 korun.', answer='1000'),
                _p(run=2, position=2, statement='Vlak jede rychlostí 80 km/h.', answer='3')]
    d = evaluate.diversity(problems)
    assert d['later_problems'] == 2 and d['same_answer_across_runs'] == 1
    assert d['statement_similarity_across_runs'] < 1.0 and max(
        evaluate.jaccard(problems[2]['draft']['statement'], q['draft']['statement']) for q in problems[:2]) == 1.0
    assert d['statement_similarity_within_run'] < 0.2


def _result(variant, per_topic):
    """A loaded-file-like result whose topics have the given (problems, wrong, copies, scope_in, repeat_rate)."""
    def group(n, wrong, copies, scope_in, repeat):
        p = [_p() for _ in range(n)]
        m = evaluate.group_metrics(p, [])
        m['gates']['wrong_answers'], m['gates']['copies'] = wrong, copies
        m['scope']['in'] = scope_in
        m['diversity']['repeat_rate_across_runs'] = repeat
        return m
    topics = {t: group(*v) for t, v in per_topic.items()}
    overall = group(sum(v[0] for v in per_topic.values()), sum(v[1] for v in per_topic.values()),
                    sum(v[2] for v in per_topic.values()), sum(v[3] for v in per_topic.values()), None)
    return {'meta': {'variant': variant, 'date': '2026-12-05', 'requests': []},
            'metrics': {'overall': overall, 'topics': topics}}


def _row(c, name):
    return next(r for r in c['rows'] if r['metric'] == name)


def test_compare_rules():
    a = _result('baseline', {t: (5, 1, 0, 4, 0.4) for t in evaluate.TOPICS})
    five = {t: (5, 0, 0, 5 if i < 5 else 3, 0.4 if i < 4 else 0.2) for i, t in enumerate(evaluate.TOPICS)}
    b = _result('plan', five)
    c = evaluate.compare(a, b)
    assert _row(c, 'wrong answers')['verdict'] == 'plan fewer' and _row(c, 'wrong answers')['b'] == 0
    assert _row(c, 'copies of real tasks')['verdict'] == 'no difference'
    assert _row(c, 'scope in (share)')['verdict'] == 'plan better (5 of 6 topics)'
    assert _row(c, 'repeat across runs (share)')['verdict'] == 'no difference'      # better in 2 topics only
    assert _row(c, 'ill-posed (share)')['verdict'] == 'no difference'               # equal everywhere
    worse = _result('plan', {t: (5, 1, 1 if t == 'data' else 0, 4, 0.4) for t in evaluate.TOPICS})
    c = evaluate.compare(a, worse)
    assert _row(c, 'copies of real tasks')['verdict'] == 'plan more; plan blocked until fixed'
    text = evaluate.format_compare(c)
    assert 'wrong answers' in text and 'no difference' in text


def test_save_writes_json_and_markdown(tmp_path):
    result = evaluate.run_variant('baseline', evaluate.VARIANTS['baseline'], Fake([WRONG, OTHER], truth={'Bazén': '160'}),
                                  requests=evaluate.test_set(['procenta'], runs=1, per_run=2), checks=CHECKS)
    j, md = evaluate.save(result, tmp_path)
    j2, _ = evaluate.save(result, tmp_path)
    assert j.name == f'{result["meta"]["date"]}_baseline.json' and j2.name.endswith('_baseline-2.json')
    assert evaluate.load(j)['metrics']['overall']['gates']['wrong_answers'] == 1
    text = md.read_text(encoding='utf-8')
    assert '| wrong answers | 1 | 1 |' in text and 'answer-mismatch' in text
    json.loads(j.read_text(encoding='utf-8'))


def test_a_db_trace_gets_an_experiment_row(pg_url):
    with db.connect(pg_url) as conn:
        result = evaluate.run_variant('baseline', evaluate.VARIANTS['baseline'], Fake([GOOD]), lambda: DbTrace(conn),
                                      requests=evaluate.test_set(['procenta'], runs=2, per_run=1), checks=CHECKS)
        exp = result['meta']['experiment_id']
        rows = conn.execute('select variant, trigger, experiment_id from gen_runs where experiment_id = %s',
                            (exp,)).fetchall()
        name = conn.execute('select name from gen_experiments where id = %s', (exp,)).fetchone()['name']
    assert len(rows) == 2 and all(r['variant'] == 'baseline' and r['trigger'] == 'experiment' for r in rows)
    assert name.startswith('eval baseline')
    assert result['runs'][0]['cost_by_step'] == {'write': 0.0, 'check': 0.0, 'rewrite': 0.0}
