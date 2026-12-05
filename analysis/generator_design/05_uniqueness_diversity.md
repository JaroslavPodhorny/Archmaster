# 05 Copy check, repeat check and diversity of the problem bank

Research for the M9 problem generator (`backend/core/generator.py` → `problem_bank.py`). Written 5 December 2026. Evidence (what the sources and the repository show) is kept apart from the proposal (what this project could do). Nothing here is decided.

## 0. Short answer

- Define "too close" in four layers: **situation, structure, numbers, question**. Forbidden against real CERMAT items: same structure plus the same situation, or the same structure plus the same numbers (or the same exercise outright). Fine: the same skill, format and instruction wording in a new situation with a different structure or numbers, because CERMAT itself reuses frames from year to year.
- **Copy check against the real items: no vector database is needed.** There are only about 610 scored items, each with a one-line official-style solution already in `analysis/data/m9_item_solutions*.json`. Gather candidates in code (same map topic, plus the lexical top 10 over all items), then have **one judge call per generated problem** that labels the closest candidates by the four layers. Embeddings are an optional extra signal, not the gate.
- **Repeat check against the bank:** the same judge, given the problem's topic neighbours in the bank, ranked by a cheap similarity. Here a level-2 match is a soft fail, to be rewritten or dropped. Copying is a hard fail only for real items.
- **Diversity:** the best-supported tactics that do not make the writer prompt longer are (1) **code-sampled attributes** for each call (setting category, format, what is unknown), as in AttrPrompt and Persona Hub, (2) asking for **several candidates in one call and letting code pick** (verbalized sampling or "sequence"), and (3) **a short list of the situations the bank already uses for the topic, as tags rather than full problems**. Raising temperature is weakly supported and costs quality.
- **Measure** per topic over time: the share of problems that fail the repeat check, the spread of situation tags and structure tags (entropy, top-tag share), and a Vendi score on embeddings. Look at all three monthly, not on each call.

---

## 1. What the repository shows (evidence)

1. **The real items are small and already structured.** `problems.sqlite` has 320 tasks, 288 of them with extracted text (about 405 characters on average). There are 610 scored items in 20 tests, and the three older tests are in `m9_item_solutions_older.json`. Every item has `reseni`, a one-line solution such as `"2 − 1,5x = 0,5x + 7; −2x = 5; x = −2,5"`, and `principy`, the skills from the tree. That is close to a "structure fingerprint" that already exists.
2. **The PDF text is not trustworthy for maths.** Superscripts and fractions are flattened: `Vypočtěte: √(−5)2 −32 =` and `(−3) ⋅(3 4 −5 6)` for 3/4 and 5/6. Comparing raw text therefore makes very different calculations look identical, which I checked: in a 3-word shingle Jaccard scan over all cross-test pairs, every pair at 1.00 was a short "Vypočtěte…" task. Text plus `reseni` is the reliable input for comparison, not text alone.
3. **The unit is the item, not the task.** Task 15 bundles 15.1–15.3, three unrelated word problems (`M9-2022-B-15`, `M9-2023-B-15`). A generated single problem must be compared with each sub-item separately.
4. **CERMAT's boilerplate dominates lexical similarity.** Once the very short tasks are removed, the most similar cross-test pairs (Jaccard 0.4–0.8) are task 4 across years ("Zjednodušte (výsledný výraz nesmí obsahovat závorky)…"), which share only the instruction, and constructions that share "V záznamovém archu obtáhněte celou konstrukci propisovací tužkou…". Boilerplate must be stripped before any lexical or embedding score, or the scores measure the format.
5. **CERMAT itself writes near-structural variants across years.** `M9-2024-D-09` and `M9-2025-C-10` are both "point A is a vertex of rectangle ABCD, D lies on line p, point S is a centre, construct ABCD, find all solutions". The first uses S as the centre of the rectangle, the second as the midpoint of side CD. Same frame, different construction. This is a useful **calibration pair**: it shows the level CERMAT treats as a new item, and it marks the edge for us (see section 3).

## 2. What the literature says (evidence)

### Homogeneous output is real, but its size is disputed
- *Artificial Hivemind* (NeurIPS 2025, Datasets and Benchmarks oral) reports strong repetition within one model and similarity across models on 26K open-ended prompts: https://arxiv.org/abs/2510.22954. A follow-up finds the effect in many languages: https://arxiv.org/pdf/2610.16755.
- A 2026 critique argues the evidence is overstated (a weak baseline) and that prompting reliably raises measured diversity: https://arxiv.org/pdf/2609.33936. Expect repetition, then measure it in our bank rather than assume it.

