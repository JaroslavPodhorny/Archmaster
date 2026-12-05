# 01 Evaluation harness for the M9 problem generator

Written 5 December 2026 for the ArchMaster problem generator (`backend/core/generator.py`, flow in `analysis/generator_flow.md`). Nothing in the repository was changed.

Labels used below:
- **[verified]**: checked in a cited source or in the repository data.
- **[proposal]**: my design suggestion for this project. Nothing like it is built.

---

## 0. What the harness must decide

Every later change to the generator (planning step, independent solve, showing the bank, different prompts) has to beat the current single-call generator, which acts as the **control** (owner's principle 4). The harness is a fixed procedure that takes a *variant* (a generator function with the same signature as `generate_problems`), runs it on fixed inputs, grades the output blind, and prints the variant next to the control. It answers four questions, in order of weight:

1. **Correctness** (gate): is the stored answer right and the problem well posed?
2. **Uniqueness vs real tasks** (gate): is anything a near-copy of a real CERMAT task?
3. **Scope**: does it stay on the requested topic and inside CERMAT's specification?
4. **CERMAT-likeness** and **diversity** (the quality the variants compete on).

Gates are pass/fail per problem. A variant that has more wrong answers or any near-copy loses, whatever its other scores **[proposal]**.

### What the sources say that shapes this design

- Anthropic's agent-eval guide: combine code graders (cheap, objective), model graders (flexible, non-deterministic) and human graders (gold standard, slow). Prefer code where possible, model where needed, and use humans to validate. It recommends starting with "20-50 simple tasks drawn from real failures", calibrating LLM judges closely against human experts, giving the judge an "Unknown" option, using a separate judge per dimension, keeping trials isolated, and reading transcripts **[verified]** ([Anthropic, Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)).
- Anthropic docs on graded evals: detailed rubrics with clear pass/fail rules, constrained output (correct/incorrect or 1–5), ask the grader to reason first and discard the reasoning, and read sample grades before trusting a grader **[verified]** ([Define success criteria and build evaluations](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests)).
- "Building effective agents": find the simplest solution and add complexity only when it demonstrably improves outcomes. The evaluator-optimizer pattern fits when clear evaluation criteria exist **[verified]** ([Anthropic, Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)). This is the owner's principle 4 in other words.
- LLM-as-judge biases (Zheng et al., NeurIPS 2023) **[verified]** ([arXiv 2306.05685](https://arxiv.org/html/2306.05685v4)):
  - *Position bias:* in pairwise judging GPT-4 gave the same verdict after the two answers were swapped in only 65% of cases (77.5% with few-shot examples).
  - *Self-enhancement:* GPT-4 had about a 10% higher win rate for its own answers. The authors say the data cannot confirm the bias.
  - *Verbosity:* weaker judges preferred padded answers, GPT-4 much less so.
  - *Agreement with humans:* GPT-4 matched experts 85% of the time on non-tie votes, against 81% human–human.
  - *Maths:* on math questions the default judge failed 70% of the time, chain-of-thought brought that to 30% and a reference-guided prompt to 15%. A judge must not be trusted to check maths by reading. It has to solve the problem or compare against a reference.
- Position bias depends strongly on the judge and the task (Shi et al., 12 judges, more than 100k instances), so measure it for your own judge rather than assume it **[verified]** ([arXiv 2406.07791](https://arxiv.org/pdf/2406.07791v5)).
- Statistics for evals (Miller, Anthropic 2024) **[verified]** ([arXiv 2411.00640](https://arxiv.org/abs/2411.00640), [Anthropic write-up](https://www.anthropic.com/research/statistical-approach-to-model-evals)):
  - Report standard errors.
  - Compare variants on *paired* per-question differences, which cuts variance for free.
  - Use *clustered* standard errors when items come in related groups. On popular evals they can be more than 3× the naive ones.
  - Here, problems from one generation call form such a cluster.
- Agreement statistics: Cohen's κ 0.61–0.80 is "substantial" (Landis–Koch bands, as cited secondarily). κ ≥ 0.6 to 0.7 is a common acceptance bar. κ misleads when one label dominates, because chance agreement approaches 1 **[verified, secondary]** ([arXiv 2608.20385](https://arxiv.org/pdf/2608.20385), [arXiv 2603.08286](https://arxiv.org/pdf/2603.08286), [arXiv 2610.18206](https://arxiv.org/pdf/2610.18206), [Judge's Verdict, arXiv 2510.09738](https://arxiv.org/html/2510.09738v1)). For correctness, where perhaps 90–95% of problems are right, report confusion counts, not κ.
- Near-copy detection: n-gram overlap and embedding similarity alone miss rephrased items. The LLM decontaminator does an embedding top-k search first, then has a strong LLM judge each candidate pair **[verified]** ([Yang et al., arXiv 2311.04850](https://arxiv.org/abs/2311.04850), [code](https://github.com/lm-sys/llm-decontaminator)). That two-stage pattern fits the copy check here.
- Diversity metrics **[verified]**:
  - Self-BLEU and distinct-n are n-gram based and blind to meaning. A random-word generator scores perfectly on Self-BLEU.
  - A standardization study recommends reporting a few low-correlated measures: compression ratio, long-n-gram self-repetition, Self-BLEU ([arXiv 2403.00553](https://arxiv.org/html/2403.00553v2), [survey arXiv 2501.12011](https://arxiv.org/pdf/2501.12011)).
  - The Vendi score is the effective number of distinct items, computed from any similarity matrix ([Friedman & Dieng, arXiv 2210.02410](https://arxiv.org/html/2210.02410v2)).
- LLM outputs tend to repeat themselves and each other on open-ended requests ("Artificial Hivemind", NeurIPS 2025) ([arXiv 2510.22954](https://arxiv.org/abs/2510.22954)). A later critique argues the evidence is weaker than claimed and that prompting can raise diversity ([arXiv 2609.33936](https://arxiv.org/pdf/2609.33936)) **[verified that the claim is contested]**. Either way, repetition across separate calls is the thing to measure here, because the bank is filled by many separate calls.
- Generated exam items vs human-written ones:
  - In a field study across 71 college courses (about 1,200 students), AI-generated questions matched expert ones in difficulty and discrimination ([Isley et al., AAAI-26, arXiv 2508.08314](https://arxiv.org/html/2508.08314v1)).
  - Students could not tell LLM-assisted MCQs from others ([arXiv 2503.18995](https://arxiv.org/pdf/2503.18995)).
  - On a game-theory problem set, individual experts could not tell AI-written from human-written problems, while pooled data still differed ([Northwestern working paper](https://faculty.wcas.northwestern.edu/msi661/Turing_Test.pdf)).
  - An SAT study with two LLM judges found average quality similar but a shortfall in *depth* ([arXiv 2602.18891](https://arxiv.org/pdf/2602.18891)).
  - **[verified, from search snippets; full texts not read]** Lesson: a discrimination test near 50% is necessary but not sufficient. Also check depth (does it test understanding, or only routine?).
- Checking generated math problems: the MathQ-Verify pipeline checks that problems are valid (conditions, contradictions, completeness) and gets higher precision by majority voting over verifier outputs ([arXiv 2505.13903](https://arxiv.org/html/2505.13903v2)). Program-verified solving beats plain voting ([PROVE, arXiv 2410.12608](https://arxiv.org/html/2410.12608v1)) **[verified, abstract level]**.

### What is in the repository already **[verified]**

- `backend/data/problems.sqlite`: 320 tasks, 288 with text. Formats: OV 116, MC 64, K 40, OV+OP 32, OP 28, AN 20, PR 20. `success_pct` per task. Catalog tags (most frequent: P-PROC 44, N-ZLOM 43, G-KON 40, A-SLOV 31, G-TEL 30, P-POM 28).
- **The extracted `text` is mangled for maths.** Example: in M9-2025-A-02, `(−3) ⋅(3 4 −5 6)` stands for (−3)·(3/4 − 5/6), with the fractions flattened. Real texts cannot be shown to a judge or the owner as they are. A clean comparison set has to be transcribed once (section 3.4).
- `analysis/data/m9_item_solutions.json` has a solution and skills (`principy`) per item, but no clean statement.
- An earlier experiment (commit `3322474`, branch `experiment/problem-generator`, 15 October 2026) had a blind-test mode in the problem database that mixed generated and real tasks under tokens. The idea can be reused. The code belongs to the retired whole-test generator.

---

## 1. Test set **[proposal]**

**Fixed inputs ("eval set v1"):**

| Topic id (`m9_mapa.md`) | Why it is in the set |
|---|---|
| `procenta` | most frequent in real tests (P-PROC 44); numbers, two-step changes |
| `zlomky` | second most frequent (N-ZLOM 43); exact arithmetic, SymPy-checkable |
| `slovni-ulohy` | equation set-up from a story; ambiguity and unrealistic answers are typical failures |
| `telesa` | figures as data (the figure check runs); 3D reasoning |
| `data` | charts and tables (the figure check runs); reading from a figure |
| `usudek` | non-standard tasks; hardest to keep in scope and CERMAT-like |

`konstrukce` is left out because the generator cannot check constructions. The set can grow to 8 topics later (`uhly`, `pomer`) if budget allows.

- **Per variant:** 6 topics × **2 independent runs** × **5 problems** = **60 problems**. Two runs per topic are needed because the bank is filled by repeated calls, and repetition across calls is the main diversity risk. They also show run-to-run variance (the CLI has no seed).
- **Fixed per experiment:** topic list, `count=5`, empty `note`, model id, the hash of `m9_mapa.md` and of each prompt, and the harness version. Each run is a fresh `claude -p` process (isolated trial).
- **Control re-run:** run the control **in the same session/day as the variant**, never against stored control numbers from weeks ago. The model behind the plan can change. Stored control runs are kept only to watch for drift.
- Eval problems **never go into the Supabase bank**. They are kept as local files (section 6).

---

## 2. Metrics and how each is measured **[proposal]**

### 2.1 Correctness (gate)

Per problem, in this order:

1. **Code checks (free):**
   - `answer` parses for its `answer_type`.
   - For `choice`: exactly one option equals the answer, and options are distinct.
   - The final value in `worked_solution` equals `answer`: extract the last number or expression and compare with SymPy (`sympy.simplify(a - b) == 0`, Czech decimal comma handled).
   - The figure check result (`figure_issues`) is recorded.
2. **Blind solve:**
   - A fresh call gets *only the statement as a student sees it*: text, figure data, options. It does not get the answer, hint or solution.
   - It returns `{answer, confidence, flags: [ambiguous | unsolvable | several_answers | needs_calculator | none]}`.
   - Compare with SymPy (number/expression), letter (choice), normalised string (text).
   - The solver is not shown the reference answer. Zheng et al. show that reading a solution is a poor check (70% failure on maths), so the solver must solve independently.
3. **Second opinion on disagreement:** if the solver disagrees or raises a flag, a second solve by a different model (Sonnet) runs. The **owner adjudicates** every case that is still open. The owner's verdict is the truth.

**Reported:** correct rate, problems flagged as ill-posed, and an owner-confirmed error count.

**Calibrate the solver on real tasks first (once):** run it on about 40 real closed tasks that have keys in `answer_key` (MC/AN/PR, plus OV whose key is in `m9_item_solutions.json`). Its error rate on real tasks bounds how many false alarms to expect. The real tasks' text needs the clean transcripts of section 3.4.

Known limit: writer and solver are the same model family, so errors can be shared. A wrong problem that the solver "agrees with" goes unnoticed. The owner's sample (section 3) is the only check on that.

### 2.2 Uniqueness vs real tasks (gate)

1. **Candidate search (code):**
   - Character 3–5-gram TF-IDF cosine between each generated statement and all 288 real texts, split into sub-items.
   - Take the top 5. Mangled real text is acceptable for this coarse search, because numbers and words still overlap.
   - Optionally add an embedding model later. Anthropic has no embedding API, so it would be a local multilingual sentence-transformer, a new dependency, and so not in v1.
2. **Pair judge (LLM):** for each problem with its top 5, ask:
   - "Is the new problem a near-copy of any real one: the same situation *and* the same mathematical structure, with only numbers, names or objects changed?"
   - Output per pair: `copy | same_structure_different_situation | unrelated`.
   - Only `copy` fails the gate. `same_structure…` is normal for an exam family and is recorded for information.
   - This is the LLM-decontaminator pattern ([Yang et al.](https://arxiv.org/abs/2311.04850)).
3. **Check the detector once:**
   - Positive controls: have Claude write 10 deliberate near-copies of real tasks (numbers and situation swapped) and confirm the check catches at least 9.
   - Negative controls: 10 problems from different topics should not be flagged.
   - Keep these 20 as a regression set for the check itself.

### 2.3 Scope

One judge call per problem (extraction, constrained output):

- **Topics:** which map topics (`m9_mapa.md` ids) the problem needs, main topic first. In scope = main topic equals the requested topic. Extra topics are fine; the map says real tasks combine topics.
- **Outside the specification:** a yes/no flag with the item named, for anything the map's boundary excludes (e.g. quadratic equations, functions beyond direct and inverse proportion, a calculator-sized computation).
- **Skills:** 1–3 skill ids from the 157-skill tree, or `none_fits`. Per principle 2, the writer never sees these. They are used only here.
  - `none_fits` rate is a second out-of-scope signal.
  - Distinct skills per topic over the 10 problems measures **coverage** of the topic.
  - The real-task skill list per topic (from the assignment) is the denominator: "covers k of the m skills real tasks of this topic use".

Code-side scope checks:
- Number sizes: largest operand and result digits vs the distribution in real tasks of the same tag.
- Non-integers where real tasks of that topic use only integers.

### 2.4 CERMAT-likeness

Three measures, from cheapest to most trusted.

**(a) Surface statistics (code, free).** Per variant, against the real tasks of the same tags:
- format mix (MC / open / AN-like / PR-like);
- statement length in words;
- share with a figure, against `analysis/data/m9_figures.tsv` per topic;
- typical CERMAT phrases („Vypočtěte“, „Rozhodněte o každém tvrzení“, „Velikosti úhlů neměřte, ale vypočtěte.“, „V záznamovém archu uveďte celý postup řešení.“), share present.

Shown as a small table next to the real numbers. Information only, not a score. Optimizing toward these would push constraints into the prompt, which principle 1 rules out.

**(b) Blind discrimination by the AI judge.**
- **Pairs:** one generated and one real task of the same topic, both as clean plain text (section 3.4), both without figures. Figures from real PDFs and our rendered SVGs differ visibly, so figure problems are judged only by the owner.
- **Question:** "One of these is from a real CERMAT test. Which one? Answer A, B or unknown, then name the giveaway."
- **Order:** every pair is judged in both orders. A pair counts as "detected" only if both orders pick the real task. Mixed verdicts count as undetected, which removes position bias in the simplest way.
- **Size:** 30 pairs per variant (5 per topic; real tasks reused across variants, so the variants are paired).
- **Score:** judge accuracy. 50% means indistinguishable. Lower accuracy is better.
- **Memorization risk:** Opus 5.5 may have seen the published CERMAT tests (online; training cutoff June 2026). It could "detect" the real task by recall rather than style.
  - Mitigation 1: prefer the 2025–2026 tests for the comparison set.
  - Mitigation 2: discard verdicts whose stated giveaway is recognition ("I know this task").
  - Mitigation 3: run a real-vs-real control. Two real tasks, "which is real?" should give no consistent pick.
- **The giveaways are the most useful output:** they name what makes our problems look generated (too wordy, too tidy, overly explained, wrong phrases).

**(c) Owner blind test (the ground truth for likeness).**
- **Per experiment:** about 24 items in random order:
  - 8 real tasks (clean transcripts; figures allowed when the screenshot is cropped to the figure);
  - 8 from the control;
  - 8 from the variant.
- All typeset the same way, ideally through the quiz page's rendering. Figures of generated items go through `figures.render`.
- **For each item the owner marks:**
  - real or generated;
  - CERMAT-like 1–3;
  - correct and well posed yes/no;
  - "depth": tests understanding / routine / trivial (covers the SAT study's depth gap).
- **Reported:** the owner's detection accuracy per source, and the mean rating per source. The real tasks give the ceiling. The control vs variant comparison is paired by topic.

### 2.5 Diversity

Two levels, both cheap.

**Text level (code):**
- TF-IDF character n-gram cosine matrix over the 5 problems of a run → mean pairwise similarity and **Vendi score** (effective number of distinct problems, max 5) ([Friedman & Dieng](https://arxiv.org/html/2210.02410v2)).
- Same over the 10 problems of both runs → effective number out of 10.
- Self-BLEU and distinct-n are skipped. They duplicate this and are blind to paraphrase.

**Idea level (one judge call per topic, both runs together):**
- For each problem, the judge writes a **signature**: the *situation* (e.g. „sleva v obchodě“, „bazén a čerpadla“), the *mathematical structure* (e.g. "two successive percentage changes, ask for the net change"), the *answer form*, and the skill ids from 2.3.
- Then compute:
  - **distinct situations / n**;
  - **distinct structures / n**;
  - **cross-run repeat rate**: share of run-2 problems whose situation *or* structure equals a run-1 problem's. This is the metric that predicts how fast the bank fills with repeats.
- Same procedure **against the bank**: once the bank has problems for a topic, compare new problems with the stored ones (signatures stored with them).

Diversity is only scored over problems that pass the gates. Otherwise a variant can buy diversity with nonsense. The diversity survey makes the same warning.

### 2.6 Overall preference (only if the metrics above disagree)

Pairwise variant vs control, by the AI judge:
- one problem from each, same topic, both orders;
- "Which would better prepare a student for the CERMAT test, and why? A / B / tie";
- consistent verdicts only;
- about 30 pairs.

Use it as a tiebreak, not a main score. It mixes everything together, and the writer and judge are the same model (possible self-preference; Zheng: unconfirmed, about 10%).

---

## 3. Who judges and how the judge is calibrated **[proposal]**

**Models:**
- Solver and the discrimination judge: Opus 5.5 (strongest available on the plan).
- Second solver on disagreements: Sonnet (a different model reduces shared errors).
- Extraction steps (scope, signatures, copy pairs): Opus by default. Sonnet once calibration shows the same agreement with the owner.
- Each dimension has its own prompt and call, reasons first, outputs a constrained label, and has an `unknown` option (Anthropic guidance).

**Blindness:**
- Problems from all variants are shuffled together and get opaque ids before any judge or the owner sees them.
- `model`, origin, run and variant are stripped.
- The judge prompt never says that the problems were generated, except in the discrimination task, where it is the question.

**Calibration against the owner (once per judge prompt version, about 1–2 hours of owner time):**
1. The owner labels **30 problems**, a mix of control output and seeded bad cases (a wrong answer, an off-topic one, a near-copy, an out-of-spec one), on the same questions the judges answer: correct / in scope / near-copy / CERMAT-like 1–3.
2. Compare per question:
   - For balanced labels (likeness, scope): % agreement and κ. Target κ ≥ 0.6.
   - For rare labels (wrong answer, copy): did the judge catch every case the owner found (recall), and how many false alarms?
3. Read every disagreement and fix the rubric, not the data. Re-run. Freeze the prompt with a version number.
4. **Spot check each experiment:** the owner's blind test of section 2.4(c) also yields 16 owner labels on generated items. If agreement on them falls clearly below calibration, the judge prompt is reopened.

**Bias controls, summarised:**

| Bias | Control |
|---|---|
| position | both orders; only consistent verdicts count |
| verbosity | judge sees the statement only, not the hint or solution (except the copy check, statement only too) |
| self-preference | gates are objective; preference judging is only a tiebreak; owner sample decides |
| recognition of real tasks | 2025–2026 comparison set, real-vs-real control, discard "I recognize" verdicts |
| same-family solving errors | second solver from another model; owner adjudication; seeded wrong problems in calibration |

---

## 4. Sample sizes and when a difference counts **[proposal; numbers computed]**

With 60 problems per variant, the 95% margin on a rate is about:

| true rate | n = 30 | n = 60 |
|---|---|---|
| 50% | ±18 pp | ±13 pp |
| 80% | ±14 pp | ±10 pp |
| 90% | ±11 pp | ±8 pp |
| 95% | ±8 pp | ±5.5 pp |

The effective n is smaller, because the 5 problems of one call are correlated (clustered errors, [Miller](https://arxiv.org/abs/2411.00640)). So keep the rules simple and conservative:

- **Gates:** look at counts, not rates.
  - "Control 4 wrong of 60, variant 0 of 60" is worth a second experiment.
  - A single owner-confirmed near-copy blocks a variant until fixed.
- **Paired binary decisions** (pairwise preference, owner's picks), two-sided sign test at 5%: needs **15 of 20**, **21 of 30**, **27 of 40**, **39 of 60** consistent decisions for one side.
- **Discrimination:** a judge accuracy of 27 or more out of 40 (or 21 of 30) means the judge reliably tells our problems apart. Below that, "not distinguishable at this sample size", which is not the same as indistinguishable.
- **Continuous metrics** (Vendi, distinct situations, repeat rate): call a difference real only if it points the same way in **at least 5 of the 6 topics** *and* in both runs. That is a crude cluster-aware rule.
- **Two-stage budget:**
  - Run 1: 6 topics × 2 runs × 5 problems.
  - Run 2: only if the result is promising but not decisive, repeat with new runs before adopting.
  - Adopt a change only when it wins on at least one quality metric, loses on none of the gates, and its cost (calls, time) is stated.

**Rough call budget per variant (v1):**
- 12 generation calls;
- 60 solves (+ about 10 second solves);
- 60 scope calls;
- 6 signature calls;
- 60 copy calls (the top 5 batched into one call);
- 60 discrimination calls (30 pairs × 2 orders).

About 260 calls, plus the same for the control re-run. On a Claude plan this is likely a day's quota. Merge scope and signature into one extraction call per topic if needed, and the discrimination test can run on 3 topics only, for small changes.

---

## 5. One-time preparation **[proposal]**

1. **Clean comparison set:** transcribe about 40 real tasks (2025–2026, the six topics, both with and without figures) from their screenshots into plain text with Unicode maths, the same convention as the generator's output. Claude can do this from the page images. The owner checks it. Store it in `analysis/data/` or `backend/data/eval/` and **never pass it to the writer** (principle 3). The same set serves the solver calibration (2.1), the discrimination test (2.4b) and the owner test (2.4c).
2. **Copy-check controls:** 10 seeded near-copies and 10 negatives (2.2).
3. **Seeded bad problems** for judge calibration: a wrong answer, an ambiguous one, an off-topic one, an out-of-spec one, a near-copy. About 8 in total.
4. **Calibration round with the owner** (section 3), then freeze prompts as `judge_v1`.

---

## 6. Storage and comparison **[proposal]**

Following the code organization in `CLAUDE.md` (logic in `core/`, a throwaway script first):

- `backend/core/generator_eval.py`: plain functions:
  - `run_variant(generate, topics, runs, count) -> list[problem]`
  - `check_code(problem)`
  - `solve_blind(problem, ask)`
  - `judge_scope`, `judge_signatures`, `find_copies`, `discriminate`
  - `summarize(results)`
  
  Every function that calls the AI takes `ask` like the generator, so tests use a fake.
- `backend/try_eval.py run <variant> | grade <exp> | owner-sheet <exp> | compare <exp_a> <exp_b>`.
- **Files, one folder per experiment**, not in git: `backend/data/` is already untracked.

```
backend/data/evals/2026-12-08_independent-solve/
  meta.json          variant name, git commit, model ids, prompt hashes, map hash, judge version, date
  problems.jsonl     raw generator output + opaque id, topic, run, variant
  grades.jsonl       one row per (problem id, metric, judge/model, prompt version): label, value, reason
  pairs.jsonl        discrimination and preference pairs: ids, order, verdict per order, giveaway
  owner.jsonl        the owner's blind labels (imported from the sheet)
  summary.json       the numbers of section 2 per topic and overall
```

- `compare` prints one table: rows are the metrics (gates as counts, the rest per topic and overall), columns are control | variant | difference, plus the rule from section 4 that the difference passes or fails. The control is the run from the same session.
- **Owner sheet:** a single static HTML file written by the script, showing the shuffled items with figures rendered by `figures.render`, with radio buttons that save to a small JSON. Or a CSV, if simpler. Not a new app page. A page in `/banka` can come later, if the owner wants review there anyway.
- Keep `grades.jsonl` rows keyed by judge prompt version, so that a re-calibrated judge can regrade old experiments without regenerating.

---

## 7. What to do first

1. Build steps 1–3 of section 5 and the code checks plus blind solve (2.1). That alone answers the most important question: how often the control writes a wrong problem.
2. Run the control on eval set v1 twice (two days) to see its run-to-run spread before testing any variant.
3. Add the copy check, scope and signatures, then the discrimination test and the owner sheet.
4. Only then start testing variants (independent solve in the pipeline, showing the bank, planning in code), one at a time against the same-day control.

## Open questions for the owner

- How much owner time per experiment is acceptable? The proposal assumes about 30 minutes for the 24-item blind test, plus 1–2 hours once for calibration.
- May Claude transcribe about 40 real tasks into a clean local comparison set (never shown to the writer, never published)?
- Is a separate local embedding model wanted later, or is TF-IDF plus judge signatures enough? The proposal says enough for v1.
