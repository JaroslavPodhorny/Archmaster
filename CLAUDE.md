# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository. For a human reader: it is the standing brief the owner gives the AI assistant, kept in the repository as a record of how the work is directed. The project itself is introduced in `readme.md`.

## What this project is

A web platform that helps students prepare for the Czech CERMAT standardized exams, using artificial intelligence. It will consist of several tools; which tools, and the overall product shape, are not decided yet. No tool of the platform exists yet. The pages that exist, the problem database (`/ulohy`) and the curriculum tree (`/strom`), are a viewer for browsing the M9 analysis, something to build on; they are not part of the website students will use.

The owner has experience with React + TypeScript frontends and has not built a full platform before. Explain backend and infrastructure choices plainly and keep the setup small.

## Current work, in order

1. **Reverse-engineer how CERMAT tests are made.** Analyze everything that can appear in them: every question type, the exact curriculum (which topics, at what difficulty), and how the tests are put together, so the tool can be built specifically for them.
   - **Mathematics for the 9th-grade entrance exam: first full pass done** (see `analysis/`).
   - The other tests are probably not very different, so expect many findings to carry over, but confirm that rather than assume it.
2. **Find out what helps students prepare most time-efficiently and effectively** (planned for the following month), so the tool is designed around what works in practice.
3. **Build tools one at a time** (see "How to build tools"), once the analysis and the research say what they should be. None is built yet; the analysis viewer (`/ulohy`, `/strom`) is not one of them.

## The M9 tree (rebuilt October 2026)

There is one tree. It was rebuilt from the solutions of all 610 items (design, rules and history: `analysis/graph_design_spec.md`) and on 24 October 2026 the owner retired the tree it replaced (7 areas, 24 topics, 162 skills, assigned from the task wording); that one is only in git history.

- The tree is in `analysis/data/` (`m9_topic_tree.json`, `m9_item_skills.json`, `m9_item_skills_older.json`): 7 areas, 23 topics, 157 skills (the spec calls them principles), 131 links. Its assignment is the `principy` lists of the solved items in `analysis/data/m9_item_solutions.json` (20 tests) and `m9_item_solutions_older.json` (the three tests before 2022, no keys to check against). Raw notes and helper scripts are in `analysis/solving/`.
- `analysis/topic_tree.py` edits it and keeps the solutions files in step (`check`, `show`, `assign … --solution`, `from-solutions`, `build`).
- **Not built:** the solution lines and per-task subgraphs (spec, section 9, steps 5–7) and the graph redesign (section 11).
- **Removed on 24 October 2026 at the owner's request:** an exam graph page (`/graf`) with its research, and an earlier graph trial. Both are in git history. Do not rebuild them unless the owner asks.

## Decisions made

- **Backend: Python with FastAPI.** Python was chosen for its libraries (e.g. SymPy for checking that answers are mathematically equivalent, PyMuPDF for working with the test PDFs) and because the analysis code is already Python.
- **Frontend: a React + TypeScript app** that talks to the backend over HTTP. Not Next.js: the owner prefers the clear split where all frontend code runs in the browser and all backend code runs on the server.

- **Tooling: Vite** for the frontend build and **uv** for Python dependencies.
- **Styling: Tailwind CSS** (v4, through its Vite plugin; no config file). Components carry utility classes; the only stylesheet is `frontend/src/index.css`, which holds the design tokens (`@theme`: the palette, a 4 px spacing step, radii) and the base font.

- **Database for students and generated problems: Supabase (Postgres)**, decided 28 November 2026. The backend connects directly with `DATABASE_URL` from `backend/.env` (not in git; shape in `backend/.env.example`). The tables keep row level security on with no policies, so Supabase's public API cannot reach them. The analysis viewer's problem database stays local SQLite.

- **Target exam: April 2027** (decided 5 December 2026). CERMAT's „Úprava Specifikací požadavků k jednotné zkoušce pro školní rok 2026/2027“ narrows the four-year M9 scope (p. 3): factoring with (a ± b)² and a² − b², the square-root rules for a fraction and a product, cylinder volume and surface, word problems on the sphere, and the tangent, circumscribed-circle and Thales constructions are removed; NSN/NSD only for two numbers. The generator, its map and its checks follow the 2027 scope; the analysis of the 2022–2026 tests stays as it is. The generator's plan is `analysis/generator_design.md`; its §6 steps 0–4 are built (see `analysis/generator_flow.md`).