### Tactics with evidence
- **Attribute-conditioned prompts (AttrPrompt, NeurIPS 2023).** Randomly combining attributes, such as location or style, in each prompt beats a plain class prompt on diversity and downstream use, at about 5% of the querying cost. The plain prompt showed strong bias, with 68% of generated items set in North America: https://arxiv.org/abs/2306.15895.
- **Persona Hub (Tencent 2024).** Adding a persona to the prompt keeps synthetic data diverse at scale, including maths problems: https://arxiv.org/abs/2406.20094.
- **Taxonomy or syllabus sampling (GLAN).** Randomly combining key concepts from a syllabus gives coverage and diversity without seed examples: https://arxiv.org/abs/2402.13064. Similarly, seed-example methods produce problems that resemble their seeds, and sampling knowledge points gives less seed similarity: https://arxiv.org/pdf/2410.18693, https://arxiv.org/html/2412.08864v3. **This supports the owner's choice not to show real tasks to the writer.**
- **Verbalized sampling (ICML 2026).** Asking for k candidates with their probabilities raises diversity 1.6–2.1× in creative writing. "Sequence", k candidates in one call, already beats one per call. On synthetic competition maths, the downstream average was Direct 30.6 < Sequence 34.3 < VS 36.1–37.5. Combining it with moderate temperature improves the trade-off further: https://arxiv.org/abs/2510.01171.
- **Showing earlier outputs.** Feeding back earlier outputs ("make something clearly different") removed repeated designs in one code-generation study: https://arxiv.org/pdf/2507.09948. In paraphrase generation, earlier outputs given as hints gave the best downstream results, while taboo words gave the most raw diversity: https://arxiv.org/html/2401.06643v1. MetaSynth found that naive history templates did worse than its agentic scaffold: https://arxiv.org/pdf/2504.12563. Evidence that this helps: moderate, mixed.
- **Temperature.** Higher temperature adds some lexical diversity but not real novelty, and costs coherence: https://arxiv.org/pdf/2405.00492, https://arxiv.org/pdf/2405.06373. It is the weakest lever.

