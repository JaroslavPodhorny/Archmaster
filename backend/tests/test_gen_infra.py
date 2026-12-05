"""Tests for the generator's infrastructure: prompts moved to files render exactly as before,
the trace (memory and database), traced asks, recorded answers and replaying a step.
No network: every ask is a fake."""
import functools
import json

import pytest

from backend.core import db, generator
from backend.core.generator import ai, baseline, prompts, trace

# --- prompts in files: byte-identical to the strings baseline.py held before the move, except one
# deliberate edit for the 2027 scope: the figure guide's example „válec s r a v“ became „kvádr s a, b, c“
# (cylinder volume and surface are out in 2027), so OLD_FIGURE_GUIDE pins the new text.

OLD_SYSTEM = 'Jsi zkušený autor úloh pro jednotnou přijímací zkoušku z matematiky po 9. třídě (CERMAT). Píšeš nové úlohy, které by mohly být v příštím testu: stejný styl, formát a obtížnost, ale ne kopie zveřejněných úloh. Matematiku piš obyčejným textem s Unicode znaky (x², √, ·, :, −, ≤, π, zlomky jako 3/4), ne LaTeXem. Pracuješ v hranicích této mapy toho, co zkouška testuje:\n\n'

OLD_FIGURE_GUIDE = '''
Obrázky. Skoro polovina úloh skutečného testu má obrázek. Obrázek přidej (pole figure), kde by ho měla
skutečná úloha:
- Geometrie (úhly, útvary, obvody a obsahy, Pythagorova věta, kruh, tělesa, souměrnost) má obrázek skoro vždy,
  hlavně když z něj žák čte, co kde je (který úhel u kterého vrcholu, z čeho je útvar složený). Bez obrázku
  jen jeden obyčejný útvar nebo těleso úplně popsané slovy (kvádr s a, b, c, krychle s hranou).
- Úhly: zadání končí „Velikosti úhlů neměřte, ale vypočtěte.“ a obrázek bývá jen ilustrační (illustrative: true).
- Data: sloupcový nebo kruhový graf, nebo tabulka; často s chybějícím údajem, který se má dopočítat (null, „?“).
- Zákonitosti: první dva až tři obrazce řady vedle sebe (panely s popisky „1. obrazec“ …), pravidlo je i v textu.
- Číselná osa u čísel a poměrů; plánek nebo schéma u slovních úloh jen výjimečně.
- Bez obrázku: počítání, výrazy, rovnice, procenta a slovní úlohy (kromě dat).
Obrázek popiš daty, program ho nakreslí. Souřadnice a rozměry volej tak, aby přesně odpovídaly číslům
v zadání a popiskům (úsečka s popiskem 8 cm má délku 8, úhel s popiskem 40° má 40°), pokud obrázek není
označen jako ilustrační. Do obrázku dej jen to, co má žák vidět: ne výsledek, ne pomocné konstrukce řešení.
Konstrukční úlohy (narýsuj) nepiš, kvíz je neumí opravit.
Jako v testu stojí výchozí text v rámečku s obrázkem (figure.text): co obrázek ukazuje a dané údaje. Zadání
(statement) pak už jen navazuje otázkou a údaje z rámečku neopakuje. Stránka ukáže nejdřív rámeček, pak
otázku. Názvy bodů, přímek a proměnných piš v celé úloze mezi hvězdičkami (*ABC*, *x*), slovo, které žák
nesmí přehlédnout, **tučně**; nic jiného hvězdičkami neoznačuj.
'''


def old_prompt_for(topic, count, note=''):
    lines = [
        f'Napiš {count} úloh na téma „{topic["name"]}“ (`{topic["id"]}`).',
        'Ať každá zkouší jinou stránku tématu a dohromady pokryjí jeho šíři; '
        'kde je to přirozené, spoj téma s jiným tématem mapy, jako to dělají skutečné testy.',
        'Střídej formáty úloh jako v testu a obtížnost od snazší po náročnou.',
        'Úloha musí jít vyřešit bez kalkulačky a mít jednoznačnou odpověď.',
        'Každá úloha má jedinou odpověď: číslo, výraz, krátký text, nebo písmeno možnosti. '
        'Úlohu ano/ne s více tvrzeními proto nepiš; zeptej se raději, které tvrzení platí, s možnostmi A–E.',
    ]
    if note:
        lines.append(note)
    return '\n'.join(lines) + '\n' + OLD_FIGURE_GUIDE


def old_repair_prompt(problems, issues):
    report = []
    for n, found in issues.items():
        p = problems[n - 1]
        report.append(f'Úloha {n}: {p["statement"]}\nObrázek: {json.dumps(p["figure"], ensure_ascii=False)}\n'
                      'Chyby: ' + '; '.join(found))
    return ('Program, který kreslí obrázky k úlohám, našel v těchto obrázcích rozpor mezi souřadnicemi '
            'a popisky. Oprav obrázky tak, aby odpovídaly zadání (zadání neměň). Vrať opravený obrázek '
            'každé uvedené úlohy s jejím číslem.\n\n' + '\n\n'.join(report))


