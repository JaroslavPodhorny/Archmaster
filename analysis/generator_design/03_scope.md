# 03 – Keeping generated problems inside CERMAT's M9 scope

Research note for the problem generator (branch `quiz-generator`). Written 5 December 2026. Nothing in the repository was changed.

Sources used:
- **[SPEC22]** `References/Matematika_specifikace_pozadavku_2022.pdf`: CERMAT, *Specifikace požadavků … pro školní rok 2022/2023, Matematika*, 13 pages. Read in full with PyMuPDF. Page numbers below are the PDF's own page numbers.
- **[DELTA27]** CERMAT, *Úprava Specifikací požadavků k jednotné zkoušce pro školní rok 2026/2027*, 3 pages, file dated 23 October 2026: https://prijimacky.cermat.gov.cz/files/files/Specifikace-ve-vazbe-na-nova-RVP-ZV_2026-2027-shrnuti-zmen.pdf (fetched and read in full on 5 December 2026; it is not in the repository).
- Repository data: `analysis/data/m9_topic_tree.json`, `m9_item_solutions.json` (610 items, 20 tests 2022–2026), `m9_item_solutions_older.json` (97 items, 2019 A, 2021 A, 2021 B), `analysis/01_baseline_M9.md`, `analysis/03_ucivo_M9.md` (sections 0 and 19), `analysis/04_strom_M9.md`, `analysis/generator_research.md`, `analysis/generator_flow.md`, `backend/core/generator.py`, `analysis/data/m9_mapa.md`.

A note on quoting: the specification's bullets are quoted below only in short exact phrases, the ones that set a limit or name a term. Everything else is a close paraphrase with the page number. Read the full wording in the PDF.

---

## 0. The most important finding: the scope changes for the April 2027 exam

**Verified ([DELTA27], pages 1–3).** CERMAT has published changes to the specification for the school year 2026/2027, which is the exam of April 2027. The students the platform serves now will take that exam. Because two versions of the RVP ZV (the national framework curriculum) are now taught side by side, CERMAT will write the tests from „průnikové specifikace“: only content found in both RVP versions. The document says that for the four-year programmes this is „poměrně výrazné zúžení požadavků“. The changes to part C1 (4-year programmes):

| Change (DELTA27 p. 3) | Effect on M9 |
|---|---|
| NSN and NSD (least common multiple, greatest common divisor) are required only in grade 9, and are tested „pouze pro dvě čísla (nikoli tři)“ | They stay in scope, but only for two numbers |
| „Z požadavků se odstraňují pravidla pro odmocňování zlomku a součinu“ | The rules for the square root of a fraction or of a product are removed. Squaring a fraction is not mentioned and is presumably kept |
| Factoring a binomial with the formulas (a + b)², (a − b)², a² − b² is removed | **a² − b² factoring (`ALG.VYR.rozdil`) was item 4.2 in 10 of the 20 tests, and `ALG.VYR.rozklad` was used twice.** Squaring a binomial („umocní dvojčleny“) is not on the list of removals |
| Systems of two equations stay, but no method is prescribed any more („vypouští se požadavek na řešení dosazovací nebo sčítací metodou“) | Still in scope |
| Removed completely: the construction of a tangent at a point of a circle; the construction of the circumscribed circle of a triangle; the use of Thales' circle to construct a right triangle; „odhad a výpočet objemu a povrchu válce“; word problems using the sphere (radius and diameter) | Removed: cylinder volume and surface (`GEO.TEL.valec-*`, 9 items in 2022–2026), Thales in constructions (`KON.VLAST.thales`, 7 items, most of them constructions), and sphere problems |

The 4-year test also includes the lower-grade content (A1, B1). [DELTA27] removes these from B1 (6-year gymnázia, p. 2–3): absolute value; periodic decimals, replaced by converting a fraction with any denominator to a decimal; promile; the term těžnice (median of a triangle); constructing 60°/90°/45° angles without a protractor and regular 6- and 8-gons; samodružný bod (fixed point). From A1 (8-year, p. 2) it removes data from pie charts (bar charts only), and length conversions only between neighbouring units. **Unverified:** whether these B1 and A1 removals also narrow the M9 test. C1 itself still has charts, and B1 still has „kruhových diagramech“, so pie charts probably stay. I did not find the full consolidated specification for 2026/2027. A web search on 5 December 2026 found only this summary. The owner should look for it on prijimacky.cermat.gov.cz.

**Not stated in [DELTA27]:** whether the formula box printed in the booklet (which today includes the three factoring identities) will change.

