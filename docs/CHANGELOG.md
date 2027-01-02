# Historie změn dokumentace

## Verze 1.60 – 2. 1. 2027

- `13` 0.3 (zkušební port 8195, protože 8096 používá Jellyfin; číselníky
  příloh), `03` 0.73 (kapitola 8), `07` 0.96, `00_README` 1.05,
- migrace `materials.0011`: výchozí kategorie a role příloh jen do prázdných
  tabulek,
- číselníky v administraci mají české popisky, bez změny modelu a oprávnění.

## Verze 1.59 – 2. 1. 2027

- `02` 0.99 (kapitola 3), `03` 0.72 (kapitola 5.2), `06` 1.32
  (bod 271), `07` 0.95, `10` 0.52 (kapitoly 9.1 a 17.3), `00_README`
  1.04: rychlé přidání matky, otce, dítěte, manžela a sourozence
  (`/osoby/<id>/rodina/…/`); `?v=20270102-rodina`,
- bez migrace a bez nového oprávnění.

## Verze 1.58 – 2. 1. 2027

- `10` 0.51 (kapitoly 17, 18 a 25 nově, 9 a 24 doplněny), `06` 1.31
  (bod 270), `07` 0.94, `00_README` 1.03: boční panel pro zápis
  a výběr Co přidat (`/osoby/<id>/pridat/`); `?v=20270102-panel`,
- oprava: tlačítko Zpět po uložení neotevře už odeslaný formulář,
- bez migrace a bez nového oprávnění.

## Verze 1.57 – 2. 1. 2027

- `10` 0.50 (kapitoly 8.1, 9 a 10 nově, 11 až 16 opraveny), `02` 0.98
  (kapitola 3), `06` 1.30 (body 268 a 269), `07` 0.93, `00_README`
  1.02: karta osoby na jedné stránce bez záložek, časová osa Život;
  `?v=20270102-karta`,
- změna řazení na kartě: záznam bez data je až za známými daty,
- bez migrace a bez nového oprávnění.

## Verze 1.56 – 2. 1. 2027

- `10` 0.49 (kapitoly 4.1 až 4.4, 5, 6, 7.1), `06` 1.29 (bod 267), `07` 0.92,
  `00_README` 1.01: svislá navigace, nabídka účtu, nabídky „⋯“, ostré rohy,
  kontrast barev a písma Inter a Source Serif 4; `?v=20270102-vzhled`,
- oprava: po návratu tlačítkem Zpět se `stemma.js` nespouští podruhé,
- bez migrace a bez nového oprávnění.

## Verze 1.55 – 2. 1. 2027

- `02` 0.97, `03` 0.71, `06` 1.28 (body 264 až 266), `07` 0.91, `10` 0.48,
  `11` 0.88, `00_README` 1.00: datum v jednom textovém poli, okamžité
  potvrzení, otevřené období a jednotný zápis data; `?v=20270102-datum`,
- migrace `people.0012`: dvě omezení proti dvojímu otevřenému období vztahu,
- bez nového oprávnění.

## Verze 1.54 – 31. 12. 2026

- `06` 1.27 (body 262 a 263, mění bod 255), `13` 0.2, `02` 0.96, `04` 0.69,
  `07` 0.90, `00_README` 0.99: zálohy jsou vždy šifrované (ZIP s WinZip
  AES-256), správa klíče a obnova s opsaným klíčem,
- nové závislosti `pyzipper` 0.4.0 a `pycryptodomex` 3.24.2,
- bez modelu, migrace a nového oprávnění.

## Verze 1.53 – 31. 12. 2026

- nový `13_NASAZENI_A_ZALOHY.md` 0.1; `02` 0.95, `04` 0.68, `06` 1.26 (body 260
  a 261), `07` 0.89, `00_README` 0.98: soubory pro Docker, skript `nasadit.sh`
  a návod k nasazení, zálohám a obnově,
- bez modelu, migrace a nového oprávnění.

## Verze 1.52 – 31. 12. 2026

- `02` 0.94, `04` 0.67, `06` 1.25 (body 258 a 259), `07` 0.88, `10` 0.47,
  `00_README` 0.97: stránka Zálohy, stažení do počítače a připomínka na
  Přehledu; `?v=20261231-zalohy`,
- bez modelu, migrace a nového oprávnění.

## Verze 1.51 – 31. 12. 2026

- `06` 1.24 (body 254 až 257), `07` 0.87, `00_README` 0.96: záloha, ověření
  a obnova z příkazové řádky, nová aplikace `backups` bez modelů,
- bez modelu, migrace a nového oprávnění.

## Verze 1.50 – 31. 12. 2026

- `02` 0.93, `04` 0.66, `06` 1.23 (body 250 až 253), `07` 0.86, `10` 0.46,
  `00_README` 0.95: produkční režim z proměnných prostředí, kontrola běhu,
  chybové stránky a změna vlastního hesla,
- výjimka pro demo správce Koše zrušena, demo účet v produkci hlásí
  `check --deploy`,
- bez modelu, migrace a nového oprávnění.

## Verze 1.49 – 31. 12. 2026

- karta Události a detail události nenabízejí úpravu, archivaci, smazání ani
  správu účastníků, je-li některý účastník skrytý, archivovaný nebo smazaný,
- záhlaví osoby se na úzké šířce zalamuje,
- tlačítka pro přidání vztahu jsou v nabídce „Přidat vztah“,
- bez modelu, migrace a nového oprávnění.

## Verze 1.48 – 31. 12. 2026

- `02` 0.92, `03` 0.70, `07` 0.85, `10` 0.45, `00_README` 0.94: stav rodinných
  událostí a vazeb srovnaný se skutečností,
- `seed_demo_data` doplňuje sňatek se svědkem, křest s kmotrem, rozvedenou
  dvojici a ruční sourozeneckou vazbu, vše s autorem demo Editor,
- bez modelu a migrace.

## Verze 1.47 – 31. 12. 2026

- `02` 0.91, `04` 0.65, `06` 1.22 (body 247 až 249), `10` 0.44, `00_README`
  0.93: zápis jiné události, sourozeneckých vazeb, rodinného přátelství a jiné
  vazby,
- bez modelu, migrace a nového oprávnění.

## Verze 1.46 – 31. 12. 2026

- `02` 0.90, `03` 0.69, `04` 0.64, `06` 1.21 (body 245 a 246), `10` 0.43,
  `00_README` 0.92: správa vedlejších účastníků v detailu události a
  kmotrovství odvozené ze křtu,
- bez modelu, migrace a nového oprávnění.

## Verze 1.45 – 31. 12. 2026

- `02` 0.89, `03` 0.68, `04` 0.63, `06` 1.20 (body 243 a 244), `10` 0.42,
  `00_README` 0.91: manželství a bývalé manželství odvozené ze sňatků a rozvodů
  na kartě Vztahy a v PDF,
- bez modelu a migrace.

## Verze 1.44 – 31. 12. 2026

- `02` 0.88, `06` 1.19 (body 236–242), `10` 0.41, `00_README` 0.90: zápis,
  úprava, archiv a Koš sňatku a rozvodu; popisky účastníků na kartě, v detailu,
  archivu a PDF,
- bez modelu a migrace.

## Verze 1.43 – 31. 12. 2026

- `06` 1.18 (bod 235): karta osoby a PDF neukazují název místa, které
  uživatel nevidí,
- bez modelu a migrace.

## Verze 1.42 – 31. 12. 2026

- opravy: formuláře vazby na hrob znovu vykreslují pole; hledání osob už
  nereaguje na selecty a hledací pole mimo svůj formulář; nadpisy sekcí se na
  mobilu správně zalamují; `?v=20261231-fixes`,
- bez modelu a migrace.

## Verze 1.41 – 30. 12. 2026

- `02` 0.87, `04` 0.62, `06` 1.17 (bod 234), `07` 0.84, `10` 0.40,
  `00_README` 0.89: vazby na hrob v osobním Koši; roadmapa (fáze 4 až 6),
  specifikace a index srovnané se skutečným stavem,
- `seed_demo_data` přidává místa, bydliště a společný hrob,
- bez modelu a migrace.

## Verze 1.40 – 30. 12. 2026

- `02` 0.86, `04` 0.61, `06` 1.16 (body 230–233, uzavřená otázka pohřeb a
  hrob), `07` 0.83, `10` 0.39, `00_README` 0.88: zápis, archiv a obnova
  hrobových míst osoby,
- datová migrace `accounts.0014` (oprávnění), bez změny modelu,
- karta Hrobová místa a PDF ukazují jen nearchivované vazby (mění bod 195).

## Verze 1.39 – 30. 12. 2026

- `02` 0.85, `04` 0.60, `06` 1.15 (bod 229), `07` 0.82, `10` 0.38,
  `00_README` 0.87: bydliště v osobním Koši,
- bez modelu a migrace.

## Verze 1.38 – 30. 12. 2026

- `02` 0.84, `04` 0.59, `06` 1.14 (body 226–228), `07` 0.81, `10` 0.37,
  `00_README` 0.86: zápis, archiv a obnova bydlišť na kartě osoby,
- datová migrace `accounts.0013` (oprávnění), bez změny modelu,
- karta Bydliště a PDF ukazují jen nearchivované záznamy (mění bod 194).

## Verze 1.37 – 30. 12. 2026

- `02` 0.83, `04` 0.58, `06` 1.13 (body 222–225), `07` 0.80, `10` 0.36,
  `11` 0.87, `00_README` 0.85: sekce Místa (`/mista/`) se zápisem a archivem,
  `?v=20261230-places`,
- datové migrace `places.0010` (typy míst) a `accounts.0012` (oprávnění),
- archivované místo zůstává u událostí vidět a událost lze dál upravit,
- bez změny modelu.

## Verze 1.36 – 30. 12. 2026

- oprava našeptávače osob (převzato z `63eab3c`): po zavření klávesou Escape
  se po výměně obsahu přes HTMX znovu neobjeví; otevře ho další psaní nebo
  šipka dolů, `?v=20261230-suggestions-escape`,
- bez modelu a migrace.


## Verze 1.35 – 7. 12. 2026

- `02` 0.82, `10` 0.35, `06` 1.12 (bod 221), `07` 0.79: adoptivní, nevlastní a
  pěstounští rodiče a poručenství v UI, nové URL
  `/osoby/<id>/vztahy/porucnik/pridat/`, `?v=20261207-relationship-types`,
- bez modelu a migrace.



## Verze 1.34 – 7. 12. 2026

- `04` 0.57, `06` 1.11 (doplněk bodu 219): skupina Správce dostává
  `people.add_personname` a `people.change_personname` (migrace `accounts.0011`),
  přímé přidělení demo Správci zrušeno.



## Verze 1.33 – 7. 12. 2026

- `02` 0.81, `04` 0.56, `06` 1.10 (body 218–220): anonym vidí jen veřejná
  alternativní jména, skupina Editor dostává oprávnění k alternativním jménům
  (migrace `accounts.0010`), nový typ „Jazyková podoba jména“ (`people.0011`).



## Verze 1.32 – 7. 12. 2026

- `02` 0.80, `10` 0.34, `06` 1.09 (bod 217): alternativní jména osoby
  (sekce Další jména, archiv jmen, URL `/osoby/<id>/jmena/...`),
- oprávnění `people.add_personname` a `people.change_personname` jen přímo
  na DEBUG demo účtech, systémové skupiny beze změny,
- bez modelu a migrace.



## Verze 1.31 – 7. 12. 2026

- `12` 0.12 (doplněk A k ACP-011), `06` 1.08 (bod 216, uzavřen dluh dvou
  košů), `02` 0.79, `04` 0.55, `00_README` 0.84: smazané zdravotní záznamy
  v osobním Koši, bez trvalého smazání,
- zrušeny `/osoby/<id>/zdravi/kos/` a
  `/osoby/<id>/zdravi/<id>/obnovit-odstraneny/`,
- bez modelu, migrace a oprávnění.



## Verze 1.30 – 7. 12. 2026

- `02` 0.78, `06` 1.07 (bod 215), `10` 0.33, `04` 0.54, `00_README` 0.83:
  trvalé smazání z Koše odpojí přílohy a zdroje; blokují jen napojení, která
  actor nesmí vidět,
- bez modelu, migrace a oprávnění.



## Verze 1.29 – 7. 12. 2026

- `02_FUNKCNI_SPECIFIKACE.md` 0.77 a `10_UI_UX_NAVRH.md` 0.32: souhrnná
  stránka Archiv osoby (`/osoby/<id>/archiv/`), odkaz **Archiv (N)** na
  kartě a **Celý archiv osoby** v dílčích archivech,
- bez modelu, migrace a oprávnění.

## Verze 1.28 – 7. 12. 2026

- `00_README.md` 0.82: lokální spuštění (`start_stemma_test.cmd` /
  `start_stemma_demo.cmd`) a proměnná `STEMMA_DEMO_PASSWORD`,
- `bootstrap_demo_accounts` čte heslo z `STEMMA_DEMO_PASSWORD` bez dotazu,
  stejná validace, chybová hláška heslo nevypisuje,
- `.gitattributes`: `*.cmd` a `*.ps1` s konci řádků CRLF,
- bez modelu, migrace, oprávnění a ACP.

## Verze 1.27 – 7. 12. 2026

- `12_ARCHITEKTONICKA_ROZHODNUTI.md` 0.11 (doplněk A k ACP-007),
  `02_FUNKCNI_SPECIFIKACE.md` 0.76 a `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 1.06
  (bod 214): římské pořadí jmenovců smí u osoby bez aktivního narození
  vycházet z jediného viditelného narození v archivu nebo koši, jen pro
  řazení,
- bez modelu, migrace a oprávnění.

## Verze 1.26 – 1. 12. 2026

- `00_README.md` 0.81 a `10_UI_UX_NAVRH.md` 0.31: typ události se bez
  vlastního názvu zobrazuje jen jednou, osoba v potvrzení trvalého smazání
  události, demo vazby v `seed_demo_data` s idempotencí vůči archivu a Koši,
- bez modelu, migrace, oprávnění a ACP.

## Verze 1.25 – 1. 12. 2026

- `00_README.md` 0.80, `10_UI_UX_NAVRH.md` 0.30 a
  `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 1.05: texty Koše (skloňování počtu
  položek, rozlišené potvrzení trvalého smazání vazby a události, „Kromě
  správce ji nikdo jiný neuvidí.“),
- demo data: události s autorem demo Editor (jedna záměrně bez autora),
  čitelné názvy a popisy, identifikační klíč mimo viditelné texty,
  idempotentní oprava starších ukázek,
