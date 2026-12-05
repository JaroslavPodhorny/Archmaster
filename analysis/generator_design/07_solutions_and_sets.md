# 07 Rich solutions, and training sets vs single exam items

Research for the problem generator, 5 December 2026. Written for `backend/core/generator.py` as it stands: one structured call, `hint` / `short_explanation` / `worked_solution` as plain strings, figures as data (`figures.FIGURE_SCHEMA`), and `emphasize(figure, refs)`. Already decided: maths stays Unicode plain text, no KaTeX. Solutions become structured blocks with figures drawn by our renderer. There are two problem kinds, `exam` and `drill`. Training sets mix them, and mock tests are put together from exam items.

Each part separates **Evidence** (with a source) from **Proposal** (mine, not decided). Where a source does not say something, I say so.

---

## Part A: Rich solutions

### A1. Evidence: how products present step-by-step maths with figures

| Product | What the student sees | How it is made (where known) |
|---|---|---|
| **ChatGPT, answers** | Markdown text with LaTeX formulas, streamed token by token. | The model writes Markdown with LaTeX inline, and the client renders it as it arrives. This is commonly observed behaviour; OpenAI has no spec page for it. |
| **ChatGPT, "interactive visual explanations"** (10 March 2026) | For more than 70 core concepts (the Pythagorean theorem, compound interest, the area of a circle, PV = nRT) the answer includes a module where the student moves variables and sees graphs and results change. | **Not published.** The fixed list of about 70 concepts *suggests* a curated library of modules that the model picks and parametrises rather than draws. That is an inference. [OpenAI](https://openai.com/index/new-ways-to-learn-math-and-science-in-chatgpt) |
| **Gemini** | Nov 2025: "interactive images", where clicking a label opens an explanation. 9 Apr 2026: "custom and interactive visualizations" in chat (sliders, exact values), Pro model only. | Not published. [Google, interactive images](https://blog.google/outreach-initiatives/education/gemini-interactive-images/), [Google, simulations and models](https://blog.google/innovation-and-ai/products/gemini-app/3d-models-charts/) |
| **Claude, inline visuals** (12 March 2026, beta) | Charts and diagrams inside the answer, adjusted as the conversation goes on. Clicking one sends a follow-up prompt. | **Free drawing:** the model writes HTML/SVG per answer, not images and not a fixed library. The visuals are ephemeral and can take a while to appear. [Anthropic blog](https://claude.com/blog/claude-builds-visuals), [support page](https://support.claude.com/en/articles/13979539-visuals-in-claude) |
| **Khanmigo** (27 Aug 2026) | Detects when a visual would help and generates an interactive diagram "with Gemini". Students drag objects (e.g. a segment on a graph) and Khanmigo reacts. Khan reports only "preliminary signs" of better next-item correctness. | Not published. [Khan Academy blog](https://blog.khanacademy.org/?p=22106) |
| **Khan Academy exercises (Perseus)** | Items with interactive widgets and hints. | **Markdown with placeholders** such as `[[☃ widget-type 1]]`, which point to a JSON map of typed, parametrised widgets. The item data is versioned. [Perseus repo](https://www.github.com/Khan/perseus), [widget options API docs](https://khan.github.io/perseus/api-docs/types/_khanacademy_perseus._internal_.WidgetOptions-1.html) |
| **Photomath** | Bite-sized steps covering "what, why and how". Each step can be expanded to deeper levels ("third-level steps"). Plus also offers hints when stuck, animated whiteboard-style tutorials and several solution methods. | The steps are "machine-generated" (a CAS pipeline), and the animated tutorials are "AI-powered". [Photomath overview](https://support.google.com/photomath/answer/14328660?hl=en), [App Store listing](https://apps.apple.com/gb/app/photomath/id919087726) |

What this shows:
- Two technical families exist.
  - *Free drawing* (Claude's HTML/SVG): flexible, but each picture is new and unchecked.
  - *A fixed library of typed widgets that the model parametrises* (Perseus for certain; probably ChatGPT's 70 concepts): consistent, checkable and printable.
- Our figure system is already the second family: seven `kind`s, data in, our renderer out. That fits a product that has to be correct and look the same as CERMAT.
- Expandable depth per step (Photomath) and an answer that streams in (ChatGPT) are the two presentation patterns worth copying.
- Nobody publishes evidence that the interactive modules improve learning. Khan's "preliminary signs" is the closest.

### A2. Evidence: learning science on solutions and help

- **Worked examples help in maths.** A meta-analysis of the worked-example effect on mathematics found g = 0.48. Correct examples alone did better than incorrect examples or mixes of the two. Pairing worked examples with self-explanation prompts did *not* add to the effect in this maths sample. [Barbieri et al. 2023, Educ. Psych. Review](https://link.springer.com/content/pdf/10.1007/s10648-023-09745-1.pdf)
- **Self-explanation in general:** g = 0.55 over 64 reports, mostly with undergraduates. The authors call for more work with younger learners. [Bisra et al. 2018](https://doi.org/10.1007/s10648-018-9434-x). Together with Barbieri, the evidence for *prompting* 14-year-olds to self-explain inside worked maths examples is mixed.
- **Fading.** Moving from a full example to solving alone by removing steps works. In *backward fading* the last step is removed first, then the last two, and so on. [Renkl & Atkinson, summary via ASU](https://faculty.engineering.asu.edu/mre/wp-content/uploads/sites/31/2020/02/Exp_Rev_LI06.pdf), [Worked-example effect overview](https://en.wikipedia.org/wiki/Worked-example_effect)
- **Expertise reversal.** Detailed guidance that helps novices hinders students who already know the material, so the amount of guidance should shrink as the student improves. [Kalyuga et al., overview](https://en.wikipedia.org/wiki/Expertise_reversal_effect), [Salden et al. 2010](https://link.springer.com/doi/10.1007/s11251-009-9102-0)
- **AI that hands out answers harms learning.**
  - In a field experiment with about 1,000 high-school maths students, unrestricted GPT-4 ("GPT Base") raised practice scores 48% but lowered the later exam (no AI) by 17%. Most students simply asked for the answer.
  - A tutor version with guardrails that gave hints, not answers ("GPT Tutor"), raised practice scores 127% and did not harm the exam.
  - [Bastani et al., PNAS 2025](https://ideas.repec.org/a/nas/journl/v122y2025pe2422633122.html), [SSRN](https://papers.ssrn.com/abstract=4895486), [Wharton summary](https://knowledge.wharton.upenn.edu/article/without-guardrails-generative-ai-can-harm-education/)
- **Hint ladders and their abuse.**
  - Intelligent tutors give hints on request, from general to a final "bottom-out" hint that shows the step.
  - In the Geometry Cognitive Tutor, hint abuse appeared on 36% of actions (14% when rapid repeated requests count as one). Students click through to the bottom-out hint without reading.
  - Unproductive hint use goes with weaker learning ([An et al., "Revisiting the Hint Button", LAK 2026](https://www.cs.cmu.edu/afs/cs.cmu.edu/Web/People/bmclaren/pubs/AnEtAl-RevisitingTheHintButton-LAK2026.pdf)). Help avoidance is the opposite failure.
  - [Roll et al. 2010](https://www.cs.cmu.edu/~bmclaren/pubs/RollEtAl-ImprovingMetacogSkillsWithITS-LandI2010.pdf), [LearnLab: help abuse](https://learnlab.org/research/wiki/index.php/Help_abuse)

### A3. Evidence: the technical side for us

- **Structured outputs** constrain Claude's answer to a JSON Schema, either through JSON outputs or strict tool use, with some schema limitations. [Claude docs, structured outputs](https://docs.claude.com/en/docs/build-with-claude/structured-outputs). `claude_cli` already uses this (`--json-schema`).
- **Streaming JSON.** Fine-grained tool streaming sends tool input as it is generated, but it "may" be incomplete or invalid JSON, so the client must parse partial input. [Claude docs, fine-grained tool streaming](https://docs.anthropic.com/en/docs/agents-and-tools/tool-use/fine-grained-tool-streaming)
- **The repo today:**
  - `worked_solution` is one string.
  - `emphasize()` works only on `geometrie` panels: segments, polygons, angles and named circles. Charts, tables, number lines, grids and solids cannot be emphasised.
  - `emphasize` silently *adds* a segment when no segment joins the two named points. For a solution that is a feature (an auxiliary line), but it also hides typos.
  - `FIGURE_GUIDE` forbids auxiliary constructions in the problem's figure, so a solution that needs a height or a diagonal has nowhere to put it.
  - The column comment in `backend/db/001_quiz.sql` still says "maths in LaTeX between $…$". It is stale: the decision is Unicode text.

### A4. Proposal: a block format for the help on a problem

There are three levels, shown in this order on request. They match the hint ladder and expertise reversal: short for those who need little, full for those who need it.

```
hints[]            1–3 strings, a ladder: the skill clue first, then the strategy, then the next concrete step.
                   Never the result. Shown one at a time on request; each request is recorded.
short_explanation  one sentence: the key idea (unchanged).
solution           an array of typed blocks (below). Its steps can also be revealed one by one, so
                   that the solution itself is the bottom-out end of the ladder.
options[].why      unchanged (choice items).
```

**Block kinds.** There are few, and each has one job. The text in every block uses the existing light markup: `*ABC*`, `*x*` and `**slovo**`, with Unicode maths.

| kind | fields | job |
|---|---|---|
| `idea` | `text` | What to understand before calculating (the "co je potřeba pochopit"). At most one, first. |
| `step` | `text`, `work?`, `focus?`, `add?`, `figure?` | One reasoning step. `work` holds 1–4 calculation lines such as `2 · 12 = 24` or `24 : 3 = 8 h`, shown on their own lines. `focus`/`add` point into the problem's figure (below). |
| `figure` | `focus?`, `add?` **or** `figure` | A drawing on its own between steps: the problem's figure with emphasis, or a new figure (a sketch the student should draw, a table of values, a number line). |
| `check` | `text`, `work?` | Ověření: plug the result back in, or estimate. |
| `mistake` | `text` | Častá chyba: one typical error and why it is wrong. At most one or two. |
| `answer` | `text` | The final answer in the exam's form, e.g. "*x* = 8", "B", "45 %". It is machine-compared with `answer`. |

**How a step refers to the figure.**
- `focus: ["AB", "∠ACB", "ABC", "k"]`: the refs that `emphasize()` already understands. The page draws the problem's figure with these parts strong and the rest toned down.
- `add: {segments: [...], points: [...], angles: [...], labels: [{"on": "AB", "text": "5 cm"}]}`: the parts the solution adds, such as an auxiliary height, a newly found length written on the segment, or a right-angle mark. They are merged into a copy of the problem's figure and emphasised by default. This is where auxiliary constructions go, since the problem's figure must not contain them.
- `figure: {...FIGURE_SCHEMA}`: a new, independent figure (rare).
- **Store refs, not resolved figures.** The solution keeps `focus`/`add`, and the API or the renderer resolves them against the current `problems.figure` when drawing. A repaired figure then shows correctly in every step, and the solution stays small. The resolution is `render(emphasize(merge(problem.figure, add), focus))`. It can be a new `figures.apply(figure, focus, add)` beside `emphasize`, so `Figure.tsx` posts the problem figure plus `focus`/`add` and nothing else in the frontend changes.
- **Extend emphasis beyond `geometrie`,** using the same idea of named parts:
  - `sloupcovy-graf`: a bar by label;
  - `kruhovy-graf`: a sector by label;
  - `tabulka`: a cell, row or column;
  - `ciselna-osa`: a point or an interval;
  - `teleso`: an edge, a face diagonal or the body diagonal (needed for Pythagoras in solids);
  - `sit`: cells.
  
  Data figures are about a quarter of the real tasks (`05_obrazky_M9.md`), and their solutions mostly say "read this bar or cell".
- One step, one emphasis. Several steps that each show the figure again, with a different part emphasised, are the static version of ChatGPT and Gemini's interactive modules, and they need no new UI.

**Example** (inverse proportion, no figure; one geometry step shown underneath):

```json
{
  "hints": ["Tady jde o nepřímou úměrnost.", "Kolik hodin by práce trvala jedinému agregátu?"],
  "short_explanation": "Víc agregátů pracuje kratší dobu; součin počtu agregátů a hodin se nemění.",
  "solution": [
    {"kind": "idea", "text": "Kolikrát víc agregátů, tolikrát kratší doba. Celková práce (agregáty · hodiny) zůstává stejná."},
    {"kind": "step", "text": "Celá práce v agregátohodinách:", "work": ["2 · 12 = 24"]},
    {"kind": "step", "text": "Tři agregáty si ji rozdělí na tři stejné díly:", "work": ["24 : 3 = 8 (h)"]},
    {"kind": "check", "text": "Agregátů je 1,5krát víc, doba je 1,5krát kratší: 12 : 1,5 = 8."},
    {"kind": "mistake", "text": "Počítat jako přímou úměrnost (12 : 2 · 3 = 18 h). Víc agregátů ale práci zkrátí."},
    {"kind": "answer", "text": "8 hodin"}
  ]
}
```
```json
{"kind": "step", "text": "V pravoúhlém trojúhelníku *ACD* je *AD* přepona:",
 "work": ["|AD|² = 6² + 8² = 100", "|AD| = 10 cm"],
 "focus": ["ACD", "AD"], "add": {"segments": [{"from": "C", "to": "D", "dashed": true}],
                                 "labels": [{"on": "AD", "text": "10 cm"}]}}
```

**JSON blocks, not Markdown with directives.** I recommend JSON blocks under the structured-output schema:
- **It is the pipeline we have.** One `ask(system, prompt, schema)`, and the output is guaranteed in shape. Markdown with `::figure{focus=AB}` directives would need a parser, a validator and a retry loop for malformed directives.
- **It can be checked block by block** (A5). A `work` line is a known place to verify arithmetic, `focus` is a known place to verify names, and `answer` is a known place to compare.
- **The renderer stays independent.** The same blocks can go to the quiz page, `/banka`, a future PDF exporter (`Params(unit='pt', marks=EXAM)`) and a future course, which matches how figures are already handled.
- **The light markup survives.** Inside `text` the model writes exactly what it writes in statements today, and `RichText.tsx` renders it.
- **Streaming later, for a live tutor:** use an array of small blocks, and render each block once its closing brace arrives. Partial-JSON parsing per array item is a solved problem, and the fine-grained streaming docs expect it. If a tutor ever needs free conversational text, its turns can be one `text` block plus optional `figure` blocks, so the format stays the same. Perseus is the precedent for "text plus references to typed widget data". We get the same thing with the references as fields instead of in-text placeholders.
- **The case against JSON:** models write slightly stiffer prose into JSON strings, and Markdown streams more naturally. For stored bank solutions, the checkability is worth more than that.

**Size by kind.**
- `drill`: 1–3 blocks.
- `exam`: idea + 2–6 steps + check + at most two mistakes + answer.
- The owner's note "bank problems get more thorough explanations" maps to these limits, set in the prompt and checked in code (block counts).

**What not to build now:**
- Self-explanation prompts inside solutions: the maths-specific evidence is mixed (Barbieri 2023).
- Interactive sliders: no evidence of benefit, and our static step-by-step emphasis covers the explanatory part.
- Erroneous examples as the main format: correct examples did better (Barbieri 2023). A `mistake` block is enough.

### A5. Proposal: how solutions are checked (cheap first)

1. **Schema and limits:**
   - block kinds and counts;
   - exactly one `answer`, and it is last;
   - `hints` 1–3.
2. **The answer agrees:** the `answer` block is normalised the way `quiz.check_answer` normalises, and compared with the problem's `answer`. A mismatch is a hard failure.
3. **Hints do not leak:** no hint contains the normalised answer (a number or the option letter in context). A simple string test, retried once.
4. **Arithmetic in `work` lines:**
   - Parse each line of the form `expr = expr (= expr …)` with Unicode operators (`·`, `:`, `−`, `²`, `√`, decimal comma, fractions `a/b`) into `fractions.Fraction`, or SymPy for expressions.
   - Check that every equality holds. Units in brackets are stripped.
   - Unparseable lines are skipped, not failed.
   - This is the first check that touches the *mathematics* (generator_flow.md, gap 1). It costs nothing, needs no AI call, and catches the commonest error: a slip in a worked solution whose final answer is right or wrong.
5. **Figure refs resolve:**
   - every name in `focus` and `add` exists in the problem's figure;
   - a new `figure` block, and the problem figure merged with each step's `add`, go through `figures.check`;
   - failures go into the same one repair round as `repair_figures`.
   - `emphasize` needs a strict mode that reports refs it could not match, instead of silently adding a segment.
6. **Independent solve** (already proposed in generator_research 5.4): a second call solves from the statement alone. If its answer disagrees, the problem goes to review.

Issues found in steps 2–5 that survive the repair are stored like `figure_issues` (e.g. `solution_issues text[]`), so `/banka` can mark them.

**Storage.** `solutions.worked_solution text` becomes `solution jsonb` (the blocks), and `hint text` becomes `hints text[]`. During migration, an existing string can be wrapped as one `step` block.

---

## Part B: Training sets vs single exam items

### B1. Evidence: learning science on practice sequences

- **Interleaving.**
  - In a cluster-randomised trial (54 seventh-grade classes) with the same problems in a different order, mostly interleaved practice scored 61% vs 38% on a delayed, unannounced test (d = 0.83). The lessons themselves were taught as usual; only the practice assignments were mixed. [Rohrer, Dedrick, Hartwig & Cheung 2020, WWC review](https://ies.ed.gov/ncee/wwc/Study/88770), [PDF](https://Www.Gwern.net/doc/psychology/spaced-repetition/2019-rohrer.pdf)
  - A later large study found a smaller effect that faded by the end of the year. [NBER w31853](https://nber.org/system/files/working_papers/w31853/w31853.pdf)
  - A meta-analysis found g ≈ 0.42 overall, and stronger effects when categories are *similar to each other* (confusable). Effects in mathematics vary strongly. [Brunmair & Richter 2019](https://pubmed.ncbi.nlm.nih.gov/31556629/)
  - Takeaway: mix *confusable* problem types after they have been introduced. The point is learning to recognise which method a problem needs. In CERMAT's test that is half the skill, since every test is fully mixed.
- **Spacing.** Spreading practice over time beats massing it, and the best gap grows with how long the knowledge must last (839 assessments, 317 experiments). [Cepeda et al. 2006](https://pubmed.ncbi.nlm.nih.gov/16719566/). Our horizon is the exam date (April), so gaps of days to weeks.
- **Retrieval practice.** Practice tests beat restudying and other comparison conditions (118 articles, 272 effects). [Adesope, Trevisan & Sundararajan 2017](https://education.wsu.edu/documents/2018/01/rethinking-use-tests.pdf/). A set of problems *is* retrieval practice. Reading solutions is not.
- **Desirable difficulties.** Spacing, interleaving, varied conditions and testing feel harder but help retention. Some difficulties are simply undesirable, for example a problem far above the student's level. [Bjork & Bjork 2011](https://bjorklab.psych.ucla.edu/wp-content/uploads/sites/13/2016/04/EBjork_RBjork_2011.pdf)
- **Worked → faded → independent:** see A2 (Barbieri 2023; Renkl & Atkinson; expertise reversal).
- **Mastery learning:** across 108 controlled evaluations, requiring mastery before moving on improved exam performance, most for weaker students. [Kulik, Kulik & Bangert-Drowns 1990](https://typeset.io/pdf/effectiveness-of-mastery-learning-programs-a-meta-analysis-45bgwh1byb.pdf)

### B2. Evidence: how products structure topic practice

- **Khan Academy.**
  - Skill levels go Attempted → Familiar → Proficient → Mastered.
  - Proficient requires all questions on the skill correct in an exercise, quiz or test.
  - Mastered requires all correct on a *Unit Test or Course Challenge*, i.e. in mixed, later conditions.
  - In the 2018 rules, a mastered skill drops back when a later exercise goes badly (70–99% → Proficient, below 70% → Familiar).
  - [Khan help: mastery levels](https://support.khanacademy.org/hc/en-us/articles/115002552631), [mastery levels article](https://support.khanacademy.org/hc/tr/articles/5548760867853)
- **Math Academy.**
  - Mastery-based and built on a knowledge graph, with spaced repetition, interleaving and mixed reviews, layering, and minimising interference between similar topics.
  - Spaced repetition gives "implicit" credit to prerequisites practised inside harder topics (FIRe).
  - Review and quiz tasks are different problems from the lesson's.
  - [Math Academy, how it works](https://mathacademy.com/how-it-works), [How our AI works](https://mathacademy.com/how-our-ai-works), [Skycak, FIRe](https://justinmath.com/individualized-spaced-repetition-in-hierarchical-knowledge-structures/), [Skycak, interleaving](https://justinmath.com/cognitive-science-of-learning-interleaving/), [Matuschak's notes](https://notes.andymatuschak.org/Math_Academy)
- **Duolingo:** short sessions, and a trained model of forgetting per item (half-life regression) to decide what to review. It cut recall-prediction error by more than 45% and raised daily engagement by 12%. [Settles & Meeder 2016](https://preview.aclanthology.org/landing_page/P16-1174)

The common shape: **introduce, then a short focused block, then mix it into later work, and count it as mastered only when it holds up later and mixed.**

### B3. Proposal: drill vs exam item

| | `drill` | `exam` |
|---|---|---|
| Purpose | Learn or repair **one** principle; make the step automatic. | Practise the real task: reading a výchozí text, recognising what is needed, combining steps, the exact format. |
| Isolates | One step or decision. Examples: "o 40 % více → ·1,4"; "is this direct or inverse proportion?"; "set up the equation only"; "read the bar and compute the difference"; one bracket product. | Nothing; it combines, as CERMAT does (often two topics). |
| Size | 1 question, 1–2 steps, 30–90 s. No výchozí text box. A figure only when the principle is visual (an angle at a vertex, a net). | Like the slot it imitates: a box with text and figure, 1–3 parts (6.1–6.3), 1–6 points, 2–6 minutes. |
| Formats | Number, short expression, choice A–D. Also formats CERMAT doesn't use: classify the problem type, fill in the missing step (faded example), choose the correct first step. | Only CERMAT's: result-only open, worked open (2 b), A–E, the A/N bundle of three, matching 3 → A–F. No constructions until they can be marked. |
| Tagging | Map topic + **principle** (a skill id from the 157-skill tree in `analysis/data/m9_topic_tree.json`; it exists and is finer than the 26 map topics) + band 1–2. | Map topic(s) + **slot** (1–16) + format + points + band 3–5. |
| Help | 1 hint, a solution of 1–3 blocks, immediate feedback. | Hint ladder of 2–3, full solution, feedback after the item (or after the test in a mock). |
| Variety | Many near-variants are fine. Repetition is the point. | Must be unique. Never a real task with new numbers (memory: generator unique). |

**Difficulty bands**, at first a label the generator is asked to hit, later measured from attempts:
1. drill, one step;
2. drill, two steps or a confusable contrast;
3. exam, an easy slot (CERMAT success ≥ 50%: warm-up, fractions, expressions, closed items);
4. exam, a standard applied slot (30–50%: tasks 6–8, A–E);
5. exam, a hard slot (< 30%: the last part of "výraz s proměnnou → rovnice", 10–27%; task 16, 10%).

Bands 3–5 come from the per-slot success rates in `analysis/01_baseline_M9.md`, section 3. Rates are not stored per generated item until students produce them.

**A gap in the schema** (for whoever owns the problem format): exam items need *parts*: one shared text and figure, then 2–3 sub-questions with their own answer and points. That covers tasks 6–8, the A/N bundle (3 statements, scored 3→4, 2→2, else 0) and matching (3 questions, 6 shared options). Today a problem has one answer, and `prompt_for` forbids A/N bundles. Drills fit the current one-answer shape as they are.

### B4. Proposal: a training set for one topic

One set is about 20 minutes, about 10 items. Code picks the items from the bank by kind and band and puts them in order; the AI is not asked to design the sequence. This follows the research note's "code picks what, the model decides how" (generator_research 5.3).

**First session on a topic** (no attempts yet):
1. **Retrieval warm-up, 1–2 items:** exam or band-2 items from *earlier* topics the student has practised, oldest due first (spacing).
2. **Worked example plus faded example, 2 items, only if the topic is new:**
   - a band-1 drill whose solution is shown open, with "Projdi si řešení";
   - then a near-twin drill where the last step is left to the student (backward fading). This reuses the drill's solution blocks: the last `step` is hidden and becomes the question.
3. **Drills, band 1 then band 2, 3–4 items:** the topic's main principles, with confusable contrasts inside the topic (o 20 % více vs o 20 % méně; přímá vs nepřímá).
4. **Exam items, band 3 then 4, 2–3 items:** at least one combined with another topic. Interleave one earlier-topic exam item *among* them, not at the end.
5. **One band-5 item, optional:** "Zkus těžší".

**Adapting within the set** (simple rules, no model):
- Two wrong in a row in a band: insert one drill a band lower with its solution open, then continue.
- All correct without hints in bands 1–2: skip the remaining drills and go to exam items. This is expertise reversal: don't drill students who already know it.

**Later sessions on the same topic** shift towards exam items and mixing: about 2 drills (only principles that were missed), 4–5 exam items on the topic, and 3–4 items from other topics. The mixing then resembles the real test. Rohrer's design is the model: lessons blocked, practice interleaved.

**When a topic counts as mastered** (the Khan/Math Academy shape):
- exam-level items on the topic answered correctly without hints in **two sessions at least ~3 days apart**, including at least once inside a mixed set or mock test;
- a miss later in a mixed set drops it back to "procvičit".

This needs only `attempts` (which exist) plus a recorded `hints_used` and the item's kind and band. `topic_progress` can be extended, with no new model.

**Bank coverage this implies per topic:** about 15–25 drills (band 1–2, near-variants are fine), 10–20 exam items (band 3–5), and 2–3 drill twins with fadeable solutions per principle.

### B5. Proposal: a mock test like CERMAT's

It is put together from exam items by slot, following the 2022/2023/2025/2026 design (baseline section 3; 2024 is a different design and not a template):

| Slot | Points | Format | Topic pool |
|---|---|---|---|
| 1 | 1 | open, result | warm-up: expression, units, one-step word problem |
| 2 | 1–4 | open, result | numbers/units, or fractions (2025 A / 2026 style) |
| 3 | 3–4 | parts, last with working | zlomky (or výrazy) |
| 4 | 4 | 1 + 1 + 2, last with working | výrazy (or rovnice) |
| 5 | 4 | 2 × 2 with working | rovnice (incl. soustava), or an applied task |
| 6–8 | 9–12 together | open, result, 2–3 parts each | applied: word problems, "vyjádřete výrazem s *x*" → rovnice, geometry, solids, a graph |
| 9–10 | 5–6 | construction | **not markable yet:** show the model drawing for self-assessment, or leave out and say so (max 44–45 b) |
| 11 | 4 | A/N bundle, 3 statements | graph, geometry, ratio |
| 12–14 | 3 × 2 | A–E | angles, solids, word problem, chart |
| 15 | 3 × 2 | matching 3 → A–F | procenta (all 16 standard tests) |
| 16 | 4 (1 + 1 + 2) | open, result | zákonitosti / non-standard |

Assembly rules:
1. The totals are fixed: 16 tasks, 50 points, 11 open (34 b) and 5 closed (16 b).
2. Each slot draws from bank items tagged with that slot and format, and the student's least-seen first (as `quiz.from_bank` does now).
3. **Topic balance** follows the average points per test in baseline section 5 (procenta about 6–7, zlomky about 5, výrazy 4, rovnice 4, …). No principle is tested twice.
4. **Difficulty curve:** each slot is filled at its CERMAT band, so the expected score lands near CERMAT's reality (typical candidate 17–24 of 50, gymnázium applicant about 29). A mock that is much easier than the real test misleads.
5. **Conditions:** 70 minutes, no hints, solutions after submission. Scoring uses the real rules: A/N 3 → 4 b, 2 → 2 b; matching 2 b each; result items all-or-nothing.
   - Worked 2-point items are marked by the answer only, with a note that the real exam marks the procedure. AI marking of the written procedure is a later idea.
6. **Afterwards:** a report per topic, and the missed principles feed the next training sets. This is the "repair" use from generator_research section 6.

---

## What to do first (smallest useful steps)

1. Change `PROBLEM_SCHEMA`: `hints[]`, and `solution` as blocks (`idea`, `step` with `work`/`focus`/`add`, `figure`, `check`, `mistake`, `answer`). Add `kind` (`exam` | `drill`), `band`, and for exam items `slot`/`format`/`points`. Migration: `solution jsonb`, `hints text[]`, `solution_issues text[]`.
2. Add `figures.apply(figure, focus, add)`, with a strict mode for unknown names, and emphasis for chart, table, number-line and solid parts.
3. Add the checks that need no AI call: the answer block equals the answer, hints don't leak, and the `work` lines' arithmetic holds.
4. Show steps one at a time on the quiz page, with the figure re-emphasised per step (`Figure.tsx` with `focus`/`add`).
5. Training-set assembly in `core/` as plain functions over the bank and attempts, tried on the bank from a script first (CLAUDE.md, "How to build tools"). Mock-test assembly after exam items have parts.

## Sources

Products: [OpenAI, interactive visual explanations](https://openai.com/index/new-ways-to-learn-math-and-science-in-chatgpt) · [Google, Gemini simulations](https://blog.google/innovation-and-ai/products/gemini-app/3d-models-charts/) · [Google, interactive images](https://blog.google/outreach-initiatives/education/gemini-interactive-images/) · [Anthropic, Claude visuals](https://claude.com/blog/claude-builds-visuals) · [Claude support, visuals](https://support.claude.com/en/articles/13979539-visuals-in-claude) · [Khan Academy & Gemini diagrams](https://blog.khanacademy.org/?p=22106) · [Khan Perseus](https://www.github.com/Khan/perseus) · [Photomath overview](https://support.google.com/photomath/answer/14328660?hl=en) · [Photomath App Store](https://apps.apple.com/gb/app/photomath/id919087726) · [Khan mastery](https://support.khanacademy.org/hc/en-us/articles/115002552631) · [Math Academy](https://mathacademy.com/how-it-works) · [Skycak FIRe](https://justinmath.com/individualized-spaced-repetition-in-hierarchical-knowledge-structures/) · [Settles & Meeder 2016](https://preview.aclanthology.org/landing_page/P16-1174)

Technical: [Claude structured outputs](https://docs.claude.com/en/docs/build-with-claude/structured-outputs) · [Claude fine-grained tool streaming](https://docs.anthropic.com/en/docs/agents-and-tools/tool-use/fine-grained-tool-streaming)

Learning science: [Bastani et al. PNAS 2025](https://ideas.repec.org/a/nas/journl/v122y2025pe2422633122.html) · [Barbieri et al. 2023](https://link.springer.com/content/pdf/10.1007/s10648-023-09745-1.pdf) · [Bisra et al. 2018](https://doi.org/10.1007/s10648-018-9434-x) · [Renkl & Atkinson fading (ASU summary)](https://faculty.engineering.asu.edu/mre/wp-content/uploads/sites/31/2020/02/Exp_Rev_LI06.pdf) · [Salden et al. 2010](https://link.springer.com/doi/10.1007/s11251-009-9102-0) · [Expertise reversal](https://en.wikipedia.org/wiki/Expertise_reversal_effect) · [An et al. LAK 2026](https://www.cs.cmu.edu/afs/cs.cmu.edu/Web/People/bmclaren/pubs/AnEtAl-RevisitingTheHintButton-LAK2026.pdf) · [Roll et al. 2010](https://www.cs.cmu.edu/~bmclaren/pubs/RollEtAl-ImprovingMetacogSkillsWithITS-LandI2010.pdf) · [Rohrer et al. 2020 (WWC)](https://ies.ed.gov/ncee/wwc/Study/88770) · [NBER w31853](https://nber.org/system/files/working_papers/w31853/w31853.pdf) · [Brunmair & Richter 2019](https://pubmed.ncbi.nlm.nih.gov/31556629/) · [Cepeda et al. 2006](https://pubmed.ncbi.nlm.nih.gov/16719566/) · [Adesope et al. 2017](https://education.wsu.edu/documents/2018/01/rethinking-use-tests.pdf/) · [Bjork & Bjork 2011](https://bjorklab.psych.ucla.edu/wp-content/uploads/sites/13/2016/04/EBjork_RBjork_2011.pdf) · [Kulik et al. 1990](https://typeset.io/pdf/effectiveness-of-mastery-learning-programs-a-meta-analysis-45bgwh1byb.pdf)

Repo: `analysis/01_baseline_M9.md` (slots, points, success rates), `analysis/05_obrazky_M9.md`, `backend/core/figures/spec.py` (`emphasize`), `backend/core/generator.py`, `backend/db/001_quiz.sql`–`004_bank.sql`.