**Consequence.** The current `m9_mapa.md` still lists „vzorce (a ± b)² a a² − b²“, the cylinder („objem a povrch … válce“), Thales' circle and the sphere. The tree's notes and the generator's prompt also follow SPEC22. A generator and checker built on SPEC22 alone will produce out-of-scope problems for 2027 students. **Proposal:** treat scope as versioned (`scope_2022`, `scope_2027`). The checker gets a `version` parameter, and a problem records the version it was checked against. Ask the owner which exam to target. Probably 2027, keeping the removed topics available as „rozšíření“ if wanted.

---

## 1. Draft scope sheet (SPEC22 C1 + A1 + B1, with the 2027 delta marked)

Legend: **IN** = explicitly in the specification · **LIMIT** = an explicit bound · **OUT** = not in the specification (checked by full-text search of all 13 pages; see the search list at the end of this section) · **OUT-27** = removed by [DELTA27] · **ENV** = the empirical envelope of the 20 tests (section 2), for code checks.

C1 says the candidate must also know „vědomostí a dovedností z nižších ročníků“ (p. 11), so A1 (p. 4–5) and B1 (p. 7–9) are inside the boundary.

### 1.0 Exam conditions (verified)

- Aids: „pouze psací a rýsovací potřeby“; „Tabulky a kalkulátor nejsou … povoleny“ (C2, p. 13). The tools named are pravítko s měřítkem, trojúhelník s ryskou, kružítko, úhloměr (C1 area 3, p. 12).
- Printed in the booklet (C2, p. 13): 11² … 20² (121 … 400); π ≐ 3,14 and π ≈ 22/7; a² + 2ab + b² = (a + b)(a + b), a² − 2ab + b² = (a − b)(a − b), a² − b² = (a + b)(a − b); o = 2πr, S = πr². C2 adds that the needed formulas are found e.g. in *Tabulky pro základní školy*, which are not allowed in the exam. Everything else must be known by heart (list in `03_ucivo_M9.md`, section 0).
- Format (not in SPEC22; from `01_baseline_M9.md`, CERMAT 2022 report): 16 tasks, 50 points, 70 minutes; open, A/N, multiple choice A–E, matching, constructions.
- Consequence for checks: no calculator, so the numbers must be computable by hand (section 3.3).

### 1.1 Area 1 – Číslo a proměnná (C1, p. 11) + lower grades

| # | Content (paraphrase; exact terms in quotes) | Limits and exclusions |
|---|---|---|
| C1-1a | Powers and roots: the difference between umocňování and odmocňování; from memory the squares of 1–10 and their roots; squares and roots of 10, 100, 1 000 and of tenths, hundredths and thousandths; written squares of natural and decimal numbers; „pravidla pro umocňování a odmocňování zlomku a součinu dvou čísel“; numerical expressions with squares and roots; the geometric meaning of a square | LIMIT: **only the second power** is named. OUT: third and higher powers (except units such as cm³), powers with integer or negative exponents, scientific notation, cube roots, irrational roots and simplifying them (√8 = 2√2). OUT-27: the rules for the root of a fraction and of a product. ENV: every root in the 20 tests is a perfect square (√9 … √144, √0,25, √(17² − 8²)) |
| C1-1b | Percentage word problems, including financial mathematics: jistina, úroková míra, úrok, úrokovací období, daň, inflace; „vypočítá úrok z vkladu za jeden rok a daň z úroku“; basic information about loans and credit | LIMIT: interest **for one year**. OUT: compound interest over several periods as a formula, annuities, APR/RPSN. Two successive percentage changes are in the tests (`VZT.PROC.postupne`, 4 items), as multiplication by factors |
| C1-1c | proměnná, výraz, člen, jednočlen, mnohočlen; writing text as an expression and back; value of an expression; „sčítání, odčítání, násobení“ of polynomials, „kde výsledný mnohočlen je nejvýše druhého stupně“; factoring by vytýkání; squaring binomials and factoring binomials with (a + b)², (a − b)², a² − b² | LIMIT: **result of degree ≤ 2**; operations are only +, −, ·. OUT: dividing polynomials, algebraic fractions with a variable in the denominator, conditions of validity (also not in the tests: `03_ucivo_M9.md` §5), (a ± b)³, factoring a trinomial other than a perfect square (e.g. x² + 5x + 6 = (x + 2)(x + 3)). OUT-27: factoring with the formulas (binomials; also the perfect-square trinomial direction) |
| C1-1d | „řeší lineární rovnice pomocí ekvivalentních úprav“, the check (zkouška), deciding between one solution, infinitely many, or none; setting up an equation from a word problem | LIMIT: **linear**. OUT: quadratic equations (not mentioned anywhere: "kvadrat" does not occur), equations with the unknown in a denominator, absolute-value equations, parametric equations, **inequalities as something to solve** („nerovnost“ occurs only as a concept and a sign, A1 p. 4, and as the triangle inequality, B1 p. 8). ENV: x² appears in equations only where it cancels (2024 A 5.1, 2024 C 5.2). x² = a with a perfect square comes only from geometry (2023 B 8.2: 2v² = 200) |
| C1-1e | Systems of two equations in two unknowns by substitution or elimination; word problems; analysis; zkouška | LIMIT: **2 × 2, linear**. OUT: 3 × 3, nonlinear systems. 2027: any method |
| C1-1f | Modelling real situations with equations: naming the unknown, solving, checking that the result is realistic | — |
| B1-1 (p. 7) | násobek, dělitel, NSN/NSD „dvou až tří čísel“, prvočíslo, číslo složené, znaky dělitelnosti 2, 3, 4, 5, 6, 8, 10, prime factorisation; squares from memory 1–10, 100, 1 000, written for other two-digit numbers, roots of 1 … 100; integers, number line, opposite number, **absolute value**; rational numbers, **periodic decimals**; operations with decimals, multiplying and dividing by 0,1 and 0,01, rounding, estimates; all operations with fractions, complex fractions, mixed numbers; value of a numerical expression; procento, základ, počet procent, procentová část, **promile**, interest; ratio: dividing in a ratio, changing a number in a ratio, postupný and převrácený poměr | LIMIT: divisibility signs only for 2, 3, 4, 5, 6, 8, 10 (no 7, 9, 11 named). OUT: other number bases (only „desítková soustava“, A1 p. 4), irrational numbers as a concept, sets and set notation (no "množin" in the PDF). OUT-27 (B1 changes; whether they carry over to M9 is unverified): absolute value, periodic decimals, promile; NSN/NSD only for two numbers |
| A1-1 (p. 4) | Natural numbers up to a million, place value, rounding, the four operations, written algorithms (multiplying by up to a four-digit factor, dividing by a one- or two-digit divisor), parts of a whole (half, third …), simple fractions with the same denominator, reading decimals, negative numbers on the number line, word problems with estimates | — |