- bez modelu, migrace, oprávnění a ACP.

## Verze 1.24 – 1. 12. 2026

- `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 1.04 (bod 213, deploy checklist,
  známý dluh Koše zdravotních záznamů), `04_UZIVATELSKE_ROLE_A_PRAVA.md`
  0.53 (5.13), `02_FUNKCNI_SPECIFIKACE.md` 0.75 a `00_README.md` 0.79:
  mazat do Koše smí jen autor položky a admin (bez autora jen admin),
  deploy check `common.E001` proti dočasnému adminovi Koše, vysypání
  Koše po položkách s ponecháním položek s přílohami nebo zdroji,
  údaj „Smazal“ pro admina a jednotná identifikace osob v Koši,
- bez modelu, migrace, oprávnění a ACP.

## Verze 1.23 – 1. 12. 2026

- `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 1.03 (bod 212),
  `04_UZIVATELSKE_ROLE_A_PRAVA.md` 0.52 (5.13), `02_FUNKCNI_SPECIFIKACE.md`
  0.74, `10_UI_UX_NAVRH.md` 0.29, `07_ROADMAPA.md` 0.78 a `00_README.md` 0.78:
  smazání událostí a vazeb osoby do osobního Koše (`/kos/`) nezávisle na
  archivaci, obnova do stavu před smazáním, trvalé smazání a vysypání
  vlastního Koše; koše všech vidí jen admin,
- **dočasné pravidlo, které se musí při deployi změnit:** admin Koše je
  superuser a navíc demo správce `stemma-demo-administrator` při `DEBUG`,
- bez modelu, migrace, oprávnění a ACP.

## Verze 1.22 – 1. 12. 2026

- `10_UI_UX_NAVRH.md` 0.28 a `02_FUNKCNI_SPECIFIKACE.md` 0.73: jednotná
  identifikace osoby ve vztazích (jméno, římské pořadí, „(nar. rok)“, u
  jmenovce bez viditelného roku „(bez data narození)“) na kartě Vztahy, ve
  formuláři úpravy, v archivu vztahů a jeho potvrzeních, v detailu události,
- čistě zobrazení; bez modelu, migrace, oprávnění a ACP.

## Verze 1.21 – 1. 12. 2026

- `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 1.02 (bod 211),
  `02_FUNKCNI_SPECIFIKACE.md` 0.72, `07_ROADMAPA.md` 0.77 a `00_README.md` 0.77:
  archivovaná rodičovská hrana se nepočítá do kontroly cyklu; cyklus se při
  obnově archivované vazby kontroluje proti aktivním hranám a obnova s cyklem
  se odmítne českou hláškou (mění pravidlo z řezu 2b),
- bez modelu, migrace, oprávnění a ACP.

## Verze 1.20 – 1. 12. 2026

- `02_FUNKCNI_SPECIFIKACE.md` 0.71, `10_UI_UX_NAVRH.md` 0.27,
  `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 1.01 (bod 210), `07_ROADMAPA.md` 0.76 a
  `00_README.md` 0.76: archivace a obnova vztahů osoby (rodič, dítě, partner)
  se samostatným seznamem Archiv pod kartou Vztahy,
- dotazy „současného pohledu“ na vazby (přehled, sourozenci, PDF) vylučují
  archivované vazby; vytvoření stejné vazby jako archivované vrací hlášku o
  archivu; čtení v Materials beze změny,
- nezahrnuto: soft-delete a Koš, ostatní typy vztahů, souhrnná stránka Archiv,
  hromadné operace; bez modelu, migrace, oprávnění a ACP.

## Verze 1.19 – 1. 12. 2026

- `02_FUNKCNI_SPECIFIKACE.md` 0.70, `10_UI_UX_NAVRH.md` 0.26,
  `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 1.00 (bod 209), `07_ROADMAPA.md` 0.75 a
  `00_README.md` 0.75: archivace a obnova událostí osoby se samostatným
  seznamem Archiv, s nepovinným důvodem a upozorněním u narození a úmrtí,
- archivované události se nevydávají a nezapočítávají do odvozených údajů;
  duplicita typů „jednou na osobu“ je nepočítá, obnova při existující aktivní
  události téhož typu se odmítá (mění pravidlo z řezu 1b),
- nezahrnuto: vztahy, soft-delete a Koš, souhrnná stránka Archiv, hromadné
  operace, zobrazení autora archivace; bez modelu, migrace, oprávnění a ACP.

## Verze 1.18 – 1. 12. 2026

- `10_UI_UX_NAVRH.md` 0.25: označení povinných polí ve formulářích (hvězdička,
  skrytý text „povinné“, `aria-required`, legenda) podle skutečného stavu pole
  přes sdílené šablony,
- stránka 404: nepřihlášený uživatel vidí větu s odkazem na přihlášení, text
  404 je stejný pro neexistující i skrytý obsah; návrat po přihlášení zůstává
  na `/`,
- čistě UI změna, bez modelu, migrace, oprávnění a ACP.

## Verze 1.17 – 30. 11. 2026

- `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 0.99 a `07_ROADMAPA.md` 0.74:
  zaznamenána otevřená otázka propojení pohřbu s hrobovým místem; řeší se až
  v řezu zápisu hrobových míst, formulář pohřbu zatím pole hrobu nemá,
- pouze dokumentace; kód, model, migrace, oprávnění ani ACP se nemění.

## Verze 1.16 – 30. 11. 2026

