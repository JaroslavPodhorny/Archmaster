"""Throwaway script: fill the problem bank, make quizzes from it, practise in the terminal.

    uv run --project backend python backend/try_bank.py topics
    uv run --project backend python backend/try_bank.py migrate                    # create the tables, load the topics
    uv run --project backend python backend/try_bank.py generate procenta --count 5 # new problems into the bank
    uv run --project backend python backend/try_bank.py bank [procenta]             # what the bank holds
    uv run --project backend python backend/try_bank.py practice procenta --student Jarda [--generate]
    uv run --project backend python backend/try_bank.py progress --student Jarda
    uv run --project backend python backend/try_bank.py import-files                # the old quiz files, once

`generate` and `practice --generate` need the `claude` command line signed in (`claude auth login`).
Everything needs DATABASE_URL in backend/.env (see backend/.env.example).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.core import db, generator, problem_bank, quiz  # noqa: E402

OLD_QUIZZES = Path(__file__).resolve().parent / 'data' / 'quizzes'


def show(p: dict, with_answer: bool = True) -> None:
    print(p['statement'])
    for letter, option in zip('ABCDE', p.get('options') or []):
        print(f'  {letter}) {option["text"] if isinstance(option, dict) else option}')
    if p.get('figure'):
        print(f'  [obrázek: {p["figure"].get("kind", "?")}]')
    if with_answer:
        print(f'Nápověda: {p.get("hint", "")}')
        print(f'Odpověď: {p["answer"]}')
        print(f'Krátce: {p["short_explanation"]}')
        print(f'Řešení: {p["worked_solution"]}')


def cmd_generate(args) -> None:
    started = time.time()
    problems = generator.generate_problems(args.topic, args.count, note=args.note)
    with db.connect() as conn:
        problem_bank.save_problems(conn, args.topic, problems, origin='bank', model=generator.MODEL)
    for i, p in enumerate(problems, 1):
        print(f'\n=== {i}. [{", ".join(p["topics"])}] {p["answer_type"]}')
        show(p)
        if p.get('figure_issues'):
            print('Obrázek nesedí:', '; '.join(p['figure_issues']))
    print(f'\n{len(problems)} problems added to the bank in {time.time() - started:.0f} s')


def cmd_bank(args) -> None:
    with db.connect() as conn:
        if args.topic:
            for p in problem_bank.list_problems(conn, args.topic):
                print(f'\n=== {p["id"]}  {p["created_at"]:%d. %m. %Y}  [{", ".join(p["topics"])}]')
                show(p, with_answer=args.answers)
        else:
            counts = problem_bank.counts(conn)
            for t in generator.topics():
                print(f'{t["id"]:<16} {counts.get(t["id"], 0):>4}')


def cmd_practice(args) -> None:
    with db.connect() as conn:
        student = quiz.student_by_name(conn, args.student)
        try:
            quiz_id = (quiz.generate(conn, args.topic, args.count, student_id=student) if args.generate
                       else quiz.from_bank(conn, args.topic, args.count, student))
        except LookupError:
            print('The bank has no problems on this topic; add some with: generate', args.topic)
            return
        problems = quiz.get_quiz(conn, quiz_id)['problems']
        for i, p in enumerate(problems, 1):
            print(f'\n=== {i}/{len(problems)}')
            show(p, with_answer=False)
            started = time.time()
            given = input('Tvoje odpověď (nebo ? pro řešení): ').strip()
            viewed = given == '?'
            if viewed:
                print(f'Krátce: {p["short_explanation"]}\n{p["worked_solution"]}')
                given = input('Tvoje odpověď: ').strip()
            correct = quiz.answer(conn, p['id'], given, student, quiz_id, viewed, int(time.time() - started))
            print('Správně.' if correct else f'Špatně, správně je {p["answer"]}.')
            if not viewed:
                print(f'Krátce: {p["short_explanation"]}')
                if not correct:
                    print(p['worked_solution'])


def cmd_progress(args) -> None:
    with db.connect() as conn:
        rows = quiz.progress(conn, quiz.student_by_name(conn, args.student))
    if not rows:
        print('No attempts yet.')
    for r in rows:
        print(f'{r["name"]:<32} {r["correct"]}/{r["attempts"]} správně, naposledy {r["last_attempt"]:%d. %m. %Y}')


def cmd_import(args) -> None:
    files = sorted(OLD_QUIZZES.glob('*.json')) if OLD_QUIZZES.exists() else []
    with db.connect() as conn:
        for path in files:
            print(path.name, '->', quiz.import_file(conn, path))
    print(f'{len(files)} quizzes imported; the files in {OLD_QUIZZES} can be deleted.')


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('topics')
    sub.add_parser('migrate')
    gen = sub.add_parser('generate', help='generate problems into the bank')
    gen.add_argument('topic')
    gen.add_argument('--count', type=int, default=5)
    gen.add_argument('--note', default='', help='an extra instruction for the AI')
    bank = sub.add_parser('bank', help='problems per topic, or the problems of one topic')
    bank.add_argument('topic', nargs='?')
    bank.add_argument('--answers', action='store_true')
    pr = sub.add_parser('practice', help='a quiz from the bank (or generated) in the terminal')
    pr.add_argument('topic')
    pr.add_argument('--student', required=True)
    pr.add_argument('--count', type=int, default=5)
    pr.add_argument('--generate', action='store_true', help='let the AI write the quiz on the spot')
    prog = sub.add_parser('progress')
    prog.add_argument('--student', required=True)
    sub.add_parser('import-files', help='store the old quiz files as generated quizzes')
    args = parser.parse_args()

    if args.cmd == 'topics':
        for t in generator.topics():
            print(f'{t["area"]}  {t["id"]:<16} {t["name"]}')
    elif args.cmd == 'migrate':
        with db.connect() as conn:
            print('applied', ', '.join(db.migrate(conn)))
            problem_bank.sync_topics(conn, generator.topics())
            print('topics loaded')
    else:
        {'generate': cmd_generate, 'bank': cmd_bank, 'practice': cmd_practice,
         'progress': cmd_progress, 'import-files': cmd_import}[args.cmd](args)


if __name__ == '__main__':
    main()