TRIANGLE = {'kind': 'geometrie', 'points': [
    {'name': 'A', 'x': 0, 'y': 0}, {'name': 'B', 'x': 4, 'y': 0}, {'name': 'C', 'x': 0, 'y': 3}],
    'segments': [{'from': 'A', 'to': 'B', 'label': '8 cm'}, {'from': 'A', 'to': 'C', 'label': '6 cm'}]}
WRONG = {'panels': [{**TRIANGLE, 'segments': [{'from': 'A', 'to': 'B', 'label': '8 cm'},
                                              {'from': 'A', 'to': 'C', 'label': '9 cm'}]}]}


def problem(**kw):
    return {'statement': 'Vypočtěte {x} a „y“.', 'answer_type': 'number', 'answer': '1', 'hint': 'h',
            'short_explanation': 'e', 'worked_solution': 'w', 'topics': ['pythagoras'], **kw}


def test_constants_are_unchanged():
    """The writer's texts as pinned above; the figure guide's 2027 example (kvádr, not válec) is a
    deliberate change of the writer prompt."""
    assert 'válec s r a v' not in baseline.FIGURE_GUIDE
    assert baseline.SYSTEM == generator.SYSTEM == OLD_SYSTEM
    assert baseline.FIGURE_GUIDE == generator.FIGURE_GUIDE == OLD_FIGURE_GUIDE


@pytest.mark.parametrize('note', ['', 'Jedna úloha ať je s {závorkami} a „uvozovkami“.'])
def test_writer_prompt_is_unchanged_for_every_topic(note):
    for topic in generator.topics():
        assert generator.prompt_for(topic, 4, note) == old_prompt_for(topic, 4, note)


def test_the_calls_send_exactly_what_they_sent_before():
    """generate_problems end to end: the writer call and the figure repair call."""
    sent = []

    def ask(system, prompt, schema):
        sent.append((system, prompt))
        if 'problems' in schema['properties']:
            return {'problems': [problem(figure=WRONG), problem(statement='bez obrázku')]}
        return {'fixes': []}

    problems = generator.generate_problems('pythagoras', 2, ask=ask, note='Pozn.')
    topic = next(t for t in generator.topics() if t['id'] == 'pythagoras')
    assert sent[0] == (OLD_SYSTEM + generator.load_map(), old_prompt_for(topic, 2, 'Pozn.'))
    issues = {1: problems[0]['figure_issues']}
    assert sent[1] == (OLD_SYSTEM, old_repair_prompt(problems, issues))
    assert len(sent) == 2


# --- the trace in memory

def fake_reply(tokens_in=100, tokens_out=50, cost=0.01):
    return {'type': 'result', 'is_error': False, 'total_cost_usd': cost,
            'usage': {'input_tokens': tokens_in, 'output_tokens': tokens_out, 'cache_read_input_tokens': 7,
                      'cache_creation_input_tokens': 3, 'output_tokens_details': {'thinking_tokens': 20}},
            'modelUsage': {'claude-test-1': {}}, 'structured_output': {'answer': '42'}}


def cli_like(answer='42', **reply):
    """A fake ask that leaves a whole reply behind, as claude_cli does."""
    def ask(system, prompt, schema, model=None):
        ai._set_reply({**fake_reply(**reply), 'structured_output': {'answer': answer}})
        return {'answer': answer}
    return ask


SCHEMA = {'type': 'object', 'properties': {'answer': {'type': 'string'}}, 'required': ['answer']}


