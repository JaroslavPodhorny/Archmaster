# Problem generator: architecture proposal

Written 5 December 2026. **The owner's plan for the generator. Steps 0–4 of §6 and the decide / rewrite / save step of §4.6 were built on 5 December 2026; the rest is not built.** It describes how problem generation should work. The design rests on seven research reports in `analysis/generator_design/` (01–07), written the same day; each claim below names the report it comes from. What exists today is described in `generator_flow.md`.

## 1. Goal

Generate problems for the bank that are:
1. **correct**: one unambiguous answer, a correct worked solution;
2. **in scope**: inside what CERMAT's M9 exam tests, for the exam year the students will sit;
3. **CERMAT-like**: asked the way CERMAT asks;
4. **unique**: never near a real CERMAT task (students practise real past tests too and must not meet a known problem), and not repeating each other;
5. **of known difficulty**: rough at first, measured from students later.

The bar is a vanilla 2026 chatbot quiz. Anything added to the generator must beat the current simple generator in a blind comparison (§4.10), or it is removed.

## 2. Principles (owner, 5 December 2026)

1. **Constraints go into checks after writing, not into the writing prompt.** A narrow target makes the AI write the same problem over and over.
2. **The writer sees the topic level only.** The 157 skills of the tree are used after writing, to check scope and to measure what the bank covers.
3. **Real CERMAT tasks: statistics yes, content no.** The writer never sees a real task's text, situation or numbers. The real tasks are a forbidden list for the copy check.
4. **Baseline first; no bloat.**
5. **Difficulty comes from real students**, as at CERMAT. The AI's estimate is a starting value.
6. **A very good debug environment**, so the owner can see and improve every step.

## 3. Findings that shape the design

| Finding | Source | Consequence |
|---|---|---|
| **The current AI call is contaminated.** `claude_cli` run from the repository loads `CLAUDE.md` and the owner's memory into every call (≈97,000 input tokens for a one-line prompt; verified by a test call). The writer reads the project brief, which changes what it writes and makes prompt comparisons meaningless. Run from an empty working directory with `--setting-sources '' --strict-mcp-config --disable-slash-commands`, the same call took 945 tokens. | 02 §0 | Fix before any experiment (§6, step 0). |
| **The scope changes for the April 2027 exam.** CERMAT's „Úprava Specifikací požadavků k jednotné zkoušce pro školní rok 2026/2027“ (p. 3) removes, for four-year programmes: factoring with (a+b)², (a−b)², a²−b²; the rules for the square root of a fraction and of a product; the tangent and circumscribed-circle constructions and Thales' circle in constructing a right triangle; cylinder volume and surface; word problems on the sphere. NSN/NSD only for two numbers; systems of equations stay with no prescribed method. Verified in the PDF on 5 December 2026. Whether the removals listed for six- and eight-year programmes (absolute value, promile, periodic decimals, těžnice, pie charts) also narrow M9 is not stated. | 03 §0 | `m9_mapa.md` still lists removed topics. Scope must be versioned (2022 / 2027). a²−b² factoring was item 4.2 in 10 of the 20 tests, so a generator tuned on past tests would over-produce a removed topic. |
| **Format follows the position in the test, not the topic.** Tasks 1–2 short warm-ups, 3–5 fractions/expressions/equations with working, 6–8 applied tasks with 2–3 sub-items (1+1+2, the 2-point item last in 71 of 78), 9–10 constructions, 11 the A/N bundle, 12–14 A–E, 15 matching (percentages in all 16 standard tests), 16 patterns. | 04 §1.2 | Code can choose format, points and structure from a slot table. |
| **CERMAT's wording is formulaic and measurable**: a fixed set of instruction sentences, ~15 imperative verbs („Vypočtěte“ in 85 tasks), short starting texts (~2 sentences, 24–32 words), round given numbers, whole-number results in 91 % of result-only answers, distractors built from typical errors. | 04 §3–7 | Style can be described in ~11 lines and checked in code without showing any real task. |
| **The tree's finest layer is made of item patterns**, and its notes quote real items. | 03 §4 | Confirms principle 2: never a writer input; fine as a checker vocabulary together with the scope sheet. |
| **CERMAT does pretest items, loosely.** An official CERMAT answer (č. j. C2214/B/2023/Ř/2) confirms pilot testing with anchor items and assembling tests for year-to-year comparable difficulty; a 2025 Ministry analysis (via press only) says about 65 % of maths sub-items were piloted. | 06 §1 | The owner's model of CERMAT holds. Our bank should work the same way. |
| **An AI difficulty estimate is about as good as knowing the slot.** Predicting the band from the position alone gets 59–62 % right; the best published LLM result on maths items is 54.5 %. | 06 §2.5, §3 | Difficulty starts from the slot's real success rate; an AI rater stays only if it adds to that. |
| **The extracted text of real tasks is garbled for maths** (flattened fractions and powers). | 01, 04, 05 | Copy checks compare text **plus** the solution line from `m9_item_solutions.json`; about 40 real tasks need a clean transcription for blind tests. |
| **Exam items need parts.** Tasks 6–8 have 2–3 sub-questions on one starting text; the A/N bundle and matching are three questions each. Today a problem has one answer, and the prompt forbids A/N bundles. | 07 §B3 | The problem format must change before CERMAT-like exam items are possible. |

