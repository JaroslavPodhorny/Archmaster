# Problem generator: proposal

Written 28 November 2026, revised twice the same day after the owner's review. This is a proposal, not a decision.

> **Superseded the same evening: start simple.** The owner decided to begin with a plain baseline and add constraints only once it exists:
> - The map is a short list of topics (`analysis/data/m9_mapa.md`), not detailed nodes. The AI works out what to understand and the typical mistakes itself, and a detailed map would make it test the same things over and over.
> - The AI writes quizzes for a topic the way a chatbot does (`backend/core/quiz.py`).
> - Student progress goes into a hosted database (Supabase or Firebase, not chosen yet).
>
> Sections 1, 2, 4 and 6 below still describe where it can go later. Section 3, the detailed map, was dropped.

## 0. The owner's direction (28 November 2026)

1. **The bar is a 2026 chatbot.** The generator has to be better than asking a current model for a quiz, not better than 2023 models. Today's models (Opus 5.5 and its successors) solve and write 9th-grade problems well.
2. **The AI is guided, not boxed in.** It gets a map of the knowledge and a short brief, and it is trusted to write a good problem, the way CERMAT's authors are, who are not constrained either. No long checklists, no code templates.
3. **Solutions live in their own store, linked to the problems.** Each has a short explanation of a few words and a thorough worked solution: what you need to understand, the steps, why they work.
4. **The knowledge graph becomes a map of understanding drawn from the curriculum,** within CERMAT's boundaries but not derived from CERMAT's tasks. The AI uses it as a map and writes problems that test the whole of it, often across several areas at once.

## 1. What makes this better than a chatbot

A chatbot writes a good question. What it lacks is the frame around the questions:

- **A reviewed map** of what the student must understand, instead of the model's own idea of the curriculum;
- **memory of the student:** what they understand, what they keep missing;
- **spaced repetition** over the map;
- **sets built on purpose:**
  - mixed like the real test;
  - a chain from a missing foundation up to the goal;
  - problems where two areas meet;
- **explanations linked to the map and the course,** so "why" leads to the lesson.

How ChatGPT's in-chat quiz works is not public. Section 7 compares against a chatbot as a black box.

## 2. Learning findings that shape the design

These are about how students learn, not about models, so they still hold:

