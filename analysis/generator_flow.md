# Problem generator: the generation flow as built

Written 5 December 2026, rewritten the same day when the checking pipeline was built. This document describes what the code does today, not a plan. The plan is `generator_design.md`; this round built its §6 steps 0–4 plus the decide / rewrite / save step. Keep this file in step with `backend/core/generator/` whenever the flow changes, and record each change under "Changes" at the end.

## 1. The flow

```
 /banka „Vygenerovat do banky“ (POST /api/bank/generate) or try_gen.py run
                         |
                         v
 WRITE   baseline writer, unchanged: one AI call writes `count` problems
         (system: writer_system.md + the 2027 map; request: writer.md + figure_guide.md)
         figure check → one figure repair call (repair_figures.md)
                         |
                         v   each problem (3 at once)
 CHECK   code checks, no AI:  code (schema, numbers, SymPy calculations, answer vs solution,
                              closed formats, style)   figure (figure against its labels)
         AI checks in parallel threads:
             solve   a fresh AI call solves from what the student sees; SymPy compares answers
             scope   AI audit of every solution step against the 2027 scope sheet + skill names,
                     then code: tripwire words, skills removed in 2027
             copy    code picks ≤ 12 real CERMAT tasks 2022–2026; an AI judge rates each pair on
                     situation / structure / numbers / question; code applies the owner's copy rule
             repeat  the same judge against the bank's problems of the topic and the earlier drafts
                     of this run
                         |
                         v
 DECIDE  all pass → ok;  copy, scope `out`, empty problem → rejected (never rewritten);
         a check error → review;  a fixable failure → ONE REWRITE (rewrite.md: the problem and only
         the failing reasons, plain Czech, no skill ids) → every check runs again →
         pass → ok, still failing → review, unfixable → rejected
                         |
                         v
 SAVE    ok and review → problems (status, run_id) + solutions;  rejected → only gen_candidates
         students get only 'ok' (quiz.from_bank, counts); /banka shows ok and „ke kontrole“ with reasons
```

Everything is traced: one `gen_runs` row per run, one `gen_candidates` row per draft or rewrite, one `gen_steps` row per AI call or check, with the prompt exactly as sent, the template's sha and inputs, the raw reply, tokens, cost and time, and the verdict with reasons.

The on-the-spot quiz („Vygenerovat“ on `/kviz`, `quiz.generate`) still uses the baseline writer without checks, for speed. Its problems are stored with origin `quiz` and never reach the bank.

## 2. The pieces