- `02_FUNKCNI_SPECIFIKACE.md` 0.69, `10_UI_UX_NAVRH.md` 0.24,
  `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 0.98 (bod 208), `07_ROADMAPA.md` 0.73 a
  `00_README.md` 0.74: zápis křtu, pohřbu, vzdělání, absolvování, vojenské
  služby a zaměstnání v person-centric shellu,
- jednou na osobu birth, death, baptism, funeral; opakovatelné education,
  graduation, military_service, employment s povinným názvem; datum od–do jen
  u typů s `supports_date_range`,
- jediná konfigurace typů `events/life_events.py`; karta Události s jednou
  nabídkou „Přidat událost“; odkaz Upravit na detailu pro všechny typy,
- nezahrnuto: správa účastníků, ochrana proti dvojímu odeslání, chronologické
  řazení, typy marriage, divorce, relocation a other; bez modelu, migrace,
  oprávnění a ACP.

## Verze 1.15 – 29. 11. 2026

- `02_FUNKCNI_SPECIFIKACE.md` 0.68, `10_UI_UX_NAVRH.md` 0.23,
  `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md` 0.97 (bod 207), `07_ROADMAPA.md` 0.72 a
  `00_README.md` 0.73: read-only detail události
  `/osoby/<person_id>/udalosti/<event_id>/` v person-centric shellu,
- účastníci se zobrazují jen při viditelné osobě, bez stopy po skrytých;
  poznámka účastníka, DeathDetail, materiály a historie změn se nezobrazují,
- karta Události odkazuje každou položkou na detail; zápis jiných typů událostí
  a správa účastníků zůstávají plánované,
- bez nového modelu, migrace, oprávnění či ACP.

## Verze 1.14 – 25. 11. 2026

- `02_FUNKCNI_SPECIFIKACE.md` 0.67: vyhledávání osob zahrnuje odvozené římské
  pořadí; token podobný římské číslici se porovnává přesně („I.“ nenajde
  „II.“), kombinace „dvorak ii“ i „josef dvorak ii.“ fungují,
- tokeny bez písmene a číslice (např. „.“) se ignorují, dříve „.“ našla každého
  s datem narození; stejné pravidlo má klientský filtr výběru osoby u vztahu,
- model, migrace ani oprávnění se nemění; pořadí vychází jen z viditelných osob.

## Verze 1.13 – 25. 11. 2026

- `04_UZIVATELSKE_ROLE_A_PRAVA.md` 0.51, `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md`
  0.96 (bod 206), `02_FUNKCNI_SPECIFIKACE.md` 0.66, `10_UI_UX_NAVRH.md` 0.22 a
  `00_README.md` 0.72: skupina Správce získává všechna zápisová oprávnění
  Editora (`people.add_person`, `events.add_event`, `events.change_event`,
  `people.add_relationship`, `people.change_relationship`) datovou migrací
  `accounts.0009` a bootstrapem `stemma-demo-administrator`; prozatímní
  rozhodnutí uživatele z 25. 11. 2026,
- nahrazuje „Správce je automaticky nezískává“ u osob, událostí a vztahů;
  use-cases, views ani autorizační logika se nemění, Čtenář a Editor také ne.

## Verze 1.12 – 25. 11. 2026

- `10_UI_UX_NAVRH.md` 0.21: výběr osoby ve formuláři vztahu rozlišuje
  jmenovce římským pořadím a rokem narození („Dvořák Josef II. (nar. 1921)“),
  jen z údajů viditelných pro actora; skrytý rok se do textu nedostane,
- klientské vyhledávání hledá i v novém textu; model, migrace ani oprávnění
  se nemění.

## Verze 1.11 – 25. 11. 2026

- `10_UI_UX_NAVRH.md` 0.20: formulář vytvoření vztahu (rodič, dítě, partner)
  doplňuje nad výběrem osoby progresivní klientské vyhledávání bez ohledu na
  diakritiku a velikost písmen a oznámení vybrané osoby přes `aria-live`;
  bez JavaScriptu zůstává obyčejný výběr,
- vyhledávání neoznačuje formulář jako neuložený a nikdy neskryje vybranou
  osobu; nabídka protistran, oprávnění ani serverová validace se nemění,
- převzato jen z klientské části zálohy `codex/vztahy-lokalni` (`da17c2d`);
  model, migrace, permission ani ACP nevznikly.

## Verze 1.10 – 25. 11. 2026

- kořenový `CLAUDE.md` je stručný pracovní vstup pro Claude Code: aktivní
  větev, závazná architektonická pravidla, příkazy a mapa dokumentů podle
  oblasti; podrobná procesní pravidla zůstávají v `AGENTS.md`,
- aplikační kód, architektura ani ACP se nemění.

## Verze 1.09 – 25. 11. 2026

- karta Vztahy osoby doplňuje full-page/HTMX formuláře pro vytvoření rodiče,
  dítěte a partnera a úpravu existujících vazeb `biological_parent` a `partner`;
  typ i orientaci určuje akce, účastníky nelze při úpravě měnit,
- úzké actor-aware use-cases vyžadují `people.add_relationship`, respektive
  `people.change_relationship`, čerstvého aktivního actora, aktivní viditelnou
  osobu i protistranu a viditelnou navrženou access úroveň; výběr protistrany
  je omezen na autorizovaný person browser,
- datová migrace `accounts.0008` přiděluje obě existující Relationship
  permissions pouze skupině Editor a lokální demo bootstrap je s tímto
  kontraktem synchronizovaný,
- zápis deleguje na existující atomické služby včetně kontroly cyklu a
  duplicity; obecná hláška porušeného omezení se převádí na českou zprávu,
- ostatní typy vazeb, lifecycle a Relationship Materials UI zůstávají mimo
  tento řez; nevznikla nová permission, model ani ACP.

## Verze 1.08 – 25. 11. 2026

- aktivní vývojová větev je nově `agent/rc-0.2-dev`, vytvořená z `9f596f7`,
  posledního commitu `agent/rc-0.2` před změnami pro nástroje Cezar/swarm,
- `agent/rc-0.2` je pozastavená a uchovaná pro pozdější použití; bez
  výslovného souhlasu se do ní dál nevyvíjí ani se nemerguje,
- `AGENTS.md`, `00_README.md` a `07_ROADMAPA.md` odkazují na novou větev;
  aplikační kód, architektura ani ACP se nemění.

## Verze 1.07 – 6. 11. 2026

- karta Události osoby doplňuje samostatné full-page/HTMX formuláře pro
  vytvoření a úpravu systémového narození a úmrtí; typy `birth`/`death` a role
  `born_person`/`deceased_person` nejsou uživatelsky měnitelné,
- úzké actor-aware use-cases vyžadují `events.add_event`, respektive
  `events.change_event`, čerstvého aktivního actora, viditelnou aktivní osobu a
  při úpravě také viditelnou aktivní událost propojenou přesnou rolí,
- datová migrace přiděluje obě existující Event permissions pouze skupině
  Editor a lokální demo bootstrap je s tímto kontraktem synchronizovaný,
- server ověřuje současný i navržený access a strukturované místo; úprava
  zachovává identitu události i všechny ostatní participanty, vyžaduje
  viditelnost jejich aktivních osob a deleguje na existující atomické
  agregátní služby včetně pravidla jedné měkce neodstraněné životní události
  daného typu na osobu; archivace slot neuvolní,
- úspěšný HTMX zápis aktualizuje kartu, záhlaví a celý aktuální person browser,
  takže se bez reloadu projeví odvozený věk, stav, rok života a římské pořadí,
- obecný Event detail, zápis ostatních typů, participant management, lifecycle
  a Materials událostí zůstávají mimo tento řez; nevznikla nová permission,
  obecný permission framework ani nový ACP.

## Verze 1.06 – 5. 11. 2026

- person-centric seznam používá nový úzký actor-aware browser pro společné
  částečné hledání v základních a viditelných alternativních jménech i ve
  viditelném roce narození; porovnání nerozlišuje velikost ani diakritiku a
  veřejný dotaz je serverově omezen na 200 znaků,
- HTMX endpoint `/osoby/vysledky/` vrací nejvýše osm přístupných návrhů a
  filtrovaný seznam, zachovává otevřený detail, podporuje klávesnici a bezpečný
  empty state s oprávněnou akcí vytvoření osoby,
- filtr používá stávající kategorie a zachovává přiřazené neaktivní hodnoty;
  šest voleb řazení lze kombinovat s filtrem i hledáním,
- řazení podle narození vychází výhradně z jediné actorovi viditelné události a
  jejích technických mezí neúplného data; skryté, chybějící a nejednoznačné
  narození pořadí neprozrazuje a zůstává za známými hodnotami,
- nevznikl nový model, migrace, permission framework, vyhledávací engine ani ACP;
  zvláštní lifecycle filtr archivovaných osob a globální hledání mimo sekci
  Osoby zůstávají plánované.

## Verze 1.05 – 5. 11. 2026

- schválené přiřazení standardního `people.add_person` systémové skupině Editor
  je implementováno úzkou datovou migrací a sladěno s opakovatelným lokálním
  bootstrapem; Čtenář ani Správce nezískávají nové automatické oprávnění,
- person-centric shell zpřístupňuje oprávněnému aktivnímu actorovi full-page a
  HTMX formulář vytvoření osoby v pravém panelu,
- zápis deleguje na existující atomickou službu `create_person()`, nastavuje
  aktuálního actora jako autora a připouští pouze access úroveň dostupnou podle
  centrální policy,
- formulář vyžaduje alespoň jméno nebo příjmení a omezuje rozsah na tituly,
  jméno, příjmení, pohlaví, aktivní kategorii, poznámku a access; narození,
  úmrtí, vztahy, přílohy, životopis, ověření a lifecycle zůstávají mimo řez,
- po úspěchu HTMX současně zobrazí nový detail a nahradí celý seznam, takže se
  bez ručního reloadu zachová výběr, řazení a odvozené římské pořadí,
- nevznikl nový model, obecný permission framework ani ACP.
- cílené permission/create testy prošly 29/29 a přímo dotčená regrese 101/101;
  Django system check a kontrola migrací jsou čisté a izolovaný browser smoke
  prošel pro Editorův úplný HTMX tok i přímý POST Čtenáře odmítnutý 403.

## Verze 1.04 – 5. 11. 2026

- schválený řez **M3.5b – Nahrávání a připojování příloh k osobě** používá jediný
  actor-aware `upload_person_attachment()` s čerstvým `people.change_person`,
  aktivní viditelnou osobou, vlastním Vaultem a shodným povoleným access levelem
  přílohy i vazby,
- `AttachmentUploadInput` zpětně kompatibilně doplňuje zobrazovaný název, popis a
  access level; formulář navíc vybírá povinnou aktivní kategorii a roli vazby,
- upload a person link probíhají v jedné DB transakční a kompenzační hranici;
  selhání po blob write rollbackne metadata i vazbu a best-effort odstraní pouze
  nový blob přes chráněné Django Storage API bez překrytí původní chyby,
- karta Materiály nabízí oprávněnému uživateli full-page/HTMX akci Přidat
  přílohu, po úspěchu vrací aktualizovaný seznam a zachovává kontextové M3.4
  otevření a stažení,
- pokud chybí aktivní kategorie nebo role přílohy, UI nevydá nefunkční submit a
  zobrazí bezpečnou informaci o nutné konfiguraci katalogů,
- privacy/grant management, výběr již existující přílohy, editace, lifecycle,
  obecná reconciliace, nový model, migrace, permission framework ani ACP
  nevznikly.
- cílená regrese prošla 68/68 testy a Django system checkem; reálný browser
  ověřil anonymní odmítnutí, oprávněný formulář, výsledný seznam a M3.4
  otevření/stažení s HTTP 200. Automatizovaný browser multipart POST nebylo
  možné dokončit, protože dostupný in-app browser nepodporuje nativní file
  chooser; úplný upload a HTMX obnovu seznamu ověřuje cílený integrační test.

## Verze 1.03 – 5. 11. 2026

- řez **M3.5a – Uživatelské rozhraní pro prohlížení příloh** aktivuje kartu
  Materiály v detailu osoby ve full-page i HTMX režimu,
- karta načítá vazby přes existující actor-aware selector, zobrazuje základní
  metadata a pro Otevřít/Stáhnout používá výhradně kontextové M3.4 URL osoby a
  konkrétní vazby,
- neveřejné přílohy ani jejich metadata se neoprávněnému actorovi nevydají do
  HTML; prázdný a pouze skrytý seznam mají shodný bezpečný stav,
- nevznikl model, migrace, permission framework, upload, propojování, editace,
  mazání, grant management, náhled ani obecné Materials management UI.

## Verze 1.02 – 5. 11. 2026

- řez **M3.4 – Kontextové doručení příloh** přidává serverově autorizované GET
  otevření a stažení přes typ a ID konkrétního kontextu a ID explicitní vazby,
- delivery znovu vyhodnocuje target/link/Attachment access a lifecycle,
  `FileStatus.AVAILABLE` a u private přílohy aktivního ownera nebo validní grant;
  staff, superuser, obecná permission ani znalost URL nejsou bypass,
- podporované jsou kontexty osoby, události, zdravotního záznamu, vztahu,
  bydliště a hrobového místa; `PlaceAttachment` zůstává fail-closed a Health
  hranice výslovně váže vazbu na požadovaný `health_record_id`,
- blob se otevírá pouze přes `ProtectedAttachmentStorage`; obecná URL podle
  Attachment ID, storage key, filename nebo fyzické cesty nevzniká,
- inline/download `FileResponse` používá PDF/JPEG/PNG allowlist, bezpečný
  `Content-Disposition`, `nosniff`, `private, no-store` a `no-referrer`,
- neautorizovaný, neplatný, lifecycle-nepřípustný nebo fyzicky nedostupný cíl
  končí jednotnou 404 bez úniku citlivých metadat,
- DEBUG-only `bootstrap_attachment_delivery` vytvoří přes existující upload a
  person-link služby skutečný lokální blob a vypíše kontextové open/download
  URL pro ruční ověření bez hesla, storage key nebo fyzické cesty,
- stabilní diff prošel plnou sadou 1 681/1 681 testů, Django system checkem a
  nezávislým QA, security a dokumentačním/HTTP review,
- nevzniká model, migrace, permission, Materials UI, lifecycle orchestrace,
  audit downloadu, reconciliation, šifrování ani nový ACP.

## Verze 1.01 – 15. 10. 2026

- řez **M3.3 – Soukromé přílohy: žádosti a granty přístupu** přidává historické
  `AttachmentAccessRequest` a `AttachmentAccessGrant` s `PROTECT`, stavovými
  check constrainty a podmíněnou jedinečností pending requestu a aktivního
  grantu,
- actor-aware request odvozuje Attachment pouze z existujícího viditelného
  kontextového linku; approve/deny/revoke používají čerstvý request či grant a
  owner-only rozhodování nemá staff, superuser ani permission bypass,
- centrální private policy uznává aktivního ownera nebo aktivní validní grant,
  ale nikdy nenahrazuje target/link/Attachment access, lifecycle ani
  `FileStatus.AVAILABLE`,
- nová immutable presentation vrací bez owner/grant práva pouze
  `Soukromý dokument`; nevydává raw ORM objekt, citlivá metadata ani interní
  `storage_key`,
- migrace `materials.0010_attachment_access_requests_and_grants` je čistě
  strukturální; download, delivery, HTTP/UI, Materials Koš a lifecycle
  orchestrace zůstávají mimo M3.3,
- další plánovaný, tímto řezem neautorizovaný krok je
  **M3.4 – Kontextové doručení příloh**; ACP-012 zůstává beze změny.

## Verze 1.00 – 14. 10. 2026

- řez **M3.2 – Chráněné storage a bezpečný upload** zavádí privátní
  Vault-aware filesystem bez veřejného URL/path API a s rootem
  konfigurovatelným přes settings,
- actor-aware `upload_attachment()` zapisuje pouze do vlastního Vaultu,
  přijímá PDF/JPEG/PNG do 25 MiB a bezpečně normalizuje filename metadata,
- MIME, magic bytes a hlubší kontrolu zajišťuje explicitní allowlist, nově
  připnuté Pillow 12.3.0 a stávající pypdf 6.10.0; aktivní, vložený, šifrovaný
  nebo poškozený obsah se odmítá fail-closed,
- SHA-256 zůstává neunikátní, každý upload má nový opaque klíč a blob bez
  deduplikace; metadata přecházejí `pending -> available` až po blob write,
- DB rollback a kompenzační cleanup řeší známé chyby, aniž by cleanup překryl
  původní selhání; crash reconciliation zůstává mimo řez,
- nevznikl download, grant workflow, Materials UI, permission, model, migrace,
  šifrování ani nový ACP; browser/UI gate se nepoužívá.

## Verze 0.99 – 13. 10. 2026

- řez **M3.1 – Vault a vlastnictví příloh** zavádí `Vault` s jediným ownerem,
  povinný `Attachment.vault` a ownera odvozeného pouze z Vaultu,
- nový pevný `privacy_status` (`standard`, `private`) je ortogonální k
  `access_level`; actor-aware attachment selectory a Health link write hranice
  vydají private přílohu pouze aktivnímu vlastníkovi a cizí staff ani superuser
  nemají bypass,
- `Attachment` zakazuje současně vyplněné archive/delete timestampy, indexuje
  `(vault, deleted_at)` a bezpečný `__str__` už nikdy nepoužije `storage_key`,
- migrace `materials.0009_vault_attachment_ownership` vytvoří Vaulty existujícím
  uživatelům a zavede povinné vlastnictví bez nullable mezikroku; legacy demo
  přílohy vyžadují schválený reset vývojové DB,
- demo účty i technický health seed actor získávají Vault idempotentním
  use-casem; demo zdravotní příloha patří tomuto technickému actorovi,
- nový **ACP-012 – Vault, chráněné úložiště a přístup k přílohám** je
  autoritativním dlouhodobým kontraktem; storage, upload, download,
  request/grant, Materials UI, společný Koš a šifrování zůstávají mimo řez,
- původně navrhovaný M3.2 legacy ownership mezikrok byl zrušen, protože
  vývojová databáze neobsahuje hodnotná data a lze ji bezpečně obnovit ze seedu;
  nevznikla nová permission.

## Verze 0.98 – 13. 10. 2026

- dokumentační řez **M2.9 – Kořenový README pro GitHub** přidává krátký
  kořenový vstupní bod s milestone RC 0.2, dokončenými person-centric funkcemi,
  technologickým základem a odkazy na detailní dokumentaci,
- stavová sekce uvádí další etapu **M3 – Materials a bezpečné soubory** a
  poslední dokončený návrhový řez **M3.0 – Návrh Materials/File Storage
  architektury**,
- pravidla dokumentace stanovují jeden standardní kořenový `README.md` na každé
  aktivní vývojové větvi, bez branch-specific variant a bez duplikace detailní
  dokumentace,
- nevznikla změna aplikace, modelu, migrace, permission ani ACP.

## Verze 0.97 – 12. 10. 2026

- samostatný řez RC 0.2 zpřístupňuje actor-aware PDF/A4 export jedné osoby na
  `/osoby/<person_id>/export/pdf/` a běžnou akci **Export PDF** v záhlaví,
- frozen `PersonPdfExport` skládá existující bezpečné prezentace základních a
  odvozených údajů, vztahů, bydlišť, hrobových míst a událostí bez vlastního
  ORM nebo autorizační policy v HTTP vrstvě,
- serverový ReportLab 4.4.9 vytváří PDF přímo v paměti, s přenosným Unicode
  fontem Roboto (Apache 2.0), A4 portrait layoutem, tisknutelnými okraji a
  automatickým stránkováním; pypdf 6.10.0 ověřuje text a strukturu v regresních
  testech,
- Health, Materials, přílohy, zdroje, storage údaje, interní ID a alternativní
  jména bez actor-aware read API se neexportují,
- dokument rolí rozlišuje actor-aware PDF profilu jedné viditelné osoby od
  širších administrátorských exportů a záloh,
- nevznikl model, migrace, permission ani ACP.

## Verze 0.96 – 12. 10. 2026

- čtvrtý samostatně schválený řez RC 0.2 zpřístupňuje read-only kartu Události
  osoby ve full-page i HTMX režimu,
- nový lazy actor-aware `get_visible_person_events()` používá centrální access
  policy, běžnou viditelnost rodičovské osoby a aktivní Event lifecycle,
- UI zobrazuje typ, neúplné datum, název, popis a bezpečný textový kontext Place;
  jiné participanty, jejich počet ani metadata nevydává,
- focused a affected regrese potvrzují fail-closed HTTP hranici a konstantní
  query profil bez N+1,
- funkční specifikace a UI/UX návrh rozlišují implementovaný read-only seznam
  od nadále plánovaného Event detailu, zápisu, lifecycle a Materials,
- finální brána prošla 1 573/1 573 testy, system checkem, query regresí,
  nezávislými review a skutečným browser smoke,
- nevznikl model, migrace, permission ani ACP; Event detail/write/lifecycle,
  participant write, Place a Materials UI zůstávají mimo rozsah.

## Verze 0.95 – 12. 10. 2026

- třetí samostatně schválený řez RC 0.2 zpřístupňuje read-only kartu Hrobová
  místa osoby ve full-page i HTMX režimu,
- HTTP vrstva používá existující lazy actor-aware
  `get_visible_person_grave_site_links()` bez vlastních ORM dotazů nebo policy,
- UI zobrazuje bezpečný textový kontext místa, typ, fyzický stav, roli osoby,
  identifikaci hrobu a poznámku vazby bez Place či GraveSite detailu,
- archivované vazby a archivovaná či zaniklá místa zůstávají v historii;
  soft-deleted a obsahově skryté záznamy se nevydávají,
- finální brána prošla 1 553/1 553 testy, systémovou kontrolou, query regresí
  a skutečným browser smoke,
- nevznikl model, migrace, permission ani ACP; write/lifecycle, Place a
  Materials UI zůstávají mimo rozsah.

## Verze 0.94 – 12. 10. 2026

- druhý samostatně schválený řez RC 0.2 zpřístupňuje read-only kartu Bydliště
  osoby ve full-page i HTMX režimu,
- HTTP vrstva používá existující lazy actor-aware
  `get_visible_person_residences()` bez vlastních ORM dotazů nebo policy,
- UI zobrazuje typ, kontextový název Place, adresní text, období a poznámku;
  nevytváří Place detail, Materials UI ani storage cestu,
- archivovaná bydliště zůstávají v historii, soft-deleted a obsahově skryté
  záznamy se nevydávají a empty state neprozrazuje jejich existenci,
- finální brána prošla 1 539/1 539 testy, systémovou kontrolou, query regresí
  a skutečným browser smoke,
- nevznikl model, migrace, permission ani ACP; Residence write/lifecycle,
  Place management a další person taby zůstávají mimo rozsah.

## Verze 0.93 – 7. 10. 2026

- RC 0.1 zůstává uzavřeným baseline a aktivní vývoj pokračuje jako RC 0.2 na
  `agent/rc-0.2`,
- první schválený RC 0.2 řez zpřístupňuje read-only kartu Vztahy osoby ve
  full-page i HTMX režimu nad existujícím `get_visible_relationship_overview()`,
- UI vydává pouze bezpečné jméno protějšku, směrové popisky a dostupný person
  detail odkaz; skrytá data nezanechávají odlišný empty state,
- HTTP/security a query regrese ověřují actor-aware delegaci, fail-closed person
  hranici, centrální access policy a konstantní dotazový profil,
- finální brána prošla 1 526/1 526 testy, systémovou kontrolou a browser smoke,
- relationship write/lifecycle, Materials UI i další person taby zůstávají mimo
  schválený rozsah; nevznikl model, migrace, permission ani ACP.

## Verze 0.92 – 7. 10. 2026

- sjednoceny aktivní stavové části README, roadmapy a funkční specifikace po
  dokončení Health vertikály,
- výslovně potvrzeno, že všechna acceptance kritéria RC 0.1 A–H jsou splněna
  bez otevřeného blockeru a další funkční rozvoj je post-RC,
- roadmapa nově rozlišuje dokončený UI základ a Health vertikálu, backendově
  připravené domény bez UI a dosud plánované capability,
- současný ověřený baseline je uveden jako 1 514/1 514; původní údaj 1 020
  zůstává zachován jako historická evidence tehdejší closure brány,
- funkční specifikace označuje obecné vyhledávání, produktové doménové UI,
  file upload/storage/download, PDF/A4 export osoby a auditní historii jako
  plánovaný cílový stav, nikoli hotovou funkci,
- nevznikl nový milestone ani ACP a nebyl změněn executable obsah, architektura
  nebo aplikační chování.

## Verze 0.91 – 30. 9. 2026

- implementováno samostatné actor-aware read API pro Health Koš, omezené na
  nearchivovaný `SOFT_DELETED` stav, aktivní dostupnou osobu,
  `health.delete_healthrecord` a content access,
- aktivní detail nově vede přes potvrzení s povinným důvodem a POST do
  existujícího soft-delete use-case; Koš přes oddělené potvrzení a POST do
  restore-soft-deleted use-case,
- full-page i HTMX tok zachovávají person-centric shell a kanonické URL; archiv
  a Koš jsou zřetelně oddělené,
- Koš má bezpečný empty state, nevydává skryté záznamy, nenačítá Materials a
  lifecycle operace je nemění kaskádou,
- role policy rozhodnutí 191 zůstává zachována a implementační kontrakt je
  zaznamenán běžným rozhodnutím 192,
- aktuální funkční a datový popis nově rozlišuje běžné, archivní a samostatné
  deleted-management read hranice i jejich URL bez změny databázového modelu,
- nevznikl hard delete, editace odstraněného záznamu, model, migrace,
  DB constraint, permission, Group ani nový ACP.

## Verze 0.90 – 30. 9. 2026

- potvrzeno, že produkční systémové skupiny Čtenář, Editor ani Správce
  automaticky nezískávají `health.delete_healthrecord`,
- deletion management zůstává explicitně delegovanou citlivou pravomocí
  aktivního superusera, individuálně oprávněného uživatele nebo samostatně
  upravené skupiny,
- DEBUG-only `stemma-demo-administrator` nově dostává existující
  `health.delete_healthrecord` přímo vedle Health add/change permissions pro
  reprodukovatelné browser/UI testování,
- focused testy potvrzují oddělení přímé demo permission od nezměněné produkční
  skupiny Správce a přesný idempotentně opravovaný demo whitelist,
- nevznikla nová role, permission, migrace, ACP, deleted-management read hranice
  ani HTTP/UI.

## Verze 0.89 – 29. 9. 2026

- implementovány actor-aware `soft_delete_health_record()` a
  `restore_soft_deleted_health_record()` přesně podle ACP-011 včetně
  delegujících use-cases,
- operace používají existující `health.delete_healthrecord`, čerstvou actor a
  content autorizaci, aktivní osobu a typ, uzamčený čerstvý stav a stabilní
  fail-closed chybové rozhraní,
- soft-delete vyžaduje oříznutý neprázdný důvod; restore čistí delete metadata a
  obě operace zachovávají autorství i business data,
- focused/security testy ověřují stavový automat, neprozrazující hranici,
  revokaci permission, TOCTOU recheck, rollback a striktní non-cascade chování
  Health Materials,
- nevznikl HTTP/UI, deleted-management read, hard delete, model, migrace,
  DB constraint, permission ani nový ACP.

## Verze 0.88 – 29. 9. 2026

- schváleno ACP-011 s přesným HealthRecord soft-delete a restore-soft-deleted
  kontraktem bez produkční implementace,
- stavový model nově povoluje pouze `ACTIVE -> SOFT_DELETED -> ACTIVE`; přechody
  mezi `ARCHIVED` a `SOFT_DELETED` zůstávají zakázané a kombinovaný stav je
  neplatný,
- obě operace používají existující `health.delete_healthrecord`, centrální
  actor/content policy, aktivní osobu a typ, fresh locked state a fail-closed
  chybovou hranici,
- soft-delete vyžaduje povinný oříznutý důvod; restore delete metadata vyčistí,
  `created_by` a business data zachová a obě operace aktualizují `updated_at`,
- Health Materials zůstávají striktně non-cascade, běžné selectory se o deleted
  záznamy nerozšiřují a produktový hard delete HealthRecord je zakázán,
- backend, read management a HTTP/UI zůstávají navazujícími samostatnými řezy;
  nevzniká executable změna, model, migrace, DB constraint ani nová permission.

## Verze 0.87 – 29. 9. 2026

- přidán person-centric HTTP/UI tok archivace aktivního a obnovy archivovaného
  `HealthRecord` přes existující actor-aware lifecycle use-cases,
- vznikl samostatný archivní seznam a úzké actor-aware read use-cases pro
  archivované, neodstraněné záznamy aktivní dostupné osoby; vyžadují existující
  `health.change_healthrecord` a centrální content policy,
- full-page i HTMX potvrzení používají POST s CSRF; po archivaci se vrací běžný
  Health seznam a po obnově běžný detail s kanonickou URL,
- běžné Health list/detail API nadále archivované záznamy nevydává, archivní
  management nenačítá Materials a archive/restore je nemění kaskádou,
- soft-delete a undelete zůstávají neimplementované; nevznikl model, migrace,
  permission ani nové ACP.

## Verze 0.86 – 29. 9. 2026

- implementovány backendové actor-aware operace `archive_health_record()` a
  `restore_archived_health_record()` přesně podle ACP-010,
- služby a delegující use-cases používají explicitní kontext osoby, stávající
  `health.change_healthrecord`, fresh locked stav a centrální Health policy,
- ne-idempotentní přechody zachovávají stabilní validační kódy a fail-closed
  `HealthRecord.DoesNotExist` pro skryté, cizí, odstraněné či jinak
  neautorizovatelné cíle,
- archive metadata a `updated_at` se mění bez zásahu do `created_by`, business
  dat, příloh a zdrojů; integrační regrese dokládá non-cascade skrytí a opětovné
  zpřístupnění aktivních vazeb běžnými selectory,
- soft-delete, undelete, HTTP, HTMX a UI lifecycle zůstávají neimplementované;
  nevzniká model, migrace, permission ani nové ACP.

## Verze 0.85 – 29. 9. 2026

- schváleno ACP-010 s přesným actor-aware kontraktem archivace a obnovení
  archivovaného `HealthRecord`,
- lifecycle rozlišuje vzájemně výlučné `ACTIVE`, `ARCHIVED` a `SOFT_DELETED`,
  ale nyní povoluje pouze ne-idempotentní přechody `ACTIVE -> ARCHIVED` a
  `ARCHIVED -> ACTIVE`,
- archive i restore archived používají existující
  `health.change_healthrecord`, aktivní osobu a typ, centralizovanou health
  policy, fresh locked state a fail-closed rozhraní bez existence leak,
- sjednoceny stabilní validační kódy `health_record_not_active` a
  `health_record_not_archived`, pravidla archive metadata, `updated_at`,
  zachování `created_by` a striktní non-cascade chování příloh a zdrojů,
- soft-delete, undelete a HTTP/HTMX/UI transport zůstávají odloženy; opravena
  příliš obecná UI formulace, která zaměňovala lifecycle všech záznamů s
  měkkým odstraněním,
- změna je pouze dokumentační: nevzniká executable kód, migrace ani permission.

## Verze 0.84 – 29. 9. 2026

- schváleno ACP-009, které upřesňuje validační a review část ACP-006 zavedením
  invalidačně řízené gate bez změny produkční aplikace,
- `AGENTS.md` nově definuje úrovně 0–5, invalidační matici, dopadovou review
  matici a zákaz redundantního opakování kontrol bez změny relevantního vstupu,
- registr přijatých rozhodnutí doplňuje stručný záznam ACP-009,
- finální acceptance brána RC 0.1 a přísné bezpečnostní požadavky zůstávají
  beze změny,
- opravena zastaralá current mission, evidence dosud neexistující aplikace
  `audit/` a povinnost připravovat Git či shellové příkazy po každém
  dokumentačním balíčku,
- samostatný dokument 13 nevznikl, protože by duplikoval závazný kontrakt v
  `AGENTS.md`, ACP registru a existující procesní dokumentaci,
- automatizace gate, CI, test tags, Ruff a nový test runner zůstávají pouze
  možnými budoucími optimalizacemi.

## Verze 0.83 – 28. 9. 2026

- přidán samostatný create/update Health UI řez v existujícím person-centric
  shellu s full-page i HTMX režimem,
- zápisy delegují výhradně na existující actor-aware health use-cases; osoba
  pochází z URL, create nenastavuje místo a update zachovává místo, autorství i
  lifecycle,
- formulář neobsahuje Materials zápisy, upload, download ani lifecycle operace
  a skryté, cizí či neaktivní cíle zůstávají fail-closed,
- DEBUG-only demo Správce získává přímo existující
  `health.add_healthrecord`/`health.change_healthrecord`; skupinová policy se
  nemění,
- nevznikl model, migrace, permission, API ani ACP.

## Verze 0.82 – 27. 9. 2026

- přidána první read-only karta Zdraví do existujícího detailu osoby včetně
  full-page a HTMX varianty,
- seznam, detail, přílohy a zdroje používají výhradně existující actor-aware
  aplikační use-cases; skryté, cizí a chybějící cíle končí jednotnou 404,
- přílohy zobrazují pouze bezpečná metadata bez storage URL, klíče, downloadu či
  fyzického obsahu a query profil zůstává bez N+1,
- `seed_demo_data` nově poskytuje syntetický restricted health průchod bez
  fyzického souboru; health záznam a jeho vazby vytváří přes existující
  actor-aware write use-cases pod stabilním neinteraktivním actorem bez
  použitelného hesla, `is_staff` či `is_superuser`,
- HTTP regresní testy potvrzují fail-closed detail pro restricted i admin-only
  záznam, neaktivního uživatele, samotný `is_staff` a aktivního superusera,
- nevznikla migrace, permission, write UI, API ani ACP.

## Verze 0.81 – 25. 9. 2026

- přidány aplikační read use-cases pro přílohy a zdroje jednoho zdravotního
  záznamu,
- oba pouze delegují na existující contextual actor-aware materials selectory
  a zachovávají jejich lazy `QuerySet`, lifecycle, access i výjimky,
- nevznikl reverse ORM dotaz, storage URL, doručení souboru, zápis, permission,
  model, migrace, HTTP, API ani UI.

## Verze 0.80 – 25. 9. 2026

- health source create/update služby jsou actor-aware a používají existující
  standardní `add/change_healthrecordsource` permissions,
- současný i navržený health kontext procházejí centrální health policy a update
  načítá vazbu stejným dostupným querysetem jako bezpečný selector,
- vazba a zdroj musí projít access a aktivní lifecycle, role musí být aktivní;
  create odvozuje autora z actora a update zachovává autorství i lifecycle,
- aplikační use-cases pouze delegují; nevznikl nový permission, model, migrace,
  HTTP, API, formulář, admin ani UI.

## Verze 0.79 – 4. 9. 2026

- health attachment create/update služby jsou actor-aware a používají existující
  standardní `add/change_healthrecordattachment` permissions,
- současný i navržený health kontext procházejí centrální health policy a update
  načítá vazbu stejným vydatelným querysetem jako bezpečný selector,
- vazba a příloha musí projít access a aktivní lifecycle; příloha navíc vyžaduje
  `FileStatus.AVAILABLE`, create odvozuje autora z actora a update zachovává
  autorství i lifecycle,
- aplikační use-cases pouze delegují; nevznikl nový permission, model, migrace,
  HTTP, API, formulář, admin, UI, storage URL ani obsah souboru.

## Verze 0.78 – 4. 9. 2026

- health create/update služby jsou actor-aware a vyžadují existující standardní
  Django `add_healthrecord`/`change_healthrecord` spolu s obsahovým access,
- update zamyká pouze aktuální cíl procházející centralizovaným health
  visibility filtrem; neaktivní typ nelze použít při žádném zápisu,
- create odvozuje autora z čerstvého actora a update zachovává autorství i
  lifecycle,
- aplikační create/update use-cases pouze delegují na doménové služby,
- nevznikl nový permission, model, migrace, HTTP, API, formulář, admin ani UI.

## Verze 0.77 – 4. 9. 2026

- přidán transportně neutrální aplikační list/detail use-case zdravotních
  záznamů,
- obě veřejné funkce pouze delegují na existující actor-aware health selectory
  a nevytvářejí vlastní ORM visibility nebo permission logiku,
- detail beze změny zachovává bezpečné `HealthRecord.DoesNotExist`,
- zdroje, přílohy ani reverse relations se nepřipojují; nevzniká migrace, zápis,
  HTTP, API ani UI.

## Verze 0.76 – 4. 9. 2026

- přidán explicitní `HealthRecordSource` nad společným source-link modelem,
- přidány create/update služby a strukturální migrace `materials.0008`,
- jediný veřejný read selector je kontextový a actor-aware; vynucuje úplnou
  health policy a access i aktivní lifecycle vazby a zdroje,
- sdílený zdroj ani znalost ID zdroje či vazby health policy neobchází,
- nevznikl obecný ID selector, HTTP, UI ani nové zdravotní oprávnění.

## Verze 0.75 – 3. 9. 2026

- přidán explicitní `HealthRecordAttachment` nad společným attachment modelem,
- přidány create/update služby a strukturální migrace `materials.0007`,
- jediný veřejný read selector je kontextový a actor-aware; vynucuje úplnou
  health policy, access a lifecycle vazby i přílohy a stav souboru `available`,
- znalost ID přílohy či vazby health policy neobchází a selector nevydává
  storage URL ani obsah,
- nevznikla Source vazba, HTTP, UI ani nové zdravotní oprávnění.

## Verze 0.74 – 3. 9. 2026

- přidány kolekční a detailní actor-aware selectory zdravotních záznamů,
- oba používají jediný health visibility filtr pro access osoby i záznamu a
  lifecycle osoby, záznamu a typu,
- archivované či odstraněné záznamy, neaktivní typy a neaktivní nebo
  nepřístupné osoby se nevydávají,
- skrytý, chybějící a chybný detail je jednotně nedostupný; nevzniká HTTP,
  serializace, UI, nový permission ani migrace.
- volitelné `Place` zůstává kontextem, nikoli další autorizační vrstvou.

## Verze 0.73 – 3. 9. 2026

- přidán frozen slotted `HealthRecordInput` a transakční create/update služby,
- služby používají čerstvé uzamčené FK, úplnou validaci, bezpečné výchozí
  `restricted` a vracejí přednačtený aktuální záznam,
- nový záznam vyžaduje aktivní typ; update zachová stejný neaktivní typ,
  odmítne jiný neaktivní typ a neumožní změnu měkce odstraněného záznamu,
- service vrstva je permissionless a nevytváří actor-aware selector, admin,
  API, UI ani novou migraci.

## Verze 0.72 – 3. 9. 2026

- přidán `HealthRecord` s osobou, typem, volitelným místem, neúplným časem,
  obsahem, poskytovatelem, ověřením, autorstvím a lifecycle,
- výchozí `restricted` a databázový constraint zakazují širší `public` a
  `authenticated`, zatímco `admin_only` zůstává dovolené,
- M2 nepřidává zdravotní permission; actor-aware rozhodnutí soustřeďuje
  `health.permissions.can_view_health_record_access()` nad obecným helperem,
- přidána strukturální migrace `health.0002_health_records`; citlivý model
  zůstává mimo admin, služby, selectory, API, UI a materiálové vazby.

## Verze 0.71 – 3. 9. 2026

- založena a registrována aplikace `health` s prázdným rozšiřitelným
  katalogem `HealthRecordType`,
- přidána čistě strukturální migrace `health.0001_health_record_types` bez
  seed dat a admin se společnou ochranou systémových hodnot,
- kořenová exekuční pravidla a pořadí migrací nyní rozlišují skutečně
  založenou aplikaci a implementované kroky od stále plánovaných částí,
- samotný citlivý `HealthRecord`, jeho přístupová policy, materiálové vazby,
  služby, selectory, API a UI zůstávají fail-closed navazujícími řezy,
- obecné čtení `PlaceAttachment` a `AttachmentSource` zůstává odložené do
  bezpečného kontextu cílového objektu.

## Verze 0.70 – 3. 9. 2026

- přidány permissionless a actor-aware selectory `GraveSiteSource`,
- actor-aware cesta kontroluje hrobové místo, zdrojovou vazbu i zdroj,
- zachovává archivované místo a samostatně neautorizuje status, typ ani
  připojené `Place`,
- sdílený zdroj nemůže odhalit chráněné hrobové místo.

## Verze 0.69 – 3. 9. 2026

- přidány permissionless a actor-aware selectory `GraveSiteAttachment`,
- actor-aware cesta kontroluje hrobové místo, přílohovou vazbu i přílohu,
- zachovává archivované místo a vydává pouze aktivní přílohy ve stavu
  `available`,
- status místa ani připojené `Place` nejsou samostatnou autorizační vrstvou.

## Verze 0.68 – 3. 9. 2026

- přidány permissionless a actor-aware selectory `ResidenceSource`,
- actor-aware cesta kontroluje bydliště, jeho osobu, zdrojovou vazbu i zdroj,
- zachovává archivované bydliště, respektuje lifecycle oprávnění osoby a
  samostatně neautorizuje připojené místo,
- sdílený zdroj nemůže odhalit chráněné bydliště.

## Verze 0.67 – 3. 9. 2026

- přidány permissionless a actor-aware selectory `ResidenceAttachment`,
- actor-aware cesta kontroluje bydliště, jeho osobu, vazbu i přílohu podle
  existující residence policy,
- zachovává archivované bydliště, respektuje lifecycle oprávnění osoby a vydává
  pouze aktivní přílohy ve stavu `available`,
- sdílená příloha nemůže odhalit chráněné bydliště.

## Verze 0.66 – 3. 9. 2026

- přidány permissionless a actor-aware selectory `RelationshipAttachment`,
- actor-aware cesta kontroluje vztah, obě osoby, přílohovou vazbu i přílohu,
- vydává pouze aktivní přílohy ve stavu `available` a zachovává lazy
  databázovou refiltraci bez N+1,
- sdílená příloha nemůže odhalit chráněný vztah nebo jeho účastníka.

## Verze 0.65 – 3. 9. 2026

- přidány permissionless a actor-aware selectory `RelationshipSource`,
- actor-aware cesta kontroluje vztah i obě osoby a zachovává schválený
  lifecycle historického vztahu a propojených osob,
- výsledný lazy dotaz znovu filtruje všechny vrstvy a přednačítá kontext bez
  N+1,
- sdílený zdroj nemůže odhalit chráněný vztah nebo jeho účastníka.

## Verze 0.64 – 2. 9. 2026

- přidána permissionless historie a actor-aware selector zdrojových vazeb
  konkrétní události,
- actor-aware varianta vyžaduje viditelný aktivní event a filtruje access i
  lifecycle události, vazby a zdroje v lazy výsledku,
- celý eventový kontext je přednačten bez N+1 a sdílený zdroj neodhalí jinou
  chráněnou událost,
- obecný selector podle `Source.id`, admin, API a UI nevznikají.

## Verze 0.63 – 2. 9. 2026

- přidána permissionless historie a actor-aware selector zdrojových vazeb
  konkrétního `PersonName`,
- actor-aware čtení kontroluje access a lifecycle osoby, jména, vazby i zdroje
  a opakuje podmínky ve výsledkovém lazy dotazu,
- celý kontext je přednačten bez N+1 a jiná přístupná vazba ke stejnému zdroji
  nemůže odhalit chráněné jméno,
- obecný selector podle `Source.id`, admin, API a UI nevznikají.

## Verze 0.62 – 2. 9. 2026

- přidán `SourceLinkInput` a transakční create/update služby pro všech šest
  explicitních zdrojových vazeb,
- služby znovu načítají endpointy, zdroj, roli a autora, validují celý model a
  ořezávají textový kontext,
- create a update vynucují lifecycle a aktivitu role se zachováním stejného
  mezitím archivovaného endpointu nebo neaktivní role při update,
- služby nejsou actor autorizací; admin, API, UI a actor-aware selectory stále
  nevznikají.

## Verze 0.61 – 2. 9. 2026

- přidán pevný `SourceSupport` pro potvrzení, naznačení, doplnění a rozpor,
- implementován abstraktní `SourceLinkModel` a šest explicitních vazeb ke
  jménu osoby, události, vztahu, bydlišti, hrobovému místu a příloze,
- všechny endpointy, zdroj i role používají chráněné cizí klíče; nevzniká
  generický vztah, deduplikační constraint ani default síly podpory,
- přidána strukturální migrace `materials.0006_source_links` a cílené testy;
  služby, selectory, admin, API a UI zůstávají navazujícími řezy.

## Verze 0.60 – 2. 9. 2026

- implementován znovupoužitelný `Source` s povinným chráněným `SourceType` a
  neprázdným názvem,
- doplněna volitelná bibliografie, společné neúplné datum, access, autorství a
  lifecycle bez verification nebo globálního hodnocení důvěryhodnosti,
- přidána čistě strukturální migrace `materials.0005_sources` a cílené testy
  povinnosti, neúplnosti, ochrany typu, absence důvěryhodnosti a registrace v
  adminu,
- `Source` zatím není registrován v adminu ani vystaven službou, selectorem,
  API nebo UI; explicitní vazby a jejich kontextová autorizace následují.

## Verze 0.59 – 2. 9. 2026

- schváleno, že `Source` je znovupoužitelný informační pramen, `SourceType`
  klasifikuje jeho druh a `SourceRole` význam vůči konkrétnímu cíli,
- kromě názvu a typu mohou být bibliografické údaje neúplné a globální
  hodnocení důvěryhodnosti se v této etapě nemodeluje,
- access cíle je pro zdrojovou vazbu povinný, případný access vazby nebo
  zdroje jej smí jen zpřísnit a lifecycle se vyhodnocuje na celé cestě; jiná
  přístupná vazba nesmí prozradit chráněný cíl,
- implementovány prázdné katalogy `SourceType` a `SourceRole`, admin guard,
  strukturální migrace `materials.0004_source_lookups` bez seed hodnot a
  cílené testy modelů, registrace, tabulek a migrace,
- konkrétní `Source`, bibliografická pole, explicitní vazby, služby, selectory
  a UI zůstávají navazujícími řezy.

## Verze 0.58 – 2. 9. 2026

- bezpečné čtení příloh rozšířeno o permissionless historii vazeb události a
  actor-aware event selector,
- vstupní událost musí projít centrální access policy a být nearchivovaná a
  měkce neodstraněná; stejné lifecycle omezení platí pro výslednou vazbu a
  přílohu a soubor musí být `available`,
- výsledkový dotaz znovu filtruje access všech tří vrstev a přednačítá typ a
  místo události, přílohu, kategorii, roli a autory bez N+1,
- doplněny cílené testy API, access/lifecycle, actor semantics, file statusu,
  čerstvého DB stavu, řazení a query profilu,
- nevzniká migrace, permission, storage URL, doručení, admin ani UI.

## Verze 0.57 – 2. 9. 2026

- přidán permissionless selector interní historie vazeb příloh osoby a
  actor-aware selector pro bezpečné kontextové čtení,
- autorizovaný výsledek vyžaduje současně viditelnou osobu, vazbu i přílohu,
  nearchivovanou a měkce neodstraněnou vazbu i přílohu a
  `FileStatus.AVAILABLE`; lifecycle vstupní osoby dál řídí existující
  oprávnění,
- vstupní osoba, stav actora a oprávnění se čtou z aktuální databáze a
  související osoba, příloha, kategorie, role a autoři se načítají bez N+1,
- doplněny cílené testy API, access/lifecycle matice, file statusu, čerstvého
  DB stavu, řazení, laziness a dotazového profilu,
- nevzniká migrace, nové oprávnění, obecná přílohová URL, upload, doručení,
  admin ani UI; obecný `Place` se bez své target policy nezpřístupňuje.

## Verze 0.56 – 30. 8. 2026

- rozhodnutí 156 konkretizuje šest explicitních vazeb příloh ke stávajícím
  doménám, jejich vlastní access/lifecycle a kontextovou autorizaci bez ACP,
- implementovány modely `PersonAttachment`, `EventAttachment`,
  `RelationshipAttachment`, `ResidenceAttachment`, `GraveSiteAttachment` a
  `PlaceAttachment` s chráněnými FK a společnými poli vazby,
- jedna osoba smí mít nejvýše jednu primární vazbu s `deleted_at IS NULL`;
  `is_primary` zatím není tvrzením o fotografii, kategorii, roli ani MIME,
- transakční create/update služby rozhodují z čerstvého DB stavu a vynucují
  schválené zacházení s archivovanými a měkce odstraněnými endpointy i vazbou,
- přidána strukturální migrace `materials.0003_attachment_links` a cílené
  testy struktury, služeb, constraintů, `PROTECT`, lifecycle a migrace,
- odstraněn zastaralý přímý návrh ID hlavní fotografie na `Person`; budoucí
  health/source vazby zůstávají explicitně plánované,
- nevzniká generický vztah, seed role, selector, admin, URL, doručení ani UI.

## Verze 0.55 – 30. 8. 2026

- přidán pevný `FileStatus(pending, available, missing, quarantined)` s
  výchozím `pending`; pouze `available` smí budoucí doručovací vrstva vydat,
- implementován backendově neutrální metadata model `Attachment` s kategorií,
  neúplným datem, access, autorstvím, lifecycle, unikátním `storage_key`, MIME,
  velikostí, indexovaným neunikátním SHA-256 a technickým JSON objektem,
- file status je nezávislý na access, archivaci a soft-delete; hash není
  identitou přílohy a model záměrně nedědí verification,
- přidána strukturální migrace `materials.0002_attachments` a cílené testy
  výčtu, modelu, validace, databázových constraintů, lifecycle a admin hranice,
- nevzniká storage backend, fyzický upload, doručení, vazba, služba, selector,
  admin ani UI; schválený kontrakt je zaznamenán rozhodnutím 155 bez ACP.

## Verze 0.54 – 30. 8. 2026

- založena a v `INSTALLED_APPS` registrována aplikace `materials` jako první
  samostatný řez navazujícího infrastrukturního milníku,
- přidány prázdné rozšiřitelné katalogy `AttachmentCategory` a
  `AttachmentRole`, strukturální migrace `materials.0001_attachment_lookups`
  bez seed hodnot a admin se společnou ochranou systémové identity,
- cílené testy ověřují registraci, přesná pole a metadata, prázdný výchozí
  stav, databázové tabulky, migraci a admin guard,
- příloha, zdroj, vazby, služby, selectory, úložiště a UI zatím nevznikají,
- `AGENTS.md` nyní správně uvádí `materials` mezi současnými aplikacemi;
  `health` a `audit` zůstávají plánované,
- zahájení je zaznamenáno rozhodnutím 154 a nevyžaduje nové ACP.

## Verze 0.53 – 30. 8. 2026

- skutečný audit kódu, nikoli historický roadmapový status, potvrdil dokončení
  infrastrukturního milníku M2,
- roadmapa, README a databázový návrh nyní shodně evidují modely, číselníky,
  migrace, integritu, servisní zápisy, autorizované aplikační čtení a regresní
  bránu jádra Person, Place, Event a Relationship,
- obecný `Place` zůstává bez produktového use-case a fail-closed mimo business
  admin; případné budoucí rozhraní musí nejprve doplnit servisní a actor-aware
  hranici,
- jako nejbližší další infrastrukturní milník byly vyhodnoceny jednou ukládané
  přílohy a zdroje s explicitními vazbami; tento samostatný stavový řez jejich
  implementaci nezahajuje,
- exekuční pravidla rozlišují současné Django aplikace od plánovaných balíčků
  `materials`, `health` a `audit`, které v repozitáři zatím neexistují,
- dokončení M2 je zaznamenáno rozhodnutím 153 a nevyžaduje nové ACP.

## Verze 0.52 – 30. 8. 2026

- implementován 1:1 `events.DeathDetail` pro volitelné texty příčiny a
  okolností systémové události úmrtí; alespoň jeden text je povinný,
- detail beze zbytku dědí access, lifecycle, verification a autorství z
  rodičovské události a nemá vlastní produktové, API ani admin rozhraní,
- přidány transakční služby vytvoření, změny a explicitního odstranění s
  jednotným pořadím zámků, stabilním mapováním databází potvrzené duplicitní
  1:1 kolize a ochranou proti změně rodičovské události na jiný typ; SQLite
  skutečnou řádkovou serializaci neposkytuje,
- přidána strukturální migrace `events.0008_deathdetail` a cílené modelové,
  servisní, migrační a registrační regresní testy,
- uživatelsky schválený kontrakt je zaznamenán jako rozhodnutí 152; nové ACP
  není potřeba.

## Verze 0.51 – 17. 8. 2026

- všechny runtime adminy uživatelsky spravovatelných číselníků používají
  společnou ochranu identity systémových hodnot,
- systémový `code`, dvojice typu a role u `AllowedEventRole` a fyzické
  odstranění systémového řádku jsou chráněné i proti podstrčenému POSTu a bulk
  delete; systémové typy vazeb mají navíc zamčenou kategorii, symetrii, podporu
  rozmezí a odvoditelnost,
- prezentační pole, aktivita, snapshotové defaulty a validační konfigurace typů
  událostí, konfigurační počty rolí a uživatelské řádky zůstávají spravovatelné,
- doplněny integrační admin testy systémové i uživatelské změny a přímého i
  hromadného odstranění; modely a migrace se nemění.

## Verze 0.50 – 17. 8. 2026

- model `Person` byl dorovnán se schváleným databázovým návrhem o titul před
  jménem, titul za jménem a životopisný text,
- úplný `PersonInput` a služby vytvoření i změny tato pole normalizují a ukládají
  přes stávající transakční doménovou hranici,
- scoped `BasicPersonInput` a `update_person_basic()` dovolují současnému
  úzce vymezenému RC formuláři měnit jen jeho pět polí; tituly a biografii
  zachovávají z čerstvě uzamčeného databázového řádku a nevracejí souběžnou
  změnu skrytých údajů na zastaralou hodnotu,
- produktové UI se tímto infrastrukturním řezem nemění,
- přidána strukturální migrace `people.0010_person_titles_biography` a cílené
  modelové, servisní a webové regresní testy.

## Verze 0.49 – 17. 8. 2026

- všechny vztahové mutace nově začínají společným coarse-grained mutexem a
  poté načítají obě osoby jedním dotazem v rostoucím pořadí primárních klíčů,
- jednotný protokol omezuje deadlocky z rozdílného pořadí zámků na databázích
  s řádkovými zámky; SQLite zůstává bez skutečného `select_for_update()`,
- chybějící systémový rodičovský sentinel nyní selže uzavřeně místo tichého
  pokračování bez mutexu,
- doplněny regresní důkazy pořadí SQL protokolu pro create i update;
  validace, modely ani migrace se nemění.

## Verze 0.48 – 17. 8. 2026

- uzavřen neautorizovaný zapisovací i čtecí bypass v Django adminu pro
  `Place`, `Residence`, `GraveSite` a `PersonGraveSite`,
- business modely míst jsou do vzniku servisně a autorizačně napojeného
  rozhraní fail-closed odregistrovány; současné produktové UI se nemění,
- uživatelsky spravovatelné číselníky míst zůstávají v adminu dostupné,
- aktualizovány regresní testy admin registrací; modely ani migrace se nemění.
- role dokument nyní rozlišuje cílovou schopnost Správce od aktuálně
  dostupných bezpečných admin cest.

## Verze 0.47 – 17. 8. 2026

- doplněna atomická servisní hranice pro vytvoření a aktualizaci události
  společně s úplnou sadou účastníků,
- nové události snapshotují neuvedený přístup a zobrazení z aktuálního typu;
  aktualizace uložené hodnoty bez výslovného požadavku nepřepisuje,
- vynucena schválená nejvýše jedna neodstraněná událost narození a úmrtí na
  osobu, přičemž archivovaná historická událost zůstává platná,
- demonstrační seed zapisuje životní události výhradně přes novou servisní
  hranici; modely ani migrace se nemění,
- `Event` a `EventParticipant` byly odregistrovány z Django adminu, aby přímý
  aplikační zápis neobcházel servisní pravidla; měkce odstraněnou událost ani
  její účastníky služby neupravují,
- doplněny regresní testy snapshotů, atomického rollbacku, životní
  jedinečnosti a lifecycle okrajů.

## Verze 0.46 – 17. 8. 2026

- schválen ACP-008 pro globální aplikační shell, kořenový Přehled a samostatnou
  person-centric sekci Osoby,
- globální navigace nově odděluje pracovní sekce od kontextového seznamu a
  detailu osob; neimplementované oblasti jsou jasně disabled/plánované,
- Přehled zobrazuje pouze skutečné actor-visible osoby a poctivé prázdné nebo
  plánované stavy bez falešných dat,
- výchozí motiv je tmavý bez ohledu na systémové nastavení, light zůstává
  plnohodnotný a explicitní volba se zachovává lokálně v prohlížeči,
- skutečný browser průchod ověřil shell a oba motivy na desktopu 1440×900,
  tabletový mezistupeň 768×900 a mobil 390×844 bez horizontálního overflow;
  mobilní globální a person-list drawer se vzájemně vylučují a správně řídí
  focus i dostupnost zavřeného obsahu,
- úplná brána prošla 1020 testy, `manage.py check`, kontrolou migrací,
  nezávislým QA, security a UI/dokumentačním review,
- aktualizovány dokumenty 00, 02, 06, 07, 10 a 12; modely ani migrace se
  nemění.

## Verze 0.45 – 17. 8. 2026

- dokončen skutečný RC browser průchod anonymní návštěvník → Editor →
  validace → HTMX uložení → logout → Čtenář → zakázaná přímá editace,
- ověřeny actor-specific kohorty a odvozené údaje, desktop 1280×720,
  mobil 390×844 bez horizontálního overflow, mobilní panel a oba motivy,
- závěrečná brána prošla 1012 testy, `manage.py check`, kontrolou migrací,
  cílenými testy, nezávislým QA a security review a kontrolou diffu,
- oblasti RC 0.1 A–H jsou označeny za splněné; nejde o produkční nasazení,
  merge do `feature/mvp` nebo `main` ani dokončení pozdější roadmapy,
- aktualizovány dokumenty 00 a 07; kód, modely ani migrace se nemění.

## Verze 0.44 – 17. 8. 2026

- schválen ACP-007: žádný odvozený prezentační údaj nesmí vycházet ze zdroje,
  který aktuální actor sám nevidí podle access a lifecycle policy,
- přidán actor-specific selector pro viditelné narození, úmrtí, životní stav,
  spolehlivě určitelný věk a římské pořadí ve viditelné kohortě,
- seznam, plný detail i HTMX fragment zobrazují odvozené údaje bez jejich
  ukládání na osobu a po editaci obnoví všechny dotčené položky seznamu,
- skryté, archivované, odstraněné, chybně propojené a nejednoznačně duplicitní
  zdroje nemohou způsobit únik ani náhodně zvolený výsledek,
- `seed_demo_data` nyní vytváří pět osob a tři životní události včetně dvou
  shodně pojmenovaných osob pro reprodukovatelné ruční ověření derived UI,
- doplněny cílené testy viditelnosti, neúplných dat, věku, lifecycle,
  duplicit, římského pořadí, HTMX a konstantního dotazového profilu,
- aktualizovány dokumenty 00, 02, 04, 06, 07, 10, 11 a 12; modely ani migrace se
  nemění.

## Verze 0.43 – 17. 8. 2026

- přidán lokální `DEBUG=True` příkaz `bootstrap_demo_accounts` pro
  reprodukovatelného Čtenáře, Editora a Správce,
- heslo se zadává skrytě dvakrát, prochází Django validátory a není součástí
  zdrojů, argumentů ani výstupu příkazu,
- opakované spuštění účty neduplikuje, bezpečně resetuje heslo a opraví přesnou
  skupinu, přímá oprávnění i privilegované příznaky demo identity,
- doplněny automatické testy DEBUG pojistky, idempotence, resetu, efektivních
  oprávnění rolí, atomického rollbacku, kolize vyhrazeného jména a neplatných
  přihlašovacích údajů,
- `AGENTS.md` nyní vyžaduje reprodukovatelný lokální stav a testovací identity
  před uzavřením autentizovaného vertikálního řezu.

## Verze 0.42 – 17. 8. 2026

- přidán `PersonForm` pro jméno, příjmení, pohlaví, kategorii a poznámku;
  bezpečnostní metadata ani údaje narození a úmrtí nevystavuje,
- doplněn transakční `update_person()` s `select_for_update()`, čerstvým
  actorem a cílem, opakovanou permission/visibility kontrolou, modelovou
  validací a zachováním security, lifecycle i technických metadat,
- edit view kombinuje objektovou viditelnost s aktuálním
  `people.change_person`, CSRF a omezením HTTP metod; skrytý cíl neprozradí,
- HTMX úspěch obnoví detail i položku seznamu přes OOB fragment, validační
  chyba zachová formulář a rozpracovaná editace má ochranné varování,
- cílené testy pokrývají service i webovou permission matici, tampering,
  rollback, invalidní formulář a fragmentovou aktualizaci,
- aktualizovány dokumenty 00, 02, 04, 07 a 11; modely, migrace ani ACP se
  nemění.

## Verze 0.41 – 17. 8. 2026

- doplněn standardní Django session login s bezpečným lokálním `next` a
  odmítnutím neaktivního účtu,
- horní lišta rozlišuje anonymní přihlášení a identitu přihlášeného účtu;
  logout je pouze CSRF chráněný POST,
- nová datová migrace přiřazuje konkrétní `people.change_person` rolím
  Editor a Správce, zatímco Čtenář zůstává pouze pro čtení,
- cílené testy pokrývají login, externí návratovou URL, invalidní a neaktivní
  účet, logout, CSRF a obsahové rozdíly rolí,
- aktualizovány dokumenty 00, 02, 04 a 07; modelová pole ani ACP se nemění.

## Verze 0.40 – 17. 8. 2026

- doplněn jednoznačný postup čistého lokálního spuštění pro Windows,
  Linux a macOS od Pythonu 3.14 přes `venv`, instalaci, lokální tajný klíč,
  migrace a vývojový server,
- přidán bezpečný lokální příkaz `seed_demo_data` se třemi syntetickými
  osobami pro veřejnou, přihlášenou a omezenou úroveň a režimem `--dry-run`;
  při `DEBUG=False` příkaz selže bez zápisu,
- příkaz existující ukázkové záznamy nepřepisuje, nic nemaže a nevytváří
  účty, hesla ani jiná tajemství,
- zápis ukázkových osob používá novou validační doménovou hranici
  `PersonInput` + `create_person()` v transakci,
- izolovaný Windows clean-snapshot smoke test ověřil nový venv, instalaci,
  migrace, dry-run, opakovanou idempotenci, systémovou kontrolu a HTTP 200
  skutečného vývojového serveru; POSIX kroky prošly statickou kontrolou,
- aktualizovány dokumenty 00, 07 a 11; modely, migrace ani ACP se nemění.

## Verze 0.39 – 17. 8. 2026

- přidány autorizované selectory `get_visible_people(*, actor)` a
  `get_visible_person(*, person_id, actor)` pro výchozí RC seznam a detail,
- oba průchody respektují centrální access policy a standardně vylučují
  archivované i měkce odstraněné osoby,
- neexistující a neviditelná osoba mají shodnou HTTP 404 odpověď pro plnou
  stránku, HTMX i přímou URL,
- hlavní obrazovka nyní čte skutečná data přes Django views a templates,
- doplněn dvousloupcový desktopový základ, mobilní vysouvací seznam,
  světlý a tmavý motiv a běžné empty, loading a error stavy,
- list/detail průchod byl ověřen v reálném browseru na desktopu i mobilním
  viewportu včetně opakované HTMX výměny a zavření mobilního panelu,
- HTMX 2.0.10 je lokálně verzovaný v projektové statice s BSD licencí,
- Person i navazující `PersonName` a `Relationship` v Django Adminu
  respektují viditelnost vlastního záznamu a propojených osob a jsou do
  zavedení doménové editační služby pouze pro čtení,
- roadmapa výslovně ponechává oblasti B, C a G částečné do odvozených
  údajů, login/editace a úplného browser ověření navazujícího RC průchodu,
- aktualizovány dokumenty 00, 02, 04, 07 a 11; nové ACP ani migrace
  nevznikly.

## Verze 0.38 – 17. 8. 2026

- založen oddělený experimentální vývojový směr `agent/rc-0.1` se zachováním původního non-agentního základu `feature/mvp` a návratového bodu `backup/pre-agent-2026-08-17`,
- schválen ACP-006 pro autonomní agentní vývoj pouze na `agent/rc-0.1`,
- hlavní agent může v rámci schválené architektury samostatně volit malé vertikální řezy, implementovat je, testovat, používat nezávislé review role, opravovat nálezy a po úspěšném ověření commitovat a pushovat na agentní větev,
- explicitně zachována eskalace změn architektury a ACP, významu systémových hodnot, bezpečnostní a přístupové policy, destruktivních zásahů, produkčního nasazení a integrace do `feature/mvp` či `main`,
- `07_ROADMAPA.md` nově definuje RC 0.1 jako měřitelný end-to-end průřez se všemi povinnými acceptance kritérii a explicitními non-goals,
- RC 0.1 vyžaduje reprodukovatelné spuštění, skutečný seznam a detail osoby, login/logout a role, jednoduchou editaci základních údajů `Person`, serverovou autorizační bránu, použitelné desktopové a mobilní UI, skutečné browser ověření a úplnou kontrolní bránu projektu,
- dokončení RC 0.1 samo neznamená dokončení celé roadmapy ani povolení produkčního nasazení,
- aktualizovány `00_README.md`, `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md`, `07_ROADMAPA.md`, `12_ARCHITEKTONICKA_ROZHODNUTI.md` a kořenový `AGENTS.md` tak, aby agentní workflow a cílový stav měly jediný konzistentní kontrakt.

## Verze 0.37 – 23. 7. 2026

- přidány keyword-only autorizované selectory
  `get_visible_person_grave_site_links(*, person, actor)` a
  `get_visible_grave_site_person_links(*, grave_site, actor)` vracející
  lazy `QuerySet[PersonGraveSite]`,
- vstupní osoba nebo hrobové místo je chráněný cíl: fyzická neexistence
  zachovává `person_unsaved` či `grave_site_unsaved`, zatímco neviditelný
  existující vstup vyvolá `PermissionDenied`,
- vstupní osoba používá čerstvý access a existující lifecycle permissions;
  vstupní hrobové místo dovoluje archivaci i všechny statusy, ale odmítá
  soft-delete,
- každý výsledný řádek databázově vyžaduje viditelnou access úroveň vazby,
  osoby i hrobového místa; neviditelné řádky a protistrany se tiše
  odfiltrují,
- výsledné osoby respektují `people.view_archived_person` a
  `people.view_deleted_person`, archivované vazby a místa se vracejí a
  soft-deleted vazby či místa nikoli,
- status, verification, typ, role ani připojené `Place` se samostatně
  neautorizují,
- zachováno přesné ordering, `select_related()`, lazy vyhodnocení,
  legitimní duplicity a konstantní dotazový profil bez N+1,
- přidáno 37 cílených testů API, actor a vstupních chyb, fresh-state,
  tří access vrstev, lifecycle, filtrování, řazení, duplicit, dotazů,
  neměnnosti a permissionless regresí,
- nevznikla migrace, nový permission codename, obecný permission framework
  ani ACP.

## Verze 0.36 – 23. 7. 2026

- přidán keyword-only autorizovaný selector
  `get_visible_grave_sites(*, actor)` vracející lazy
  `QuerySet[GraveSite]`,
- selector používá centrální `can_view_access_level()` nejvýše jednou pro
  každou známou úroveň a databázový filtr `access_level__in`,
- zachován společný actor kontrakt `actor_invalid` a `actor_unsaved` i
  rozhodování podle čerstvého databázového stavu uloženého actora,
- AnonymousUser a neaktivní uživatel vidí pouze `public`, `is_staff`
  přístup nerozšiřuje, vyšší úrovně mají oddělená oprávnění a aktivní
  superuser vidí všechny,
- selector navazuje na `get_grave_sites()`, tiše filtruje neviditelné
  záznamy a zachovává zahrnutí archivovaných i vyloučení soft-deleted
  míst,
- status, ověření, typ a připojené `Place` se samostatně neautorizují,
- zachováno modelové ordering, `select_related()` a lazy konstantní
  dotazový profil bez N+1,
- doplněny testy API, actor chyb, access matice, fresh-state chování,
  lifecycle, statusů, typů, lokalizace, Place policy, řazení, laziness,
  dotazů a neměnnosti,
- nevznikla migrace, permission codename, změna centrální policy ani ACP;
  autorizované selectory `PersonGraveSite` následují v M2.7f-2.

## Verze 0.35 – 23. 7. 2026

- přidány keyword-only permissionless selectory
  `get_person_grave_site_links(*, person)` a
  `get_grave_site_person_links(*, grave_site)` vracející lazy
  `QuerySet[PersonGraveSite]`,
- vstupní osoba nebo hrobové místo musí mít PK a existující databázový
  řádek; chyby používají `person_unsaved` a `grave_site_unsaved`,
- lifecycle a status existujícího vstupu ani protistrany se nefiltrují;
  z výsledku se vylučují pouze měkce odstraněné vazby,
- zahrnuty archivované vazby, všechny access a verification hodnoty,
  aktivní, neaktivní, systémové i uživatelské role, více rolí a duplicitní
  tvrzení,
- doplněno deterministické řazení podle místa nebo osoby, role a PK,
- `select_related()` pro osobu, místo, typ místa, `Place`, roli a autora
  zachovává po validačním `exists()` jeden lazy SELECT bez N+1,
- selectory nemají actor, nevolají permission policy ani modelovou
  revalidaci, nededuplikují a nic nezapisují,
- doplněny testy API, vstupních chyb, lifecycle, access, verification,
  rolí, typů, statusů, řazení, laziness, query profilu a neměnnosti,
- nevznikla migrace, autorizovaný selector ani ACP; autorizované varianty
  následují v M2.7f.

## Verze 0.34 – 23. 7. 2026

- přidán bezparametrový permissionless `get_grave_sites()` vracející lazy
  `QuerySet[GraveSite]`,
- selector vylučuje pouze `deleted_at IS NOT NULL` a zahrnuje archivované,
  zaniklé, neveřejné a neověřené záznamy i aktivní, neaktivní, systémové a
  uživatelské typy,
- zachováno modelové řazení podle hřbitova, oddílu, řady, čísla a PK,
- `select_related()` pro typ, `Place` a autora zajišťuje jeden konstantní
  SELECT bez N+1; samotné zavolání zůstává lazy,
- selector nevaliduje historické řádky, neprefetchuje vazby osob, nevolá
  permission policy a nic nezapisuje,
- doplněny testy API, lifecycle, statusů, access, verification, typů,
  lokalizací, řazení, laziness, query profilu a neměnnosti,
- nevznikla migrace, selector `PersonGraveSite`, autorizované čtení ani
  ACP.

## Verze 0.33 – 23. 7. 2026

- přidán frozen slotted úplný snapshot `PersonGraveSiteInput` a
  keyword-only služby `create_person_grave_site()` a
  `update_person_grave_site()`,
- update může opravit osobu, hrobové místo, roli, poznámku, access i
  verification; autorství, vytvoření a lifecycle nejsou editovatelné,
- služby čerstvě načítají všechny FK a autora, používají
  `transaction.atomic()`, při update `select_for_update()` a vždy
  `full_clean()` před `save()`,
- poznámka se stripuje pouze na servisní hranici; create vyžaduje aktivní
  roli a update dovoluje zachovat stejnou neaktivní nebo přejít na aktivní,
- archivovanou vazbu lze upravit, soft-deleted nikoli; archivovaná nebo
  soft-deleted osoba a `GraveSite` i zaniklý fyzický status jsou povoleny,
- služby nemají compatibility matici, párování přesunových rolí,
  deduplikaci ani mapování obecného `IntegrityError`,
- doplněny testy veřejného API, rolí, fresh-state FK, normalizace,
  lifecycle, duplicit, kardinality, rollbacku, locking a absence
  vedlejších zápisů,
- nevznikla migrace, selector, autorizované čtení ani ACP.

## Verze 0.32 – 23. 7. 2026

- přidán frozen slotted úplný snapshot `GraveSiteInput` a keyword-only
  služby `create_grave_site()` a `update_grave_site()`,
- služby čerstvě načítají typ, volitelné místo, autora a aktualizovaný
  `GraveSite`, používají `transaction.atomic()`, při update
  `select_for_update()` a vždy `full_clean()` před `save()`,
- všech sedm textových polí se stripuje pouze na servisní hranici;
  souřadnice zůstávají `Decimal | None` a jejich validaci zachovává model,
- create vyžaduje aktivní typ; update dovoluje zachovat stejný neaktivní
  typ, přejít na aktivní, změnit nebo odebrat `Place` a souřadnice a
  upravit archivovaný záznam, ale odmítá jiný neaktivní typ a
  soft-deleted `GraveSite`,
- update zachovává čerstvé autorství a lifecycle metadata; existující
  archivovaný nebo soft-deleted `Place` je povolen,
- služby nededuplikují ani nemapují obecný `IntegrityError`; přidány testy
  veřejného API, fresh-state validace, normalizace, lokalizace, souřadnic,
  lifecycle, rollbacku, locking a absence vedlejších zápisů,
- nevznikla migrace, služba `PersonGraveSite`, selector, autorizované
  čtení ani ACP.

## Verze 0.31 – 23. 7. 2026

- přidán explicitní `places.PersonGraveSite` jako jedno samostatné tvrzení
  o osobě, hrobovém místě a rozšiřitelné roli propojení,
- model dědí timestamp, access, verification, author a lifecycle metadata,
  ale nepoužívá `PartialDateModel`; čas pohřbu, rozptylu a přesunu patří do
  událostí,
- povinné FK na `Person`, `GraveSite` a `PersonGraveSiteRole` používají
  `PROTECT` a reverzní relace `grave_site_links`, `person_links` a
  `person_grave_site_links`,
- model dovoluje neaktivní i uživatelskou roli, více rolí stejné osoby u
  jednoho místa a více shodných tvrzení; nemá unikátnost, deduplikaci,
  compatibility validaci ani explicitní index,
- přidána poznámka, obranný textový výstup, lokální admin konfigurace a
  strukturální migrace `places.0009_persongravesite`,
- doplněny testy struktury, mixinů, rolí, kardinality, duplicit,
  lifecycle, nezávislého access/verification, `PROTECT`, textu a adminu;
  služby, selectory a autorizované čtení zůstávají pro další krok.

## Verze 0.30 – 23. 7. 2026

- přidán konkrétní `places.GraveSite` pro jeden fyzický nebo pamětní
  objekt, oddělený od obecného `Place`, událostí a budoucí vazby osoby,
- model dědí timestamp, access, verification, author a lifecycle metadata,
  ale záměrně nepoužívá `PartialDateModel`,
- přidán povinný chráněný typ, fyzický status, volitelný chráněný `Place`,
  textová lokalita, hřbitov, oddíl, řada, číslo, nápis, souřadnice a
  poznámka,
- lokalizační validace vyžaduje alespoň strukturovanou či textovou
  lokalitu nebo úplnou dvojici souřadnic; souřadnice se kontrolují na
  úplnost a zeměpisné rozsahy,
- model dovoluje neaktivní i uživatelský typ, nemá unikátnost, deduplikaci
  ani explicitní index a zachovává nezávislost statusu, ověření a
  lifecycle,
- přidána lokální admin konfigurace, strukturální migrace
  `places.0008_gravesite` a testy struktury, validace, `PROTECT`, duplicit,
  lifecycle a obranného textového výstupu; `PersonGraveSite`, služby,
  selectory a permissions zůstávají pro navazující kroky.

## Verze 0.29 – 22. 7. 2026

- zahájen M2.7 potvrzením budoucích modelů `GraveSite` a
  `PersonGraveSite`, které v tomto kroku ještě nevznikají,
- přidán pevný `GraveSiteStatus` s fyzickými stavy `existing`,
  `destroyed` a `unknown`, oddělenými od ověření, archivace a měkkého
  odstranění,
- přidány rozšiřitelné katalogy `GraveSiteType` s osmi systémovými typy a
  `PersonGraveSiteRole` se sedmi systémovými rolemi,
- symbolický hrob je typ `cenotaph`, zatímco vztah osoby vyjadřuje
  `commemorated`; přemístění ostatků používá oddělené směrové role pro
  původní a cílové místo,
- strukturální migrace `places.0006_grave_site_lookups` a datová
  `places.0007_initial_grave_site_lookups` oddělují schéma od systémových
  dat; společná kontrola kolizí proběhne před prvním zápisem a reverse
  zachová uživatelské i odsystemizované hodnoty,
- doplněna lokální admin konfigurace a testy choices, modelů, systémových
  katalogů, idempotence, kolizí a reverse; M2.7a neimplementuje hlavní
  hrobové místo, vazbu osoby, služby, selectory ani permissions a
  nevyžaduje ACP.

## Verze 0.28 – 22. 7. 2026

- přidán autorizovaný lazy selector
  `get_visible_person_residences(*, person, actor)` nad nezměněným
  permissionless přehledem M2.6d,
- actor a vstupní osoba se ověřují podle aktuálního databázového stavu;
  lifecycle osoby používá `people.view_archived_person` a
  `people.view_deleted_person` a neviditelný vstup obecnou
  `PermissionDenied`,
- Residence se databázově filtrují přes povolené `AccessLevel`; archivované
  zůstávají zahrnuté a měkce odstraněné vyloučené bez zavedení nových
  lifecycle oprávnění,
- zachována úplná historie, neaktivní a uživatelské typy, původní ordering,
  `select_related()`, lazy vyhodnocení a konstantní dotazový profil bez
  N+1,
- doplněny stabilní chyby actora a osoby a testy permission matice,
  zastaralých instancí, laziness, řazení, vedlejších zápisů a query profilu;
  M2.6e nemění modely, služby ani migrace a nevyžaduje ACP.

## Verze 0.27 – 22. 7. 2026

- přidán permissionless `get_person_residences(*, person)` vracející lazy
  `QuerySet[Residence]` úplné historie jedné osoby,
- selector přijímá běžnou, archivovanou i měkce odstraněnou existující
  vstupní osobu a používá stabilní chybu `person_unsaved`,
- vrací archivované, neveřejné, historické a budoucí Residence i neaktivní
  a uživatelské typy, ale vylučuje měkce odstraněné Residence,
- schváleno deterministické řazení podle obou technických mezí data,
  pořadí a názvu typu a PK bez zvláštního NULL pravidla,
- `select_related()` pro osobu, typ, místo a autora zajišťuje po validačním
  `exists()` jeden lazy SELECT bez N+1,
- M2.6d nemění modely, služby ani migrace; autorizovaný selector bydlišť
  zůstává pro navazující M2.6e.

## Verze 0.26 – 22. 7. 2026

- přidán frozen slotted úplný snapshot `places.services.ResidenceInput` a
  keyword-only služby `create_residence()` a `update_residence()`,
- služby načítají čerstvý databázový stav všech FK, normalizují okrajové
  mezery textů a atomicky volají `full_clean()` před `save()`,
- update používá `select_for_update()`, může změnit osobu, typ i místo, ale
  zachovává `created_by`, vytvoření a lifecycle metadata,
- nový záznam ani přechod nesmí použít neaktivní typ; existující neaktivní
  typ lze podle PK zachovat, archivovaný Residence lze upravit a měkce
  odstraněný nikoli,
- služba nededuplikuje ani nemapuje obecný `IntegrityError`; doplněny testy
  validace, stale instancí, rollbacků a absence vedlejších zápisů,
- M2.6c nemění modely ani migrace; selectory a oprávněné čtení bydlišť
  zůstávají pro navazující krok.

## Verze 0.25 – 22. 7. 2026

- implementován `places.Residence` pro jeden souvislý pobyt povinné osoby
  a povinného typu s volitelným strukturovaným místem,
- schválen `address_text` délky 500, poznámka a modelová podmínka alespoň
  jednoho z `Place` nebo neprázdného lokalizačního textu; obojí lze
  kombinovat a text se při uložení automaticky nenormalizuje,
- zapojen úplný `PartialDateModel` a společná access, verification, author,
  lifecycle a timestamp metadata; všechny doménové FK používají `PROTECT`,
- potvrzena tolerance uživatelských i neaktivních typů, povolené překryvy a
  absence vlastní unikátnosti, lokalizačního check constraintu a dalších
  explicitních indexů,
- přidána lokální administrace, strukturální migrace
  `places.0005_residence` a testy struktury, validace i databázového chování;
  služby a selectory zůstávají pro navazující M2.6c.

## Verze 0.24 – 22. 7. 2026

- zahájen blok M2.6 číselníkem `places.ResidenceType`, který přímo dědí z
  `LookupModel`, nepřidává vlastní pole a umožňuje uživatelské typy,
- schválen katalog hlavního, dočasného, úředního, institucionálního a jiného
  bydliště včetně stabilních kódů, popisů a pořadí,
- odděleno faktické hlavní bydliště od administrativně evidované úřední
  adresy a odmítnuty nejednoznačné kódy odkazující na trvalý pobyt,
- přidány strukturální `places.0003_residence_type` a datová
  `places.0004_initial_residence_types`,
- datová migrace před zápisem odmítá kolizi s uživatelským kódem, je
  idempotentní a reverse maže pouze schválené stále systémové hodnoty,
- doplněna lokální admin konfigurace a testy; konkrétní model `Residence`
  zatím nebyl implementován.

## Verze 0.23 – 22. 7. 2026

- přidán autorizovaný selector
  `get_visible_relationship_overview(*, person, actor)` nad nezměněným
  permissionless přehledem M2.5g,
- doplněna kontrola aktuálního actora a vstupní osoby včetně stabilních
  validačních chyb a jednotné `PermissionDenied`,
- zavedeno společné vyhodnocení přístupové úrovně a lifecycle pro vstupní,
  výsledné a rodičovské osoby,
- explicitní důvody nově zachovávají pouze viditelná měkce neodstraněná
  `relationship_ids` ve stávajícím pořadí,
- biologický důvod je autorizován pouze kompletní viditelnou cestou přes
  jednoho stejného společného rodiče a dvě hrany `biological_parent`,
- potvrzeno zachování pořadí a neměnnost frozen permissionless objektů,
  dávkové dotazy bez N+1 a absence zápisů, modelových změn a migrací.

## Verze 0.22 – 22. 7. 2026

- konkretizována obecná policy pro všechny čtyři hodnoty `AccessLevel`,
- doplněna globální obsahová oprávnění pro omezený a administrátorský obsah
  a lifecycle oprávnění archivovaných a měkce odstraněných osob,
- zaveden keyword-only helper `can_view_access_level()` s kontrolou
  aktuálního databázového stavu actora a stabilními chybovými kódy,
- určeno, že `is_staff` není obsahová role, aktivní superuser má úplný
  přístup a neaktivní uživatel se posuzuje jako anonymní,
- založeny systémové skupiny Čtenář, Editor a Správce; pouze Správce dostává
  čtyři nová zvýšená oprávnění,
- migrační základ M2.5h-1 nemění modelová pole a autorizovaný relationship
  selector zůstává vyhrazen pro M2.5h-2.

## Verze 0.21 – 22. 7. 2026

- schválen celkový agregovaný čtecí přehled vztahů osoby
  `get_relationship_overview(*, person)`,
- zavedeny frozen slotted položky `RelationshipOverviewItem` a
  `RelationshipOverviewReason` s důvodově orientovaným kontraktem,
- určeno seskupení podle druhé osoby, deduplikace důvodů a zachování
  provenance explicitních období přes vzestupně seřazená `relationship_ids`,
- doplněny směrové a genderované názvy včetně biologického sourozence a
  zahrnutí uživatelských typů vztahů,
- stanoveno stabilní pořadí kategorií, důvodů a osob, lifecycle a konstantní
  pětidotazový profil bez N+1,
- potvrzena permissionless hranice a povinnost vyšší vrstvy filtrovat osoby,
  explicitní vztahy i biologicky odvozený důvod,
- krok M2.5g nic neukládá a nevytváří modelovou změnu, systémová data,
  migraci ani ACP.

## Verze 0.20 – 21. 7. 2026

- konkretizován agregovaný sourozenecký přehled nad biologicky odvozenými a
  čtyřmi explicitními typy sourozenectví,
- schválen frozen slotted `SiblingOverviewItem` a veřejné API
  `get_sibling_overview(*, person)`,
- určeno seskupení podle osoby, zachování všech důvodů a jejich stabilní
  pořadí,
- doplněno oboustranné vyhodnocení explicitních vazeb, lifecycle a řazení
  výsledku podle příjmení, jména a PK,
- potvrzena konstantní tří-dotazová strategie bez N+1 a povinná aplikační
  kontrola viditelnosti osob i explicitních důvodů,
- krok M2.5f nic neukládá a nevytváří modelovou změnu, migraci ani ACP.

## Verze 0.19 – 21. 7. 2026

- konkretizována definice biologického sourozence alespoň jedním společným
  biologickým rodičem bez rozlišení plného a polovičního sourozenectví,
- určeno použití pouze měkce neodstraněných vztahů `biological_parent` a
  lifecycle pravidla vztahů, vstupní osoby a výsledných osob,
- schválen veřejný lazy selector `get_biological_siblings(*, person)` s
  návratem `QuerySet[Person]`, standardním řazením a chybou
  `person_unsaved`,
- oddělen nízkoúrovňový doménový dotaz od povinné aplikační kontroly
  oprávnění a viditelnosti,
- explicitní sourozenecké vztahy se do odvozeného výsledku neslučují,
- krok M2.5e nic neukládá a nevytváří modelovou změnu, migraci ani ACP.

## Verze 0.18 – 21. 7. 2026

- konkretizován a implementován společný rodičovský graf typů
  `biological_parent`, `adoptive_parent`, `step_parent` a `foster_parent`,
- doplněna transakční kontrola přímých i nepřímých cyklů při create a
  update vztahu,
- určeno zahrnutí archivovaných a historických vztahů a vyloučení měkce
  odstraněných vztahů,
- potvrzeno, že `guardian` ani uživatelské typy nejsou automatickou
  součástí genealogického grafu,
- zdokumentován kód `relationship_parent_cycle` a omezení databázových
  zámků,
- krok M2.5d nevytvořil modelovou změnu, migraci ani nové ACP.

## Verze 0.17 – 21. 7. 2026

- konkretizováno veřejné create/update API doménové služby vazeb,
- schválen frozen vstup `RelationshipInput` s výchozím
  `DateQualifier.NONE`,
- určena editovatelná pole, práce s `created_by` a aktuálním databázovým
  stavem,
- schválena normalizace symetrických dvojic a lifecycle pravidla,
- konkretizováno bezpečné rozlišení duplicitního a neočekávaného
  `IntegrityError`,
- implementován krok M2.5c bez změny modelů, migrace nebo nového ACP.

## Verze 0.16 – 20. 7. 2026

- konkretizován a implementován historický model `Relationship`,
- potvrzen význam osob A a B a použití úplného `PartialDateModel`,
- povoleno více samostatných období stejného typu mezi stejnými osobami,
- schválena normalizace symetrických dvojic podle PK v budoucí službě
  a modelová kontrola kanonického pořadí,
- doplněn zákaz vztahu osoby k sobě a dva podmíněné unikátní constrainty,
- rozlišeno započítání archivace a měkkého odstranění do unikátnosti,
- vytvořena strukturální migrace `people.0008_relationship` a integrační
  testy bez potřeby nového ACP.

## Verze 0.15 – 20. 7. 2026

- konkretizován pevný výčet sedmi kategorií vztahů a uživatelsky
  rozšiřitelný číselník `RelationshipType`,
- schválen význam uloženého směru, genderovaných názvů, symetrie, podpory
  časového rozmezí a odvoditelnosti,
- schválen katalog čtrnácti systémových typů vztahů,
- schválena modelová validace a databázový constraint symetrických názvů,
- opraveno skutečné pořadí migrací aplikace `people`,
- potvrzeno, že konkrétní `Relationship` vznikne až v následujícím kroku
  M2.5 a že konkretizace nevyžaduje nové ACP.

## Verze 0.14 – 20. 7. 2026

- konkretizován veřejný kontrakt služby `replace_event_participants()`,
- implementována atomická náhrada celé sady účastníků události,
- doplněna validace aktivních rolí a aktuální konfigurace
  `AllowedEventRole`,
- oddělena průběžná kontrola `max_count` od kontroly `min_count` při
  požadavku na úplnost,
- potvrzeno striktní ověření nové sady bez automatických zpětných změn
  historických účastí,
- krok M2.4e nevytvořil databázovou migraci.

## Verze 0.13 – 20. 7. 2026

- konkretizován minimalistický spojovací model `EventParticipant`,
- potvrzeny povinné vazby na `Event`, `Person` a `ParticipantRole`,
- schválena jedinečnost trojice událost, osoba a role,
- oddělena databázová integrita účasti od budoucí servisní validace
  `AllowedEventRole`, aktivity role a počtů účastníků,
- implementován krok M2.4d včetně strukturální migrace a testů.

## Verze 0.12 – 18. 7. 2026

- konkretizován základní model `Event`, jeho společná a vlastní pole,
- schválena validace podpory rozmezí, strukturovaného místa a lokalizačního
  detailu,
- potvrzen snapshotový význam defaultů `EventType` a jejich budoucí použití
  v doménové službě bez zpětného přepisování existujících událostí,
- odděleny migrace základního `Event` a budoucího `EventParticipant`,
- implementován krok M2.4c včetně strukturální migrace a testů.

## Verze 0.11 – 18. 7. 2026

- konkretizován číselník `ParticipantRole` a jedenáct systémových rolí,
- konkretizován konfigurační model `AllowedEventRole`, jeho integritní
  omezení a genderově neutrální role `spouse`,
- schválena matice rolí pro dvanáct systémových typů událostí,
- implementační krok M2.4b rozdělen na jednu strukturální a dvě datové
  migrace,
- implementován krok M2.4b včetně modelů, systémových dat a testů,
- nebyla zjištěna potřeba nového ACP.

## Verze 0.10 – 17. 7. 2026

- konkretizován model `EventType`, jeho výchozí nastavení a dvanáct
  systémových typů událostí,
- oddělena strukturální a datová migrace typů událostí,
- zdravotní skutečnosti sjednoceny jako zdravotní záznamy a příčina
  úmrtí přesunuta do specializovaného `DeathDetail`,
- nebyla zjištěna potřeba nového ACP.

## Verze 0.9 – 17. 7. 2026

- konkretizována implementovatelná struktura modelu `Place`, jeho metadata,
  hierarchie, souřadnice a validační pravidla,
- potvrzen textový charakter země nebo historického státního útvaru a
  explicitní zadávání normalizovaného názvu,
- nebyla zjištěna potřeba nového ACP.

## Verze 0.8 – 16. 7. 2026

- dokončen milník M1 – společný základ aplikace `common`,
- implementováno pět pevných výčtů a sedm abstraktních modelů,
- doplněna validace neúplných a nejistých dat se stabilními chybovými kódy,
- doplněno automatické odvozování `sort_date` a `sort_date_end` bez falešné historické přesnosti,
- ověřeno 26 testů aplikace `common` a 28 testů celého projektu,
- potvrzen čistý stav migrací: `No changes detected`,
- roadmapa přesunuta na M2 – jádro Osoba, Místo, Událost a Vazba,
- aktualizován implementační stav v databázovém návrhu a evidence rozhodnutí,
- přidán editovatelný HTML zdroj a PDF stavového A4 sheetu,
- nebyla zjištěna potřeba nového ACP.

## Verze 0.7 – 15. 7. 2026

- zahájena implementace MVP ve větvi `feature/mvp`,
- dokončen milník M0 – založení Django projektu,
- potvrzen podporovaný základ Python 3.14 a Django 5.2 LTS,
- zaznamenáno ověřené prostředí Python 3.14.6, Django 5.2.16 a SQLite 3.50.4,
- založen konfigurační balíček `config`,
- vytvořena aplikace `accounts` a vlastní model `accounts.User`,
- vytvořena a aplikována migrace `accounts.0001_initial`,
- doplněna registrace uživatele v Django Adminu a základní testy,
- zavedena lokální tajná konfigurace mimo Git a veřejný vzor nastavení,
- doplněn `requirements.txt` a pravidla reprodukovatelného prostředí,
- uzavřena otevřená otázka podporovaných verzí,
- nebyla zjištěna potřeba nového ACP.

## Verze 0.6 – 15. 7. 2026

- dokončen logický a technický databázový návrh,
- uzavřen společný model neúplných a nejistých dat,
- upřesněny entity osoby, jmen, míst, událostí, vazeb, bydlišť a hrobových míst,
- potvrzen zdravotní záznam jako samostatná entita bez duplicitní obecné události,
- potvrzeny explicitní spojovací modely příloh a zdrojů,
- doplněn model auditní operace a změn jednotlivých polí,
- navrženo rozdělení Django aplikací,
- navrženy abstraktní modely, doménové služby a selektory,
- určeno rozdělení validace mezi databázi, modely a servisní vrstvu,
- navrženo pořadí migrací a základní indexy,
- vytvořen verzovaný ER diagram a jednoduchý A4 přehled databáze,
- databázová etapa označena jako připravená k implementaci,
- nebyla zjištěna potřeba nového ACP.

## Verze 0.5 – 15. 7. 2026

- GitHub určen jako jediné autoritativní úložiště projektu,
- projektové zdroje ChatGPT definovány jako pracovní kopie,
- přidán registr `12_ARCHITEKTONICKA_ROZHODNUTI.md`,
- zpětně zapsána rozhodnutí ACP-001 až ACP-005,
- databázový handoff doplněn o postup pro případnou změnu architektury.

## Verze 0.4 – 15. 7. 2026

- UI/UX označeno jako dokončený schválený pracovní základ,
- projekt přesunut do databázové a technické fáze,
- roadmapa doplněna o konkrétní databázové výstupy,
- přidán `11_DATABAZOVY_NAVRH.md`,
- doplněna pravidla pro vznik Django modelů a migrací,
- připraveno předání do samostatné databázové konverzace.

## Verze 0.3 – 15. 7. 2026

- přidán `10_UI_UX_NAVRH.md`,
- uzavřena základní struktura seznamu a detailu osoby,
- definovány karty Přehled, Vztahy, Události, Bydliště, Zdraví a Materiály,
- doplněno responzivní chování,
- definována editace, archivace, prázdné stavy, upozornění a ochrana neuložených změn,
- definován světlý a tmavý motiv,
- doplněny kategorie osob do datového modelu.

## Verze 0.2 – 14. 7. 2026

- zvolen Python a Django,
- zvoleny serverově renderované šablony a HTMX,
- zvolena SQLite,
- odmítnuta SPA architektura,
- doplněn GitHub repozitář,
- přidán `09_CODING_STANDARD.md`.

## Verze 0.1 – 14. 7. 2026

Sjednocení funkčního návrhu, datového modelu, oprávnění a architektonických principů.

## Verze 0.0 – 14. 7. 2026

Vytvořen počáteční balíček.