- **Spaced, mixed practice** helps. In a randomised trial in 7th-grade maths, interleaving beat blocked practice by d ≈ 0.83 on a delayed test ([Rohrer et al. 2019](https://ies.ed.gov/ncee/WWC/Study/80702)). A later study found a smaller effect that faded by the end of the year ([NBER w31853](https://nber.org/system/files/working_papers/w31853/w31853.pdf)). The real test is fully mixed, so **recognising what a problem needs is itself part of the skill**.
- **Worked, then faded examples** help in maths ([meta-analysis 2023](https://link.springer.com/content/pdf/10.1007/s10648-023-09745-1.pdf)).
- **Hints should be given on request, not pushed** ([arXiv 2511.04997](https://arxiv.org/pdf/2511.04997)).
- **An AI that hands out answers lowers exam results.** One that gives hints does not ([Bastani et al., PNAS 2025](https://ideas.repec.org/a/nas/journl/v122y2025pe2422633122.html)).
- **Practice on a map of prerequisites:** a solved problem also refreshes what it builds on ([Math Academy, FIRe](https://justinmath.com/individualized-spaced-repetition-in-hierarchical-knowledge-structures/)).

The **skill clue** is the first hint („Tady jde o nepřímou úměrnost.“). It is given on request and recorded, because a correct answer after the clue says less about understanding.

## 3. The map of understanding

### 3.1 Why the current tree is not that map

The current tree (7 areas, 23 topics, 157 skills) was built from the solutions of the 610 CERMAT items. A node exists because tasks used it, and a node no task used is kept only as "specification-only", without links. That makes it a good description of past tests and a weak map of understanding:

- 76 of the 157 nodes are procedures. "Understanding why" is rarely a node.
- Some nodes follow task types; the area "Zákonitosti a úsudek" is one.
- The lower-grade content the specification includes (dělitelnost, NSN/NSD, zaokrouhlování, absolutní hodnota) is thin or unlinked, because CERMAT tests it only inside other tasks.

### 3.2 What the new map should be

**Boundary:** CERMAT's specification for the 4-year programmes (`References/Matematika_specifikace_pozadavku_2022.pdf`, part C1). Part C1 states that it includes "vědomosti a dovednosti z nižších ročníků", so parts A1 and B1 are inside the boundary too. The specification itself rests on the RVP ZV and the *Standardy pro základní vzdělávání – Matematika*, which give the finer indicators. Its four areas are:

1. Číslo a proměnná;
2. Závislosti, vztahy a práce s daty;
3. Geometrie v rovině a prostoru;
4. Nestandardní aplikační úlohy a problémy.

**Node:** one piece of understanding. Each node says:

- what the student must *understand*, not only what they must do;
- how the idea shows up: picture, table, equation or words;
- the typical misunderstanding;
- the limits of the boundary, for example "polynomials up to the second degree" or "combinatorics without formulas";
- which bullet of the specification it comes from.

**Links:**

- *builds on* (prerequisite);
- *connects with*: places where two ideas meet in a problem. Percent and proportion are one example, the Pythagorean theorem in a solid another. These links are what let the AI write problems that overlap areas.

**What CERMAT's 610 items are used for:**

- weights: how often a node is needed, the points that depend on it, success rates;
- typical errors;
- a completeness check: every solved item must be explainable with the map's nodes.

They no longer decide which nodes exist.

### 3.3 How to build it

1. List every bullet of A1, B1 and C1 and the matching Standardy indicators.
2. Draft the nodes and links from the curriculum alone, with the AI, area by area. The owner reviews each area.
3. Check it against the 610 solved items. An item that cannot be explained by the map shows a gap. A node no item and no bullet needs is probably too fine.
4. Move the problem database and `/strom` to the new map. The current item–skill assignment is translated through a mapping from old nodes to new ones.

This replaces the tree's current role, so it touches `graph_design_spec.md`, `topic_tree.py` and the viewer pages. It is a task of its own and comes before the generator.

## 4. Storage

### 4.1 Problems and solutions, separately

```
problems            id, version, status, source (cermat|generated), format, points,
                    statement (JSON: text blocks, inline maths, tables, figure specs),
                    items (JSON: per sub-question prompt, answer type, answer, accepted forms, points),
                    predicted_success, measured_success, created_at, provenance

solutions           id, problem_id, problem_version, method (e.g. "rovnicí", "úsudkem"),
                    short        – the key idea in a few words
                                   („Víc agregátů = kratší doba; součin zůstává stejný.“)
                    worked       – the full worked solution (JSON blocks): what you need to understand,
                                   the steps with the reasoning, the check, the common mistake
                    hints        – the hint ladder for this method (skill clue first, the worked step last)
                    status, provenance

solution_nodes      solution_id, node_id, role (main|uses)     – links to the map
problem_nodes       problem_id, node_id                          – what the problem tests (derived)

attempts            user, problem_id, version, item, answer, correct,
                    hints_used, solution_opened, seconds, mode, at
node_state          user, node_id, mastery, last_seen, next_due   (derived from attempts)
```

Why separate:

- **More than one solution per problem:** by equation and by reasoning, or a short and a long one. CERMAT's own "průvodce řešením" sometimes does this.
- **Solutions can be improved or regenerated** without touching the problem or its statistics.
- **Real CERMAT items get our solutions too,** stored the same way.
- **Links to the map belong to a solution,** because two methods can use different knowledge.

A problem version is immutable once students answer it. A solution can change freely: the answer itself is stored with the problem, not with the solution.

SQLite for now, as the problem database already uses. It moves to Postgres/Supabase unchanged if that is chosen.

### 4.2 One solution, two levels (example, a new problem)

```json
{
  "problem_id": "G-0003", "method": "úvahou",
  "short": "Víc agregátů pracuje kratší dobu: součin počtu agregátů a hodin se nemění.",
  "worked": [
    {"kind": "understand", "text": "Jde o nepřímou úměrnost. Kolikrát víc agregátů, tolikrát kratší doba. Celková práce (agregáty · hodiny) je pořád stejná."},
    {"kind": "step", "text": "Celá práce je", "math": "2 \\cdot 12 = 24 \\text{ agregátohodin}"},
    {"kind": "step", "text": "Tři agregáty ji rozdělí na tři díly:", "math": "24 : 3 = 8 \\text{ h}"},
    {"kind": "check", "text": "3 agregáty jsou 1,5krát víc než 2, a 8 h je 1,5krát méně než 12 h."},
    {"kind": "mistake", "text": "Častá chyba: počítat jako přímou úměrnost (12 : 2 · 3 = 18 h). Víc agregátů ale práci zkrátí."}
  ],
  "hints": ["Tady jde o nepřímou úměrnost.", "Kolik hodin by sklep čerpal jediný agregát?"],
  "nodes": [{"id": "VZT.POM.neprima", "role": "main"}]
}
```

## 5. Generation: guided, not constrained

### 5.1 What the AI gets

- **The map,** or the part of it being targeted with its neighbours: what each node means, where its limits are, what it connects with.
- **A short brief:** "a problem for the 9th-grade entrance exam in CERMAT's format and wording; it should test X, ideally together with Y; difficulty around Z; it must be new, not a known task with changed numbers". The rest is up to the model.
- **A few real CERMAT tasks as an example of the style,** not as templates.
- **What the bank already has,** so it does not repeat situations.

### 5.2 What it returns

The problem, one or more solutions (short + worked + hints), and the map nodes the solution uses. It returns them in the storage format through structured output, so it can be saved directly.

### 5.3 Planning so the whole map gets tested

Code chooses *what* to ask for next, and the model decides *how*:

- **Coverage:** every node gets problems, weighted by its importance (CERMAT data) and by the student's state.
- **Overlap:** many briefs name two or three nodes joined by a *connects with* link, so problems cross areas the way real tests do.
- **Difficulty** comes from the brief ("a harder one"). It is calibrated later with student data.

### 5.4 Light checks

These keep wrong answers away from students and leave the content alone:

- **Independent solve:** a second model call solves the problem from its text alone. If its answer differs from the stored one, the problem goes to the owner instead of the bank.
- **The answer format is valid,** and the nodes exist in the map.
- **Owner review:** all problems at first, a sample later. The blind test from the experiment branch shows whether problems pass for CERMAT's.

### 5.5 Bank first, live later

Generate into a bank and pick from it per student. Problems stay stable, their statistics mean something, and the owner can review them. Live generation can come later: "another one like this", or a tutor answering "why?" from the stored solution. A tutor gives hints before the result (Bastani).

## 6. Using the map with the student

- **Mastery per node** comes from attempts: credit to the nodes of the solution, weaker credit to what they build on.
- **Spaced repetition:** each node has a next-due date. A set prefers problems that cover several due nodes at once.
- **Sets:**
  - *test:* mixed like CERMAT's;
  - *practice:* due and weak nodes, mixed;
  - *repair:* from the deepest missing foundation up to the goal;
  - *course:* one node, from a worked example through a faded one to solving alone.
- **Explanations link out:** each step of a worked solution links to its node, and the node to its lesson.

## 7. The test: better than a chatbot

For the same nodes, compare our problems with what a plain chatbot request gives, blind. Rate each on:

- whether it is correct;
- whether it would pass for a CERMAT task;
- whether it really tests what it should;
- the quality of the explanation.

Do this first with the owner, later with students.

## 8. Order of work

1. **The map** (section 3.3), since the generator, the course and progress tracking all rest on it.
2. **The storage schema** (section 4) tried on about 15 real items: their problems and our solutions at both levels.
3. **Generation** for a few nodes, including overlapping ones, in a throwaway script, compared as in section 7.
4. Then the bank, an API and the quiz page.

## 9. Open for the owner

1. **Running the model:** Claude Code on the Pro plan for development. An API key once students use AI live.
2. **Base for the generator:** `experiment/problem-generator` (typesetting, blind test) or a fresh branch.
3. **The map:** whether it replaces the current tree in `/strom` and the database right away, or sits beside it until reviewed.
4. **Publication:** generated problems avoid the copyright question about CERMAT's tasks. Real items shown beside them do not (CLAUDE.md).

## Sources

- [Rohrer et al. 2019, WWC review](https://ies.ed.gov/ncee/WWC/Study/80702); [NBER w31853](https://nber.org/system/files/working_papers/w31853/w31853.pdf)
- [Worked-examples meta-analysis 2023](https://link.springer.com/content/pdf/10.1007/s10648-023-09745-1.pdf); [ITS meta-analysis, arXiv 2511.04997](https://arxiv.org/pdf/2511.04997)
- [Bastani et al., PNAS 2025](https://ideas.repec.org/a/nas/journl/v122y2025pe2422633122.html)
- [Skycak, FIRe / HSRS](https://justinmath.com/individualized-spaced-repetition-in-hierarchical-knowledge-structures/)
- CERMAT, *Specifikace požadavků … Matematika, 2022/2023* (`References/Matematika_specifikace_pozadavku_2022.pdf`), parts A1, B1, C1