Suggested but **not decided** (confirm with the owner before adopting): KaTeX for rendering math, where to host, Supabase Auth for student accounts.

## Repository layout

Exists now:

- `References/` holds the official CERMAT test booklets and answer keys (PDFs) plus CERMAT's requirements specification for the math exam. These are the primary evidence for the analysis.
- `analysis/` holds the findings derived from those PDFs and from official CERMAT publications (written October 2026): `01_baseline_M9.md` is the baseline for the 9th-grade math test, `02_katalog_uloh.md` lists every task of the 20 tests with CERMAT's success rates, `03_ucivo_M9.md` says per topic what a student must know, how it is tested and which tasks show it (it links to the screenshots in `backend/data/screenshots/`), `05_obrazky_M9.md` says which tasks have a figure, of what kind and when (written 30 November 2026), `04_strom_M9.md` arranges the same curriculum as a tree in learning order: 7 areas, 23 topics, 157 skills, each with its prerequisites, how often it is needed, the points that depend on it, the success rate and its hardest items. It is generated from three JSON files in `data/`: `m9_topic_tree.json` (the tree), `m9_item_skills.json` (for every scored item of the 20 tests, the skills it needs, main one first) and `m9_item_skills_older.json` (the same for 2019 A, 2021 A and 2021 B from `References/Matematika_starsi/`, a check that counts in no statistic). Those files are changed only through `topic_tree.py`, a console editor that validates, saves and rebuilds that view (`uv run --project backend python analysis/topic_tree.py --help`). Priorities are computed from the assignment, not stored; a skill no item needs is specification-only. The assignment comes from solving every item from its page image and checking the result against the official key (`graph_design_spec.md`); which skills an item needs is one solver's judgement. `data/` has the catalog and statistics as TSV/CSV, and `build_catalog.py` regenerates the catalog and summary numbers. Extend these rather than starting over; the 2024 tests follow a different design from the other years (see the baseline, section 3).

Layout the code follows:

```
backend/
  core/      the tools themselves: plain Python, no web code
  api/       FastAPI endpoints that only call into core/
  tests/     tests for core/
frontend/    React + TypeScript pages that only call the API
```

The analysis viewer: two pages for browsing the M9 analysis, built as analysis tooling, not as part of the platform. Present and describe them that way (in Czech: „prohlížeč analýzy“). They follow the same code organization as future tools.

Problem database (October 2026), working end to end for M9 2022–2026 only:

