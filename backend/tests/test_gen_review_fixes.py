"""Regressions for the review of 5 December 2026: re-checking after a rewrite, one failing problem
not ending the run, the judge leaving a candidate out, the 2027 tripwires on real tasks, the map's
scope, no skill ids for the writer, one 'what the student sees'. Fake asks only, no network."""
import re

import pytest

from backend.core import db, problem_bank
from backend.core.generator import ai, baseline, pipeline
from backend.core.generator.checks import copy, scope, seen_text, solve
from backend.core.generator.trace import MemoryTrace

GOOD = {'statement': 'Cena knihy byla 500 korun. Kolik korun ušetříme, když ji koupíme se slevou 20 %?',
        'answer_type': 'number', 'answer': '100', 'hint': 'Sleva je pětina ceny.',
        'short_explanation': '20 % je pětina, pětina z 500 je 100.',
        'worked_solution': '20 % je pětina celku. Pětina z 500 korun: 500 : 5 = 100. Ušetříme 100 korun.',
        'topics': ['procenta']}
# Same statement, another answer with a solution that matches it (but not the statement).
CHANGED_ANSWER = dict(GOOD, answer='125', short_explanation='Čtvrtina z 500 je 125.',
                      worked_solution='Sleva je čtvrtina ceny: 500 : 4 = 125. Ušetříme 125 korun.')
IN = {'steps': [], 'verdict': 'in', 'reason': '', 'in_scope_alternative': '', 'unsure': []}
SOLUTION_OUT = dict(IN, verdict='solution_out', reason='Řešení používá rovnici s procenty jako zlomkem.',
                    in_scope_alternative='Spočítej pětinu.')


def fake(problems, scope_replies, rewrite=None, solver='100'):
    """An ask answering by schema; the scope audit gives `scope_replies` in turn (the last repeats)."""
    scope_replies = list(scope_replies)
    calls = []

    def ask(system, prompt, schema):
        if schema is baseline.PROBLEM_SCHEMA:
            return {'problems': [dict(p) for p in problems]}
        if schema is baseline.FIX_SCHEMA:
            return {'fixes': []}
        if schema is solve.SCHEMA:
            calls.append('solve')
            return {'answer': solver, 'solution': 'pětina z 500', 'issue': 'none', 'issue_reason': ''}
        if schema is scope.AUDIT_SCHEMA:
            calls.append('scope')
            return scope_replies.pop(0) if len(scope_replies) > 1 else scope_replies[0]
        if schema is pipeline.ITEM_SCHEMA:
            calls.append('rewrite')
            return dict(rewrite)
        raise AssertionError(schema)
    ask.calls = calls
    return ask


def test_a_rewrite_with_a_new_answer_is_solved_again():
    """Scope fails the solution, the rewrite changes the answer (statement unchanged): the stale solve
    pass must not approve it; every check runs again and the solver's 100 ≠ 125 sends it to review."""
    ask = fake([GOOD], [SOLUTION_OUT, IN], rewrite=CHANGED_ANSWER)
    trace = MemoryTrace()
    [c] = pipeline.generate('procenta', 1, ask=ask, trace=trace, checks=('code', 'figure', 'solve', 'scope'), plan=False)
    assert c['rewritten'] and c['problem']['answer'] == '125'
    assert c['status'] == 'review'
    assert {r['check']: r['verdict'] for r in c['results']}['solve'] == 'fail'
    assert ask.calls.count('solve') == 2 and ask.calls.count('scope') == 2
    draft, rewrite = trace.candidates
    assert draft['verdict'] == 'review' and rewrite['parent_id'] == draft['id'] and rewrite['verdict'] == 'review'


def test_one_failing_problem_does_not_end_the_others():
    class Flaky(MemoryTrace):
        def candidate(self, problem, *, position, **kw):
            if position == 1:
                raise RuntimeError('database went away')
            return super().candidate(problem, position=position, **kw)

    ask = fake([GOOD, dict(GOOD, statement=GOOD['statement'].replace('500', '400'), answer='80',
                           worked_solution='Pětina z 400 korun: 400 : 5 = 80. Ušetříme 80 korun.')], [IN], solver='80')
    first, second = pipeline.generate('procenta', 2, ask=ask, trace=Flaky(), checks=('code', 'solve', 'scope'), plan=False)
    assert first['status'] == 'review' and first['cid'] is None
    assert first['results'][0]['verdict'] == 'error' and 'database went away' in first['results'][0]['reasons'][0]['message']
    assert second['status'] == 'ok'


def test_a_candidate_the_judge_leaves_out_is_an_error():
    bank = [dict(GOOD, id='b1'), dict(GOOD, id='b2', statement='Jiná úloha o 300 korunách.')]

    def judge(system, prompt, schema):
        return {'pairs': [{'candidate': 'b2', 'item': '', 'situation': 'different', 'structure': 'different',
                           'numbers': 'different', 'question': 'different', 'chain': False, 'verdict': 'fine',
                           'reason': 'jiná'}]}
    r = copy.check_repeat(dict(GOOD, id='new'), bank, judge)
    assert r['verdict'] == 'error' and 'b1' in r['reasons'][0]['message']


