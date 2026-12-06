"""The planner (generator/planner.py): limits set by code, the plan check, the retry, and the planned
pipeline (briefs carried onto the problems and back from the bank)."""
import random

from backend.core import db, problem_bank
from backend.core.generator import baseline, pipeline, planner
from backend.core.generator.trace import DbTrace, MemoryTrace

GOOD = {'statement': 'Kolik korun ušetříme na kole za 8 000 korun se slevou 15 %?', 'answer_type': 'number',
        'answer': '1200', 'hint': 'Desetina a polovina desetiny.', 'short_explanation': '15 % z 8 000 je 1 200.',
        'worked_solution': '10 % z 8 000 je 800, 5 % je 400, dohromady 1 200 korun.', 'topics': ['procenta']}


def brief(skill='VZT.PROC.cast', kind='sport', direction='dopředu', **kw):
    return {'skill': skill, 'second_skill': '', 'situation_kind': kind, 'situation': f'{kind}: nová situace',
            'direction': direction, 'format': 'otevřená', 'move': 'spočítat část', 'why_new': 'jiná situace', **kw}


def limits(**kw):
    return dict({'count': 2, 'required': ['VZT.PROC.cast'], 'allowed': ['VZT.PROC.cast', 'VZT.PROC.zaklad'],
                 'avoid_situations': ['nákupy']}, **kw)


def test_empty_bank_requires_the_skills_cermat_tests_most():
    lim = planner.limits('procenta', 5, [], random.Random(1))
    assert len(lim['required']) == 3
    assert set(lim['required']) <= {'VZT.PROC.nasobitel', 'VZT.PROC.o-kolik-procent', 'VZT.PROC.zaklad',
                                    'VZT.PROC.cast'}
    assert 'VZT.PROC.promile' not in lim['allowed']        # unsure for 2027: never planned
    assert lim['avoid_situations'] == []


def test_a_skill_the_bank_has_plenty_of_is_not_required_and_used_kinds_are_avoided():
    bank = [{'statement': 'x', 'brief': brief('VZT.PROC.nasobitel', 'nákupy')} for _ in range(10)]
    bank += [{'statement': 'stará úloha bez briefu'}]
    lim = planner.limits('procenta', 5, bank, random.Random(1))
    assert 'VZT.PROC.nasobitel' not in lim['required']
    assert lim['avoid_situations'] == ['nákupy']
    assert lim['usage']['without_brief'] == 1


def test_check_plan_drops_briefs_that_break_the_rules():
    briefs = [brief(), brief(kind='Sport'), brief('VZT.PROC.zaklad', 'nákupy'), brief('VZT.PROC.urok', 'banka'),
              brief('VZT.PROC.zaklad', 'vaření', second_skill='NIC.TAKOVEHO')]
    good, reasons = planner.check_plan(briefs, limits())
    assert good == [briefs[0]]
    assert len(reasons) == 6                                # brief 2 breaks two rules; and the wrong count
    good, reasons = planner.check_plan([brief('VZT.PROC.zaklad'), brief('VZT.PROC.zaklad', 'vaření')], limits())
    assert reasons == ['brief 2: stejnou hlavní dovednost i směr otázky už má jiný brief',
                       'chybí brief s hlavní dovedností VZT.PROC.cast']


class Fake:
    """Planner answers in turn, then the writer and figure repair."""

    def __init__(self, plans, problems=(GOOD, GOOD)):
        self.plans, self.problems, self.prompts = list(plans), problems, []

    def __call__(self, system, prompt, schema):
        self.prompts.append(prompt)
        if schema is planner.PLAN_SCHEMA:
            return {'briefs': self.plans.pop(0)}
        if schema is baseline.PROBLEM_SCHEMA:
            return {'problems': [dict(p) for p in self.problems]}
        if schema is baseline.FIX_SCHEMA:
            return {'fixes': []}
        raise AssertionError('unexpected schema')


def good_plan(lim):
    skills = list(dict.fromkeys(lim['required'] + lim['allowed']))
    return [brief(s, kind) for s, kind in zip(skills, ('sport', 'doprava', 'vaření'))]


def test_a_broken_plan_goes_back_once_with_the_reasons(monkeypatch):
    lim = limits()
    monkeypatch.setattr(planner, 'limits', lambda *a, **k: lim)
    fake = Fake([[brief('VZT.PROC.urok')], good_plan(lim)[:2]])
    briefs, used = planner.plan('procenta', 2, fake)
    assert [b['skill'] for b in briefs] == ['VZT.PROC.cast', 'VZT.PROC.zaklad'] and used['broken'] == []
    assert 'Minulý návrh porušil pravidla' in fake.prompts[1] and 'VZT.PROC.urok' in fake.prompts[1]
    assert 'Jak CERMAT téma testuje' in fake.prompts[0]


def test_planned_pipeline_puts_briefs_on_problems_and_leaves_out_solve_and_scope(monkeypatch):
    lim = limits()
    monkeypatch.setattr(planner, 'limits', lambda *a, **k: lim)
    fake = Fake([good_plan(lim)[:2]])
    trace = MemoryTrace()
    candidates = pipeline.generate('procenta', 2, ask=fake, trace=trace, checks=('code', 'figure'))
    assert [c['problem']['brief']['skill'] for c in candidates] == ['VZT.PROC.cast', 'VZT.PROC.zaklad']
    assert 'VZT.PROC.cast' in fake.prompts[1] and 'Jak CERMAT téma testuje' not in fake.prompts[1]
    assert [s['kind'] for s in trace.steps][:2] == ['plan', 'write']
    assert set(pipeline.DEFAULT_CHECKS) == {'code', 'figure', 'copy', 'repeat'}


def test_the_bank_returns_each_problem_with_its_brief(pg_url, monkeypatch):
    lim = limits(count=1)
    monkeypatch.setattr(planner, 'limits', lambda *a, **k: lim)
    with db.connect(pg_url) as conn:
        trace = DbTrace(conn)
        candidates = pipeline.generate('procenta', 1, ask=Fake([good_plan(lim)[:1]], [GOOD]), trace=trace,
                                       checks=('code', 'figure'))
        [pid] = pipeline.save(conn, 'procenta', candidates, trace)
        [row] = problem_bank.problems_by_id(conn, [pid])
        assert row['brief']['skill'] == 'VZT.PROC.cast'
        assert planner.usage([row])['skills'] == {'VZT.PROC.cast': 1}
        conn.execute('delete from gen_runs where id = %s', (trace.run_id,))
        conn.commit()