- `backend/core/booklet.py` finds and crops each task in a booklet PDF, `answer_key.py` does the same for each task's rows (solution and scoring notes) in the official key PDF, `catalog.py` reads `analysis/data`, `topic_tree.py` reads the tree and the item–skill assignment kept there (see "Curriculum tree page" below), `problem_db.py` has `build_database`, `search_problems`, `filter_options`.
- The database stores the tree (`skills`), its prerequisite links (`skill_requires`) and the skills of every item (`problem_skills`); `search_problems(skills=[...])` takes a skill, topic or area id, and every problem comes back with its skills per item and with `skill_graph`: those skills plus everything they rest on, directly or not, each with its direct prerequisites.
- `backend/api/problems.py` exposes `GET /api/problems` and `GET /api/problems/filters`; `main.py` mounts it and serves the images under `/api/screenshots/`. `create_app(data_dir)` lets tests point it at a temporary database.
- `backend/tests/` builds the database from the real booklets once per run (about 6 s) and tests core and API against it.
- `frontend/src/features/problem-database/` is the page: a filter bar with one dropdown menu per filter on top, where the „Téma“ menu is the curriculum tree (areas, topics that open to their skills; it replaced the 19 catalog tags in the page, the API still accepts `tags`), a compact result list on the left (the row above it holds the count, the filters in use and the sort order; the next page loads by itself as the end of the list comes near) and the selected problem with its skills, each once with the items that need it (click one to filter by it), under it its screenshot, its solution (opened by a button) and last the graph of those skills with all their prerequisites (`components/ProblemSkillGraph.tsx`; the problem's own skills in the accent colour, a box links to the skill in the tree), on the right. The window never scrolls as a whole; arrow keys step through the list; below 640 px the list and the detail take turns. The search and the shown problem are kept in the address (`/ulohy?skills=VZT.PROC&years=2025&problem=M9-2025-B-15`, same parameter names as the API; `address.ts`). In development Vite proxies `/api` to FastAPI on port 8000, so there is no CORS setup.
- SQLite is used locally for this viewer.

Problem generator and problem bank (first tool, started 28 November 2026, branch `quiz-generator`; restructured 5 December 2026 at the owner's request). The generator writes problems into a **problem bank** in the hosted database; it does not make quiz sets. A quiz is a list of problems, either drawn from the bank or generated by the AI on the spot (the owner wants to try both). Next step: the full baseline evaluation run, then variants one at a time against it (plan §6 step 5). The generation flow as built, what has been measured and the known gaps are in `analysis/generator_flow.md`; keep it in step with `backend/core/generator/`. `analysis/generator_research.md` is the earlier proposal the ideas come from.

- `analysis/data/m9_mapa.md` is the short map of what the exam tests: the format and 26 topics with ids, within CERMAT's specification. It is kept short on purpose: no per-skill detail. The AI works out what to understand and the typical mistakes itself.
- `backend/core/generator/` (a package since 5 December 2026; the flow is in `analysis/generator_flow.md`):
  - `baseline.py` (`generate_problems`): gives Claude the map and a topic and gets back problems, each with a hint, a one-sentence explanation and a worked solution; one call writes them all.
  - `pipeline.py`: the bank's generator. It writes with the baseline, then checks every problem: `checks/code.py` and `checks/maths.py` (SymPy, no-calculator numbers, style), `checks/solve.py` (blind solve), `checks/scope.py` (2027 scope sheet), `checks/copy.py` (against the real tasks, and repeats against the bank). Then it decides: ok, one rewrite (`prompts/rewrite.md`), review or rejected. Students get only 'ok' problems.
  - `trace.py` records every step in the `gen_*` tables (`db/005_gen_trace.sql`).
  - `evaluate.py` measures a variant on a fixed test set; results go to `analysis/generator_eval/`.
  - Prompts are files in `generator/prompts/`.
  - Every AI call goes through `ai.claude_cli`, which runs the `claude` command line signed in with the owner's plan, from an empty directory with no settings, MCP servers or slash commands (otherwise it loads this file and the memory into every call). Serving students will need an API key.
  - The writer never sees real tasks, the skills or the checks' rules.
  - `backend/try_gen.py`: `run`, `show`, `replay`, `eval`.
  - The test fixtures under `backend/tests/data/` hold transcriptions of a few real CERMAT tasks (local use only).
- Figures (30 November 2026): about half of the real tasks have one (`analysis/05_obrazky_M9.md`, per task in `analysis/data/m9_figures.tsv`). The AI does not draw: it describes a figure as data (`figure` on a problem: points in cm, bodies with dimensions, graph values; `figures.FIGURE_SCHEMA`). `backend/core/figures/` is a package meant for every place the app will show figures, not only quizzes: `spec` (schema; `normalize`, which puts points meant to lie on a circle or line exactly on it; `emphasize`, which picks out parts of a figure for an explanation), `check` (the figure against its own labels: lengths to scale, angles, right angles, pie percentages, unless marked illustrative), `design` (the render parameters and the design rules), `canvas` (SVG writer; places labels where they hit no line or other label), `plane`, `solids`, `charts`, `text` (running text: `*name*` italic, `**word**` semibold, Czech non-breaking spaces, line wrapping), `layout` (blocks that measure themselves for a width and draw: `Art` (the panels), `Paragraphs`, `Column`, `Beside`, `Frame`), `render` (composes the blocks). As in the tests, a figure is a framed box: its starting text (`text` on the figure: what it shows and what is given; the question stays in the statement) sits beside the drawing when both fit, otherwise above it, and the illustrative note under the drawing; the frame is a convention of the marks (`frame`: 'soft' rounded grey on screens, 'rule' square ink for print, or 'none'). A new part of a figure (a legend, a scale bar) is a new block placed in `render.compose`, not a change to the others. The renderer does not know where a figure is shown: `render(figure, Params(...))` takes only drawing parameters (label size, room, unit px or pt, weight, fonts, `Palette`, `Marks`: `MODERN` for screens, `EXAM` for the printed CERMAT conventions). Whoever shows a figure owns its choice of parameters: the quiz page in its feature, a future course in its own code, a future PDF exporter with `Params(unit='pt', marks=EXAM, palette=PAPER, …)`. Every size and colour follows from the parameters by the rules written out in `design.py` (sizes in em, spacing in quarter-em steps, exactly three line weights 1 : 0.8 : 0.5, marks such as right angles and angle arcs growing with the figure within em limits and never over a third of their side; fluid scale: a figure fills its room between 0.5 and 1.25 of its ideal size while its labels change only by the scale^0.35 within 0.86–1.12 of the page's text; panels of a several-panel figure wrap into rows instead of shrinking, and chart legends move under the chart when narrow); do not add per-figure or per-place styling to the renderer. The generator sends figures that fail the check back to the AI once (`baseline.repair_figures`); what still fails stays on the problem as `figure_issues`. Kinds: geometrie, teleso, sloupcovy-graf, kruhovy-graf, tabulka, ciselna-osa, sit. Not covered: constructions, stacked bar charts. Figures stay data all the way to the page: the database and the quiz API keep and send the data (`db/003_figures.sql`), and the shared `frontend/src/shared/Figure.tsx` measures the font size and room of its place and sends those with the page's look (`shared/figureLook.ts`: the app's font and theme tokens by default; a feature passes what it wants different, e.g. the quiz's `textScale`) to `POST /api/figures/render` (`backend/api/figures.py`), again when the room changes; nothing is scaled.
- `backend/core/db.py`: the connection (`DATABASE_URL`) and the migrations `backend/db/*.sql`, shared by the tools. `001_quiz.sql`: topics, problems, solutions (their own table, linked to the problem), students, attempts, the `topic_progress` view; `004_bank.sql`: `problems.origin`, `quizzes`, `quiz_problems`, `attempts.quiz_id`; `005_gen_trace.sql`: the generator's trace tables, `problems.status` and `problems.run_id`.
- `backend/core/problem_bank.py`: stores problems one by one with their solution (`save_problems`), fetches and lists them, counts per topic. `origin` says where a problem was made: `bank` (generated for the bank) or `quiz` (generated with a quiz on the spot). Only `bank` problems are drawn into quizzes from the bank.
- `backend/core/quiz.py`: quizzes of two kinds, `bank` (`from_bank`: the problems the student has tried least first, ties at random) and `generated` (`generate`: the AI writes them now; they are stored with origin `quiz`), plus students, attempts (`answer` checks against the stored answer), progress and the simple answer check. `import_file` loaded the quiz files kept in `backend/data/quizzes/` before the bank existed.
- `backend/try_bank.py`: `migrate`, `generate <topic> --count N` (into the bank), `bank [topic]`, `practice <topic> --student NAME [--generate]`, `progress --student NAME`, `import-files`.
- The database tests run against a throwaway local Postgres started by the dev dependency `pixeltable-pgserver` (fixtures `pg_server`, `pg_url` in `tests/conftest.py`); no Supabase is needed for tests.
- The bank page: `backend/api/problem_bank.py` (`/api/bank/...`: topics with counts, problems of a topic, `POST /generate`, which waits for the AI and returns the new problems) and `frontend/src/features/problem-bank/` at `/banka` („Banka úloh“ in the sidebar): a bar with the topic (and how many bank problems it has), how many to generate and „Vygenerovat do banky“ (the page stays usable while it runs); the topic's problems newest first on the left, marked when the figure check still failed (`problems.figure_issues`); on the right the problem as the student sees it, then the answer, hint, short explanation, worked solution, figure issues, topics, model and date, all open for review. Topic and problem are in the address (`/banka?topic=procenta&problem=<uuid>`). Editing, deleting and rating problems are not built.
- `backend/api/quiz.py` (`/api/quiz/...`; everything but the topic list needs the database and answers 503 without it) and the page `frontend/src/features/quiz/` at `/kviz`: the bar makes a quiz on a topic „Z banky (N úloh)“ or „Vygenerovat“; the page shows it one problem at a time, like ChatGPT's quizzes:
  - choice options with an explanation of each, and a hint on request;
  - after answering, the short explanation and the worked solution on request;
  - a summary at the end.
  - A problem whose figure has a starting text shows the box first and the question under it, as in the tests; problem texts use the figures' markup (`*ABC*`, `**slovo**`), shown by `shared/RichText.tsx`.
- The open quiz and its problem are in the address (`/kviz?quiz=<uuid>&q=2`). Answers are recorded per student when a name is given.

Curriculum tree page (October 2026), cross-referenced with the problem database:

- `backend/core/topic_tree.py` also holds the numbers the tree is read by (`statistics`: priority, tests, points, success, hardest items; moved there from the console editor, which now imports them) and `tree_view(analysis_data_dir)`, which returns every area, topic and skill in learning order with those numbers and, for a skill, the items that need it with the id of their problem.
- `backend/api/topic_tree.py` exposes `GET /api/topic-tree`. It reads `analysis/data` on every request (about 10 ms), so an edit made with the console editor shows on reload. The problem database is a snapshot: **after editing the tree or the assignment, rebuild it** (`try_problem_db.py build`), or the tree's links lead to stale results. `backend/tests/test_topic_tree.py` checks that every node's problem count equals what the database finds for its id.
- `frontend/src/features/topic-tree/` is the page at `/strom`: a filter bar (search, priority and kind of skill as dropdown menus like the problem database's, „Jen související“; the switch between tree and graph at its right end), the tree on the left (arrow keys move, left/right close and open) and the selected node on the right with its numbers and the graph of its prerequisites. The selected node is in the address (`/strom?node=VZT.NEZ.obraceni`). It replaced an older static HTML view of the tree, which was deleted on 25 October 2026.
- The same page has a second view, switched by „Strom | Graf“ in the bar (`/strom?node=…&view=graf`): the graph of all prerequisite links in place of the tree pane (`components/SkillGraph.tsx`). A skill's column is the length of the longest chain of prerequisites before it; skills no link joins form separate groups, one under another; the skills without any link are listed below by area. Selecting a skill draws its whole chain in the accent colour, the filters grey skills out without moving them, „Jen související“ hides the rest, arrow keys move between boxes, and the detail pane lists „Potřebuje“ and „Navazuje“ instead of the small graph. The layout is our own code (`shared/graphLayout.ts`, also used by the problem database for a problem's graph; no library; dagre was tried and was no clearer), deterministic, worked out once per load.
- The cross-references: in the tree, every node has „Zobrazit N úloh v databázi úloh“ and every item of a skill opens its task in the database filtered by that skill; in the database, every skill of a problem has „ve stromu“. Tasks of the tests before 2022 are not in the database and are plain text in the tree.

Commands, all from the repository root (Python dependencies are managed with uv: `backend/pyproject.toml`, `backend/uv.lock`, Python 3.13 in `backend/.venv`):

```bash
uv run --project backend python backend/try_problem_db.py build   # writes backend/data/ (SQLite + 640 images: each task and its solution, not in git)
uv run --project backend pytest backend/tests
uv run --project backend uvicorn backend.api.main:app --reload    # API on :8000
npm --prefix frontend install                                      # once
npm --prefix frontend run dev                                      # page on :5173
npm --prefix frontend run build && npm --prefix frontend run lint
```

Before 1 October 2026 the repository held scaffolding generated by another AI tool (folders `scripts/`, `docs/`, `output/`, earlier versions of `backend/` and `frontend/`, and `GEMINI.md`). It was judged low quality and deleted. Do not restore it from git history, build on it, or cite its conclusions. The current `readme.md` is the owner's own.

## Code organization

The owner plans a large project and wants every tool kept as an isolated, neatly organized feature. Each tool gets one module or folder per layer, under the same name, and nothing of it leaks into shared files:

```
backend/core/<tool>.py            logic (plus helper modules it needs)
backend/api/<tool>.py             an APIRouter built by create_router(...); main.py only includes it
backend/tests/test_<tool>*.py
frontend/src/features/<tool>/     index.ts (the only file imported from outside), <Tool>Page.tsx,
                                  api.ts, types.ts, a use<Tool>.ts state hook, components/
frontend/src/shared/              code used by more than one feature (http.ts, routes.ts, controls.ts, graphLayout.ts, Figure.tsx, figureLook.ts, RichText.tsx,
                                  Dropdown.tsx, CheckOption.tsx, Section.tsx, Loading.tsx, icons.tsx,
                                  SidebarButton.tsx, sidebar.ts)
```

- `frontend/src/App.tsx` and `backend/api/main.py` are shells that only mount features. Do not put feature code in them. The shell's other pieces are `frontend/src/Sidebar.tsx` (`WithSidebar`: the navigation around every page) and `ThemeSwitch.tsx` (light or dark theme, in the sidebar).
- A feature never imports from another feature's folder; code two features need moves to `shared/` (frontend) or its own `core/` module (backend).
- Styling is Tailwind utility classes in the component itself. A class list used more than once becomes a constant in that file, or a small component; the ones every page uses (button, input, link, message, focus ring) are in `shared/controls.ts`. Use only the colours defined in `index.css` (Tailwind's default palette is switched off), and do not add feature stylesheets.
- Pages are routed with React Router (`BrowserRouter` and `Routes` in `App.tsx`; the links to the pages are in `Sidebar.tsx`). Each page has a Czech address (`/strom`, `/ulohy`) defined in `shared/routes.ts`; a page links to another only through the address builders there (`treeUrl`, `problemsUrl`). State another page or a reload must be able to restore (the selected node, the search and the shown problem) lives in the address, not only in component state.

## Interface design

**Read `frontend/DESIGN.md` before any UI work.** It is the design guide: what the owner wants and has rejected, the tokens (colours for both themes, the four text sizes, spacing, corners, shadows, layers), the page anatomy (sidebar, bar, panes, detail pane), the shared controls and patterns, the responsive, dark-theme, interaction and wording rules, and a checklist for finishing UI work. Keep it in step with the code, and update it whenever the owner decides something new about the interface.

The rules that matter most:

- The owner rejects generic AI-looking interfaces (gradients, purple, letter-spaced or uppercase labels, decorative cards and icons, animations) and long scrolling pages. The model is the ChatGPT web interface: plain, calm, soft greys, pills, rounded rows.
- Controls the user needs repeatedly stay visible: a fixed bar plus panes that scroll on their own; the window never scrolls.
- Every colour is a token from `index.css` (light and dark themes); shared class names are in `shared/controls.ts`, shared components in `shared/`. No fixed colours, no ad-hoc text sizes.
- Every number has its label beside it, related things sit in a section under a heading, weight shows level and never importance, and nothing moves, overflows or wraps into more than two rows when the window changes.
- For a new page or a real redesign, show the owner a mockup before building; when unsure, offer variants on real data.

## How to build tools

- **Logic first, web last.** Write each tool as plain Python functions in `backend/core/`, with defined inputs and outputs. Try them from a small throwaway script on real data before anything else. The function is the product; the script is not.
- Nothing in `core/` may know it is part of a website (no FastAPI imports, no request objects). This keeps tools testable and lets one tool call another directly.
- Once the behaviour is settled, add tests, then wrap the function in a thin API endpoint, then build the page that calls it.
- One tool at a time, as a thin slice through data → API → page, working end to end on real data before it is polished. One feature per git branch.
- If a tool idea does not work at the script stage, stop there; do not build an endpoint and page for it.
- Do not add accounts, payments, deployment setup or other platform features until a tool needs them.

## How to work here

- Every claim about CERMAT tests must be checked against the official PDFs or official CERMAT publications, and should say which tests it was verified on. Do not fill gaps with plausible-sounding guesses.
- The tests are in Czech; keep Czech terminology and wording exact when describing or reproducing tasks.
- Do not introduce product features, tools or infrastructure the owner has not asked for. Beyond the decisions listed above, the product shape waits for the analysis and the preparation research.
- The test booklets are marked "Předmětem autorských práv Centra pro zjišťování výsledků vzdělávání". Using them privately for analysis and development is fine; whether CERMAT's tasks or screenshots of them can be shown on a public site is unresolved and must be raised before anything is published.
