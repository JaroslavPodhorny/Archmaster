"""Throwaway script: generate quizzes for the M9 map, store them in Supabase, practise in the terminal.

    uv run --project backend python backend/try_quiz.py topics
    uv run --project backend python backend/try_quiz.py migrate                  # create the tables, load the topics
    uv run --project backend python backend/try_quiz.py generate procenta --count 5 [--save]
    uv run --project backend python backend/try_quiz.py practice procenta --student Jarda
    uv run --project backend python backend/try_quiz.py progress --student Jarda

`generate` needs the `claude` command line signed in (`claude auth login`) and also writes
the quiz to backend/data/quizzes/ (not in git). Everything with the database needs
DATABASE_URL in backend/.env (see backend/.env.example).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.core import quiz, quiz_store  # noqa: E402

OUT = Path(__file__).resolve().parent / 'data' / 'quizzes'


def show(p: dict, with_answer: bool = True) -> None:
    print(p['statement'])
    options = p.get('options')
    if isinstance(options, str):
        options = json.loads(options)
    for letter, option in zip('ABCDE', options or []):
        print(f'  {letter}) {option["text"] if isinstance(option, dict) else option}')
    if with_answer:
        print(f'Nápověda: {p.get("hint", "")}')
        print(f'Odpověď: {p["answer"]}')
        print(f'Krátce: {p["short_explanation"]}')
        print(f'Řešení: {p["worked_solution"]}')


def cmd_generate(args) -> None:
    started = time.time()
    problems = quiz.generate_quiz(args.topic, args.count, note=args.note)
    if args.save:
        with quiz_store.connect() as conn:
            ids = quiz_store.save_quiz(conn, args.topic, problems, model=quiz.MODEL)
        for p, pid in zip(problems, ids):
            p['id'] = pid
        print(f'stored {len(ids)} problems in the database')
    quiz_id = quiz.save_local(OUT, args.topic, problems, time.strftime('%Y%m%d-%H%M%S'))
    for i, p in enumerate(problems, 1):
        print(f'\n=== {i}. [{", ".join(p["topics"])}] {p["answer_type"]}')
        show(p)
    print(f'\n{len(problems)} problems in {time.time() - started:.0f} s, saved as {OUT / quiz_id}.json')


def cmd_practice(args) -> None:
    with quiz_store.connect() as conn:
        student = quiz_store.student_by_name(conn, args.student)
        problems = quiz_store.next_problems(conn, student, args.topic, args.count)
        if not problems:
            print('No new problems for this topic; generate some with: generate', args.topic, '--save')
            return
        for i, p in enumerate(problems, 1):
            print(f'\n=== {i}/{len(problems)}')
            show(p, with_answer=False)
            started = time.time()
            answer = input('Tvoje odpověď (nebo ? pro řešení): ').strip()
            viewed = answer == '?'
            sol = quiz_store.solution(conn, p['id'])
            if viewed:
                print(f'Krátce: {sol["short_explanation"]}\n{sol["worked_solution"]}')
                answer = input('Tvoje odpověď: ').strip()
            correct = quiz_store.record_attempt(conn, student, p['id'], answer, viewed, int(time.time() - started))
            print('Správně.' if correct else f'Špatně, správně je {p["answer"]}.')
            if not viewed:
                print(f'Krátce: {sol["short_explanation"]}')
                if not correct:
                    print(sol['worked_solution'])


def cmd_progress(args) -> None:
    with quiz_store.connect() as conn:
        student = quiz_store.student_by_name(conn, args.student)
        rows = quiz_store.progress(conn, student)
    if not rows:
        print('No attempts yet.')
    for r in rows:
        print(f'{r["name"]:<32} {r["correct"]}/{r["attempts"]} správně, naposledy {r["last_attempt"]:%d. %m. %Y}')


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('topics')
    sub.add_parser('migrate')
    gen = sub.add_parser('generate')
    gen.add_argument('topic')
    gen.add_argument('--count', type=int, default=5)
    gen.add_argument('--note', default='')
    gen.add_argument('--save', action='store_true', help='store the quiz in the database')
    pr = sub.add_parser('practice')
    pr.add_argument('topic')
    pr.add_argument('--student', required=True)
    pr.add_argument('--count', type=int, default=5)
    prog = sub.add_parser('progress')
    prog.add_argument('--student', required=True)
    args = parser.parse_args()

    if args.cmd == 'topics':
        for t in quiz.topics():
            print(f'{t["area"]}  {t["id"]:<16} {t["name"]}')
    elif args.cmd == 'migrate':
        with quiz_store.connect() as conn:
            print('applied', ', '.join(quiz_store.migrate(conn)))
            quiz_store.sync_topics(conn, quiz.topics())
            print('topics loaded')
    elif args.cmd == 'generate':
        cmd_generate(args)
    elif args.cmd == 'practice':
        cmd_practice(args)
    elif args.cmd == 'progress':
        cmd_progress(args)


if __name__ == '__main__':
    main()