def test_real_tasks_read_only_and_a_clear_error_without_the_database(tmp_path):
    missing = tmp_path / 'problems.sqlite'
    with pytest.raises(FileNotFoundError, match='try_problem_db.py build'):
        copy.real_tasks(str(missing))
    assert not missing.exists()


# --- tripwires (2027)

@pytest.mark.parametrize('text, strength', [
    ('Které z těles je koule?', None),
    ('Míč tvaru koule má průměr 20 cm. Jaký je jeho poloměr?', 'fail'),
    ('Petr pravděpodobně přijde.', None),
    ('Určete pravděpodobnost, že padne šestka.', 'fail'),
    ('Podle vzorce pro obsah obdélníku je obsah součin délek stran.', None),
    ('Rozložte na součin užitím vzorce: 4a² − 9 =', 'fail'),
    ('4.1 Rozložte na součin vytknutím: 2x + 4 = 4.2 Určete pomocí vzorce výraz, kterým je třeba vynásobit', None),
    ('Číslo 231 lze rozložit na součin tří prvočísel.', None),
    ('Robot jezdil v pravidelných intervalech.', None),
    ('Bazén má objem 400 m³.', None),
    ('Střed opsané kružnice leží na straně AB. Vypočtěte úhel.', 'review'),
    ('Sestrojte kružnici opsanou trojúhelníku ABC.', 'fail'),
])
def test_tripwires(text, strength):
    hits = scope.scan(text)
    worst = 'fail' if any(h['strength'] == 'fail' for h in hits) else ('review' if hits else None)
    assert worst == strength, hits


def test_fail_tripwires_hit_only_real_tasks_of_removed_topics(db_path):
    """On the 2022–2026 tasks a 'fail' tripwire may hit only what 2027 removed: cylinder volume or
    surface and factoring by the formulas (checked by hand against the tasks, 5 December 2026)."""
    removed = {'M9-2022-B-12', 'M9-2022-C-14', 'M9-2023-A-13', 'M9-2023-B-08', 'M9-2023-C-07', 'M9-2025-A-06',
               'M9-2025-B-14',                                                     # válec
               'M9-2023-C-04', 'M9-2023-D-04', 'M9-2024-C-04', 'M9-2025-A-03', 'M9-2025-D-04', 'M9-2026-A-03',
               'M9-2026-C-03'}                                                     # rozklad podle vzorce
    hit = {t['id'] for t in copy.real_tasks(db_path) if any(h['strength'] == 'fail' for h in scope.scan(t['text']))}
    assert hit == removed


# --- the writer's map and what the writer reads

def test_the_map_keeps_what_2027_keeps_and_names_no_files():
    text = baseline.load_map()
    lines = {m.group(1): line for line in text.splitlines() if (m := re.search(r'\(`([\w-]+)`\)', line))}
    assert 'válec' in lines['telesa'] and 'koul' in lines['telesa'] and 'objem a povrch krychle, kvádru a hranolu' in lines['telesa']
    assert 'Thalet' in lines['kruh']
    header = text.split('## 1.')[0]
    assert 'References/' not in header and 'analysis/' not in header and 'ověřen' not in header
    assert '2026/2027' in header


def test_the_rewrite_reads_no_skill_ids():
    audit = dict(IN, steps=[{'text': '4a² − 9 = (2a − 3)(2a + 3)', 'skills': ['ALG.VYR.rozdil'],
                             'out_of_scope': False, 'rule': ''}])
    r = scope.check_scope(dict(GOOD, worked_solution='4a² − 9 = (2a − 3)(2a + 3)'), lambda *a: audit)
    [x] = r['reasons']
    assert x['code'] == 'skill-out' and x['detail']['skill'] == 'ALG.VYR.rozdil'
    out = dict(IN, verdict='solution_out', reason='Rozklad podle vzorce (ALG.VYR.rozdil) je mimo.',
               in_scope_alternative='Bez GEO.TEL.valec-objem: spočítej pětinu.')
    r2 = scope.check_scope(GOOD, lambda *a: out)
    text = pipeline._reasons_text([r, r2])
    assert 'Postup v rámci učiva' in text and not re.search(r'[A-Z]{3}\.[A-Z]{2,}', text)


def test_scope_scans_what_the_student_sees_including_the_figure_text():
    p = dict(GOOD, figure={'text': ['Míč tvaru koule má průměr 20 cm.'], 'panels': []})
    assert 'průměr 20 cm' in seen_text(p) and 'průměr 20 cm' in copy._problem_text(p)
    assert copy._problem_text(p).endswith('100')            # the copy check also reads the answer
    assert any(h['strength'] == 'fail' for h in scope.scan(seen_text(p)))


def test_last_reply_is_gone():
    assert not hasattr(ai, 'last_reply')


def test_bank_counts_ok_and_review_and_says_whether_a_problem_was_rewritten(pg_url):
    with db.connect(pg_url) as conn:
        problem_bank.save_problems(conn, 'procenta', [GOOD, GOOD, GOOD], statuses=['ok', 'review', 'review'])
        assert problem_bank.counts(conn) == {'procenta': 1}
        assert problem_bank.counts(conn, 'review') == {'procenta': 2}
        assert [p['rewritten'] for p in problem_bank.list_problems(conn, 'procenta')] == [False] * 3