### Near-duplicate and rephrase detection
- **Embedding top-k, then an LLM judge** is the standard way to catch rephrased copies, which n-gram overlap misses (LLM Decontaminator: https://arxiv.org/abs/2311.04850, code https://github.com/lm-sys/llm-decontaminator). It beat n-gram and embedding-only methods.
- **Enemy items in test assembly** are the closest operational precedent: pairs that "require the same knowledge to answer correctly, or where one item cues the other". The deployed system uses an embedding pre-filter on the stem plus key (cosine cut 0.50–0.60), then a Claude judge per pair at temperature 0 with few-shot edge cases, returning a label, a reason of up to 50 words and a confidence of 1–5. Recall moved between 0.54 and 0.82 with model and prompt changes, and the four human experts themselves ranged 0.70–0.91. Where similarity was not sensitive enough, they gated by **content tag** instead: https://aclanthology.org/2026.aimecon-sessions.9.pdf. Lesson: keep a labelled set and re-run it whenever the model or prompt changes.
- **MinHash / shingle Jaccard** (Broder 1997) catches only near-verbatim text: https://www.cs.princeton.edu/courses/archive/spring13/cos598C/broder97resemblance.pdf. Self-Instruct drops a new item when its ROUGE-L against the pool is above 0.7, which removes about half of the generated items: https://arxiv.org/abs/2212.10560, https://arxiv.org/pdf/2502.04774. SAND-Math deduplicates synthetic maths with embeddings at cosine 0.99, which flagged about 7%: https://arxiv.org/pdf/2507.20527v2. All of these are lexical or near-lexical. None catches "same structure, new story".
- **Isomorphic problems.** The classic definition (Simon and Hayes) is problems whose states map one to one. In education the practical sense is the same structure and principles with different surface features: https://reasoninglab.psych.ucla.edu/wp-content/uploads/sites/273/2021/04/Novick_Holyoak1.1991.pdf, https://www.cambridgemaths.org/blogs/the-same-but-different/. LLM isomorph generation deliberately keeps the structure and varies "scenarios and numerical values": https://arxiv.org/abs/2607.13190. GSM-Symbolic makes templates where the names and numbers are parameters, i.e. **exactly the kind of variant we must forbid against real items**: https://arxiv.org/abs/2410.05229.

### Embeddings for Czech
- I found **no Czech-specific head-to-head** of current multilingual embedders. MMTEB covers 250+ languages and is the leaderboard to check: https://arxiv.org/abs/2502.13595, https://huggingface.co/spaces/mteb/leaderboard. Qwen3-Embedding and Gemini Embedding lead overall: https://arxiv.org/pdf/2506.05176, https://arxiv.org/pdf/2509.20354. Czech-specific models exist (Seznam: https://github.com/seznam/czech-semantic-embedding-models, ÚFAL evaluation: https://arxiv.org/html/2506.20203v1).
- OpenAI text-embedding-3-small costs $0.02 per 1M tokens, with MIRACL (multilingual) 44.0. The large model costs $0.13 with 54.9: https://developers.openai.com/api/docs/models/text-embedding-3-small. At our size the cost is negligible: about 600 real items plus 10,000 bank problems at about 300 tokens is about 3M tokens, roughly $0.06.
- Supabase supports pgvector with HNSW: https://supabase.com/docs/guides/ai/vector-indexes/hnsw-indexes, https://supabase.com/docs/guides/ai/automatic-embeddings. **However, the project calls Claude through the owner's plan and has no other AI API key; an embedding API is a new dependency.**

## 3. What "too close" means (proposal)

Describe every problem, real or generated, by four layers:

| Layer | What it is | Example (procenta) |
|---|---|---|
| **S** situation | setting, objects, roles | a lawnmower in a shop, price cut |
| **M** structure | the relation and what is unknown, i.e. the solution path | from the old and new price, find the percentage decrease |
| **N** numbers | the givens and the result | 20 000 → 8 000, 60 % |
| **Q** question and format | what is asked, answer form | „O kolik procent…?“, open answer |

Levels:

| Level | Match | Against real items | Within the bank |
|---|---|---|---|
| 0 | same skill or topic only | fine (the purpose) | fine |
| 1 | same structure M, different S and N | **fine**: CERMAT does this every year (e.g. task 4, the „o kolik procent“ items in 15.x) | fine, but count it (too many is low diversity) |
| 2 | M plus S (same story, new numbers), **or** M plus N (same numbers, new story) | **forbidden**: the GSM-Symbolic-style variant; a student would recognise it | **repeat**: rewrite or drop |
| 3 | M+S+N, a paraphrase | forbidden | duplicate: drop |
| (cue) | the problem gives away or contains the answer of a real item | forbidden | — |

Notes:
- For calculation tasks („Vypočtěte“, „Zjednodušte“) S is empty, so "level 2" is M+N, i.e. the same expression or one that differs only trivially (reordered terms, one sign). A new expression of the same type is level 1 and fine.
- For constructions, M is the set of givens and the construction (the 2024-D-09 / 2025-C-10 pair). The same figure with a different given point is level 1. Same givens and a new letter naming is level 3.
- „Same situation“ means specific, not generic: „shop discount“ alone is generic and allowed. „A lawnmower going from 20 000 to 8 000“ is specific.

## 4. Copy check against real items (proposal)

**Forbidden list, built once.** For each of the ~610 scored items, store: id, item text (strip boilerplate: points, „V záznamovém archu…“, „VÝCHOZÍ TEXT…“), `reseni`, `principy`, and the map topic(s). For the 288 items without good text, the text can be read from the crops once by the AI and saved: a one-off job, kept in `analysis/data/` like the solutions. Optionally the same job writes the S/M/N/Q layers per item as short strings, so the judge compares like with like.

**Candidates, in code (cheap, deterministic):**
1. every real item whose skills map to the generated problem's topic. Through the tree this is usually 10–40 items. **With so few items per topic, show all of them.** Retrieval is only a safety net for problems that cross topics;
2. plus the top 10 over all items by BM25 (the existing FTS5 index, `remove_diacritics`) on the problem text with numbers kept;
3. plus every item sharing two or more numbers with the problem (exact number overlap catches level-2 M+N cases that text similarity misses; a small regex over text plus `reseni`).

**Judge (one AI call per generated problem, temperature 0, structured output):** input: the generated problem with its answer and worked solution, and the candidate items with `reseni`. Output per candidate it considers relevant: `{item_id, situation_same, structure_same, numbers_same, cue, level, reason (≤ 1 sentence)}`, plus the overall maximum level. Rule in code: level ≥ 2 against any real item → reject (or one rewrite round with only "change the situation and the numbers", then re-check). The judge sees real items; the writer never does, so principle (a) holds.

**Embeddings:** not needed for a first version. Add them only if the validation (below) shows misses that the topic, BM25 and number signals cannot catch. Then embed text plus solution with one multilingual model (test 2–3 on our own Czech pairs, because there is no Czech benchmark result to rely on) and store the vectors in pgvector, or simply as a numpy file for 600 items.

**Thresholds:** do not tune a similarity cut. The judge decides; the candidate stage only has to have high recall, which "all items of the topic" gives almost by construction.

**Validation (do before trusting it), about 80 labelled pairs, kept as a test fixture:**
- *Positives (must be caught):* for about 20 real items, have the AI make (a) the same story with new numbers, (b) the same numbers in a new story, (c) a paraphrase. These are level 2–3. Catching them is the requirement: aim for recall ≥ 0.95.
- *Negatives (must pass):* real cross-year pairs that CERMAT treats as different items (2024-D-09 vs 2025-C-10, task 4 across years, the 15.x percentage items) as level 1, and existing bank problems against their nearest real item.
- *Edge cases:* the pairs the owner labels himself. Expert agreement in the enemy-item study was only 0.70–0.91, so the owner's labels are the standard.
- Re-run the set whenever the judge model or prompt changes (the enemy-item study saw recall drop 0.75 → 0.54 on a model change alone).

## 5. Repeat check against the bank (proposal)

The same judge and output, with a different policy:
- **Candidates:** the bank problems of the same topic. While a topic has fewer than about 50 problems, send their compact signatures (situation tag, structure tag, numbers; one line each) in full. Beyond that, the top 15 by a cheap score (Postgres `pg_trgm` similarity or FTS on the statement with boilerplate stripped; embeddings if they exist) plus the same number-overlap rule.
- **Policy:** level 3 → drop. Level 2 → one rewrite or drop. Level 1 → keep, but count it (it feeds the diversity measure).
- Store the judge's tags on the problem (`situation`, `structure`, also useful for the bank page filters and for the writer's "already used" list). This needs one migration: two text columns or a jsonb `signature`.
- Run within a batch too: problems written in the same call are compared with each other first.