| Piece | Where | What it does |
|---|---|---|
| AI call | `generator/ai.py` | `claude_cli(system, prompt, schema, model=, effort=)` runs `claude -p` from an empty directory with `--setting-sources '' --strict-mcp-config --disable-slash-commands`, so the request carries only our prompt. A one-line prompt now costs ~1.4k tokens; from the repository it cost ~97k, because CLAUDE.md and the owner's memory were loaded. `RecordingAsk` records answers as files and replays them (cassettes) for offline tests. |
| Prompts | `generator/prompts/*.md`, `prompts.py` | Every prompt is a file, rendered with `str.format_map`; the trace stores the file's sha and the values. The writer prompts are the old baseline text; the only change is the cylinder example, replaced with a cuboid for 2027. |
| Map and scope | `analysis/data/m9_mapa.md`, `m9_scope_2027.md`, `m9_scope_tripwires.tsv`, `m9_skills_2027.tsv` | The map (what the writer sees) follows the April 2027 scope; all 26 topic ids kept. The scope sheet (IN / LIMIT / OUT / OUT-27 / UNSURE-27), tripwire patterns and the per-skill 2027 status are only for the scope check. |
| Code checks | `checks/code.py`, `checks/maths.py` | Deterministic checks with stable reason codes; `answers_equal` (SymPy where answers parse; also used by the quiz to mark students' answers). Thresholds come from the real tests (03 §2.2, 04 §3–7). |
| Blind solve | `checks/solve.py` | Sonnet solves from `student_view` (statement, starting text, the figure written out as text, options). It never sees the answer, the help texts or the option `why`s. It can flag the problem as ambiguous, unsolvable, having several answers or needing a calculator. |
| Scope audit | `checks/scope.py` | Sonnet maps each solution step to a skill or a broken rule: `in`, `out` or `solution_out` (fixable). |
| Copy / repeat | `checks/copy.py`, `analysis/data/m9_map_topics_tree.tsv` | Candidates by code (shared distinctive numbers, text similarity with the task and its solution line, topic); a Sonnet judge; code enforces the copy rule (§8.2 of the plan). A candidate the judge leaves out → error. |
| Pipeline | `generator/pipeline.py` | `generate(...)` and `save(...)` as in §1; `decide(...)` is the whole decision rule. |
| Trace | `generator/trace.py`, `backend/db/005_gen_trace.sql` | `DbTrace(conn)` or `MemoryTrace()`; `traced(ask, …)` records an AI call; `replay_step(conn, step_id, ask, prompt_file=, model=)` re-runs one step with a changed prompt or model. |
| Evaluation | `generator/evaluate.py`, `analysis/generator_eval/` | Runs a variant on the fixed test set (6 topics × runs × problems). It measures the **first draft** (before any rewrite): wrong answers and copies as gates, scope, code reasons, style statistics, figure issues, diversity (repeat check across runs + character 3-gram similarity), and cost. `compare` applies the rules of 01 §4. Only the variant `baseline` exists. |
| Script | `backend/try_gen.py` | `run`, `show <run_id>`, `replay <step_id>`, `eval`, `eval --compare`. |

## 3. Measured so far (5 December 2026)

- **Validation of each check** (on small, hand-made labelled sets, so weak evidence):
  - scope: 27 of 27;
  - blind solve: 21 of 21 (8 real tasks, 4 stored quiz problems, 9 broken);
  - copy: retrieval 11 of 11 and the judge 20 of 20 pairs;
  - code checks: 0 false failures on the real items' solutions and keys, 0 false positives on the 78 stored quiz problems.
- **Cost per problem** with all checks: about $0.16–0.21 ($0.19 write, $0.83 checks, $0.10 rewrite in a 6-problem run); about 50 s for 3 problems.
- **Small evaluation run** (`analysis/generator_eval/2026-12-05_baseline.md`: procenta and telesa, 3 problems each): no wrong answers, copies or out-of-scope problems; all 6 ended ok, 1 after a rewrite.
- **The full 60-problem baseline run has not been done** (about $11–14 at API prices; the owner decides the budget).

## 4. Known gaps

1. The writer repeats itself across runs. For procenta the pipeline runs gave the same three problem types (a chart difference, a price raised then cut, interest after tax). The repeat check catches this against the bank; the writer still produces it. A variant (planning in code, the bank summary) is the next experiment, once the baseline is measured.
2. Every check was validated only on small hand-made sets; the plan wants ~140/115 scope cases and ~80 copy pairs.
3. The 32 tasks of 2024 A and B have no extracted text in the problem database, so the copy check compares generated problems with them only through their solution lines. (The recorded test run's rejection of a deposit-with-tax problem as a copy of 2024 A 16 was checked by hand and is correct: same situation, two of three numbers.)
4. No problem format with parts, no solution blocks, no difficulty, no debug page (needs a mockup), no owner rating of problems.
5. Rejected problems can be seen only in the trace (`try_gen.py show`), not on the page.
6. The hosted database needs migration 005 (`try_bank.py migrate`) before the bank page works with the pipeline.

## 5. How to try it

```bash
uv run --project backend python backend/try_gen.py run procenta --count 3          # trace in memory, nothing saved
uv run --project backend python backend/try_gen.py eval --runs 2 --per-run 3 --topics procenta
uv run --project backend pytest backend/tests -k gen                              # offline, fake asks and cassettes
```

## Changes

- 28 November 2026: first version, generating quiz files (`quiz.py`).
- 30 November 2026: figures as data, the figure check and the one repair round.
- 5 December 2026: restructured into generator → problem bank → quizzes. `generate_problems` only writes problems, and the caller stores them with an origin.
- 5 December 2026: `generator.py` became the package `generator/`. Added a clean-context AI call, prompts in files, tracing, code / solve / scope / copy / repeat checks, the decide–rewrite–save pipeline with a status per problem, the evaluation harness, and the 2027 map and scope sheet.