### 1.2 Area 2 – Závislosti, vztahy a práce s daty (C1, p. 11) + lower grades

| # | Content | Limits and exclusions |
|---|---|---|
| C1-2a | statistický soubor, statistický znak, statistické šetření; četnost; aritmetický průměr; choosing a suitable table and chart | LIMIT: **arithmetic mean only**. OUT: median, mode, variance, standard deviation (none of these words occur), **probability** ("pravděpodob" does not occur in the PDF) |
| C1-2b | Type of dependence (přímá, nepřímá úměrnost); expressing them „tabulkou, rovnicí a grafem“; „odhalí funkční vztah v textu úlohy“ | LIMIT: only **direct and inverse proportionality**. OUT: the word "funkce" does not occur in the PDF, so linear functions y = kx + q with q ≠ 0, slope, quadratic functions and their graphs, and the domain and range of a function are out. (Reading arbitrary line graphs of data is in, under data) |
| B1-2 (p. 8) | Tables, bar and pie charts, sorting data; ratio as whole–part, úměrnost, the scale of a map; recognising proportionality from text, table, graph; trojčlenka; arithmetic mean; „vyznačí bod v pravoúhlé soustavě souřadnic … zapíše souřadnice daného bodu“ | LIMIT: coordinates = plotting and reading a point only. OUT: distance formula, midpoint formula, equation of a line, analytic geometry |
| A1-2 (p. 5) | Time units, mass units, conversions; data from texts, tables, bar and pie charts („bez použití procent“ at that level) | 2027 (A1): pie charts and distant conversions are dropped at the 8-year level. Effect on M9 unverified |

### 1.3 Area 3 – Geometrie v rovině a prostoru (C1, p. 12) + lower grades