def test_memory_trace_records_run_candidates_steps_and_sums():
    t = trace.MemoryTrace()
    with t.run({'topic': 'procenta', 'count': 1}, trace.config(['writer'], {'write': 'm'}), topic_id='procenta'):
        cid = t.candidate(problem(), position=1)
        write = trace.traced(cli_like(), t, 'writer', {'count': 1}, kind='write', candidate=cid)
        assert write('sys', 'prompt', SCHEMA) == {'answer': '42'}
        with t.step('maths', cid) as s:
            s.check({'check': 'code', 'verdict': 'fail', 'fixable': True,
                     'reasons': [{'code': 'answer-mismatch', 'message': 'x'}], 'output': {'computed': '41'}})
        with t.step('solve', cid) as s:     # a check that calls the AI records into its own step
            trace.traced(cli_like(tokens_in=10, tokens_out=5, cost=0.002), t, 'solver')('s2', 'p2', SCHEMA)
            s.set(verdict='pass', reasons=[], output={'solver': '42'})
        t.update_candidate(cid, verdict='review', reasons=[{'code': 'answer-mismatch'}])
    run = t.run_row
    assert run['status'] == 'done' and run['git_commit'] and run['config']['prompts']['writer'] == prompts.load('writer')[1]
    assert run['input_tokens'] == 110 and run['output_tokens'] == 55 and run['cache_read_tokens'] == 14
    assert run['cache_write_tokens'] == 6 and t.steps[0]['thinking_tokens'] == 20
    assert run['cost_usd'] == pytest.approx(0.012) and run['duration_ms'] >= 0
    assert [s['kind'] for s in t.steps] == ['write', 'maths', 'solve'] and [s['seq'] for s in t.steps] == [1, 2, 3]
    w, m, s = t.steps
    assert w['prompt_text'] == 'prompt' and w['system_text'] == 'sys' and w['inputs'] == {'count': 1}
    assert w['model'] == 'claude-test-1' and w['output'] == {'answer': '42'} and w['raw_output']['total_cost_usd'] == 0.01
    assert w['schema_sha'] == ai.schema_sha(SCHEMA) and w['prompt_sha'] == prompts.load('writer')[1]
    assert m['verdict'] == 'fail' and m['reasons'][0]['code'] == 'answer-mismatch' and 'prompt_text' not in m
    assert s['prompt_text'] == 'p2' and s['output'] == {'solver': '42'} and s['verdict'] == 'pass' and s['input_tokens'] == 10
    assert t.candidates[0]['verdict'] == 'review' and t.candidates[0]['position'] == 1


def test_a_failing_step_and_run_are_recorded():
    t = trace.MemoryTrace()

    def broken(system, prompt, schema):
        raise RuntimeError('claude CLI error: boom')

    with pytest.raises(RuntimeError):
        with t.run({}, {}):
            trace.traced(broken, t, 'writer')('s', 'p', SCHEMA)
    assert t.steps[0]['verdict'] == 'error' and 'boom' in t.steps[0]['error']
    assert t.run_row['status'] == 'failed' and 'boom' in t.run_row['error']


def test_model_comes_from_what_the_ask_is_bound_to():
    assert ai.bound(ai.claude_cli, 'model') == ai.MODEL
    ask = functools.partial(ai.claude_cli, model='claude-haiku-5-5', effort='low')
    assert ai.bound(ask, 'model') == 'claude-haiku-5-5' and ai.bound(ask, 'effort') == 'low'
    t = trace.MemoryTrace()
    t.start({}, {})
    trace.traced(functools.partial(cli_like(), model='x'), t, 'solver')('s', 'p', SCHEMA)
    assert t.steps[0]['model'] == 'x'
    with pytest.raises(KeyError):
        with t.step('maths') as s:
            s.set(nonsense=1)


# --- recorded answers

def test_recording_and_replaying_answers(tmp_path):
    calls = []

    def ask(system, prompt, schema):
        calls.append(prompt)
        return cli_like(answer=prompt.upper())(system, prompt, schema)

    rec = ai.RecordingAsk(ask, tmp_path, 'record', model='m1')
    assert rec('s', 'abc', SCHEMA) == {'answer': 'ABC'}
    play = ai.RecordingAsk(None, tmp_path, 'replay', model='m1')
    ai.clear_reply()
    assert play('s', 'abc', SCHEMA) == {'answer': 'ABC'} and ai.reply()['total_cost_usd'] == 0.01
    assert calls == ['abc']
    with pytest.raises(ai.MissingCassette):
        play('s', 'abd', SCHEMA)                                    # a changed prompt fails loudly
    with pytest.raises(ai.MissingCassette):
        ai.RecordingAsk(None, tmp_path, 'replay', model='m2')('s', 'abc', SCHEMA)   # so does another model
    with pytest.raises(ai.MissingCassette):
        play('s', 'abc', {**SCHEMA, 'required': []})


def test_the_baseline_runs_offline_from_recorded_answers(tmp_path):
    def ask(system, prompt, schema):
        return {'problems': [problem(statement='nová úloha')]}

    generator.generate_problems('procenta', 1, ask=ai.RecordingAsk(ask, tmp_path, 'record'))
    replayed = generator.generate_problems('procenta', 1, ask=ai.RecordingAsk(None, tmp_path, 'replay'))
    assert replayed[0]['statement'] == 'nová úloha'
    with pytest.raises(ai.MissingCassette):
        generator.generate_problems('procenta', 2, ask=ai.RecordingAsk(None, tmp_path, 'replay'))


# --- the trace in the database, and replaying a step

def delete_runs(conn, ids):
    conn.execute('delete from gen_runs where id = any(%s::uuid[])', (list(ids),))
    conn.commit()