## 4. The architecture

### 4.1 Overview

```
                 ┌──────────────────────── code ────────────────────────┐
  request ──►    │ PLAN: kind (exam/drill), topic, slot → format, points, │
 (topic, count)  │ parts, figure yes/no, context category, answer regime, │
                 │ target band, bank summary (what the topic already has)│
                 └──────────────────────────┬───────────────────────────┘
                                            ▼
                 WRITE (AI, one call per problem, in parallel)
                 short role + map (2027) + style note + the plan's brief
                                            ▼
                 CHECKS (in parallel; cheap code checks first)
                 ├ code: schema, figure check (exists), numbers & SymPy,
                 │       style rules, closed-format layout, no-calculator limits
                 ├ blind solve (AI, clean context: statement + figure + options only)
                 ├ scope audit (AI: scope sheet + skill names; code recomputes its steps)
                 ├ copy check (code finds candidates among real items → AI judges)
                 └ repeat check (same, against the bank's problems of the topic)
                                            ▼
                 DECIDE (code): all pass → ok │ fixable → one REWRITE (AI, failing
                 reasons only) → re-check │ copy / still failing → review or rejected
                                            ▼
                 DIFFICULTY prior (code: slot's real success; + AI rater if it earns it)
                                            ▼
                 SAVE to the bank: status, prior difficulty, checks, trace id
                                            ▼
                 students' attempts → measured difficulty → mock tests & training sets
```

It is a **workflow, not an agent**: fixed steps in plain Python, each AI call through `ask(system, prompt, schema)`. Anthropic's guidance favours this when the steps are known: prompt chaining with checks between steps, parallel independent checks, and one evaluator-optimizer round. No framework is needed; the Claude Agent SDK is built for agents with file and shell tools (02 §B1–B2).

### 4.2 Plan (code, no AI)

Code decides **what** to write; the AI decides **how**. Variety comes from these draws, not from long instructions (05 §6: code-varied attributes have the strongest evidence among diversity tactics).

