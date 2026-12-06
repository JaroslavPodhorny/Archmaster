# Problem generator in brief

How the generator makes problems for the bank today (December 2026). The details, measurements and known gaps are in `generator_flow.md`; the plan and research are in `generator_design.md` and `generator_design/` (08 is the diversity research behind the planner).

## The idea

Correctness was never the real problem; sameness was. Left alone, the AI writes the same few problem types every run (for percentages: a price raised then cut, interest after tax, a chart difference). So variety is chosen **before** writing, not filtered after it: code and a planner design a varied set, and only then does the writer write.

## The steps

1. **Code sets the limits** (`planner.limits`). It reads the briefs of the bank's problems on the topic. It picks the skills this set must include: the topic's 2027 skills the bank has least of, measured against how often CERMAT tests them. It bans the kinds of situation the bank already uses most.
2. **The planner designs the set** (one AI call, `prompts/planner.md`). It sees the topic profile (`profiles.py`: which skills CERMAT tests and how often, formats, positions, success rates, links to other topics, plus checked notes in `analysis/data/m9_profiles/`), the bank's problems and the limits. It returns one brief per problem: skill (and an optional second skill), kind of situation, the situation in one sentence, direction of the question (forward, backwards, judge a statement), format (open or A–E), and what the student has to figure out.
3. **Code checks the plan** (`planner.check_plan`): required skills present, allowed skills only, a different kind of situation in every brief, no two briefs with the same skill and direction. A broken rule goes back to the planner once; briefs still breaking a rule are dropped.
4. **The writer writes one problem per brief** (one AI call, `prompts/writer_briefs.md`). It never sees the profile, so it cannot fall back on the most typical pattern. A figure that disagrees with its labels gets one repair call.
5. **Checks** run on each problem, 3 problems at a time: code checks (format, numbers, SymPy calculations, style, figure), then the AI copy check (against the real CERMAT tasks 2022–2026) and repeat check (against the bank and the rest of the run). The blind solve and scope checks are off by default; the evaluation runs every check.
6. **Decide** (`pipeline.decide`): all pass → ok; a copy or an empty problem → rejected; a fixable failure → one rewrite and every check again (pass → ok, still failing → review).
7. **Save**: ok and review problems go to the bank; each keeps its brief in the trace (`gen_candidates`), which is how step 1 of the next run knows what the bank holds. Students get only ok problems.

Every AI call and check is traced (`gen_runs`, `gen_candidates`, `gen_steps`). The old writer (one call writes the whole set, no planning) remains as `--no-plan` and as the `baseline` variant of the evaluation.

## Evidence so far

Small evaluation on 6 December 2026 (percentages and data, 12 problems per variant, `analysis/generator_eval/2026-12-06_*`): with the planner there were no repeats across runs (old writer: 2 of 6), no copies (old writer: 1), all 12 problems ok (old writer: 9), and a cost of $0.24 per ok problem (old writer: $0.35). The full 6-topic evaluation has not been run.

## Try it

```bash
uv run --project backend python backend/try_gen.py run procenta --count 5          # planner + writer, trace in memory
uv run --project backend python backend/try_gen.py run procenta --count 5 --no-plan  # the old writer
uv run --project backend python backend/try_gen.py eval --variant planned --runs 2 --per-run 3 --topics procenta,data
```