def test_db_trace_and_replay(pg_server):
    topic = next(t for t in generator.topics() if t['id'] == 'procenta')
    inputs = baseline.writer_inputs(topic, 1)
    with db.connect(pg_server) as conn:
        t = trace.DbTrace(conn)
        try:
            with t.run({'topic': 'procenta'}, trace.config(['writer'], {'write': ai.MODEL}), topic_id='procenta',
                       trigger='test'):
                cid = t.candidate(problem(), position=1)
                system = prompts.render('writer_system', map='M')[0]
                trace.traced(cli_like(), t, 'writer', inputs, kind='write', candidate=cid)(
                    system, generator.prompt_for(topic, 1), SCHEMA)
                with t.step('maths', cid) as s:
                    s.set(verdict='pass', reasons=[], output={})
                t.update_candidate(cid, verdict='ok')
            run = conn.execute('select * from gen_runs where id = %s', (t.run_id,)).fetchone()
            assert run['status'] == 'done' and run['input_tokens'] == 100 and float(run['cost_usd']) == 0.01
            steps = conn.execute('select * from gen_steps where run_id = %s order by seq', (t.run_id,)).fetchall()
            assert [s['kind'] for s in steps] == ['write', 'maths']
            write = steps[0]
            assert write['inputs'] == inputs and write['schema'] == SCHEMA and write['prompt_text'] == generator.prompt_for(topic, 1)
            assert str(write['candidate_id']) == cid and write['raw_output']['usage']['input_tokens'] == 100
            cand = conn.execute('select * from gen_candidates where id = %s', (cid,)).fetchone()
            assert cand['verdict'] == 'ok' and cand['problem']['statement'] == problem()['statement']

            # replay with the current prompt file and another model
            seen = {}

            def ask(system, prompt, schema, model=None):
                seen.update(system=system, prompt=prompt, model=model)
                return cli_like('43')(system, prompt, schema)

            new_id = trace.replay_step(conn, write['id'], ask, model='claude-haiku-5-5')
            new = conn.execute('select * from gen_steps where id = %s', (new_id,)).fetchone()
            assert seen == {'system': system, 'prompt': write['prompt_text'], 'model': 'claude-haiku-5-5'}
            assert str(new['replay_of']) == str(write['id']) and new['seq'] == 3 and new['kind'] == 'write'
            assert new['output'] == {'answer': '43'} and new['model'] == 'claude-haiku-5-5'
            assert str(new['candidate_id']) == cid
        finally:
            delete_runs(conn, [t.run_id])
        assert conn.execute('select count(*) as n from gen_steps where run_id = %s', (t.run_id,)).fetchone()['n'] == 0


def test_replay_with_another_prompt_file(pg_server, tmp_path):
    with db.connect(pg_server) as conn:
        t = trace.DbTrace(conn)
        t.start({}, {}, trigger='test')
        try:
            trace.traced(cli_like(), t, 'repair_figures', {'report': 'Úloha 1: …'})('S', 'old text', SCHEMA)
            step_id = t.last_step_id
            template = tmp_path / 'repair_v2.md'
            template.write_text('Oprav obrázky.\n\n{report}', encoding='utf-8')
            seen = {}

            def ask(system, prompt, schema, model=None):
                seen['prompt'] = prompt
                return {'answer': 'x'}

            new_id = trace.replay_step(conn, step_id, ask, prompt_file=template)
            new = conn.execute('select * from gen_steps where id = %s', (new_id,)).fetchone()
            assert seen['prompt'] == 'Oprav obrázky.\n\nÚloha 1: …' and new['prompt_text'] == seen['prompt']
            assert new['prompt_sha'] != prompts.load('repair_figures')[1] and new['raw_output'] is None

            # a step stored without inputs can be re-sent but not re-rendered
            trace.traced(cli_like(), t, 'solver')('S', 'as sent', SCHEMA)
            bare = t.last_step_id
            trace.replay_step(conn, bare, ask)
            assert seen['prompt'] == 'as sent'
            with pytest.raises(ValueError):
                trace.replay_step(conn, bare, ask, prompt_file=template)
        finally:
            delete_runs(conn, [t.run_id])


def test_the_migration_adds_status_and_run_to_problems(pg_server):
    with db.connect(pg_server) as conn:
        cols = {r['column_name']: r for r in conn.execute(
            "select column_name, column_default from information_schema.columns where table_name = 'problems'")}
        assert 'run_id' in cols and "'ok'" in cols['status']['column_default']
        rls = {r['relname']: r['relrowsecurity'] for r in conn.execute(
            "select relname, relrowsecurity from pg_class where relname like 'gen\\_%' and relkind = 'r'")}
        assert rls == dict.fromkeys(['gen_experiments', 'gen_runs', 'gen_candidates', 'gen_steps', 'gen_ratings'], True)
