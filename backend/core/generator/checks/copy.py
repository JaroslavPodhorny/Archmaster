"""Copy check and repeat check (generator_design.md §4.5, §8.2; research in generator_design/05).

The owner's copy rule (5 December 2026): a real item's mathematical structure in a new situation
with new numbers is allowed, as CERMAT itself does every year. Forbidden: the same structure with
the same situation, or with the same numbers; one item's distinctive chain of sub-questions or
figure configuration also counts as a copy (October 2026: a generated task 16 repeated
2026 A 16 with robots).

Both checks work in two steps:
1. Code gathers candidates (no AI). For the copy check: the real tasks of the 20 tests 2022–2026
   (text from the problem database, solution line and skills from analysis/data), ranked by
   text similarity of the statement to the task text and of the worked solution to the solution
   line (the PDF text is garbled for maths, the solution line is clean), with a bonus for the
   problem's map topic (analysis/data/m9_map_topics_tree.tsv) and for shared distinctive numbers.
   For the repeat check: the bank problems the caller passes, ranked the same way.
2. One AI judge call rates every candidate on four layers (situation, structure, numbers,
   question) and gives a verdict: copy / close / fine. Code applies the rule on top of the
   judge's verdict: same structure plus same situation, same numbers or the same chain is a copy.

A copy of a real item fails and is not fixable (copies are not rewritten, §4.6). A repeat of a
bank problem fails and is fixable (rewrite into a new situation). 'close' passes with a note.
The judge sees real items only here; the writer never does.
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

from backend.core.generator import prompts
from backend.core.generator.ai import Ask
from backend.core.generator.checks import reason, result, seen_text

ROOT = Path(__file__).resolve().parents[4]
DB_PATH = ROOT / 'backend' / 'data' / 'problems.sqlite'
ANALYSIS_DATA = ROOT / 'analysis' / 'data'
MAX_CANDIDATES = 12
MAX_NUMBER_CANDIDATES = 4       # tasks admitted for shared numbers alone, before the ranked ones
MAX_BANK_CANDIDATES = 10

JUDGE_SCHEMA = {
    'type': 'object',
    'properties': {
        'pairs': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'candidate': {'type': 'string', 'description': 'The candidate id exactly as given.'},
                    'item': {'type': 'string', 'description': 'The closest sub-item, e.g. "16.1"; "" if none.'},
                    'situation': {'type': 'string', 'enum': ['same', 'similar', 'different', 'none']},
                    'structure': {'type': 'string', 'enum': ['same', 'similar', 'different']},
                    'numbers': {'type': 'string', 'enum': ['same', 'some', 'different']},
                    'question': {'type': 'string', 'enum': ['same', 'similar', 'different']},
                    'chain': {'type': 'boolean',
                              'description': 'Repeats the candidate\'s distinctive chain of sub-questions or figure configuration.'},
                    'verdict': {'type': 'string', 'enum': ['copy', 'close', 'fine']},
                    'reason': {'type': 'string', 'description': 'One sentence.'},
                },
                'required': ['candidate', 'situation', 'structure', 'numbers', 'question', 'chain', 'verdict', 'reason'],
            },
        },
    },
    'required': ['pairs'],
}

# What the candidates are, for the judge.
AGAINST = {
    'real': ('The candidates are real tasks of published CERMAT tests. Their text was extracted from the PDF, so '
             'fractions, powers and roots are flattened ("3 4" may be 3/4, "72" may be 7²) and figure labels '
             'are mixed into the text; the solution line of each sub-item is clean.'),
    'bank': 'The candidates are problems already in our problem bank, written by the same generator.',
}

# CERMAT's boilerplate, which would otherwise dominate text similarity (05 §1.4).
_BOILERPLATE = [
    r'VÝCHOZÍ TEXT[^\n]*?K ÚLOZE \d+', r'\(CZVV\)', r'max\. \d+ bod[yů]?', r'\b\d+ bod[yů]?\b',
    r'V záznamovém archu[^.]*\.', r'Doporučení:[^.]*\.', r'Velikosti úhlů neměřte, ale vypočtěte\.',
    r'Obrázek je pouze ilustrační\.', r'\(výsledný výraz nesmí obsahovat závorky\)',
]
_STOP = set('''a i o u v k s z na do od po za ze se je jsou byl byla bylo by aby kde kdy jak jaky jaka jake
jeho jeji ten ta to tak ktery ktera ktere nebo ale pro pri jen kolik vsech cele celkem jiny jina jine'''.split())
_NUMBER = re.compile(r'(?<![\d,])\d{1,3}(?:[   ]\d{3})+(?:,\d+)?(?![\d])|(?<![\d,])\d+(?:,\d+)?')


# ---------- text, tokens, numbers ----------

def _plain(text: str) -> str:
    text = unicodedata.normalize('NFKD', text.lower())
    return ''.join(c for c in text if not unicodedata.combining(c))


def clean(text: str) -> str:
    """Task text without CERMAT's boilerplate."""
    for pattern in _BOILERPLATE:
        text = re.sub(pattern, ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def tokens(text: str) -> list[str]:
    """Words without diacritics, cut to six letters (a crude Czech stem), plus numbers."""
    words = [w[:6] for w in re.findall(r'[a-z]{3,}', _plain(text)) if w not in _STOP]
    return words + ['#' + n for n in numbers(text)]


def numbers(text: str) -> list[str]:
    """Numbers as written in Czech ("1 200 000", "2,5"), normalised ("1200000", "2.5")."""
    out = []
    for m in _NUMBER.finditer(text):
        n = re.sub(r'[   ]', '', m.group()).replace(',', '.')
        if '.' in n:
            n = n.rstrip('0').rstrip('.')
        whole, _, part = n.partition('.')
        out.append((whole.lstrip('0') or '0') + ('.' + part if part else ''))
    return out


class _Index:
    """TF-IDF over a set of documents; cosine similarity of a query to each document."""

    def __init__(self, docs: list[list[str]]):
        df = Counter(t for d in docs for t in set(d))
        self.n = len(docs)
        self.idf = {t: math.log((1 + self.n) / (1 + c)) + 1 for t, c in df.items()}
        self.vectors = [self.vector(d) for d in docs]

    def vector(self, doc: list[str]) -> dict[str, float]:
        tf = Counter(doc)
        v = {t: c * self.idf.get(t, math.log(1 + self.n) + 1) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def scores(self, doc: list[str]) -> list[float]:
        q = self.vector(doc)
        return [sum(w * v.get(t, 0.0) for t, w in q.items()) for v in self.vectors]


# ---------- the real items ----------

def _map_topics(analysis_dir: Path) -> dict[str, list[str]]:
    rows = [line.rstrip('\n').split('\t') for line in
            (analysis_dir / 'm9_map_topics_tree.tsv').read_text(encoding='utf-8').splitlines()
            if line and not line.startswith('#')]
    return {topic: ids.split() for topic, ids in rows[1:]}


def _item_segment(text: str, item: str, items: list[str]) -> str:
    """The part of a task's text that belongs to one sub-item ("15.2 … " up to "15.3 ")."""
    def at(name):
        m = re.search(rf'(?<![\d(–\-]){re.escape(name)}(?=\s)', text)
        return m.start() if m else None
    start = at(item)
    if start is None:
        return ''
    later = [p for p in (at(o) for o in items[items.index(item) + 1:]) if p is not None and p > start]
    return text[start:min(later) if later else len(text)]


@lru_cache(maxsize=4)
def real_tasks(db_path: str = str(DB_PATH), analysis_dir: str = str(ANALYSIS_DATA)) -> list[dict]:
    """The real tasks of the 20 tests 2022–2026, each with its items:
    {id, test, task, text, items: [{item, segment, reseni, principy}], topics, numbers}."""
    analysis = Path(analysis_dir)
    solutions = json.loads((analysis / 'm9_item_solutions.json').read_text(encoding='utf-8'))
    topic_ids = _map_topics(analysis)
    if not Path(db_path).exists():
        raise FileNotFoundError(f'no problem database at {db_path}: build it with '
                                '`uv run --project backend python backend/try_problem_db.py build`')
    db = sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)
    rows = db.execute('SELECT id, year, term, task, text FROM problems ORDER BY id').fetchall()
    db.close()
    tasks = []
    for pid, year, term, task, text in rows:
        test = f'{year} {term}'
        names = [k for k in solutions.get(test, {}) if k.split('.')[0] == str(task)]
        text = clean(text)
        items = [{'item': k, 'segment': _item_segment(text, k, names) if '.' in k else '',
                  'reseni': solutions[test][k]['reseni'], 'principy': solutions[test][k]['principy']}
                 for k in names]
        topics = sorted({topic for it in items for skill in it['principy'][:2]
                         for topic, ids in topic_ids.items()
                         if any(skill == i or skill.startswith(i + '.') for i in ids)})
        # Item markers ("16.1") are not numbers of the task.
        bare = re.sub(r'\b\d+\.\d\b', ' ', text)
        nums = set(numbers(bare)) | {n for it in items for n in numbers(it['reseni'])}
        tasks.append({'id': pid, 'test': test, 'task': task, 'text': text, 'items': items,
                      'topics': topics, 'numbers': nums})
    return tasks


@lru_cache(maxsize=4)
def _real_index(db_path: str, analysis_dir: str):
    tasks = real_tasks(db_path, analysis_dir)
    df = Counter(n for t in tasks for n in t['numbers'])
    units = [(t, it) for t in tasks for it in (t['items'] or [{'item': str(t['task']), 'segment': '',
                                                                 'reseni': '', 'principy': []}])]
    text_index = _Index([tokens(t['text'] if not it['segment'] else it['segment'] + ' ' + t['text'][:300])
                         + tokens(it['reseni']) for t, it in units])
    solution_index = _Index([tokens(it['reseni']) for _, it in units])
    return units, text_index, solution_index, df


def distinctive(nums, df: Counter, max_df: int = 8) -> set[str]:
    """Numbers that can identify a task: not 0–10 and not common across the real tests."""
    def small(n):
        try:
            return float(n) <= 10
        except ValueError:
            return True
    return {n for n in nums if not small(n) and df.get(n, 0) <= max_df}


# ---------- candidates ----------

def _problem_text(problem: dict) -> str:
    """What the student sees plus the answer (the answer's numbers count for similarity too)."""
    return seen_text(problem) + '\n' + str(problem.get('answer') or '')


def _problem_numbers(problem: dict) -> set[str]:
    return set(numbers(_problem_text(problem)))


def real_candidates(problem: dict, db_path: str = str(DB_PATH), analysis_dir: str = str(ANALYSIS_DATA),
                    limit: int = MAX_CANDIDATES) -> list[dict]:
    """The real tasks closest to a problem, by code: tasks sharing two or more distinctive numbers
    first (at most MAX_NUMBER_CANDIDATES), then by score = text similarity + 0.5 · solution
    similarity + 0.1 for the problem's map topic + 0.05 per shared distinctive number.
    Each: {id, item, score, text_score, solution_score, on_topic, shared_numbers}."""
    units, text_index, solution_index, df = _real_index(str(db_path), str(analysis_dir))
    text_scores = text_index.scores(tokens(_problem_text(problem)))
    solution_scores = solution_index.scores(tokens(problem.get('worked_solution', '')))
    own = distinctive(_problem_numbers(problem), df)
    topics = set(problem.get('topics') or [])
    best: dict[str, dict] = {}
    for (task, it), ts, ss in zip(units, text_scores, solution_scores):
        shared = sorted(own & distinctive(task['numbers'], df))
        on_topic = bool(topics & set(task['topics']))
        score = ts + 0.5 * ss + (0.1 if on_topic else 0) + 0.05 * len(shared)
        if task['id'] not in best or score > best[task['id']]['score']:
            best[task['id']] = {'id': task['id'], 'item': it['item'], 'score': round(score, 4),
                                'text_score': round(ts, 4), 'solution_score': round(ss, 4),
                                'on_topic': on_topic, 'shared_numbers': shared}
    ranked = sorted(best.values(), key=lambda c: -c['score'])
    by_numbers = sorted((c for c in ranked if len(c['shared_numbers']) >= 2),
                        key=lambda c: (-len(c['shared_numbers']), -c['score']))[:MAX_NUMBER_CANDIDATES]
    chosen = list(by_numbers)
    for c in ranked:
        if len(chosen) >= limit:
            break
        if c not in chosen:
            chosen.append(c)
    return chosen


def bank_candidates(problem: dict, bank_problems: list[dict], limit: int = MAX_BANK_CANDIDATES) -> list[dict]:
    """The cheap prefilter of the repeat check: the bank problems closest to a problem by text
    and solution similarity plus shared numbers above 10. The problem itself (same id) is left out.
    Returns the bank problems (as given) in order, closest first."""
    others = [b for b in bank_problems if not (problem.get('id') and b.get('id') == problem.get('id'))]
    if len(others) <= limit:
        return others
    text_index = _Index([tokens(_problem_text(b)) for b in others])
    solution_index = _Index([tokens(b.get('worked_solution') or '') for b in others])
    ts = text_index.scores(tokens(_problem_text(problem)))
    ss = solution_index.scores(tokens(problem.get('worked_solution', '')))
    own = distinctive(_problem_numbers(problem), Counter())
    scored = [(t + 0.5 * s + 0.05 * len(own & distinctive(_problem_numbers(b), Counter())), i)
              for i, (b, t, s) in enumerate(zip(others, ts, ss))]
    return [others[i] for _, i in sorted(scored, key=lambda x: -x[0])[:limit]]


# ---------- the judge ----------

def _cut(text: str, n: int) -> str:
    text = re.sub(r'\s+', ' ', text or '').strip()
    return text if len(text) <= n else text[:n] + ' …'


def describe_problem(problem: dict) -> str:
    lines = [f'Zadání: {problem.get("statement", "")}']
    for letter, o in zip('ABCDEFGH', problem.get('options') or []):
        lines.append(f'  {letter}) {o.get("text", "")}')
    lines.append(f'Odpověď: {problem.get("answer", "")}')
    figure = problem.get('figure')
    if figure:
        lines.append('Obrázek (data): ' + _cut(json.dumps(figure, ensure_ascii=False), 700))
    if problem.get('worked_solution'):
        lines.append('Řešení: ' + _cut(problem['worked_solution'], 700))
    return '\n'.join(lines)


def _describe_real(task: dict) -> str:
    lines = [f'[{task["id"]}] (test {task["test"]}, úloha {task["task"]})',
             'Text z PDF: ' + _cut(task['text'], 1200)]
    for it in task['items']:
        lines.append(f'  {it["item"]} řešení: {it["reseni"]}')
    return '\n'.join(lines)


def _describe_bank(problem: dict) -> str:
    return f'[{problem["id"]}]\n' + describe_problem(problem)


def _judge(problem: dict, against: str, candidates: list[tuple[str, str]], ask: Ask) -> tuple[list[dict], str]:
    """One judge call; returns its pairs (verdict corrected by the rule) and the prompt sha. Raises
    ValueError when the judge rated no pair for a candidate (the check's verdict is then 'error')."""
    system, _ = prompts.render('copy_system')
    prompt, sha = prompts.render('copy', against=AGAINST[against], problem=describe_problem(problem),
                                 candidates='\n\n'.join(text for _, text in candidates))
    reply = ask(system, prompt, JUDGE_SCHEMA)
    ids = {cid for cid, _ in candidates}
    # A candidate the judge left out may be the copied one: no verdict, not a pass.
    if missing := ids - {p.get('candidate') for p in reply.get('pairs', [])}:
        raise ValueError(f'the judge rated no pair for {", ".join(sorted(missing))}')
    pairs = []
    for p in reply.get('pairs', []):
        if p.get('candidate') not in ids:
            continue
        rule = p.get('structure') == 'same' and (
            p.get('situation') == 'same' or p.get('numbers') == 'same' or p.get('chain'))
        p = dict(p, judge_verdict=p.get('verdict'))
        if rule:
            p['verdict'] = 'copy'
        pairs.append(p)
    return pairs, sha


def check_copy(problem: dict, ask: Ask, db_path: str = str(DB_PATH), analysis_dir: str = str(ANALYSIS_DATA)) -> dict:
    """Compares a generated problem with the closest real CERMAT tasks. A copy fails, not fixable."""
    try:
        found = real_candidates(problem, db_path, analysis_dir)
        if not found:
            return result('copy', output={'candidates': []})
        tasks = {t['id']: t for t in real_tasks(str(db_path), str(analysis_dir))}
        pairs, sha = _judge(problem, 'real', [(c['id'], _describe_real(tasks[c['id']])) for c in found], ask)
    except Exception as e:      # a check never raises
        return result('copy', [reason('error', f'{type(e).__name__}: {e}')], verdict='error')
    copies = [p for p in pairs if p['verdict'] == 'copy']
    close = [p for p in pairs if p['verdict'] == 'close']
    reasons = [reason('copy', f'Příliš blízko skutečné úloze {p["candidate"]} {p.get("item", "")}: {p["reason"]}'.replace('  ', ' '),
                      {k: p.get(k) for k in ('candidate', 'item', 'situation', 'structure', 'numbers', 'question', 'chain')})
               for p in copies]
    output = {'candidates': found, 'pairs': pairs, 'close': [p['candidate'] for p in close], 'prompt_sha': sha}
    return result('copy', reasons, fixable=False, output=output)


def check_repeat(problem: dict, bank_problems: list[dict], ask: Ask) -> dict:
    """Compares a generated problem with the bank's problems of its topic (the caller passes them,
    shaped like problem_bank.list_problems rows: id, statement, options, answer, figure,
    worked_solution). Only the closest MAX_BANK_CANDIDATES go to the judge. A repeat fails, fixable."""
    try:
        found = bank_candidates(problem, bank_problems)
        if not found:
            return result('repeat', output={'candidates': []})
        found = [dict(b, id=str(b.get('id') or f'bank-{i + 1}')) for i, b in enumerate(found)]
        pairs, sha = _judge(problem, 'bank', [(b['id'], _describe_bank(b)) for b in found], ask)
    except Exception as e:
        return result('repeat', [reason('error', f'{type(e).__name__}: {e}')], verdict='error')
    repeats = [p for p in pairs if p['verdict'] == 'copy']
    reasons = [reason('repeat', f'Opakuje úlohu z banky {p["candidate"]}: {p["reason"]} Změň situaci i čísla.',
                      {k: p.get(k) for k in ('candidate', 'situation', 'structure', 'numbers', 'question', 'chain')})
               for p in repeats]
    output = {'candidates': [b['id'] for b in found], 'pairs': pairs,
              'close': [p['candidate'] for p in pairs if p['verdict'] == 'close'], 'prompt_sha': sha}
    return result('repeat', reasons, fixable=True, output=output)
