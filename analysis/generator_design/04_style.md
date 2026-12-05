# 04 – CERMAT's style, measured, and how to reproduce it without copying

Research for the problem generator (`backend/core/generator.py`). Scope: the 20 M9 tests 2022–2026 in the
repository. "Std" = the 16 tests of 2022, 2023, 2025, 2026 (the design to model, `analysis/01_baseline_M9.md` §3);
2024 is reported separately where it differs. Nothing in this file is meant to be shown to the writer model
except the draft in §9.2, which contains no task content.

## 0. Data and method

| Source | Used for |
|---|---|
| `backend/data/problems.sqlite`, table `problems` (320 tasks; `text` non-empty for 288 — 2024 A and B are image-only) | format, points, position, success, statement text, MC/PR/AN keys |
| `problem_skills` + `skills` | tree topic of a task = the topic (first two id segments, e.g. `VZT.PROC`) of the main skill (`position = 0`) that most items of the task share; ties → first item |
| `analysis/data/m9_task_catalog.tsv` | catalog tags (19, closer to the map's 26 topic ids), sub-item point patterns (`subpoints`), task descriptions |
| `analysis/data/m9_figures.tsv` | figure kind per task |
| `analysis/data/m9_item_stats_2022_2026.csv` | per-item success, MC option distributions (`distribution_pct`) |
| `analysis/data/m9_item_solutions.json` | worked solutions (final values; reading of distractors) |

Scripts (all read-only; temporary, not kept in the repository):
`style1.py` (formats, positions, topics, výchozí text), `ngrams.py` (2–8-gram counts), `phrases.py`
(phrase inventory, imperatives, question openers), `nums.py` (lengths, numbers, answers), `contexts.py`
(keyword contexts, abandoned as too noisy) and `ctx_manual.py` (manual context classification), `mc.py`
(MC/PR/AN keys, option order, distributions; dumps `mc.json`), `fig_grad.py` (figures per topic, sub-item gradient).
Run with `python3 -I <script>` from any folder.

Known limits of the text: the PDF extraction flattens fractions ("11 5 −11 6" for 11/5 − 11/6), appends figure
labels to the end of the text, and renders variables as math-italic Unicode. So word counts include option
texts and figure labels, and number statistics for the computational formats (OP, OV+OP) are unreliable; the
word-problem formats (OV applied, MC, AN, PR) are fine.

## 1. Format mix

### 1.1 Overall (`style1.py`, `select format, count(*), sum(points) from problems group by format`)

| Format | Std: tasks (per test) | Std points per test | Points per task (std) | Items per task (std) | 2024 points per test |
|---|---|---|---|---|---|
| OV (open, result only) | 96 (6) | 17.0 | 1:19, 2:11, 3:33, 4:33 | 1:24, 2:35, 3:36, 4:1 | 15 |
| OV+OP (open, last part worked) | 28 (1.75) | 6.7 | 4:23, 3:5 | 3:23, 2:5 | 4 |
| OP (open, fully worked) | 20 (1.25) | 5.0 | 4:20 | 2:20 | 8 |
| K (construction) | 32 (2) | 5.3 | 3:21, 2:11 | 1 | 6 |
| AN (3 statements A/N) | 16 (1) | 4.0 | 4 | 3 | 3 |
| MC (choice of 5) | 48 (3) | 6.0 | 2 | 1 | 8 |
| PR (match 3 to 6) | 16 (1) | 6.0 | 6 | 3 | 6 |

Sub-item point patterns (catalog `subpoints`, std): OV+OP `1+1+2` 23, `1+2` 5; OV `1+1+2` 23, `1+2` 16,
`1+1` 11, `1+1+1` 9, `2+2` 4, `1+2+1` 4, `2+1` 3. **The 2-point item is the last one** in 71 of the 78
multi-item OV/OV+OP tasks that have one (exceptions: `1+2+1` 4, `2+1` 3).

### 1.2 Position → format, points, success (std; success = regular terms A/B only)

| Task | Format (16 tests) | Points | Items | Success | Main tree topics |
|---|---|---|---|---|---|
| 1 | OV 16 | 1 (15×), 3 | 1 | 54 % | POC.VYR 6, POC.JED 3 |
| 2 | OV 11, OV+OP 5 | 1–4 | mostly 2 | 43 % | POC.ZLOM 5, POC.VYR 4 |
| 3 | OV+OP 12, OP 4 | 4 (13×), 3 | 2–3 | 62 % | POC.ZLOM 10, ALG.VYR 5 |
| 4 | OV+OP 11, OP 5 | 4 | 3 / 2 | 49 % | ALG.VYR 11, ALG.ROV 5 |
| 5 | OP 11, OV 5 | 4 (13×) | 2 | 48 % | ALG.ROV 11 |
| 6 | OV | 2–4 | 3 (9×), 2 | 26 % | VZT.SLOV 5, VZT.CAST 3 |
| 7 | OV | 3 (11×), 4 | 2–3 | 33 % | VZT.POM 3, mixed |
| 8 | OV | 3 (10×), 4 | 2 (11×) | 29 % | GEO.ROV 7 |
| 9, 10 | K | 3 / 2 | 1 | 39 %, 28 % | KON.VLAST |
| 11 | AN | 4 | 3 | 61 % (per statement) | DAT.GRAF 6 |
| 12–14 | MC | 2 | 1 | 41, 37, 36 % | GEO.TEL 17, VZT.SLOV 9, GEO.UHLY 5 |
| 15 | PR | 6 | 3 | 44 % | VZT.PROC 15 |
| 16 | OV | 4 (1+1+2) | 3 | 10 % | ZAK.RADA 12 |

2024 differs only in the closed block: 11–14 MC, 15 AN (3 points), 16 PR; tasks 6–8 always 4 points.
Position, not topic, predicts format; within a task the later items are harder (§2.3).

### 1.3 Topic → format (std)

By tree topic of the task's main skill (`style1.py`, task level; points per test in brackets):

| Tree topic | Tasks | Format mix | Positions |
|---|---|---|---|
| ALG.ROV (4.0) | 16 | OP 16 | 4–5 |
| ALG.VYR (4.0) | 16 | OV+OP 16 | 3–4 |
| POC.ZLOM (3.6) | 16 | OV+OP 10, OP 4, OV 2 | 1–3 |
| POC.VYR (1.1) | 11 | OV 9, OV+OP 2 | 1–3 |
| POC.JED, POC.DEL | 5, 3 | OV only | 1–2, 6 |
| VZT.PROC (6.6) | 20 | PR 15, OV 4, MC 1 | 15, 7–8 |
| VZT.SLOV (3.8) | 21 | OV 11, MC 9, PR 1 | 5–8, 12–14, 16 |
| VZT.POM (2.2) | 14 | OV 11, MC 2, AN 1 | 1–13 |
| VZT.NEZ (1.9) | 10 | OV 7, AN 2, MC 1 | 1–12 |
| VZT.CAST (1.6) | 10 | OV 6, MC 3, AN 1 | 1–14 |
| DAT.GRAF (1.6) | 7 | AN 6, MC 1 | 11, 14 |
| DAT.PRUM (1.0) | 5 | OV 2, MC 2, AN 1 | 7, 11, 14 |
| GEO.TEL (3.1) | 22 | MC 17, OV 3, AN 2 | 12–14 |
| GEO.ROV (2.6) | 14 | OV 11, MC 2, AN 1 | 6–8 |
| GEO.UHLY (1.2) | 8 | MC 5, OV 3 | 7–8, 12–14 |
| GEO.PYT, GEO.KRUH | 3, 3 | MC/OV | 7, 12–13 |
| KON.* (6.5) | 38 | K 32, OV/AN/MC 6 | 9–10 |
| ZAK.RADA, ZAK.USUDEK | 12, 2 | OV only | 16 |

By catalog tag (task counted once per tag; closer to the map's topic ids, so this is the table the code should
sample from):

| Tag | n | Format mix |
|---|---|---|
| N-ZLOM | 38 | OV 34 %, OV+OP 32 %, OP 11 %, MC 13 %, PR 8 %, AN 3 % |
| P-PROC | 30 | PR 53 %, OV 27 %, MC 13 %, AN 7 % |
| G-TEL | 27 | MC 67 %, OV 22 %, AN 7 %, PR 4 % |
| P-POM | 22 | OV 77 %, AN 14 %, MC 9 % |
| A-SLOV | 22 | OV 68 %, MC 32 % |
| G-ROV | 18 | OV 83 %, MC 11 %, AN 6 % |
| N-ARIT | 16 | OV 62 %, OV+OP 38 % |
| A-VYR / A-ROV / A-SOU | 16 / 16 / 4 | OV+OP 100 % / OP 100 % / OP 100 % |
| D-GRAF | 16 | AN 56 %, OV 25 %, MC 19 % |
| X-NEST | 16 | OV 100 % (always 1+1+2) |
| G-UHLY | 14 | MC 71 %, OV 21 %, AN 7 % |
| G-PYT | 11 | OV 45 %, MC 45 %, AN 9 % |
| N-JED | 9 | OV 89 %, AN 11 % |
| G-KRUH | 9 | MC 56 %, OV 44 % |
| N-DEL | 6 | OV 67 %, MC 33 % |
| G-SOUM | 4 | K 50 %, OV 25 %, AN 25 % |
| G-KON | 32 | K 100 % |

## 2. Task structure

### 2.1 Výchozí text (`style1.py`)

177 of 256 std tasks (69 %) open with a box headed `VÝCHOZÍ TEXT … K ÚLOZE n` and closed by `(CZVV)`.

| Format | With výchozí text |
|---|---|
| MC | 48/48 (100 %) |
| K | 32/32 (100 %) |
| AN | 15/16 (94 %) |
| OV | 77/96 (80 %; the exceptions are the warm-ups at 1–2 and some task-5 items) |
| PR | 5/16 (31 %; otherwise each of 15.1–15.3 carries its own mini-situation) |
| OV+OP, OP | 0 |

Header variants: `VÝCHOZÍ TEXT A OBRÁZEK` 103, `VÝCHOZÍ TEXT` 53, `… A GRAF` 12, `… A TABULKA` 4,
`… A OBRÁZKY` 3, `… A TABULKY` 1, `… A DIAGRAM` 1. One shared text for two tasks (`K ÚLOHÁM 13–14`) occurs once
(2022 D). The výchozí text has a median of **2 sentences** and **32 words** (OV, AN) or **24 words** (MC); it states
the situation and given data, the question part adds a condition.

### 2.2 Sub-items

153 of 256 std tasks (60 %) have sub-items. OV: 1 item 25 %, 2 items 36 %, 3 items 38 %. AN and PR always 3,
OP always 2, OV+OP 3 (82 %) or 2. A sub-item of an OV applied task is short: **median 12 words per sub-item**
(`nums.py`), often adding one new fact ("6.3 Ve stánku dnes prodali …").

### 2.3 Graduated difficulty (`fig_grad.py`)

36 multi-item OV tasks in regular std terms: first item median success **34 %**, last item **17 %**; the last
item is harder than the first in 28 of 36, and success falls monotonically in 23 of 36. AN statements: median 58 %
(33–75 %); PR items median 43 % (12–80 %).

## 3. Standard phrases

### 3.1 n-gram analysis (`ngrams.py`, 288 tasks with text, numbers → `#`)

The longest frequent n-grams are all fixed instructions, i.e. the house formulae. In descending frequency:

| Phrase (exact) | Tasks | Formats |
|---|---|---|
| „V záznamovém archu obtáhněte celou konstrukci propisovací tužkou (čáry i písmena).“ | 33 (29 with the bracket) | K |
| „V záznamovém archu uveďte celý postup řešení.“ (incl. „… uveďte v obou částech úlohy celý postup řešení“, „… v úloze 2.2 …“) | 41 | OP, OV+OP |
| „V rovině leží …“ | 41 | K 34, MC 6 (angle tasks) |
| „označte je písmeny a …“ | 27 | K |
| „Rozhodněte o každém z následujících tvrzení (n.1–n.3), zda je pravdivé (A), či nikoli (N).“ | 18 (all AN) | AN |
| „Přiřaďte ke každé úloze (n.1–n.3) odpovídající výsledek (A–F).“ | 18 (all PR) | PR |
| „… a výsledek zapište zlomkem v základním tvaru“ | 22 | OV+OP 13, OP 6, OV 3 |
| „Najděte všechna řešení.“ | 18 | K 16, OV 2 |
| „(viz obrázek)“ | 19 | OV 10, MC 7 |

### 3.2 Phrase inventory (`phrases.py`; % of the 288 tasks with text)

| Phrase | Tasks | Where |
|---|---|---|
| „Vypočtěte“ | 85 (30 %) | OV 68, OV+OP 13, OP 4; std only (2024 uses „Vypočítejte“, 6) |
| „Vypočtěte v/ve <jednotka>“ („v cm“, „v cm2“, „v metrech“, „ve stupních“, „v litrech“, „v korunách“ …) | 23 | OV — the unit of the answer is part of the instruction |
| „Určete“ (often „Určete, o kolik …“, „Určete, kolik …“, „Určete počet …“) | 37 (13 %) | OV 36 |
| „Sestrojte“ / „narýsujte“ | 36 / 33 | K |
| „Řešte rovnici:“ / „Řešte soustavu rovnic:“ | 18 | OP |
| „Vyjádřete výrazem s proměnnou x …“ / „… označíme x“ | 12 / 12 | OV (applied, tasks 5–8) |
| „Upravte …“, „Zjednodušte“, „Umocněte“, „Rozložte na součin …“, „vytknutím“, „užitím vzorce“ | 14, 9, 6, 3, 7, 2 | OV+OP |
| „(výsledný výraz nesmí obsahovat závorky)“ | 12 | OV+OP |
| „co nejjednodušší tvar“ | 8 | OV+OP |
| „(zkoušku nezapisujte)“ | 11 | OP |
| „Velikosti úhlů neměřte, ale vypočtěte“ (+ „(obrázek je pouze ilustrativní)“ 3, 2024 „ilustrační“ 2) | 11 | MC 10, AN 1 — every angle MC |
| „zaokrouhl…“ („Výsledek je zaokrouhlen na celé cm / desítky cm2“) | 10 | OV 7, MC 3 |
| „jiný / jiná / jiné …“ as the last option | 36 | MC 27, PR 9 |
| option ranges „menší / větší / více / méně než …“ | 22 | MC 14, PR 8 |
| „každý / každá …“, „stejný / stejně …“ | 63, 52 | precision words in situations |
| „chybí“ (missing data in a graph or table) | 11 | AN 5 |

Imperatives used, all tasks: Vypočtěte 85, Určete 37, Sestrojte 36, Řešte 18, Najděte 18, Rozhodněte 18,
Přiřaďte 18, Vyjádřete 14, Upravte 14, Zjednodušte 9, Umocněte 6, Vypočítejte 6 (2024), Rozložte 3,
Roznásobte 2, Zapište 2, others 1. That is a closed list of about 15 verbs.

Question openers (MC, PR and some OV): „Kolik …?“ 32 (+ „kolik“ 8 inside), „Jaký …?“ 19, „O kolik …?“ 19,
„Jaká …?“ 14, „Za kolik …?“ 3, single cases of „Kolikrát“, „Který výraz …“, „Jakou“, „Do jaké“.
MC almost always asks „Jaký/Jaká je <veličina> …?“ (33 of 56) or „Kolik …?“ (12).

Relational language in situations: „o třetinu / čtvrtinu / polovinu / pětinu …“ 23 tasks, „…krát více / méně /
větší“ 23, „o N % více / méně / vyšší / levnější …“ 13, „O kolik procent …“ 10, „Kolikrát …“ 10.

House style details: money is „korun“ in std (2024 „Kč“); decimal comma; spaces in thousands („1 200“); units
attached to options („40 cm3“, „60 pomlázek“, „o 75 míst“ — the noun of the asked quantity is repeated in every
option and in „jiný počet pomlázek“).

## 4. Length (`nums.py`; words of ≥ 2 letters, std; includes option texts and figure labels)

| Format | Whole task median (Q1–Q3) | Výchozí text median | Question part median |
|---|---|---|---|
| OV | 52 (30–75), max 148 | 32 | 21 (≈ 12 per sub-item) |
| OV+OP | 22 (14–26) | – | 22 |
| OP | 13 (6–13) | – | 13 |
| K | 48 (45–52) | 4 | 43 (mostly the fixed instructions) |
| AN | 70 (55–92) | 32 | 36 (3 statements ≈ 10–12 words each) |
| MC | 40 (33–49) | 24 | 13 (question + 5 options) |
| PR | 88 (77–93) | 20 (when present) | 80 (3 mini-situations of 2–3 sentences) |

## 5. Numbers

### 5.1 In statements (std, item numbers removed; `nums.py`)

1 965 numbers. Decimals are rare: only 59 decimal numbers in 33 of 256 tasks, mostly in equations and
expressions (OP 28, OV 13, OV+OP 9, MC 5, AN 4, PR 0). Magnitude, word-problem formats:

| Format | n | ≤ 10 | 11–100 | 101–1 000 | > 1 000 | ints > 10 that are multiples of 5 / 10 |
|---|---|---|---|---|---|---|
| OV | 600 | 66 % | 24 % | 8 % | 1 % | 52 % / 42 % |
| MC | 380 | 26 % | 52 % | 21 % | 2 % | 52 % / 40 % |
| AN | 177 | 42 % | 45 % | 3 % | 10 % | 35 % / 24 % |
| PR | 202 | 20 % | 55 % | 17 % | 8 % | 80 % / 62 % |

Numbers per task (median): OV 5.5, MC 9, AN 9.5, PR 13, K 1.

### 5.2 Answers (`nums.py`, final value of the worked solution in `m9_item_solutions.json`, OV/MC/PR items, std)

| Answer type | OV | MC | PR |
|---|---|---|---|
| integer | 187 (91 %) | 46 | 48 |
| one decimal place | 12 | 1 | 0 |
| two decimal places | 1 | 0 | 0 |
| fraction | 6 | 1 | 0 |

Integer answers (281): ≤ 10 22 %, 11–100 50 %, 101–1 000 22 %, > 1 000 6 %; 4 negative; 55 % of those > 10 are
multiples of 5. Geometry uses integer Pythagorean triples and perfect-square areas; π answers are given as
"zaokrouhleno na celé cm" or as multiples of π (baseline §7). Every intermediate value in the sampled MC
solutions (§7) is an integer or a simple fraction. **"Nice" means: whole numbers everywhere, results under 1 000,
round given data, no calculator step.**

## 6. Situations (contexts)

Keyword matching proved too noisy (`contexts.py`: 32 of 167 unmatched, many false hits), so the 185 applied
tasks (task ≥ 5, OV/MC/AN/PR, all 20 tests) were classified by hand from the catalog descriptions
(`ctx_manual.py`):

| Category | All 185 | Std 149 |
|---|---|---|
| no story: a figure, solid, angle configuration or bare numbers | 37 % | 38 % |
| rule / sequence of figures / game (task 16) | 9 % | 11 % |
| objects and containers (boxes, barrel, pool, mugs, marbles, cubes) | 6 % | 8 % |
| transport and motion (route, train, runners, parking) | 7 % | 8 % |
| statistics in a graph (visits, services, heights) | 8 % | 7 % |
| money: prices, shopping, selling, saving | 10 % | 7 % |
| school, class, sport, clubs, competitions | 6 % | 6 % |
| purely numerical word problem ("o třetinu více" without a story) | 4 % | 4 % |
| land, garden, plan, map | 3 % | 3 % |
| work and output (workers, machines, robots, upload speed) | 4 % | 3 % |
| camp, trip, expedition, event | 3 % | 3 % |
| food, recipe, household consumption | 2 % | 2 % |
| age, people | 1 % | 1 % |

Observations: contexts are everyday, small-scale and concrete (a stall, a car park, a camp, a cyclist), with
named Czech people only occasionally; finance (*úrok*, *daň*) appears only in 2024. Contexts are spread thin:
no category except "no story" exceeds 11 %, and within one test the three MC tasks and the three applied OV
tasks rarely share a category. PR bundles mix 2–3 different mini-contexts in one task.

## 7. MC distractors and typical errors (`mc.py`, `mc.json`)

### 7.1 Form

- Key position (std MC): A 10, B 11, C 12, D 11, **E 4**. E is the key only when E is a number, never when it
  is „jiný …“ (baseline §4 confirms „jiný …“ is never keyed in 20 tests).
- Last option „jiný/jiná/jiné <noun>“ in 27 of 56 MC with text; range options („menší než …“, „větší než …“) in 14.
- Numeric options are **sorted**: ascending 33, descending 5, unordered 1 (of 39 with ≥ 4 numeric options).
  PR options ascending 17 of 18; PR's F is „jiný …“ or „více než …“ in about 15 of 18.
- AN key patterns (20 bundles): A,N,A 5; N,N,A 4; A,A,A 3; N,A,N 3; A,N,N 2; A,A,N 2; N,A,A 1; **never N,N,N**;
  A 34 vs N 26.

### 7.2 How strong the distractors are (48 MC with published distributions)

Median share choosing the key 33 %; the strongest distractor 26 %; wrong options by rank 26 / 18 / 11 / 6 %.
**In 19 of 48 a distractor drew more candidates than the key.** „jiný …“ draws a median 5 % (max 13 %).
In 20 of 48 the weakest option draws under 5 %: one of the four wrong options is usually filler.

### 7.3 What the distractors are (17 MC read with their solutions, 24 distractors explained)

| Error type the distractor encodes | Examples (task: distractor = how it arises; share choosing it) |
|---|---|
| **An intermediate or neighbouring quantity** (stopped early, answered a different quantity, or a given number) | 2023 A 13: 940 = pláště only (30.8 %, above the key), 1 260 = one base forgotten; 2023 C 14: 72 = plášť, 144 = given povrch; 2025 D 12: 27 = only the small cube; 2025 D 13: 8 = first train instead of the difference; 2026 D 14: 60 = the given sum of edges; 2022 C 13: 120 = whole cuboid, 40 = a third of it |
| **A factor 2 or ½ lost** | 2022 B 12: 157 = π·r instead of 2π·r; 2022 C 14: 4 = h : r instead of 2h : r (29.3 %, above the key); 2025 A 12: 600 = wedge not halved (36.5 %, above the key); 2026 A 13: 240 = triangle area without ½ |
| **A wrong element in the formula** | 2026 A 13: 136 = leg used as height, 272 = leg as height and no ½ |
| **Naive reading of a relation / wrong base / wrong proportion** | 2023 B 14: 36 = fifth of the given 180, 45 = quarter of it; 2026 C 12: 90 = direct instead of inverse proportion; 2023 D 12: 60 = "two halves → double the perimeter" (45.1 % vs key 20.2 %); 2026 C 14: 7/20 = ratio of two given counts; 2026 D 12: 170 = price divided naively by 4 |
| **Spatial counting model** | 2025 B 13: 72 = face squares counted instead of cubes (48.1 % vs key 25 %); 2026 B 13: 584, 552, 616 = surface "loses/gains" squares when corner cubes are cut out (the key: unchanged) |
| **Neighbour filler** | 2023 C 12: 11 and 13 around the key 12; angle options in 5° steps around the key |

So the closed formats are built from **the correct path plus 2–3 named wrong paths plus one filler or „jiný“**.
The same holds for PR: in 2025 B 15.2 the naive "o třetinu méně → 33 %" drew 47.8 % against the keyed 50 % (11.5 %)
(baseline §4, §7).

## 8. Figures per topic (`fig_grad.py`, `m9_figures.tsv` joined with the tree topic of the main skill; all 20 tests)

| Tree topic | With figure | Kinds |
|---|---|---|
| GEO.ROV, GEO.UHLY, GEO.KRUH, GEO.PYT, KON.ZAKL, DAT.PRUM | 100 % (20, 11, 4, 4, 5, 5 tasks) | plane figure; solids for Pythagoras in 3D; graph/table for the mean |
| KON.VLAST | 98 % | construction frame 35, plane figure 3, grid 2 |
| GEO.TEL | 88 % (22/25) | solid |
| DAT.GRAF | 88 % (7/8) | graph |
| ZAK.RADA | 85 % (11/13) | sequence of figures |
| VZT.PROC, VZT.SLOV | 28 %, 27 % | graph/table/plane figure |
| VZT.POM | 21 % | number line, scheme, table |
| VZT.NEZ, VZT.CAST, POC.VYR | 15 %, 9 %, 9 % | graph, scheme, number line |
| ALG.*, POC.ZLOM, POC.JED, POC.DEL, ZAK.USUDEK | 0 % | – |

By format: K 40/40, AN 16/20 (11 graphs), MC 41/64 (19 plane, 17 solids), OV 53/116, PR 3/20, OP and OV+OP 0.

## 9. Proposal

### 9.1 Code choices (picked before the writer is called; passed as parameters, not prose)

1. **Format** per topic from the tag table in §1.3 (sample by the shares; allow the caller to fix it). Map ids
   map onto tags almost 1:1 (`zlomky`→N-ZLOM, `procenta`→P-PROC, `telesa`→G-TEL, `umernost`/`pomer`/`meritko`→P-POM,
   `slovni-ulohy`→A-SLOV, `obsahy`/`utvary`→G-ROV, `vyrazy`→A-VYR, `rovnice`→A-ROV, `data`→D-GRAF, `uhly`→G-UHLY,
   `pythagoras`→G-PYT, `kruh`→G-KRUH, `delitelnost`→N-DEL, `jednotky`→N-JED, `soumernost`→G-SOUM, the
   non-standard topic→X-NEST; `cisla`/`mocniny`/`vyrazy-ciselne`→N-ARIT). K is excluded while constructions cannot
   be marked.
2. **Structure** from the format: points and item count from §1.1 (OV: 1/2/3 items at 25/36/38 %, point patterns
   1+1+2, 1+2, 1+1, 1+1+1 by their frequency, the 2-point item last); AN 3 statements, 4 points; MC 1 question, 5
   options, 2 points; PR 3 questions, 6 options, 6 points; OP 2 items × 2; OV+OP 1+1+2.
3. **Výchozí text yes/no** from §2.1 (MC, AN always; OV 80 %; PR 31 %; OP/OV+OP never) and its header word from the
   figure kind (OBRÁZEK / GRAF / TABULKA / DIAGRAM).
4. **Figure yes/no and kind** from §8 per topic.
5. **Context category** drawn from §6 with replacement weighted by share, excluding categories already used in the
   same quiz; "no story" for geometry topics most of the time.
6. **Answer regime**: integer (OV 91 %) unless the format/topic says fraction in základní tvar (N-ZLOM worked items)
   or one decimal place; size band drawn from §5.2.
7. **Closed-format layout done by code, not the AI**: options sorted ascending; key position drawn uniformly
   from A–D (E only when E is numeric, ~8 %); last option „jiný/jiná/jiné + noun of the asked quantity“ in ~50 % of
   MC, a range option in ~25 %, otherwise five numbers; AN key pattern drawn from the observed patterns (never all N);
   PR keys three different letters, F „jiný …“ or „více než …“.
8. **Fixed instruction strings inserted by code** (they are CERMAT's general formulae, not task content): the AN
   and PR instructions, „V záznamovém archu uveďte celý postup řešení.“, „(zkoušku nezapisujte)“, „Vypočtěte a
   výsledek zapište zlomkem v základním tvaru.“, „Velikosti úhlů neměřte, ale vypočtěte (obrázek je pouze
   ilustrativní).“ for every angle task, „(výsledný výraz nesmí obsahovat závorky)“.
9. **Distractors as data**: the schema asks for each wrong option together with the error that produces it
   (`error`: one of the types in §7.3) and the value computed along that wrong path; the code places them.

### 9.2 Short style description for the writer (draft, Czech, contains no real task)

```
Piš jako CERMAT v testu M9 (2022–2026):
- Úloha = výchozí text (1–3 krátké věty: situace a dané údaje) a pod ním otázka, která přidá jednu podmínku.
- Podúlohy jdou od jednoho kroku k úloze, kde je třeba sestavit vztah; poslední je nejtěžší.
- Věty jsou věcné a přesné: „každý“, „stejně“, „celkem“, „pouze“; žádné příběhové vatování, žádné emoce.
- Obtížnost nese vztahový jazyk: „o třetinu více než“, „kolikrát větší“, „o kolik procent méně než“.
- Pokyny: „Vypočtěte (v cm, v korunách…)“, „Určete, o kolik…“, „Vyjádřete výrazem s proměnnou x…“;
  otázky „Jaký je…?“, „Kolik…?“, „O kolik…?“. Peníze v korunách, desetinná čárka, mezera v tisících.
- Čísla bez kalkulačky: celá a kulatá zadání, výsledek celé číslo do 1 000 (jinak jednoduchý zlomek
  nebo jedno desetinné místo), mezivýsledky také celé.
- Jednotky se mění uvnitř úlohy bez upozornění (cm a dm², litry a cm³).
- Obrázek je jen ilustrativní; vše potřebné je v textu nebo v popiscích obrázku.
- Situace jsou všední a malé (obchod, cesta, škola, sport, nádoba, pozemek); geometrie bývá bez příběhu.
- Špatné možnosti jsou výsledky typických chyb: mezivýsledek, zapomenutá polovina nebo dvojnásobek,
  záměna prvku ve vzorci, naivní čtení vztahu (špatný základ, přímá místo nepřímé úměrnosti).
```

(11 lines. Phrases quoted in it are general CERMAT formulae occurring in 10–85 tasks each, not task content.)

### 9.3 Automatic style checks after writing

| Check | Rule (from the measurements) |
|---|---|
| length | words per format within roughly Q1–Q3 × 1.3 of §4 (e.g. MC 33–64 incl. options, OV sub-item ≤ 25 words, výchozí text ≤ 3 sentences / ≤ 60 words) |
| imperative and opener | first verb from the closed list of §3.2 (std forms: „Vypočtěte“ not „Vypočítejte“); MC question starts with Jaký/Jaká/Jaké/Kolik/O kolik/Za kolik/Který |
| house style | „korun“ not „Kč“; decimal comma; space as thousands separator; unit noun repeated in every option and in „jiný …“ |
| required formulae | angle task ⇒ „Velikosti úhlů neměřte, ale vypočtěte“; N-ZLOM worked ⇒ „zlomkem v základním tvaru“; OP ⇒ „(zkoušku nezapisujte)“ (inserted by code, so this checks nothing was removed) |
| numbers | statement integers except where the topic is decimals; ≤ 1 decimal place; no number > 10 000 in applied formats; answer integer / simple fraction / one decimal; the answer and every intermediate value recomputed (SymPy) |
| closed formats | 5 (MC) or 6 (PR) distinct options, numeric ones ascending; exactly one option equals the recomputed answer; „jiný …“ is not the key; each distractor's declared wrong path recomputes to its value; no two distractors from the same error; AN: each statement's truth recomputed, pattern not N,N,N |
| graduated sub-items | the last sub-item needs more solution steps than the first (count steps in the worked solution) |
| near-copy guard (uses real tasks, never shown to the writer) | 6-gram overlap with any real task text in `problems.sqlite` after removing the fixed formulae ⇒ reject; same set of ≥ 3 given numbers as a real task of the same tag ⇒ reject; same context category + same answer as a real task of the same tag ⇒ flag for review |

### 9.4 Per-format skeletons (abstract)

- **OV, warm-up (positions 1–2)**: no výchozí text; 1–2 items; „Vypočtěte: <výraz> =“ or one sentence with a unit
  conversion or a one-step situation; 1 point each; result only.
- **OV, applied (positions 5–8)**: výchozí text 2 sentences (~30 words), figure ~50 % (plane figure or solid in
  geometry); 2–3 sub-items of ~12 words, „Vypočtěte v <jednotka> …“ / „Určete, o kolik …“, each may add one fact;
  points 1+1+2 or 1+2; integer answers with a unit.
- **OV, "výraz → rovnice" variant**: výchozí text with a relation („o třetinu více“); n.1 and n.2 „… označíme x.
  Vyjádřete výrazem s proměnnou x …“; n.3 a new condition and „Vypočtěte …“ (2 points).
- **OV, task 16**: výchozí text with a generating rule and the first 2–4 members (figure 85 %); 16.1 a near member,
  16.2 the inverse question („kolikátý obrazec …“), 16.3 the general law or „všechna řešení“; 1+1+2.
- **OV+OP**: no výchozí text, no figure; three items 1+1+2 (fractions: „Vypočtěte a výsledek zapište zlomkem v
  základním tvaru“; expressions: rozložte vytknutím / užitím vzorce, umocněte „(výsledný výraz nesmí obsahovat
  závorky)“, upravte na co nejjednodušší tvar); the last with „V záznamovém archu uveďte celý postup řešení.“
- **OP**: „V záznamovém archu uveďte v obou částech úlohy celý postup řešení (zkoušku nezapisujte).“ + n.1
  „Řešte rovnici:“ (decimals and brackets) + n.2 „Řešte rovnici:“ (fractions) or „Řešte soustavu rovnic:“; 2 × 2 points.
- **AN**: výchozí text (~32 words) usually with a graph, table or figure where something is missing or must be
  derived; fixed instruction; three statements of 10–12 words, each a checkable claim with a number or a comparison
  („… je o … větší než …“, „… je více než …“); 4/2/0 points.
- **MC**: výchozí text (~24 words, 2 sentences; figure in 64 %); one question „Jaký je <veličina> …?“ / „Kolik …?“;
  5 options ascending, each with the unit noun; correct + 2–3 error-path values + filler or „jiný …“/range; 2 points.
- **PR**: optional one-sentence výchozí text; fixed instruction; three independent questions, each a 2–3-sentence
  mini-situation ending „Kolik procent …?“ / „O kolik procent …?“; six options ascending, F „jiný …“ or „více než …“;
  keys distinct; 3 × 2 points.
- **K** (not generated for now): výchozí text „V rovině leží body … a přímka …“; „Sestrojte …, označte je písmeny a
  … narýsujte. Najděte všechna řešení.“; fixed tracing instruction.