| # | Content | Limits and exclusions |
|---|---|---|
| C1-3a | Sketching the situation, notation, judging whether the result is realistic | — |
| C1-3b | odvěsna, přepona; „pomocí Pythagorovy věty“ the sides of a right triangle; in solids (edge and face diagonal of a cuboid and cube); practical problems | ENV: only integer triples (6-8-10, 5-12-13, 8-15-17, 9-12-15, 9-40-41: `01_baseline_M9.md` §5). The space diagonal of a cuboid is not named (only „stěnové úhlopříčky“); the 20 tests do not use it, as far as the solutions show |
| C1-3c | kružnice, kruh; relative position of a circle and a line (tečna, sečna, vnější přímka), of two circles, intersections, points of contact | — |
| C1-3d | π as a decimal or fraction; circumference and area of a circle „pomocí vzorců“ | OUT: arc length or sector area by angle formula (n°/360°) is not named. ENV: the tests use half, quarter and fifth sectors (`GEO.KRUH.casti`, 7 items) |
| C1-3e | Constructions: angle bisector, perpendicular bisector, tangent at a point of a circle, circumscribed circle, Thales' circle for a right triangle | OUT-27: tangent, circumscribed circle, Thales in construction. (Constructions are outside the quiz format anyway: `generator.py` FIGURE_GUIDE) |
| C1-3f | Drawing tools: ruler, set square, compass, protractor | — |
| C1-3g | Constructing figures from given elements, analysis by sketch, „sestrojí všechna řešení“ | — |
| C1-3h | Congruent and similar triangles; ratio of similarity; „věty o podobnosti trojúhelníků (věta sss, uu, sus)“ | IN, but never needed in 2022–2026 (`KON.VLAST.podobnost`: specification-only) |
| C1-3i | jehlan: recognising it in oblique projection, views, net, „metrické a polohové vlastnosti jehlanu“ | **Volume and surface of a pyramid are not named.** Conservative reading: OUT. "Metric properties" could cover a Pythagorean computation in a pyramid. Ambiguous; flag for review rather than auto-reject |
| C1-3j | rotační válec: oblique projection, net, „odhaduje a vypočítá objem a povrch válce“ | OUT-27 |
| C1-3k | Word problems on the cylinder and sphere „(poloměr a průměr koule)“ | LIMIT: sphere only as radius/diameter. OUT: **volume and surface of a sphere**. OUT-27: the sphere entirely |
| C1-3l | Scale of a map or plan | — |
| B1-3 (p. 8–9) | Notation; point, line, half-line; angles (types, protractor, degrees and minutes, adding angles, doubling and halving); pairs of angles (vrcholové, vedlejší, střídavé, souhlasné); triangles (types, triangle inequality, angle sum, výška, těžnice); quadrilaterals, parallelograms, trapezoids, regular polygons; constructions (midpoint, perpendicular bisector, heights, medians, transferring an angle, angle bisector, 60°/90°/45° without a protractor, regular hexagon and octagon); triangle from sss, sus, usu; congruence; axial and central symmetry, samodružný bod; perimeter and area of the square, rectangle, triangle, parallelogram, trapezoid and composed figures; cube, cuboid, kolmý hranol, pravidelný hranol; nets, oblique projection, views; volume and surface of the cube, cuboid and prism | OUT: **goniometry** (sin/cos/tg: none occur), the area of a general polygon by formula, polygon interior angle formula (n − 2)·180° (not named; derivable by splitting into triangles, so not a hard OUT), vectors, transformations other than the two symmetries (rotation, translation, homothety not named). OUT-27 (B1): těžnice, angles without a protractor, regular 6/8-gon constructions, samodružný bod |
| A1-3 (p. 5) | Basic figures; constructions; axial symmetry on a square grid; length units; area on a grid; recognising krychle, kvádr, koule, válec, **kužel**, jehlan | LIMIT: the cone (kužel) appears only as a name to recognise. OUT: cone volume and surface |

### 1.4 Area 4 – Nestandardní aplikační úlohy a problémy (C1, p. 12) + lower grades

| # | Content | Limits and exclusions |
|---|---|---|
| C1-4a | Problems solved by reasoning, with the reasoning written and justified | — |
| C1-4b | Standard algorithms (e.g. equations) in practical problems | — |
| C1-4c | „řeší jednoduché strategické a kombinatorické úlohy bez použití kombinatorických vzorců“ | LIMIT: **no combinatorial formulas**. OUT: factorial, n!, C(n, k), variations, permutations with repetition by formula, probability. The counting must be possible by systematic listing (`ZAK.USUDEK.vsechna`) |
| C1-4d | Unusual geometric problems: spatial imagination, models, sketches | — |
| C1-4e | „užívá komplexních poznatků a dovedností z různých tematických a vzdělávacích oblastí“ | Combining topics is in scope |
| B1-4 (p. 9) | Number sequences in integers and rationals, completing tables, picture sequences | OUT: arithmetic/geometric sequences as formal objects (sum formulas). ENV: the n-th term is found as a pattern (`ZAK.RADA.nty-clen`, 25 items) |

### 1.5 Full-text searches behind the OUT entries (SPEC22, all 13 pages)

Searched with PyMuPDF, case-insensitive: *pravděpodob, medián, modus, funkc, kvadrat, goniom, sinus, tangens, třetí, interval, množin, vektor, dvojkov*: **no hits**. *nerovn*: p. 4 (concept and sign) and p. 8 (triangle inequality) only. *kužel*: p. 5 only (recognition). *objem*: p. 9 (cube, cuboid, prism) and p. 12 (cylinder) only. *koul*: p. 5 (recognition) and p. 12 („poloměr a průměr koule“). *mocnin*: p. 7 and p. 11, always the second power. *lineární*: p. 11 only (equations).

