# AGENTS.md

The standing brief the owner gives every coding agent working in this repository (Codex reads this file; Claude Code reads it through `CLAUDE.md`). It is kept in git as a record of how the work is directed. The project itself is introduced in `readme.md`.

## What this project is

A web platform that helps students prepare for the Czech CERMAT entrance exams, using AI. It will have several tools; which ones is decided one at a time.

- **Analysis** (`analysis/`): how the M9 (math after 9th grade) tests are made: question types, curriculum, difficulty, a curriculum tree of 157 skills. First full pass done in October 2026.
- **Analysis viewer** (`/ulohy` problem database, `/strom` curriculum tree): pages for browsing the analysis, not part of the student website. Call them „prohlížeč analýzy“.
- **Problem generator and bank** (`/banka`, `/kviz`): the first real tool. The generator writes problems, checks each one and saves the good ones to a bank; quizzes are drawn from the bank or generated on the spot.

The owner knows React + TypeScript and has not built a full platform before: explain backend and infrastructure choices plainly and keep the setup small.

## Decisions

- **Backend:** Python + FastAPI (SymPy, PyMuPDF, the analysis code is Python). **Frontend:** React + TypeScript with Vite, talking to the API over HTTP; not Next.js. **Tooling:** uv for Python.
- **Styling:** Tailwind CSS v4 (Vite plugin, no config). Design tokens live in `frontend/src/index.css`, the only stylesheet.
- **Database:** Supabase Postgres for students, problems and the generator's trace; the backend connects with `DATABASE_URL` from `backend/.env` (not in git). Tables keep row level security on with no policies. The analysis viewer uses local SQLite.
- **Target exam: April 2027.** CERMAT narrowed the M9 scope for 2026/2027; the generator's map and checks follow it, the analysis of the 2022–2026 tests stays as it is.
- **Maths in the app:** Unicode text with figures as data (`backend/core/figures/`), no KaTeX.
- Not decided yet: hosting, student accounts.

## Where things are

- `References/`: the official CERMAT booklets, keys and specification (PDFs), the primary evidence.
- `analysis/`: the findings (`01_baseline_M9.md` … `05_obrazky_M9.md`) and their data in `analysis/data/`. The tree is `m9_topic_tree.json` with the item–skill assignment; change it only through `analysis/topic_tree.py` (it validates and rebuilds `04_strom_M9.md`). After editing the tree, rebuild the problem database (`try_problem_db.py build`).
- `analysis/generator_overview.md`: the generator in brief (start here). `analysis/generator_flow.md`: what it does today in detail, what was measured, known gaps; keep both in step with the code. `analysis/generator_design.md` and `analysis/generator_design/`: the plan and the research reports (08: diversity, behind the planner).
- `backend/core/`: the tools as plain Python: `problem_db.py` (viewer database), `topic_tree.py`, `figures/` (figure schema, check and SVG renderer; its design rules are in `figures/design.py`), `generator/` (profiles, planner, writer, checks, pipeline, trace, evaluation), `problem_bank.py`, `quiz.py`, `db.py` (+ migrations in `backend/db/`).
- `backend/api/`: thin FastAPI routers over core. `backend/try_*.py`: small scripts to run things by hand.
- `frontend/src/features/<tool>/`: one folder per page; `frontend/src/shared/`: code used by more than one.

```bash
uv run --project backend python backend/try_problem_db.py build   # backend/data/: SQLite + task images (not in git)
uv run --project backend pytest backend/tests                     # DB tests use a throwaway local Postgres
uv run --project backend uvicorn backend.api.main:app --reload    # API on :8000
npm --prefix frontend run dev                                      # page on :5173 (proxies /api)
npm --prefix frontend run build && npm --prefix frontend run lint
uv run --project backend python backend/try_gen.py run procenta --count 3   # generator, trace in memory
```

## Code organization

Every tool is an isolated feature, one module or folder per layer under the same name:

```
backend/core/<tool>.py or <tool>/   logic, no web code (no FastAPI imports)
backend/api/<tool>.py               an APIRouter; main.py only includes it
backend/tests/test_<tool>*.py
frontend/src/features/<tool>/       index.ts (the only file imported from outside), page, api.ts, types.ts, hook, components/
```

- `App.tsx` and `backend/api/main.py` only mount features. A feature never imports from another feature; shared code goes to `frontend/src/shared/` or its own `core/` module.
- Tailwind classes in the component; shared class lists in `shared/controls.ts`; only colours from `index.css`.
- Each page has a Czech address in `shared/routes.ts`. State that a reload must restore lives in the address.

## Interface design

Read `frontend/DESIGN.md` before UI work and update it when the owner decides something new. In short: ChatGPT-like, plain and calm (soft greys, pills); no AI look (gradients, purple, uppercase or letter-spaced labels, decorative cards, animations); a fixed bar with panes that scroll on their own; every number labelled; tokens only. Show a mockup before building a new page.

## How to work here

- Build a tool as plain functions in `core/` first, try it on real data, then tests, API and page. One feature per branch.
- Every claim about CERMAT tests must be checked against the official PDFs or CERMAT publications. No plausible-sounding guesses.
- Keep Czech terminology and task wording exact.
- Generated problems must be new: a real task's mathematical structure in a new situation with new numbers is fine; the same situation, the same numbers or the same distinctive chain of questions is a copy.

## Working alongside other agents

- The owner runs Claude Code and Codex, sometimes at the same time in this same checkout. A file that changes under you is probably another agent's work: check `git status` and file times, treat the change as the current state and do not revert it; re-read a file right before editing it; tell the owner what you found.
- Commit or push only when the owner asks; work on a feature branch and merge into `main` when the owner says so. Do not commit `backend/.env`, `.mcp.json` or `.claude/settings.local.json`.
- Notes that apply to every agent go in this file or the docs it points to, not in an agent's private memory.
- `.claude/worktrees/` holds other branches checked out as git worktrees (excluded from this checkout): `scio-mat` (a separate SCIO test project that must not touch the CERMAT files) and `math-canvas` (the `/platno` canvas). Ignore them unless the owner asks for that work, and then work only inside that worktree.

## Machine notes

- The generator calls the AI through the `claude` command line signed in with the owner's plan (`backend/core/generator/ai.py`), not an API key; any agent can run it, but every run costs the owner's usage. Ask before runs beyond a few problems (an evaluation run is several dollars).
- PDFs: PyMuPDF (`import pymupdf`) reads the CERMAT booklets in `References/`. The 2024 A and B booklets are scans with no text layer.
- Official CERMAT data beyond the PDFs: per-task results for every test since 2017 at data.cermat.cz (Agregované výsledky úloh JPZ, XLSX); all tests back to 2015 at prijimacky.cermat.cz (links to cermat.cz redirect and 404; the same path on prijimacky.cermat.cz or data.cermat.cz works).
- Local tools: `uv` for Python, `npm` for the frontend; dev servers on :8000 (API) and :5173 (page). DB tests start a throwaway local Postgres.