- **Kind:** `exam` (a CERMAT slot) or `drill` (one principle, 1–2 steps).
- **For an exam item:** a slot from the table in 04 §1.2 that fits the topic → format, points, number of parts, the 2-point part last, starting text yes/no, figure yes/no and kind (from `m9_figures.tsv`), the fixed instruction sentences (CERMAT's general formulae such as „V záznamovém archu uveďte celý postup řešení.“, inserted by code), the layout of closed formats (options sorted, position of the key drawn, „jiný …“ option), the answer regime (whole number in most cases), and a context category drawn by its real share.
- **Target band** from the slot's real success rate (§4.7).
- **Bank summary:** short tags of the situations and structures the topic already has (not full texts), so the writer can avoid them (05 §6, moderate evidence).
- **Constructions (K) are not generated** until they can be marked.

Each of these choices is a candidate for removal: the evaluation (§4.10) shows whether it beats the plain baseline.

### 4.3 Problem format

One problem has: an optional box (starting text + figure), then **1–3 parts**, each with its own question, answer type, answer, points and, for closed formats, options with the error each wrong option comes from. Drills use one part. This covers tasks 6–8, the A/N bundle (3 statements, CERMAT scoring 3→4, 2→2) and matching (3 questions, 6 shared options) (07 §B3). Help is attached per problem (§4.8). Topic tags, slot, kind, status, difficulty and the trace id are stored with it.

### 4.4 Write (AI)

- **One problem per call**, calls in parallel (2–4 at once on the plan). Each problem gets its own trace and retry; a failure does not take down a batch. Whether one-per-call beats N-per-call is itself tested (02 §B3).
- **What the writer gets:** a short role; the map for the target exam year (topic level only); an ~11-line style note in Czech that contains no real task (draft in 04 §9.2); the plan's brief; the output schema.
- **What it never gets:** real CERMAT tasks, the skills, the checks' rules, long rule lists.

### 4.5 Checks

Each check returns a verdict and reasons; each is a separate, replaceable piece.

| Check | How | Report |
|---|---|---|
| **Code checks** (first, cheap) | schema; figure against its labels (exists); numbers a student can handle without a calculator (no number > 10 000 outside units and money, ≤ 1–2 decimal places, perfect squares under √, integer Pythagorean results); SymPy recomputes the answer and each worked-solution calculation line; style rules (length, verbs, „korun“, decimal comma, required formulae); closed formats (exactly one option equals the answer, each wrong option's declared error reproduces its value) | 03 §3.3, 04 §9.3, 07 §A5 |
| **Blind solve** | a fresh AI call solves from what the student sees, without answer, hint or solution; code compares with SymPy. A judge that only reads a solution misses most errors, so it must solve independently | 01 §2.1, 02 §B3 |
| **Scope audit** | one AI call gets the compact scope sheet (IN / LIMIT / OUT lines for the exam year, ~2k tokens) plus the 157 skill names without notes (~2.5k tokens) and maps every solution step to a skill or a broken rule. Verdict `in`, `out`, or `solution_out` (problem fine, solution uses an outside method). Code recomputes its steps and scans for tripwire words (per exam year). Both are needed: the skills have no limits, the scope sheet names no steps | 03 §3.2 |
| **Copy check** | code gathers candidates: the real items of the same topic, the top 10 from the problem database's text search, items sharing numbers. One AI judge rates each pair on four layers: situation, mathematical structure, numbers, question. Same structure in a new situation with new numbers is allowed (CERMAT does it every year); same structure plus same situation or same numbers is forbidden | 05 §3–4 |
| **Repeat check** | the same judge against the bank's problems of the topic, using stored situation/structure tags | 05 §5 |

### 4.6 Decide, rewrite, save

Code decides from the verdicts. All pass → `ok`. A fixable failure (figure, answer mismatch, scope wording, style) → **one rewrite**: the AI gets the problem and only the failing reasons, then the relevant checks run again. A copy, or anything still failing → `review` (owner looks) or `rejected`. Everything is saved with its trace (§4.9).

### 4.7 Difficulty

Staged, one number per problem with the band derived from it (06 §5):
- **Bands for M9** from the real 2022–2026 data: easy ≥ 50 %, medium 30–50 %, hard < 30 % (very hard < 15 %), after correcting closed formats for guessing.
- **At generation:** the prior is the real success rate of the slot and part position. An AI rater (a separate call, anchored on real items, returning only a number, which never reaches the writer) is added only if, tested leave-one-test-out on the real items, it beats the 59–62 % baseline.
- **With tens of students:** first attempts update the prior (Beta-binomial); a problem counts as measured after about 30 attempts (±17 points) and is precise after about 100 (±9).
- **With hundreds:** Elo with an uncertainty function, checked against Rasch.
- A first attempt without a hint counts as correct; a hint-then-correct, „nevím“ or wrong answer counts as wrong.

### 4.8 Solutions (help)

Three levels, each shown on request (07 §A4): 1–3 **hints** (a ladder; never the result), the one-sentence **short explanation**, and the **worked solution** as typed blocks: `idea`, `step` (with calculation lines `work`, and `focus`/`add` that point into the problem's figure), `figure`, `check`, `mistake`, `answer`. Steps can be revealed one by one, so the solution is the last rung of the hint ladder. Maths stays Unicode text (owner's decision). The model writes **JSON blocks**, not Markdown with directives: structured output already works, each block can be checked (the `answer` block against the answer, `work` lines with SymPy, figure names against the figure), and the same blocks serve the quiz, the bank page and a future PDF. A step stores references into the figure, which are resolved when drawn, so a repaired figure shows correctly everywhere. Emphasis must be extended from `geometrie` to charts, tables, number lines and solids.

This is the same idea as ChatGPT's interactive explanations (a fixed library of widgets the model fills in), which our figures-as-data already are.

### 4.9 Debug environment

A small tool of our own, not an external product: none of Langfuse, promptfoo, Braintrust, Phoenix or the Anthropic Console can render our figures and Czech markup or see inside the `claude` command line, and they add infrastructure (02 §A2–A4).

- **Every run traced** in Supabase (`gen_runs`, `gen_candidates`, `gen_steps`; data model in 02 §A5): the request, every prompt exactly as sent, the raw output, tokens, cost and time, every check's verdict and reasons, rewrites with their drafts. A problem in the bank links to its run.
- **Prompts in files** (`backend/core/prompts/*.md`, versioned by git); each step stores the file's hash and the rendered text.
- **Replay one step** with a changed prompt or model, without rerunning the pipeline (each step stores its inputs).
- **Recorded AI answers** (keyed by a hash of model, prompt and schema) so pipeline tests run offline; a changed prompt fails loudly.
- **A page** („dílna“, analysis tooling, not part of the student product): runs, each as a timeline of steps with prompts, outputs and verdicts, the problem rendered as students see it, a draft beside its rewrite; a second view for blind A/B rating of variants. Mockup first, as `frontend/DESIGN.md` requires.

### 4.10 Evaluation

The harness decides every other choice (01).
- **Test set:** 6 topics (`procenta`, `zlomky`, `slovni-ulohy`, `telesa`, `data`, `usudek`) × 2 independent runs × 5 problems = 60 problems per variant. Everything fixed but the variant; the control runs the same day. Eval problems never enter the bank.
- **Gates (counted):** wrong answers (code + blind solve, disagreements to a second model, then the owner); copies of real tasks.
- **Scores:** scope; CERMAT-likeness (style statistics; a blind AI "which is real?" test asked in both orders; the owner's blind test of 24 items: 8 real, 8 control, 8 variant, the ground truth); diversity (repeat rate across runs and against the bank).
- **The AI judge is calibrated** against 30 problems the owner labels (kappa ≥ 0.6).
- **A difference counts** by simple rules: gates as counts, preferences by a sign test (21 of 30), other scores in the same direction in 5 of 6 topics.
- **Each check is validated before it is trusted:** the scope checker on ~140 problems that should pass (including CERMAT's six- and eight-year tests, which the tree was not built from) and ~115 that should fail, in five groups, including topics legal in 2022 but removed for 2027 (03 §3.4); the copy check on ~80 labelled pairs (05 §4); the difficulty rater on the real items (06 §5).
- **Cost:** one variant ≈ 260 AI calls, roughly a day's plan quota. A bank problem ≈ $0.14 on the API (estimate, to be measured), half with the Batches API.

### 4.11 Training sets and mock tests

Assembled by code from the bank, not designed by the AI (07 §B4–B5).
- **Drill vs exam item:** a drill isolates one principle in 1–2 steps (30–90 s) and may use formats CERMAT does not (classify the problem type, fill in the missing step); near-variants are fine. An exam item follows a CERMAT slot exactly and must be unique.
- **Training set for a topic** (~10 items, ~20 min): 1–2 warm-up items from earlier topics; for a new topic a worked drill and its near-twin with the last step left out; drills easy → medium; 2–3 exam items with one earlier-topic item mixed in. Simple rules adapt it (two wrong → an easier drill with its solution open; all right → skip the drills). Mastered = exam items solved without hints in two sessions ≥ 3 days apart.
- **Mock test:** the 16-slot skeleton of the 2022/2023/2025/2026 tests, 50 points, each slot filled at its real difficulty (test mean ≈ 40 %). The construction slots cannot be marked yet: show the model drawing for self-assessment or leave them out and say so.

## 5. Data changes (sketch, nothing built)

- `problems`: `kind` (exam/drill), `slot`, `parts` (JSON), `status` (ok/review/rejected), `scope_version`, `difficulty_logit`, `difficulty_n`, `difficulty_source`, situation/structure tags, `run_id`. `solutions`: blocks instead of plain text.
- `attempts`: per part; `first_attempt`, `hint_used`, `skipped`.
- Trace tables `gen_runs`, `gen_candidates`, `gen_steps`, `gen_experiments`, `gen_ratings` (02 §A5).
- `quizzes` become sets with a purpose (training / mock).
- Files: the scope sheet per exam year (`analysis/data/m9_scope_2027.md`), the slot table and style statistics generated from the analysis data, the per-version skill allow-list (skill → in / out_2027 / partly), prompts in `backend/core/prompts/`.

## 6. Order of work

Each step is a thin slice, tried by a script on real data, and kept only if the evaluation says so.

0. **Fix the contaminated AI call** (§3) and verify the request body contains only our prompt. A small fix to existing code; without it no measurement means anything.
1. **Update `m9_mapa.md` for the 2027 exam** (decided) and write the 2027 scope sheet from the specification and the 2026/2027 changes (draft in 03 §1).
2. **Tracing and prompts in files**, the baseline recorded unchanged.
3. **Evaluation harness** with the code checks and the blind solve; run the baseline twice to see its spread. This alone answers the first question: how often the current generator is wrong.
4. **Copy check and scope audit**, each validated on its labelled set first.
5. **Variants, one at a time** against the same-day baseline: planning in code, the style note, the bank summary, one-per-call writing.
6. **Problem format with parts** and **solution blocks**; the debug page (mockup first).
7. **Difficulty prior**; the AI rater only if it beats the slot baseline.
8. **Training sets and mock tests** once the bank has enough problems (per topic about 15–25 drills and 10–20 exam items).

## 7. What this does not do

- No agent framework, no vector database (the problem database's text search plus an AI judge is enough to start; embeddings only if tested on our own pairs), no external tracing product.
- The writer never sees real tasks or skills.
- No interactive sliders or self-explanation prompts in solutions (no evidence they help here).
- No generated constructions until they can be marked.
- Difficulty is never claimed "comparable to the real exam" until it is linked to CERMAT's scale.

## 8. Decisions for the owner

1. **Exam year: decided 5 December 2026, the owner targets the April 2027 exam** (the narrowed scope of the 2026/2027 changes). The map, the scope sheet and the checks follow it. Still open: what happens to bank problems on removed topics (cylinder, a²−b² factoring and the rest); whether the removals listed for six- and eight-year programmes also narrow M9; the full 2026/2027 specification (only the summary of changes was found) and whether the printed formula box changes.
2. **Copy rule: decided 5 December 2026.** A real item's mathematical structure in a new situation with new numbers is allowed, as CERMAT itself does. Forbidden: the same structure with the same situation, or with the same numbers (§4.5). "Structure" means the mathematical principle and solution path; one item's distinctive chain of sub-questions or figure configuration still counts as a copy, as in the October 2026 case where a generated task 16 repeated 2026 A 16 with robots (memory: unique problems, not copies).
3. **Owner time:** about 30 minutes per experiment for the blind test, plus 1–2 hours once to calibrate the AI judge?
4. **Clean transcriptions:** may Claude transcribe about 40 real tasks into a local comparison set (never shown to the writer, never published)?
5. **Drills and the skills:** a drill isolates one principle. Should drills be briefed by a principle (finer than a topic, which bends principle 2), or by topic plus "one step" only?
6. **Specification-only content** (similarity of triangles, coordinates, pyramid): generate it, or only accept it when it occurs?

## Sources

The seven reports in `analysis/generator_design/`, each with its own sources:
- `01_evaluation.md`: evaluation harness, LLM judges, diversity metrics
- `02_debug_and_workflow.md`: debug environment, tracing data model, workflow layout, the contaminated CLI call
- `03_scope.md`: scope sheet draft, the 2027 change, scope audit and its validation
- `04_style.md`: CERMAT's style measured on the real tests, style note, style checks, per-format skeletons
- `05_uniqueness_diversity.md`: copy check, repeat check, diversity tactics
- `06_difficulty.md`: how CERMAT pretests, M9 difficulty bands, LLM estimates, measuring from students
- `07_solutions_and_sets.md`: solution blocks with figures, drills, training sets, mock tests

Key outside sources: Anthropic, [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) and [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents); CERMAT, [Úprava Specifikací požadavků k jednotné zkoušce pro školní rok 2026/2027](https://prijimacky.cermat.gov.cz/files/files/Specifikace-ve-vazbe-na-nova-RVP-ZV_2026-2027-shrnuti-zmen.pdf); OpenAI, [New ways to learn math and science in ChatGPT](https://openai.com/index/new-ways-to-learn-math-and-science-in-chatgpt).
