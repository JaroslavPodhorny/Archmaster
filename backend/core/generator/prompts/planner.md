Navrhni {count} briefů pro úlohy na téma „{topic_name}“ (`{topic_id}`).

## Jak CERMAT téma testuje

{profile}

## Úlohy, které už k tématu v bance jsou ({bank_count})

{bank}

## Pravidla (kontroluje je program; brief, který je poruší, se zahodí)

- Tyto dovednosti musí být hlavní dovedností aspoň jednoho briefu: {required}
- Hlavní dovednost (skill) vybírej jen z: {allowed}
- Druhá dovednost (second_skill) je nepovinná, nejvýš jedna: dovednost z jiného tématu nebo z tohoto, kterou skutečné úlohy s hlavní dovedností spojují (viz spojení a dvojice výše). Bez ní napiš prázdný text.
- Tyto druhy situací jsou v bance nejčastější, teď je nepoužívej: {avoid}
- Každý brief má jiný druh situace (situation_kind).
- Žádné dva briefy nemají stejnou hlavní dovednost i stejný směr otázky.{retry}

## Co brief obsahuje

- skill, second_skill: identifikátory dovedností (např. VZT.PROC.cast).
- situation_kind: druh situace obecně, dvěma až třemi slovy („sport“, „vaření a recepty“, „doprava“).
- situation: jedna věta s konkrétní novou situací. Ne situace skutečné úlohy CERMAT ani úlohy z banky.
- direction: „dopředu“ (z daných údajů se počítá výsledek), „zpětně“ (výsledek je známý, hledá se výchozí hodnota) nebo „posouzení“ (žák rozhoduje, které tvrzení platí).
- format: „otevřená“ nebo „výběr A–E“. Střídej je; v testu převažují úlohy s výběrem odpovědi.
- move: jedna věta, co musí žák pochopit nebo udělat, bez čísel.
- why_new: jedna věta, čím se úloha liší od úloh v bance a od ostatních briefů.