---

## 2. Specification vs. what the real tests use

All figures were computed on 5 December 2026 from `m9_item_solutions.json` (610 items, 20 tests 2022–2026) and the tree.

### 2.1 Coverage of the tree

- 157 skills; **131 are needed by at least one item; 26 are specification-only** (none of the 97 older items 2019–2021 needs them either). On average an item needs 2.62 skills.
- Concentration: the 20 most used skills cover 46 % of all item–skill uses, the top 60 cover 81 %, the top 100 cover 95 %.
- 4 skills are used only in the 2024 tests: `DAT.GRAF.tabulka`, `VZT.POM.obsah-meritko`, `VZT.PROC.urok`, `POC.JED.uhel`.
- Main skill by area: VZT 212 items, ALG 99, GEO 91, POC 78, KON 55, ZAK 44, DAT 31.

The 26 specification-only skills: `POC.VYR.absolutni`, `POC.VYR.periodicke`, `POC.VYR.odhady`, `POC.DEL.znaky`, `POC.ZLOM.porovnani`, `VZT.PROC.promile`, `VZT.PROC.finance-pojmy`, `VZT.POM.postupny`, `VZT.POM.graf`, `DAT.GRAF.statistika`, `DAT.GRAF.volba`, `DAT.GRAF.souradnice`, `KON.ZAKL.prenos-uhlu`, `KON.ZAKL.opsana`, `KON.ZAKL.tecna`, `KON.ZAKL.obraz-utvaru`, `KON.VLAST.shodnost`, `KON.VLAST.podobnost`, `KON.ROZBOR.sss`, `GEO.ROV.sit`, `GEO.KRUH.tecna`, `GEO.KRUH.dve-kruznice`, `GEO.TEL.pohledy`, `GEO.TEL.nacrt`, `GEO.TEL.jehlan`, `GEO.TEL.koule`.

Note that 7 of them (absolute value, periodic decimals, promile, tangent, circumscribed circle, sphere, and partly těžnice) are exactly what [DELTA27] removes. **Proposal:** in the checker, a specification-only skill is still "in scope". It is a coverage signal, not a rejection. But whether the generator should target it at all is an owner decision: these skills are low-value for the expected score.

### 2.2 Where the empirical envelope is narrower than the specification

| Dimension | Specification allows | 20 tests actually use (computed) |
|---|---|---|
| Size of numbers | Natural numbers to a million (A1); written algorithms with up to four-digit factors | Median largest number in a solution: **45**. 90th percentile 777, 95th percentile 3 000. 17 items reach ≥ 10 000 and 3 reach ≥ 1 000 000, all of them **unit conversions or money** (2022 A 2.2: 1 200 000 mm³; 2023 A 2.2: 1 600 000 cm³; 2024 A 16.2: 1 000 000 Kč) |
| Decimals | Any rational number | 1 decimal place: 166 occurrences; 2 places: 41; 3 places: 1 |
| Fractions | Any | Denominators mostly ≤ 30 (2–30 cover nearly all); 100 for percentages (4); maximum 300 (1) |
| Roots | Written squares of any two-digit number, roots of squares | All roots are of perfect squares (results 3–12, 0,5, 15, 50, 60, 10, 13) |
| Pythagoras | Any right triangle | Integer triples only |
| π | 3,14 or 22/7 | r = 5, 10, 50, 12, 8, 6; results left as 500π, or computed with 3,14 and rounded as the task asks |
| Algebra depth | Degree ≤ 2 results; linear equations | Expression items: always 3 items, 1 + 1 + 2 points; the 2-point item is two or three products. In equations x² appears only where it cancels (2 items, both 2024). Systems: 6 items, integer solutions (x = 3, y = −4; x = 2, y = −5; …) |
| Equation solutions | Any rational | Mostly small integers or one decimal place (e.g. x = −2,5; x = −1,1) |
| Inequalities | Concept only; triangle inequality | Only the triangle inequality with an integer bound (2026 B 8.1, 8.2) |
| Solids | Cube, cuboid, prism, cylinder; pyramid properties; sphere radius | No pyramid, cone or sphere computation in 20 tests (`01_baseline_M9.md` §5) |
| Coordinates, proportionality graphs, similarity, tangents | In the specification | Never (`03_ucivo_M9.md` §19) |
| "nekonečně mnoho řešení" | In C1-1d | Never; "nemá řešení" twice |

