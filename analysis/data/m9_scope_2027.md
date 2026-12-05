# Hranice učiva M9 pro zkoušku v dubnu 2027 (pro kontrolu rozsahu)

Zdroj: specifikace CERMAT 2022 (`References/Matematika_specifikace_pozadavku_2022.pdf`, C1 s. 11–12, A1 s. 4–5, B1 s. 7–9, C2 s. 13) a „Úprava Specifikací požadavků k jednotné zkoušce pro školní rok 2026/2027“ (s. 2–3; v `References/` není, převzato z `analysis/generator_design/03_scope.md`, oddíl 0 a 1, ověřeno 5. 12. 2026). Čte ji kontrola rozsahu (`backend/core/generator/checks/scope.py`), ne autor úloh.

Značky: IN = ve specifikaci · LIMIT = výslovná mez · OUT = ve specifikaci není · OUT-27 = odstraněno pro rok 2026/2027 · UNSURE-27 = odstraněno jen pro víceletá gymnázia (B1, A1); zda to platí i pro M9, není ověřeno → nejisté, ne OUT.

## 0. Podmínky zkoušky
- IN: bez kalkulačky a tabulek, jen psací a rýsovací potřeby; čísla musí jít spočítat ručně. V sešitu vytištěno: druhé mocniny 11–20, π ≐ 3,14 a π ≈ 22/7, obvod a obsah kruhu (a dosud tři vzorce (a ± b)², a² − b²; zda zůstanou v roce 2027, není známo).
- IN: elementární aritmetika a učivo 1. stupně (čtyři operace, písemné algoritmy, jednoduché zlomky) nepotřebuje žádnou dovednost ze seznamu.

## 1. Číslo a proměnná
- 1a IN: druhá mocnina a odmocnina (zpaměti 1–10, 10, 100, 1000, desetiny, setiny, tisíciny; písemně druhá mocnina přirozených a desetinných čísel; číselné výrazy s nimi; geometrický význam druhé mocniny). LIMIT: jen druhá mocnina; odmocňuje se jen dokonalý čtverec. OUT: třetí a vyšší mocniny (kromě jednotek cm³ a objemu krychle a³), záporné a celé exponenty, zápis 10ⁿ, třetí odmocnina, usměrňování a částečné odmocňování (√8 = 2√2). OUT-27: pravidla pro odmocninu zlomku a součinu (√(a/b) = √a/√b, √(ab) = √a·√b). Druhá mocnina zlomku a součinu zůstává.
- 1b IN: procenta (základ, procentová část, počet procent), finanční pojmy (jistina, úroková míra, úrok, úrokovací období, daň, inflace, půjčka, úvěr), úrok z vkladu za jeden rok a daň z úroku, dvě procentové změny po sobě. LIMIT: úrok za jeden rok. OUT: složené úročení přes více období vzorcem, anuity, RPSN.
- 1c IN: proměnná, výraz, člen, jednočlen, mnohočlen; zápis textu výrazem; hodnota výrazu; sčítání, odčítání a násobení mnohočlenů; vytýkání; umocnění dvojčlenu (a ± b)². LIMIT: výsledek nejvýše druhého stupně; jen +, −, ·. OUT: dělení mnohočlenů, lomené výrazy s proměnnou ve jmenovateli, podmínky, (a ± b)³, rozklad trojčlenu typu x² + 5x + 6. OUT-27: rozklad na součin podle vzorců a² − b², (a + b)², (a − b)² (ani doplnění trojčlenu na čtverec dvojčlenu).
- 1d IN: lineární rovnice ekvivalentními úpravami, zkouška, rovnice bez řešení a s nekonečně mnoha řešeními, rovnice ze slovní úlohy. LIMIT: lineární (x² se smí objevit jen tak, že se odečte); x² = a s dokonalým čtvercem jen z geometrie (strana z obsahu). OUT: kvadratické rovnice, neznámá ve jmenovateli, absolutní hodnota v rovnici, parametr, řešení nerovnic a intervaly.
- 1e IN: soustava dvou lineárních rovnic se dvěma neznámými, jakoukoli metodou; slovní úlohy. OUT: 3 × 3, nelineární soustavy, matice, determinanty, Cramerovo pravidlo.
- 1f IN: modelování situací rovnicí, ověření reálnosti výsledku.
- 1g IN (B1): násobek, dělitel, prvočíslo, číslo složené, rozklad na prvočísla, znaky dělitelnosti 2, 3, 4, 5, 6, 8, 10, dělení se zbytkem; celá a racionální čísla, číselná osa, opačné číslo; desetinná čísla, zaokrouhlování, odhady; všechny operace se zlomky, smíšená čísla, složené zlomky; poměr (dělení v poměru, změna v poměru, postupný a převrácený poměr). LIMIT: NSN a NSD jen dvou čísel (OUT-27: tří čísel). OUT: jiné číselné soustavy (dvojková), iracionální čísla jako pojem, množiny a množinové zápisy. UNSURE-27: absolutní hodnota, periodická čísla, promile.

