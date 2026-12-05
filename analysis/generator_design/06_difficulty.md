# 06 Difficulty: how CERMAT handles it, what it means for M9, and how our generator should estimate and measure it

Written 5 December 2026. Research only: no repository file was changed. The helper scripts (`difficulty_stats.py`, `baseline_and_ci.py`) were temporary and are not kept in the repository.

Each section keeps **verified facts** (with a source) apart from **proposals** (ours). Czech quotes are exact, copied from the extracted text of the PDFs.

---

## 1. How CERMAT develops, pretests and assembles tests

### 1.1 Verified from official CERMAT documents

**(a) CERMAT does pretest items, uses anchor items and builds tests to a difficulty structure.** The clearest official statement is an answer to a freedom-of-information request about JPZ, covering ČJL and maths for 4-, 6- and 8-year programmes (CZVV, č. j. C2214/B/2023/Ř/2, 16 June 2023, https://czvv.gov.cz/files/files/CZVV_C2214B2023%C5%982a.pdf):

> „V rámci procesu vytváření testu je využíváno několik nástrojů k udržení srovnatelnosti náročnosti testů. Jedním z nich jsou pilotáže/pretesty jednotlivých testových úloh za použití tzv. „úloh kotvících", které umožňují zasazení úlohy do kontextu populace, na níž jsou testované. Z každého pretestování je následně zpracována položková analýza, ke které se při sestavování testu přihlíží tak, aby struktura testu z hlediska úrovně obtížnosti úloh byla meziročně a mezi jednotlivými testy daného roku srovnatelná."

> „Při sestavování testu se vychází ze specifikace testu, která slouží jako předpis pro to, jaké poměrné zastoupení má daná skupina požadavků (tematický okruh úloh) a úroveň jejich obtížnosti nabývat. […] Pro zařazení úlohy do testu, ale i pro posouzení celého testu, je důležité také odborné kvalitativní posouzení nezávislými externími experty, a to jak z hlediska obsahového, tak z hlediska obtížnosti."

The same letter also says:
- Terms are compared afterwards on candidates who sat both tests („na populaci, která konala oba testy (tj. kombinaci testů A-B; A-D; B-C; C-D)").
- „Velikost statistické chyby vyvážení obtížnosti JPZ napříč uvedenými termíny v letech 2017-2023 nebyla zjišťována."

**(b) The test specification states the difficulty target only in words.** From the *Souhrnná závěrečná zpráva JPZ 2022*, section 5.2 (https://data.cermat.gov.cz/files/files/2022/JPZ/Souhrnna_zaverecna-zprava_JPZ_2022.pdf; already cited in `analysis/01_baseline_M9.md`):
- The test aims at skills „převážně v základní a standardní úrovni obtížnosti. Okrajově jsou zastoupeny nadstandardní úlohy."
- The test needs a „dostatečn[ý] poč[et] úloh v základní úrovni obtížnosti (tzv. úlohy pro minimálního žáka)".
- No numeric target is given: no target mean, no share of items per level.

**(c) Difficulty can be set by pilot data or by expert estimate, and it drives scoring.** From CERMAT's note on scoring dichotomous bundles (maturita site, https://maturita.cermat.cz/files/files/maturita/CJL_bodovani_svazku_dichotomickych_uloh.pdf):

> „Bodování svazků dichotomických úloh v didaktických testech je odvozováno od obtížnosti (určené pilotáží nebo expertním odhadem) a homogenity dílčích úloh."

So CERMAT itself falls back on expert estimates when there is no pilot value.

**(d) Tests "work with the estimated success rate of each item", and there is no numeric pass target.** From a 2025 FOI answer about the maturita, not JPZ (C2437/B/2025/Ř/2, https://czvv.gov.cz/files/files/CZVV_C2437B2025%C5%982.pdf):
- „MŠMT nikdy neukládá Centru […], jakou obtížnost by didaktické testy měly v daném roce mít. Primárním cílem je meziroční srovnatelnost didaktických testů."
- „V rámci pretestací a prevalidací byla obtížnost testu nastavována srovnatelně s předchozími lety. […] Testy se tvoří podle jednotného klíče a pracují s odhadovanou úspěšností jednotlivých úloh."

On procedure, the maturita answer C2518/B/2025/Ř/3 (https://czvv.gov.cz/files/files/CZVV_C2518B2025%C5%983.pdf) names „realizace pilotáží, realizace interní prevalidace Centra a následná prevalidace externími revizory". C2810/B/2025/Ř/2 says the 2025 maths maturita test „prošel předem osmi expertními revizemi" (https://czvv.gov.cz/files/files/CZVV_C2810B2025%C5%982.pdf).

**(e) After the exam, item analysis goes to an ex-post commission, which decides about defects, not difficulty.**
- 2022 report, ch. 10: „V souladu s interními normami CZVV proběhlo zpracování psychometrických parametrů jednotlivých testů." These went to the „ex post validační komise CZVV (tři členové z pětičlenné komise pro daný předmět vždy pocházejí z řad externistů)" and then to the Nezávislá odborná komise MŠMT.
- The published validation protocols record only whether an item is defective, and the remedy. Example: M9 2022 A, „PROTOKOL O KLASIFIKACI ÚLOH A O ROZHODNUTÍ ZAŘADIT ÚLOHU DO KATEGORIE DEFEKTNÍCH ÚLOH", https://prijimacky.cermat.gov.cz/files/files/dokumenty/testova-zadani/4lete-mat/2022/M9A_2022_VALIDACNI_PROTOKOLY.pdf.
- The legend (https://prijimacky.cermat.gov.cz/files/files/dokumenty/testova-zadani/Valida%C4%8Dn%C3%AD_protokoly/Val_kom_protokoly_zkratky.pdf) defines P = předseda, A = analytik, E1–E3 = experti. Categories: A (no defect), B (key changed), C1–C3 (points given to all, to all who answered, or to those who chose a given option).
- The protocols contain no difficulty numbers.

**(f) The published per-item results are the post-hoc difficulty.** The *Agregované výsledky úloh JPZ* (data.cermat.cz) give each item's mean % score, omission rate and option shares. These are what we have in `analysis/data/m9_item_stats_2022_2026.csv`.

### 1.2 Verified from the Ministry's 2025 analysis (secondary source)

The MŠMT analysis of CERMAT's test preparation (summer 2025) is reported by Seznam Zprávy, 8 August 2025 (https://www.seznamzpravy.cz/clanek/kampus-audit-maturit-ulohy-se-meni-od-stolu-a-netestuji-se-283470). According to the article:
- For JPZ maths, only about **65 % of sub-items** across the 8-, 6- and 4-year variants were piloted in advance.
- Final versions are changed after piloting: „Jsou měněny od stolu", „Finální varianty úloh se mění ad hoc".
- „Pilotáže navíc často probíhaly na nestandardních vzorcích, jednalo se o nadprůměrně disponované žáky."
- Pilots run at roughly 35 schools for JPZ.

I could not open the ministry's own PDF: msmt.gov.cz returned only an application shell to automated requests. Treat these numbers as reported, not checked against the primary document.

### 1.3 Expert opinion (not official)

- Martin Chvál (former CERMAT director, member of the oversight council), EDUin, 4 September 2025 (https://www.eduin.cz/clanky/je-dobre-ze-cermat-dela-tezke-testy-ma-ale-prilis-velkou-volnost-rika-expert-na-testologii-a-byvaly-reditel-cermatu/):
  - Pilots serve to find construction flaws and to estimate difficulty.
  - „Cermat ale není vázaný žádným jasným pravidlem obtížnosti".
  - About 300 motivated pupils would be a good pilot sample.
- Hynek Cígler (psychometrician, oversight council), Seznam Zprávy, 18 November 2026 (https://www.seznamzpravy.cz/clanek/320396):
  - „Cermat vyvažování obtížnosti jednotlivých termínů bohužel řádně nezajišťuje".
  - Calls for a much larger item bank, piloted on more children and prepared several years ahead.
  - Says CERMAT reports it lacks the means to do this.
- Press: pilot booklets with surplus items are given to first-year secondary students, usually from autumn to December, and the best items are selected (Eurozprávy, 29 August 2023, https://eurozpravy.cz/magazin/ze-zakulisi-cermatu-jak-se-pripravuji-a-co-testuji-jednotne-prijimacky.u6gx7fk8). No official source found for the grade or the timing.

### 1.4 What this means for the owner's model

The owner's picture (an item bank per topic → pretest on real students → assemble from items of known difficulty) **matches CERMAT's stated method**. CERMAT's own sources add three qualifiers:

1. The pretest population is not the exam population: first-year secondary students, often above average according to MŠMT. Anchor items are what link the two.
2. Not every item is pretested: about 65 % of JPZ maths sub-items, according to MŠMT. Items are also edited after the pilot, and expert estimates fill the gaps.
3. The result is imprecise. Terms are explicitly not equated: there is no published error of balancing, and the director's 2024 statement is cited in the baseline. Our data shows the imprecision too: the same sub-item position varies by SD 8–18 pp across tests (section 2.4).

**Could not be verified:**
- The size of CERMAT's item bank.
- The pilot sample sizes per item.
- The psychometric model used (classical p-values or IRT).
- How anchor items are chosen.
- Any numeric difficulty blueprint (e.g. "x items with p > 0.6").
- Whether the M9 tests specifically were assembled to target means.

---

## 2. What "easy / medium / hard" means in M9: our data

Data: `analysis/data/m9_item_stats_2022_2026.csv`. The unit is the scored sub-item (bundle aggregate rows dropped). `mean_pct_score` is the mean % of the item's points over all candidates, so blanks count as 0. This is inferred from the `n_test_takers` column and from pairs such as 2025 A 16.3 (1,0 %, 52,5 % blank).

Caveats:
- Regular terms (A, B) only: n = 67 000–95 000.
- Replacement terms C/D have 326–792 candidates and a weaker population (mean 29,0 % against 40,8 %), so they must not set bands.
- The 2023 closed items have no `mean_pct_score` in the file (only option shares). The closed-format numbers below therefore come from 2022, 2025 and 2026 (and 2024 where marked).

### 2.1 Overall distribution (regular terms, 271 sub-items, 2022–2026)

| | mean | p10 | p25 | median | p75 | p90 | min | max |
|---|---|---|---|---|---|---|---|---|
| all years | 40,8 | 12,0 | 26,4 | 39,2 | 57,8 | 69,7 | 1,0 | 82,3 |
| without 2024 (217) | 39,4 | 11,1 | 23,4 | 38,2 | 56,0 | 67,3 | 1,0 | 82,3 |

Five-way split (all regular sub-items):

| Success | Count | Share |
|---|---|---|
| < 15 % | 35 | 13 % |
| 15–30 % | 48 | 18 % |
| 30–50 % | 97 | 36 % |
| 50–70 % | 65 | 24 % |
| ≥ 70 % | 26 | 10 % |

No sub-item reaches 85 %. An M9 item that "everyone solves" does not exist: the easiest are around 75–82 %.

### 2.2 Per test (regular terms)

Means range from 31,2 % (2023 A) to 50,2 % (2024 B). Without 2024 they range from 31,2 to 45,2 %. The counts of hard / medium / easy sub-items use the cut-offs < 30 / 30–60 / ≥ 60:

| Test | n | mean | < 30 | 30–60 | ≥ 60 |
|---|---|---|---|---|---|
| 2022 A | 22 | 42,3 | 5 | 14 | 3 |
| 2022 B | 19 | 45,2 | 6 | 6 | 7 |
| 2023 A | 24 | 31,2 | 13 | 9 | 2 |
| 2023 B | 24 | 41,2 | 7 | 12 | 5 |
| 2024 A | 27 | 42,6 | 9 | 10 | 8 |
| 2024 B | 27 | 50,2 | 2 | 16 | 9 |
| 2025 A | 32 | 37,0 | 11 | 15 | 6 |
| 2025 B | 32 | 35,8 | 12 | 15 | 5 |
| 2026 A | 32 | 42,8 | 7 | 18 | 7 |
| 2026 B | 32 | 41,2 | 11 | 12 | 9 |

(2023 A/B counts lack the closed items; see caveat.)

### 2.3 Per format (regular, without 2024)

| Format (catalog code) | n | mean | median | p10–p90 |
|---|---|---|---|---|
| OV: open, result only | 106 | 28,8 | 27,7 | 5–56 |
| K: construction | 16 | 33,4 | 30,8 | 19–64 |
| MC: A–E | 12 | 34,4 | 35,1 | 22–50 |
| PR: matching | 12 | 46,7 | 42,2 | 30–71 |
| OV+OP / OP: open with working | 59 | ≈55 | 56–58 | 37–75 |
| AN: yes/no | 12 | 62,0 | 65,3 | 48–73 |

Closed formats are inflated by guessing. Corrected for guessing, (p − g)/(1 − g), across all regular years: A/N falls from 61 % to 25 % and MC from 42 % to 27 %. **A band must be format-aware.** A 40 % multiple-choice item is about as hard as a 25 % open item.

### 2.4 Per position (regular, without 2024): the skeleton has a difficulty profile

| Task | mean % | blank % | | Task | mean % | blank % |
|---|---|---|---|---|---|---|
| 1 | 56 | 8 | | 9 (constr.) | 39 | 24 |
| 2 | 45 | 11 | | 10 (constr.) | 28 | 33 |
| 3 | 62 | 3 | | 11 (A/N) | 62 | 1 |
| 4 | 47 | 5 | | 12–14 (MC) | 31–36 | 2–3 |
| 5 | 50 | 9 | | 15 (matching) | 47 | 2 |
| 6 | 28 | 26 | | 16 | 12 | 36 |
| 7 | 33 | 20 | | | | |
| 8 | 27 | 30 | | | | |

Sub-items get harder within a task: mean 43 % for the first, 37 % for the second and 30 % for the third (median 19 %).

Even with the format, topic and position fixed, difficulty varies a lot from test to test. The SD of the same sub-item position across 6–8 standard tests is:
- 8–10 pp for tasks 3–5 (computation);
- 14–18 pp for tasks 1, 2, 6.1, 7 and 9.

Examples: 7.1 ranges from 11 to 65 %, 9 from 15 to 72 %. **CERMAT, with expert authors and pilots, does not hit an item's difficulty more closely than about ±15 pp.**

### 2.5 How well does "position alone" predict difficulty? (baseline for any AI estimate)

Method: leave one test out and predict each sub-item's success as the mean of the same position in the other standard regular tests (207 sub-items).

- Pearson 0,67, Spearman 0,64, mean absolute error **12,4 pp**.
- With bands < 30 / 30–60 / ≥ 60: exact band **62 %**, exact or adjacent **99 %**.
- With empirical tertiles (cuts 29,5 / 49,6): exact band **59 %**.

This is the number to beat. Any AI rater that does no better than ~60 % exact-band accuracy adds nothing over "format + position + sub-item order". The literature in section 3 suggests LLMs alone land about there.

### 2.6 Proposed band cut-offs (proposal)

These are on the **CERMAT population scale**: the share of the national cohort of 9th-graders sitting the regular term who would get the item right. Open-item equivalent: closed items are compared after the guessing correction, or by the shifted-logistic model in section 4.

| Band | Success (open-item equivalent) | Share of real M9 sub-items | Typical real examples |
|---|---|---|---|
| **snadná** (easy) | ≥ 50 % | ≈ 34 % | tasks 1, 3, first sub-items of 4–5, A/N 11 |
| **střední** (medium) | 30–50 % | ≈ 36 % | 2, 4–5, MC 12–14, first sub-items of 6–8 |
| **těžká** (hard) | < 30 % | ≈ 31 % | later sub-items of 6–8, constructions in bad years, 16.1 |
| flag *nadstandardní* (inside hard) | < 15 % | ≈ 13 % | 16.2, 16.3, 8.3 |

Why 30 and 50:
- They are almost exactly the empirical tertiles (29,5 / 49,6).
- They give three bands of equal size, which is best for later measurement.
- They read naturally: "most solve it" / "a third to a half" / "under a third".

The alternative 30 / 60 matches the "úlohy pro minimálního žáka" idea better but leaves only 22 % in "easy". Either can work; what matters is to store the **number** (estimated p or logit) and derive the band, so the cut-offs can change later.

Mock-test targets from the same data:
- Test mean 37–43 % (regular-term range without 2024: 31–45).
- Per test, roughly 25–40 % hard, 35–55 % medium and 15–30 % easy sub-items (with 30 / 60 cuts as in the table above).

---

## 3. Literature: how well can an LLM estimate difficulty?

### 3.1 Verified findings

| Study | Domain | Method | Result |
|---|---|---|---|
| Yaneva et al., BEA 2024 shared task, https://aclanthology.org/2024.bea-1.39.pdf | 667 USMLE MCQs | 43 systems, many LLM-based | Best RMSE 0,299 vs dummy (predict the mean) 0,311: „even the best solution outperformed the baseline by only a small margin". Earlier work: 0,225 vs 0,237. |
| Scarlatos et al., SMART, EMNLP 2025, https://arxiv.org/abs/2507.05129 (tables: https://arxiv.org/html/2507.05129v2) | Grade 6 reading short answers (49 items), Java problems (50) | LLM simulated students aligned to IRT abilities by DPO; 1 000 simulated abilities; IRT fit on the responses | SMART PCC 0,65–0,67 (reading), 0,31–0,39 (code). In-context LLM prediction with random examples: PCC 0,12 (reading). With similar-item (kNN) examples: 0,53 (reading), 0,02 (code). "Powerful LLMs do not perform well … without careful calibration." |
| Acquaye et al., "Take Out Your Calculators", https://arxiv.org/abs/2601.09953 | NAEP math MCQ, grades 4/8/12 | LLM role-play of a classroom with named students; IRT on simulated answers | r = 0,75 / 0,76 / 0,82 with real correctness. LLMs are "poor direct judges of problem difficulty". A weaker maths model (Gemma) simulated better than stronger ones. |
| Wang et al., https://arxiv.org/abs/2607.28634 | Reading & Writing test | Direct LLM labels vs fine-tuned encoders | Best LLM QWK 0,578 (GPT-4.1 zero-shot) < ConvBERT 0,625. All LLMs "struggled to label hard items" and tended to call items easy. Item embeddings did not separate difficulty levels. |
| Bezirhan & von Davier, AIME-Con 2026, https://aclanthology.org/2026.aimecon-main.40.pdf | TIMSS grade 4 math: 101 new items, 80 calibrated anchors | LLM **pairwise comparison against calibrated anchors**, fixed-anchor Bradley–Terry | r = 0,48 overall. Inside the anchor range r = 0,37; below it ≈ 0. **Tertile band: 54,5 % exact (chance 33 %), 90,1 % exact-or-adjacent.** Pairwise order correct 66,8 %. The LLM's "slight/moderate/large" labels carried no information about the size of the gap. |
| Kolesnikova et al., https://arxiv.org/abs/2605.18562 | primary math, six domains, online-learning item bank | absolute vs pairwise; zero- vs few-shot with known-difficulty examples; token probabilities | Moderate to strong Spearman. „Pairwise comparison consistently outperformed absolute judgement in the absence of additional refinements". Few-shot examples with known difficulty plus token probabilities brought absolute ratings to moderate–high. |

### 3.2 What this means for a rough band (proposal / interpretation)

- **Direct, unanchored rating** ("is this easy/medium/hard?") is the weakest option. It is close to useless on its own and biased towards "easy", especially for hard items. The last point matters for M9, where a third of the items are hard.
- **Anchored rating**, whether absolute few-shot with calibrated examples or pairwise against calibrated anchors, reaches about **55 % exact tertile and about 90 % within one band**. That is no better than our position baseline (59–62 % exact, 99 % adjacent; section 2.5). It works only **inside the anchor range**: anchors must cover very hard items, such as task 16 and 8.3.
- **Simulated students + IRT** is the strongest published method (r ≈ 0,65–0,8 on math). It is expensive: hundreds to thousands of simulated responses per item. It also needs tuning against real response data, which we do not have for generated items.
- **Conclusion:** expect an AI band to be right about half the time and almost never off by two bands. That is enough for a **prior** and for keeping a mock test from being lopsided. It is not enough to call an item "measured". This matches the owner's plan.
- **Combine** the AI estimate with the structural prior: format, the analogous position in the skeleton, number of steps, relational wording. Both have similar accuracy, and their errors are probably partly independent. That last point is a hypothesis to test on held-out real items.

### 3.3 Is anchoring on real items compatible with "real task content never reaches the writer"? (proposal)

Yes, under these conditions:
1. **The rater is a separate call** with no shared conversation. The writer never sees the rater's prompt.
2. **The rater returns only a number or band** (estimated p, or pairwise "harder/easier" verdicts) and at most a short generic reason ("needs two relational steps"). It must not quote or paraphrase anchors. Do **not** feed the rater's reasons back to the writer as "make it more like X". That would be a path for real content to leak.
3. If difficulty steering is wanted, the writer gets **abstract targets**: band, number of steps, kinds of relation ("o kolik procent více"). These come from the analysis, not from items.
4. **Anchors can be abstracted.** Instead of full CERMAT text, give the rater per-anchor descriptors: format, position, skills from `m9_item_skills.json`, number of steps, measured p. This loses some signal but removes the content risk entirely.
5. **Long term, anchors migrate to our own bank:** generated problems whose difficulty has been measured on our students. They are on our population's scale and carry no CERMAT content.

Note also: sending CERMAT items to an API call for private development is within what `CLAUDE.md` allows (private analysis). Showing them to students is the unresolved copyright question and is not needed for rating.

---

## 4. Measuring difficulty from our own students

### 4.1 Verified methods and numbers

**Proportion correct with uncertainty.** Use the Wilson interval, preferred over the normal approximation for small n (Brown, Cai & DasGupta 2001, *Statistical Science* 16(2), https://projecteuclid.org/journals/statistical-science/volume-16/issue-2/Interval-Estimation-for-a-Binomial-Proportion/10.1214/ss/1009213286.full). Our computation at p = 0,40:

| attempts n | 95 % interval | ± |
|---|---|---|
| 10 | 17–69 % | 26 pp |
| 20 | 22–61 % | 20 pp |
| 30 | 25–58 % | 17 pp |
| 50 | 28–54 % | 13 pp |
| 100 | 31–50 % | 9 pp |
| 200 | 33–47 % | 7 pp |

Attempts needed before a band is statistically settled:
- About 36 when the item is clearly inside a band (true 45 % vs a cut at 30).
- 80–90 when it is 10 pp from a cut.

**Rasch / IRT sample size.** Linacre (1994), *Rasch Measurement Transactions* 7:4, https://www.rasch.org/rmt/rmt74m.htm:
- About 30 examinees for item difficulty stable within ±1 logit (95 %): „30 examinees is enough for well-designed pilot studies".
- About 100 for ±0,5 logit.
- 250+ for high stakes.

For scale: ±1 logit around p = 0,4 spans roughly 20–64 %. So 30 attempts gives a band, not a number.

**Elo for adaptive practice.** Pelánek (2016), *Computers & Education*, accepted manuscript https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf.
- The model is P(correct) = 1/(1 + e^−(θs − di)). After each answer: θs += K·(correct − P) and di += K·(P − correct). This is the Rasch functional form with online updates.
- Instead of a fixed K, use an uncertainty function U(n) = a/(1 + b·n), with a = 1, b = 0.05 fitted on real data. This gives „fast coarse estimates after few answers and stability in the long run".
- Guessing is handled by a shifted logistic: the chance floor is added to P.
- In simulation, Elo gives nearly the same estimates as joint maximum likelihood.
- **When items are chosen adaptively, plain proportion correct gives poor estimates, and they do not improve with more students.** The reason is that stronger students get harder items.
- With good item estimates, about 10 answers per student give skill estimates correlating 0,8 with the truth.

**Hints and partial credit.**
- Ostrow, Donnelly & Heffernan, EDM 2015 (https://www.educationaldatamining.org/EDM2015/proceedings/short404-407.pdf) grid-searched 441 partial-credit schemes in ASSISTments, with penalties per hint and per attempt, to predict next-item correctness.
- Partial credit predicted better than binary.
- The authors expect hint use to rise if partial credit were shown to students.

**Target difficulty for practice.**
- Papoušek, Stanislav & Pelánek, ITS 2016 (https://www.fi.muni.cz/~xpelanek/publications/its-target-difficulty.pdf) compared target error rates of 5/20/35/50 % in an adaptive system.
- Easy questions were better for short-term engagement; harder ones were better for long-term engagement and learning.
- The 30–50 % error conditions could not hold their target after about 30 questions.

### 4.2 Proposal: what counts as an observation

| Event | For item difficulty | Note |
|---|---|---|
| First attempt, correct, no hint | 1 | the only clean "solved" |
| First attempt, wrong | 0 | |
| Hint opened, then correct | 0 for difficulty; store `hint_used` | Simplest and conservative. Later, test partial credit (e.g. 0,5) on our data, as Ostrow et al. did, before adopting it. |
| "Nevím" / explicit skip | 0 | Matches CERMAT: blank = 0 points, inside `mean_pct_score`. |
| Left without answering (closed tab, timeout) | ignored | not a judgement on the item |
| Second and later attempts by the same student, or the item seen before | ignored for difficulty | otherwise memory inflates success |
| Answer shown before answering | ignored | |

Store attempts raw (`attempts` already exists in `001_quiz.sql`). Estimates are recomputed from them, so a rule can change later without losing data.

### 4.3 Population caveat

Our students will not be CERMAT's population: self-selected, motivated, practising with hints. Measured p on our platform will probably be higher than the national p. That is fine for ordering items and assembling sets. It is not fine for statements like "40 % of candidates solve this".

Two ways to link the scales, in order of effort:
- (a) Have students also attempt a small set of real CERMAT items with known national p. This is the anchor-item method CERMAT itself uses. It is blocked until the copyright question is resolved for showing items to students.
- (b) Fit a single shift between our scale and CERMAT's from students who report their real JPZ score.

---

## 5. Proposed staged design (proposal)

All stages store the same thing per problem:
- `difficulty_logit` (estimate on a Rasch/Elo scale where 0 = an average CERMAT candidate);
- `difficulty_n` (effective number of observations);
- `difficulty_source` (`prior`, `measured`).

The **band is derived** from the logit by the cut-offs in section 2.6, never stored as the truth.

### Stage 0: at generation (no students)

1. **Structural prior, in code, from our CERMAT data:** start from the mean success of the analogous slot and sub-item order (sections 2.3–2.4). For a 2nd sub-item of a result-only applied task that is about 27 %. This is already as good as an LLM band (section 2.5).
2. **AI rater** (separate call, after the independent-solve check):
   - Few-shot absolute rating with 10–15 calibrated anchors spanning 2–80 %, incl. task 16 / 8.3. The anchors are given as full items or as abstract descriptors (section 3.3).
   - Pairwise comparison with Bradley–Terry is a later upgrade if the absolute rating proves weak.
   - Output: estimated p and band only.
3. **Combine:** average the two on the logit scale. Record a prior strength of about 5–10 pseudo-attempts (Beta-binomial view) or n = 0 in the Elo uncertainty function.
4. **Validate the rater once before trusting it:** run it on the 207 standard regular real sub-items, leave-one-test-out so that no anchor is rated against itself. Measure exact and adjacent band accuracy. **Keep the AI rater only if it beats or complements the 59–62 % structural baseline.** This is a script-stage test in the spirit of "logic first".

### Stage 1: first attempts (tens of students)

- Quizzes from the bank currently draw "least-tried first, ties at random". That is close to non-adaptive, so a **Beta-binomial posterior** on first attempts is enough: (k + m·p0)/(n + m), with m ≈ 10 and p0 the stage-0 prior. Show the Wilson interval in `/banka` next to the band.
- Mark a problem as `measured` when its 95 % interval lies inside one band (typically 30–90 first attempts) or when n ≥ 30. "Measured" carries the population caveat in section 4.3.
- Flag problems whose measured band differs from the prior by two bands. Those are the rater's failures and the review queue for the owner. They also indicate a possible error in the problem, much like CERMAT's ex-post defect check.

### Stage 2: once students attempt many problems (hundreds of students, adaptive selection)

- Switch to **Elo with the uncertainty function** (Pelánek: U(n) = 1/(1 + 0,05 n), a separate U for items and students). Use a shifted logistic for A–E (floor 0,2) and yes/no (0,5) items.
- Proportion correct becomes biased once selection depends on student skill, as Pelánek shows.
- Periodically refit a Rasch model offline (JMLE/CML) on all first attempts as a check. Elo and Rasch should agree.
- Student skill θ comes out of the same model. It drives which problems a student gets next, and later per-topic skill if topic-level θ is wanted. Pelánek reports correlations around 0,6 between topic skills in his geography system, which argues for a global θ plus topic offsets.

### Stage 3: linking to the CERMAT scale (optional, later)

Use real CERMAT anchors (if allowed) or self-reported JPZ results to shift our logit scale onto the national one. Only then can a mock test claim "comparable to the real exam".

### Using difficulty

- **Mock tests (přijímačky nanečisto):**
  - Fill the 16-slot skeleton (format and topic per position, baseline section 3).
  - For each slot pick a problem whose difficulty is near the slot's real profile (section 2.4: e.g. task 3 ≈ 60 %, 16.x ≈ 10 %, last sub-items hardest).
  - Aim for a test mean of about 40 %, with 25–40 % hard / 35–55 % medium / 15–30 % easy sub-items.
  - Prefer `measured` problems. Allow at most a few `prior`-only ones per test. These also collect data, much like CERMAT's pretesting inside live tests.
  - Result: score → "you would have about X / 50" (only meaningful after stage 3).
- **Training sets:**
  - Choose problems by the predicted success for this student, P = σ(θ − d), not by band alone.
  - A reasonable starting target is 60–75 % success. That leans towards engagement early on and towards harder items later, following Papoušek et al.
  - Tune the target on our own data.
- **Generation steering:** the planner (code) requests the bands the bank lacks per topic. The writer gets only abstract difficulty instructions, never anchors.

### What this needs in the code (for orientation, nothing built)

- Columns on `problems`: `difficulty_logit`, `difficulty_n`, `difficulty_source`, `difficulty_prior`.
- On `attempts`: `first_attempt`, `hint_used`, `skipped`.
- A small `backend/core/difficulty.py`: the structural prior from `analysis/data`, the Beta-binomial and Elo updates, the band.
- A script that validates the AI rater on real items before it is wired in.

---

## Sources

Official CERMAT / CZVV
- Souhrnná závěrečná zpráva JPZ 2022: https://data.cermat.gov.cz/files/files/2022/JPZ/Souhrnna_zaverecna-zprava_JPZ_2022.pdf
- FOI answer on comparability of JPZ terms, C2214/B/2023/Ř/2: https://czvv.gov.cz/files/files/CZVV_C2214B2023%C5%982a.pdf
- FOI answers 2025 (maturita): https://czvv.gov.cz/files/files/CZVV_C2437B2025%C5%982.pdf ; https://czvv.gov.cz/files/files/CZVV_C2518B2025%C5%983.pdf ; https://czvv.gov.cz/files/files/CZVV_C2810B2025%C5%982.pdf ; https://czvv.gov.cz/files/files/CZVV_C3142B2025%C5%982.pdf
- Scoring of dichotomous bundles: https://maturita.cermat.cz/files/files/maturita/CJL_bodovani_svazku_dichotomickych_uloh.pdf
- Validation protocol M9 2022 A: https://prijimacky.cermat.gov.cz/files/files/dokumenty/testova-zadani/4lete-mat/2022/M9A_2022_VALIDACNI_PROTOKOLY.pdf ; legend: https://prijimacky.cermat.gov.cz/files/files/dokumenty/testova-zadani/Valida%C4%8Dn%C3%AD_protokoly/Val_kom_protokoly_zkratky.pdf
- Item results: https://data.cermat.cz/data-a-analyticke-vystupy-jednotna-prijimaci-zkouska/agregovana-data-jpz/agregovane-vysledky-uloh-jpz.html

Secondary / expert
- Seznam Zprávy on the MŠMT analysis (8 Aug 2025): https://www.seznamzpravy.cz/clanek/kampus-audit-maturit-ulohy-se-meni-od-stolu-a-netestuji-se-283470
- EDUin interview with M. Chvál (4 Sep 2025): https://www.eduin.cz/clanky/je-dobre-ze-cermat-dela-tezke-testy-ma-ale-prilis-velkou-volnost-rika-expert-na-testologii-a-byvaly-reditel-cermatu/
- Seznam Zprávy with H. Cígler (18 Nov 2026): https://www.seznamzpravy.cz/clanek/320396
- Eurozprávy (29 Aug 2023): https://eurozpravy.cz/magazin/ze-zakulisi-cermatu-jak-se-pripravuji-a-co-testuji-jednotne-prijimacky.u6gx7fk8

Literature
- Yaneva et al. 2024, BEA shared task: https://aclanthology.org/2024.bea-1.39.pdf
- Scarlatos et al. 2025, SMART: https://arxiv.org/abs/2507.05129
- Acquaye et al. 2026: https://arxiv.org/abs/2601.09953
- Wang et al. 2026: https://arxiv.org/abs/2607.28634
- Bezirhan & von Davier 2026, AIME-Con: https://aclanthology.org/2026.aimecon-main.40.pdf
- Kolesnikova et al. 2026: https://arxiv.org/abs/2605.18562
- Pelánek 2016, Elo in adaptive educational systems: https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf
- Papoušek, Stanislav & Pelánek 2016, target difficulty: https://www.fi.muni.cz/~xpelanek/publications/its-target-difficulty.pdf
- Ostrow, Donnelly & Heffernan 2015, partial credit: https://www.educationaldatamining.org/EDM2015/proceedings/short404-407.pdf
- Linacre 1994, sample size for Rasch calibration: https://www.rasch.org/rmt/rmt74m.htm
- Brown, Cai & DasGupta 2001, binomial intervals: https://projecteuclid.org/journals/statistical-science/volume-16/issue-2/Interval-Estimation-for-a-Binomial-Proportion/10.1214/ss/1009213286.full