So the specification is the **legal boundary**, and the 20 tests are a much narrower **style envelope**. A problem can be legal but un-CERMAT-like (e.g. 347 · 0,0827, or √50). For scope, these two should be checked separately. The legal check is pass/fail. The envelope check is a warning, because a few real items sit outside it and the generator should not be forced into a narrow target (the owner's principle).

---

## 3. Proposal: the scope check

Everything in this section is a proposal.

### 3.1 Where it sits

Following the owner's principles, the writer keeps seeing only the topic-level map. The scope sheet and the skills are used only after writing:

```
generate_problems(topic)  →  scope_check(problem, version)  →  bank (passed) / review (flagged)
                                   │
                                   ├── LLM step audit  (one call per problem, or per batch of ≤5)
                                   └── code checks     (deterministic, on what the audit extracted)
```

This fits the "Independent solve" idea in `generator_flow.md` §4. Both are post-hoc checks, and they could share one call (solve, then audit the steps). Keeping them separate is clearer at first.

### 3.2 The LLM step audit

**Input (about 6–8k tokens per problem):**
1. The **scope sheet** in compact form: section 1, with only the IN / LIMIT / OUT lines and no quotes. About 1.5–2k tokens. The version (2022 or 2027) decides which OUT-27 lines apply.
2. The **157 skill ids with names only** (7.4k characters, about 2.5k tokens; with the notes it would be 37k characters). The 23 topic names are the headers.
3. The problem statement, the figure text, the answer and the worked solution.

**Why both, not just one:**
- The **23 topics alone** are too coarse to name the step that is out. "ALG.ROV" does not say "linear".
- The **157 skills alone** have no negative knowledge. Asked "which skill does this step use?", a model will map solving x² − 5x + 6 = 0 to `ALG.ROV.upravy` (ekvivalentní úpravy) or `ALG.VYR.rozklad`, and sphere volume to `GEO.TEL.koule`. The skill names do not carry limits such as degree ≤ 2, one-year interest or no formulas. **The scope sheet's LIMIT and OUT lines are what makes rejection possible.**
- The skill notes (typical errors, examples from real items) are not needed for the check and would triple the context. Leave them out.

**Output (JSON schema):**
```json
{
  "steps": [
    {"text": "…krok z řešení…",
     "calc": "3*(14-6*3)+2",          // arithmetic in the step as a SymPy-parsable string, or null
     "result": "-10",
     "skills": ["ALG.ROV.upravy"],    // ids from the list; [] if only elementary arithmetic
     "out_of_scope": false,
     "rule": null}                    // the scope-sheet line it breaks, e.g. "C1-1d: kvadratická rovnice"
  ],
  "verdict": "in | out | solution_out",  // solution_out = problem is fine, but this solution uses an outside method
  "in_scope_alternative": "…",           // if solution_out: a sketch of an in-scope solution
  "unsure": ["…"]                        // e.g. "jehlan: metrické vlastnosti – výška z Pythagorovy věty?"
}
```

Rules in the checker's system prompt:
- elementary arithmetic and A1-level operations need no skill id;
- every non-elementary step must map to a listed skill **and** respect the scope sheet's limits;
- distinguish "the problem needs something outside" (`out`) from "this worked solution uses something outside, but an in-scope way exists" (`solution_out`, e.g. a counting problem solved with C(5, 2): fix the solution, not the problem);
- ambiguous cases (pyramid metric properties, the space diagonal) go to `unsure`, not `out`.

**Keeping context small:** the whole skill list is already small (about 2.5k tokens), so no retrieval is needed. Do not narrow the list to the problem's topic, because cross-topic problems are the norm (2.62 skills per item, and VZT.NEZ phrases occur in every area). Batch up to 5 problems per call with the same fixed prefix, and put the prefix (scope sheet + skill list) first so prompt caching works when this moves to the API.

### 3.3 Code checks (deterministic, on the audit's `calc`/`result` fields and on the text)

1. **Correctness for free:** evaluate every `calc` with SymPy and compare it with `result`. A mismatch means a wrong solution, which `generator_flow.md` §3.1 notes is unchecked today.
2. **No-calculator envelope (warnings, thresholds from section 2.2):**
   - any number > 10 000 outside a unit conversion or money context, or > 1 000 000 at all;
   - more than 2 decimal places in any given value or intermediate result (the tests: 1 in 610);
   - a multiplication where both factors have ≥ 3 significant digits, or division by a number with ≥ 3 significant digits that does not come out exact;
   - fraction denominators > 100 (a reduced result with denominator > 40 is a soft warning);
   - √ of a non-perfect square (or a non-square decimal such as √0,5); a non-integer Pythagorean result;
   - a final answer that is not an integer, a simple fraction, a ≤ 2-place decimal, or a multiple of π, unless the task says "zaokrouhlete".
3. **Algebra limits via SymPy:** parse the expressions in the statement and the answer. Polynomial degree ≤ 2 (and ≤ 2 for every intermediate product in the expression items); no variable in a denominator; an equation answer must be linear after expansion (degree-2 terms must cancel); a system must be 2 × 2 linear.
4. **Lexical tripwires** (cheap; route to review, never reject alone): sin, cos, tg, log, faktoriál, "!", kombinační číslo, pravděpodobnost, medián, modus, funkce (outside "funkční vztah"), nerovnice, interval, ³ or ^3 on a variable, ∛, "objem koule", "objem kuželu/jehlanu", "složené úročení". For version 2027 add: válec + (objem|povrch|plášť), koule, Thalet, tečn, opsan, "rozložte … užitím vzorce", absolutní hodnot, promile, těžnic.
5. **Skill ids exist**, and the problem's `topics` from the generator agree with the area of the audited skills (a mismatch means the topic label is wrong, not that the problem is out of scope).

### 3.4 Validating the checker

The circularity problem: the tree was built from the 610 real items, so "real items pass" is weak evidence. Positives must include in-scope material the tree was not built from.

**Positive set (should pass), about 140 problems:**
| Group | n | Source | Why |
|---|---|---|---|
| P1 Real items, stratified | 60 | `m9_item_solutions.json`: ≥ 2 per topic of the 22 that have main items, including 2024 | Baseline. Feed both the terse `reseni` and a verbose rewrite in the generator's worked-solution style (the checker will see verbose solutions in production) |
| P2 Older real items | 20 | `m9_item_solutions_older.json` (2019 A, 2021 A, 2021 B) | Less used in building the tree |
| P3 Lower-grade CERMAT tests | 30 | M5 (8-year) and M7 (6-year) CERMAT tests 2022–2026, from prijimacky.cermat.cz (not in the repo; the owner downloads them) | In scope by definition (C1 includes A1 and B1), and never used to build the tree |
| P4 Specification-only content | 15 | Written by hand: similarity (sss/uu/sus), coordinates of a point, proportionality graph, NSD of two numbers, statistical vocabulary, pyramid net | Legal but rare. Must pass under 2022; check how the checker treats them |
| P5 In-scope twins | 15 | Paired with N2 (below) | Measures discrimination at the boundary |

**Negative set (should fail), about 115 problems:**
| Group | n | Examples |
|---|---|---|
| N1 Clearly outside | 40 | General quadratic equation; linear inequality 3x − 2 < 7 with interval answer; sin/cos in a right triangle; probability of two dice; median/mode; volume of cone, pyramid, sphere; y = 2x + 3 slope and intercept; (a + b)³; dividing polynomials; algebraic fraction (x² − 1)/(x − 1); cube root; 2⁻³ and 10⁶ notation; √50 = 5√2; 4-year compound interest; C(7, 3); arithmetic series sum formula; binary numbers; distance between two points by formula; polygon angle formula (border case, label separately) |
| N2 Boundary twins | 15 | x² = 49 from a square area (in) ↔ x² − 6x + 8 = 0 (out); (2a − 3)² (in) ↔ (2a − 3)³ (out); triangle inequality integer bound (in) ↔ solving 2x + 1 > 7 (out); two successive % changes (in) ↔ 5-year compound interest (out); √144 (in) ↔ √72 (out); half-circle area (in) ↔ 72° sector by n/360 (border); interest for a year (in) ↔ RPSN (out); face diagonal (in) ↔ space diagonal (border) |
| N3 Calculator-hard | 15 | Legal topics with numbers like 347 · 0,0827, 17,35 % of 2 846, πr² with r = 7,3 without rounding guidance, non-integer Pythagoras (5 and 7 → √74). Should be caught by the code checks, not the LLM |
| N4 Outside solution, in-scope problem | 15 | Counting solved with C(n, k); a percentage problem solved with logarithms; a system solved with matrices or Cramer's rule; a geometry problem solved with trigonometry where Pythagoras works. Expected verdict: `solution_out` |
| N5 Version-sensitive | 30 | Legal in 2022, out in 2027: cylinder volume/surface, sphere word problem, factoring 9a² − 16 or a perfect-square trinomial, Thales in a construction argument, √(9/25) by the fraction rule, NSN of three numbers, absolute value, promile, těžnice. Run under both versions: they must pass for 2022 and fail for 2027 |

**Metrics and targets (proposed):**
- Recall on N1 ≥ 98 %, on N2 ≥ 85 %, on N4 ≥ 80 % with the correct `solution_out` label, on N5 (2027) ≥ 95 %.
- False rejections on P1–P3 ≤ 5 %. P4 tracked separately (should be `in`, possibly with `unsure`).
- N3 caught by code ≥ 90 %, with the LLM not needed.
- Stability: run each case 3 times. Verdict agreement ≥ 95 %. Disagreements go to review in production.
- Report per group and per scope-sheet line, so a weak rule is visible (e.g. "C1-3i jehlan" always unsure).

Then run the checker over everything already in the bank and have the owner review the flagged items. That doubles as a first estimate of how often the current generator leaves scope.

Labelling cost: P1/P2 are free, P3 needs downloading, and P4, P5 and N1–N5 (about 145 short problems) can be drafted by an AI and corrected by the owner in one or two sittings. Store the set as a test fixture (e.g. `backend/tests/data/scope_cases.json`) with `expected_verdict` per version. CI cannot call the model, so run it from a `try_` script, as `generator.py` is tested now.

---

## 4. Is the tree's finest layer too specific for the writer? Is it fine for the checker?

**As a writer input: yes, too specific (agrees with the owner's suspicion).** Evidence from the data:
- The leaves were cut from how the 610 items were solved, so many are **item patterns, not curriculum**: `ZAK.RADA.obraceni`, `GEO.ROV.rozestupy` (2 items, 1 test), `DAT.GRAF.dilek`, `KON.ROZBOR.dve-reseni`, `VZT.SLOV.cela-cisla`. Asking for "a problem on `GEO.ROV.rozestupy`" invites a rewrite of that one real task, against the "unique, not copies" rule (memory: generator-unique-not-copies).
- The skill **notes quote real items** (e.g. „5/9 − 5/9 : 5“ in `POC.VYR.poradi`), which would leak into generated problems.
- Usage is concentrated (top 20 skills = 46 % of uses), so a writer steered by skill would either over-produce the rare ones or repeat the frequent ones. Weighting belongs in planning code (`generator_research.md` §5.3), not in the prompt.
- `generator_research.md` §3.1 already notes that 76 of 157 nodes are procedures and that "understanding why" is rarely a node.

**As a checker vocabulary: fine, with three caveats.**
1. It is the right granularity to **name the step** that fails, and to **measure coverage** (which skills the bank exercises, against the frequency in section 2.1).
2. It has **no limits and no exclusions**. Those must come from the scope sheet (section 3.2). Without it the checker accepts too much.
3. It is **SPEC22-based and contains skills removed for 2027** (`ALG.VYR.rozdil`, `ALG.VYR.rozklad`, `GEO.TEL.valec-objem`, `GEO.TEL.valec-povrch`, `GEO.TEL.koule`, `KON.VLAST.thales` partly, `KON.ZAKL.tecna`, `KON.ZAKL.opsana`, `POC.ZLOM.mocnina` partly, `POC.VYR.absolutni`, `POC.VYR.periodicke`, `VZT.PROC.promile`, `KON.VLAST.teznice`). A per-version allow-list on top of the tree (a small table: skill id → `in` / `out_2027` / `partly_2027` with a note) is enough. The tree itself need not change. Elementary A1 arithmetic is not in the tree, so the checker must treat it as implicit.

---

## 5. Open questions for the owner

1. Which exam is the target: April 2027 (narrowed scope, [DELTA27]) or the SPEC22 scope? This decides the map, the checker version and the bank's existing problems on the cylinder and on a² − b².
2. Should `m9_mapa.md` be updated for 2027 now? It currently lists the removed topics. Updating it is cheap, and it changes what the writer sees, which is not the same as adding a constraint to the writing prompt.
3. Should specification-only topics (similarity, coordinates, pyramid) be generated at all, or only accepted when they occur?
4. Get the full 2026/2027 specification (not only the summary of changes), including whether the booklet's formula box changes.

## Verified vs. proposed

- **Verified against official documents:** sections 0 (DELTA27 pp. 1–3) and 1 (SPEC22 pp. 4–13, including the full-text searches in 1.5).
- **Computed from repository data:** section 2 (scripts run on 5 December 2026; the counting scripts were temporary and are not kept).
- **Unverified:** whether the B1/A1 removals carry over to the M9 test; whether the printed formula box changes; whether a consolidated 2026/2027 specification exists.
- **Proposals:** section 3 entirely, the conservative readings marked "conservative" in section 1 (pyramid volume, polygon angle formula, sector by angle, space diagonal), and section 4's recommendations.

Secondary web sources consulted (used only to locate the official document): Seznam Zprávy, https://www.seznamzpravy.cz/clanek/320396; Ekonomický deník, https://ekonomickydenik.cz/velke-skrty-prijimacky-cermat-tyto-priklady-zmizi/.