## 2. Závislosti, vztahy a práce s daty
- 2a IN: statistický soubor, znak, šetření, četnost, aritmetický průměr, tabulky, sloupcové a kruhové diagramy (procenta a úhly, celý kruh 360°), čtení grafů. LIMIT: jen aritmetický průměr. OUT: medián, modus, rozptyl, směrodatná odchylka, pravděpodobnost.
- 2b IN: přímá a nepřímá úměrnost (tabulkou, rovnicí, grafem), trojčlenka, funkční vztah v textu, společná práce, pohyb s = v·t, směsi, měřítko mapy a plánu. LIMIT: jen přímá a nepřímá úměrnost. OUT: lineární funkce y = kx + q s q ≠ 0, směrnice, kvadratická funkce, definiční obor a obor hodnot.
- 2c IN: bod v pravoúhlé soustavě souřadnic (vyznačit, přečíst). OUT: vzdálenost bodů a střed úsečky vzorcem, rovnice přímky, analytická geometrie.
- 2d IN: jednotky délky, obsahu, objemu, hmotnosti, času, úhlu a jejich převody.

## 3. Geometrie v rovině a prostoru
- 3a IN: úhly (druhy, stupně a minuty, vedlejší, vrcholové, souhlasné, střídavé), součet úhlů trojúhelníku, úhly v mnohoúhelníku rozkladem na trojúhelníky; trojúhelníky (druhy, výška, trojúhelníková nerovnost), čtyřúhelníky, pravidelné mnohoúhelníky; shodnost a podobnost trojúhelníků (sss, sus, usu, uu, poměr podobnosti); osová a středová souměrnost. OUT: goniometrie (sin, cos, tg), vektory, posunutí, otočení, stejnolehlost. UNSURE-27: těžnice, samodružný bod, úhly 60°/90°/45° bez úhloměru, konstrukce pravidelného šesti- a osmiúhelníku.
- 3b IN: obvod a obsah čtverce, obdélníku, trojúhelníku, rovnoběžníku, lichoběžníku, složených útvarů a útvarů ve čtvercové síti; rozměr z obsahu nebo obvodu.
- 3c IN: Pythagorova věta v rovině a v tělesech (stěnové úhlopříčky krychle a kvádru), praktické úlohy. LIMIT: čísla tak, aby výsledek šel spočítat ručně (celočíselné trojice). Tělesová úhlopříčka není jmenována → nejisté.
- 3d IN: kružnice, kruh, obvod a obsah kruhu vzorcem (π jako 3,14, 22/7 nebo ponechané π), půlkruh, čtvrtkruh a jednoduché části kruhu; vzájemná poloha kružnice a přímky (tečna, sečna, vnější přímka) a dvou kružnic. OUT: délka oblouku a obsah výseče vzorcem s n°/360° (jen jako nejisté, ne OUT, když jde o jednoduchý zlomek kruhu). OUT-27: konstrukce tečny v bodě kružnice, kružnice opsaná trojúhelníku, Thaletova kružnice při konstrukci pravoúhlého trojúhelníku. Thaletova věta při výpočtu úhlů je ve specifikaci jen u konstrukce → nejisté.
- 3e IN: konstrukce (osa úsečky a úhlu, kolmice, rovnoběžka, trojúhelníky a čtyřúhelníky ze zadaných prvků, rozbor, všechna řešení), rýsovací potřeby.
- 3f IN: krychle, kvádr, kolmý a pravidelný hranol: objem, povrch, síť, volné rovnoběžné promítání, pohledy; tělesa z krychliček; jehlan: rozpoznání, síť, pohledy, metrické a polohové vlastnosti; rozpoznání válce, koule a kužele podle tvaru (A1). LIMIT: objem a povrch jehlanu nejsou jmenovány → nejisté. OUT: objem a povrch kužele, objem a povrch koule. OUT-27: odhad a výpočet objemu a povrchu válce (i plášť), slovní úlohy na kouli (poloměr, průměr).

## 4. Nestandardní aplikační úlohy a problémy
- 4a IN: úlohy řešené úvahou se zdůvodněním, běžné algoritmy v praktických úlohách, spojování témat, prostorová představivost, netradiční geometrické úlohy, číselné a obrázkové řady, n-tý člen jako pravidlo.
- 4b IN: jednoduché strategické a kombinatorické úlohy řešené systematickým vypsáním. OUT: kombinatorické vzorce (faktoriál, n!, kombinační číslo, variace, permutace vzorcem), pravděpodobnost, aritmetická a geometrická posloupnost se vzorci pro součet.