## 6. Diversity tactics that do not narrow the writer (proposal, graded by evidence)

1. **Code-sampled attributes per call (strong evidence: AttrPrompt, Persona Hub, GLAN).** Code picks, at random weighted towards what the topic has least, one value per slot and sends one line, e.g. „prostředí: sport; formát: výběr A–E; neznámá: původní hodnota“. Slots, small lists in a data file:
   - setting category (obchod, sport, cestování, škola, domácnost, příroda, stavba, práce, hry, technika…),
   - format (from the map: open, A–E, ano/ne, přiřazování),
   - what is unknown or which way the relation runs (structure variant), taken from the tree's skills under the topic (`principy`), which already list the principles a topic has.
   This is the "planning in code" idea of `generator_research.md` 5.3 and keeps the writer prompt short.
2. **k candidates in one call, code keeps the best one or two (good evidence: VS / Sequence).** E.g. ask for 4 brief sketches (situation + structure + numbers, one line each), have the repeat and copy checks run on sketches first (cheap), and only then write the full problem, solution and figure for the survivors. This also saves work on rejected problems.
3. **Situations already used, as tags (moderate evidence).** Send the topic's top used situation tags and structure tags (≤ 15 short tags, counts included), not whole problems: „už v bance: sleva v obchodě (12), mzda (5), …“. Avoid listing full texts. That would bloat the prompt, and it anchors the writer on them.
4. **One problem (or one sketch batch) per call rather than 10 full problems in one call.** The current single call that writes `count` problems has internal diversity ("each tests a different side") but no memory between calls. Per-call attributes (1) solve the between-call side. No source compares the two directly for maths; this is a judgement.
5. **Temperature (weak evidence).** Leave the default. Through `claude -p` it is not settable anyway.

## 7. Measuring diversity of the bank over time (proposal)

Per topic, computed by a small script (e.g. `try_bank.py diversity [topic]`), monthly or after each batch:
- **Repeat rate:** the share of newly generated problems rejected or flagged level 2+ by the repeat check. Rising = the topic is saturating, so widen the attribute lists.
- **Tag spread:** the number of distinct situation and structure tags, the share of the top tag, and normalised entropy. Directly readable by the owner ("40% of procenta problems are shop discounts").
- **Vendi score** on embeddings (effective number of distinct problems; https://arxiv.org/abs/2210.02410), only once embeddings exist. Track it per topic against the bank size: a flattening curve means new problems add no diversity.
- **Coverage:** the share of the topic's tree skills (`principy`) that at least one bank problem exercises, compared with how often CERMAT needs them (`04_strom_M9.md`).
- **Copy-check hits:** the share rejected as too close to real items, per topic. If high, the topic's real items are few and stereotyped, and the attribute lists should push away from them.

## 8. Order of work, smallest first

1. Build the forbidden list file (items, cleaned text, `reseni`, skills, topic) from what exists; read missing texts from the crops once.
2. Write the four-layer judge as `ask(system, prompt, schema)` in core, a new module such as `backend/core/similarity.py`, so both checks share it. Build the 80-pair validation set and run it.
3. Wire the copy check, then the repeat check, into `generate_problems` after writing. Store the signature tags.
4. Add the attribute sampling and the "used tags" line.
5. Add the diversity script. Consider embeddings only if step 2 or 5 shows the need.

## 9. Open points for the owner

- Is **level 1 against real items** (same structure, new story and numbers) acceptable? The proposal says yes, because CERMAT does it every year and forbidding it would forbid most of the curriculum. The memory note "never a real task with swapped numbers/situation" maps to level 2.
- Who labels the edge cases of the validation set: the owner, about 30 pairs, once.
- An embedding API key would be a new external dependency; it can wait (section 4).
