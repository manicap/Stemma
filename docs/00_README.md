# Rodinná databáze – dokumentace projektu

**Verze dokumentace:** 1.05
**Stav:** příprava prvního nasazení dokončena, nasazení provede majitel
**Datum revize:** 2. 1. 2027

## Účel balíčku

Tento balíček je aktuálním zdrojem pravdy pro projekt **Rodinná databáze – Návrh a vývoj**.

Projekt není zamýšlen pouze jako rodokmen, ale jako dlouhodobě rozšiřitelný rodinný informační systém pro evidenci osob, událostí, vazeb, míst, zdrojů, dokumentů, fotografií a citlivých rodinných informací.

## Obsah

Kořenový [`README.md`](../README.md) slouží pouze jako stručný vstupní bod pro
GitHub; tento dokument zůstává detailním indexem a zdrojem projektového stavu.

1. `01_VIZE_A_ROZSAH.md`
2. `02_FUNKCNI_SPECIFIKACE.md`
3. `03_DATOVY_MODEL.md`
4. `04_UZIVATELSKE_ROLE_A_PRAVA.md`
5. `05_PRAVIDLA_DOKUMENTACE.md`
6. `06_ROZHODNUTI_A_OTEVRENE_OTAZKY.md`
7. `07_ROADMAPA.md`
8. `08_ARCHITEKTONICKE_PRINCIPY.md`
9. `09_CODING_STANDARD.md`
10. `10_UI_UX_NAVRH.md`
11. `11_DATABAZOVY_NAVRH.md`
12. `12_ARCHITEKTONICKA_ROZHODNUTI.md`
13. `13_NASAZENI_A_ZALOHY.md`
14. `CHANGELOG.md`

Přehledové výstupy:

- `stemma_databaze_a4_prehled.pdf` – stručný přehled databázového návrhu,
- `stemma_stav_aplikace_a4.html` – editovatelný zdroj stavového sheetu,
- `stemma_stav_aplikace_a4.pdf` – A4 stavový sheet po dokončení M1.

## Jak dokumentaci používat

- Za platnou se považuje vždy nejnovější verze dokumentu.
- Při rozporu mezi chatem a dokumentací má přednost novější dokumentace, pokud uživatel výslovně neurčí jinak.
- Důležitá nová rozhodnutí se po schválení zapracují do dokumentace.
- Dokumentace se neaktualizuje po každé drobnosti, ale vždy dříve, než by hrozila ztráta kontextu.
- Starší verze se nemažou; přesouvají se do archivu.

## Stav verze 0.69

Verze 0.69 doplňuje úzké person-centric UI narození a úmrtí:

- aktivní actor s aktuálním `events.add_event` může u viditelné aktivní osoby
  vytvořit narození nebo úmrtí; úprava vyžaduje `events.change_event`,
- obě standardní permissions získává datovou migrací pouze systémová skupina
  Editor a lokální demo bootstrap zůstává s tímto stavem synchronizovaný,
- server vždy znovu načte actora, osobu, událost, participanty i místo a
  kontroluje současný i navržený access a kontext přes přesnou systémovou roli,
- typ a hlavní role jsou neměnné; aktualizace zachová identitu události a
  všechny ostatní participanty, vyžaduje viditelnost jejich aktivních osob a
  používá existující atomické Event služby,
- full-page i HTMX tok aktualizuje kartu a po úspěchu také záhlaví, odvozené
  životní údaje a aktuální person browser bez oslabení actor-aware čtení,
- obecný Event detail, ostatní typy, participant management, lifecycle a
  Materials událostí zůstávají mimo tento řez.

## Stav verze 0.99

Verze 0.99 šifruje každou zálohu (body 262 a 263 v dokumentu 06):

- `create_backup_key` jednou vytvoří a vypíše klíč,
- `check_backup_key` porovná opsaný klíč s uloženým,
- `verify_backup` a `restore_backup` se s `--ask-key` zeptají na opsaný klíč.

Do `requirements.txt` přibyly `pyzipper` a `pycryptodomex`.

## Stav verze 0.98

Verze 0.98 přidává `Dockerfile`, `compose.yaml`, `.env.example`, skript
`nasadit.sh` a návod `13_NASAZENI_A_ZALOHY.md` (body 260 a 261 v dokumentu 06).
V Dockeru soubory zatím spuštěné nebyly.

## Stav verze 0.97

Verze 0.97 přidává stránku Zálohy pro superusera a připomínku na Přehledu
(body 258 a 259 v dokumentu 06). Stav záloh drží soubor `stav-zaloh.json`
v pracovní složce záloh, nevzniká model ani migrace.

## Stav verze 0.96

Verze 0.96 přidává zálohu a obnovu z příkazové řádky (body 254 až 257
v dokumentu 06):

- `prepare_backup_target SLOŽKA` jednou označí cílovou složku,
- `create_backup [--target SLOŽKA]` vytvoří a ověří zálohu,
- `verify_backup SOUBOR` ověří existující zálohu,
- `restore_backup SOUBOR [--replace-existing]` obnoví data při zastavené
  aplikaci.

Ukázková data z `seed_demo_data` obsahují přílohu bez fyzického souboru, takže
záloha vývojové databáze s nimi skončí chybou o chybějící příloze.

## Stav verze 0.95

Verze 0.95 přidává produkční režim řízený proměnnými prostředí, kontrolu běhu
`/stav/`, chybové stránky a změnu vlastního hesla. Admin Koše je jen superuser.
Viz body 250 až 253 v dokumentu 06.

### Produkční proměnné

| Proměnná | Význam |
| --- | --- |
| `STEMMA_ENV` | `production` zapne produkční režim |
| `STEMMA_SECRET_KEY` | povinná, aspoň 50 náhodných znaků |
| `STEMMA_ALLOWED_HOSTS` | povinná, adresy oddělené čárkou, bez `*` |
| `STEMMA_DATA_DIR` | povinná, absolutní cesta k datům |
| `STEMMA_DATABASE_PATH` | výchozí `db.sqlite3` v datové složce |
| `STEMMA_ATTACHMENTS_DIR` | výchozí `attachments` v datové složce |
| `STEMMA_STATIC_ROOT` | výchozí `staticfiles` u kódu |
| `STEMMA_BACKUP_DIR` | cílová složka záloh na NASu |
| `STEMMA_BACKUP_WORK_DIR` | výchozí `zalohy-pracovni` v datové složce |
| `STEMMA_BACKUP_KEY_FILE` | šifrovací klíč záloh, výchozí `zaloha.klic` v datové složce |
| `STEMMA_COMMIT` | commit aplikace zapsaný do zálohy |
| `STEMMA_HTTPS` | `1` za reverzní proxy s HTTPS, jinak `0` |

`check --deploy` v tomto režimu nekončí chybou. Očekávaná varování při HTTP jsou
`security.W004` (HSTS), `W008` (přesměrování na HTTPS), `W012` a `W016`
(cookies bez příznaku Secure). S `STEMMA_HTTPS=1` zbývají `W004` a `W008`:
přesměrování a HSTS patří do reverzní proxy.

Balíčky pro server jsou jen v `requirements-production.txt`.

## Stav verze 0.94

Verze 0.94 uzavírá rodinné události a vazby. `seed_demo_data` přidává osobu
Marie Novotná a idempotentně zakládá sňatek se svědkem (1948), křest s kmotrem
(1950), rozvedenou dvojici (sňatek 1955, rozvod 1965) a ruční sourozeneckou
vazbu. Záznamy v archivu nebo v Koši nechává být.

## Stav verze 0.93

Verze 0.93 přidává zápis jiné události, čtyř sourozeneckých vazeb, rodinného
přátelství a jiné vazby včetně archivu a Koše. Viz body 247 až 249 v dokumentu
06.

## Stav verze 0.92

Verze 0.92 přidává v detailu události správu vedlejších účastníků (svědek,
kmotr a další) a na kartě Vztahy a v PDF kmotry a kmotřence odvozené z křtů.
Viz body 245 a 246 v dokumentu 06.

## Stav verze 0.91

Verze 0.91 odvozuje na kartě Vztahy a v PDF manžela a bývalého manžela
z viditelných sňatků a rozvodů. Viz body 242 až 244 v dokumentu 06.

## Stav verze 0.90

Verze 0.90 přidává sňatek a rozvod jako společné události dvou manželů a
popisky událostí podle role osoby. Viz body 236 až 242 v dokumentu 06.

## Stav verze 0.89

Verze 0.89 přidává vazby osoby na hrob do osobního Koše (bod 234 v dokumentu
06), rozšiřuje `seed_demo_data` o čtyři místa s hierarchií, dvě bydliště a
jeden hrob společný dvěma osobám a srovnává roadmapu a funkční specifikaci se
skutečným stavem.

## Stav verze 0.88

Verze 0.88 přidává zápis, archiv a obnovu hrobových míst osoby (nový i
existující hrob), úpravu společného hrobu a předvyplnění místa z pohřbu
(`accounts.0014`). Viz body 230 až 233 v dokumentu 06.

## Stav verze 0.87

Verze 0.87 přidává bydliště do osobního Koše: smazání, obnovu, trvalé smazání
a vysypání včetně odpojení příloh a zdrojů (bod 229 v dokumentu 06).

## Stav verze 0.86

Verze 0.86 přidává zápis, archiv a obnovu bydlišť na kartě osoby včetně
založení nového místa z formuláře (`accounts.0013`). Karta a PDF ukazují jen
nearchivovaná bydliště. Viz body 226 až 228 v dokumentu 06.

## Stav verze 0.85

Verze 0.85 přidává sekci Místa (`/mista/`): seznam s hledáním, detail,
vytvoření, úpravu, archiv a obnovu, systémové typy míst (`places.0010`) a
oprávnění skupin Editor a Správce (`accounts.0012`). Viz body 222 až 225
v dokumentu 06.

## Stav verze 0.82

Verze 0.84 přesouvá smazané zdravotní záznamy do osobního Koše (bod 216
v dokumentu 06, doplněk A k ACP-011); seznam smazaných u osoby je zrušen.

Verze 0.83 mění trvalé smazání z Koše (bod 215 v dokumentu 06): události a
vazby se odpojí od příloh a zdrojů; blokují jen napojení, ke kterým uživatel
nemá přístup.

Verze 0.82 přidává lokální spouštěcí skripty a proměnnou pro demo heslo
(bez změny modelu, oprávnění a ACP):

- `start_stemma_test.cmd` / `.ps1` připraví lokální prostředí (venv, závislosti,
  `config/settings_local.py`, `check`, `makemigrations --check`, `migrate`) a
  spustí server; `-FullTest` navíc spustí celou sadu testů,
- `start_stemma_demo.cmd` totéž a navíc při prvním spuštění nebo s `-Demo`
  vytvoří demo účty (`bootstrap_demo_accounts`) a demo data (`seed_demo_data`),
- `STEMMA_DEMO_PASSWORD` nastaví heslo demo účtů bez interaktivního dotazu;
  nastavte ji např. `setx STEMMA_DEMO_PASSWORD "…"` a otevřete nové okno.
  Heslo se nevypisuje a musí projít stejnou validací,
- jde pouze o lokální prostředí s `DEBUG=True`; proměnnou nenastavujte
  v produkci a demo účty tam nesmí existovat.

## Stav verze 0.81

Verze 0.81 sjednocuje zobrazení názvu události a doplňuje demo vazby:

- událost bez vlastního názvu zobrazuje typ jen jednou (karta, detail,
  archiv, potvrzení smazání, archivace a obnovy, PDF); s názvem se typ i název
  zobrazují jako dřív,
- potvrzení trvalého smazání události v Koši uvádí osobu s identifikací
  (jen osoby viditelné pro uživatele),
- `seed_demo_data` vytváří vazby: Josef Dvořák I. a Anna Nováková jsou rodiči
  mladšího Josefa Dvořáka a navzájem partneři (autor `stemma-demo-editor`,
  přes `create_relationship`). Existující vazbu nebo událost včetně
  archivované a smazané (v Koši) seed nechá být; znovu je založí, jen když
  v databázi vůbec nejsou,
- bez modelu, migrace, oprávnění a ACP.

## Stav verze 0.80

Verze 0.80 opravuje texty Koše a demo data:

- potvrzení vysypání a hláška používají sdílené české skloňování
  (`common/text.py`); potvrzení trvalého smazání rozlišuje vazbu (typ a obě
  osoby s identifikací) a událost; potvrzení smazání říká „Kromě správce ji
  nikdo jiný neuvidí.“,
- `seed_demo_data` vyžaduje demo účet Editora (nejdřív `bootstrap_demo_accounts`),
  události mají autora `stemma-demo-editor`; **událost narození mladšího
  Josefa Dvořáka je záměrně bez autora** (smí ji smazat jen admin),
- demo záznamy mají čitelné texty; identifikační klíč osoby je v
  `Person.biography` (`stemma-demo:<klíč>`, v UI se nezobrazuje, jen v PDF),
  události se dohledávají přes demo osobu, typ a roli a zdravotní záznam přes
  osobu a typ; opakované spuštění starší ukázku opraví (autor, názvy, popisy)
  bez duplicit,
- bez modelu, migrace, oprávnění a ACP.

## Stav verze 0.79

Verze 0.79 upravuje osobní Koš (bod 213 v dokumentu 06):

- položku smí smazat jen její autor a admin Koše, bez autora jen admin;
  archivace beze změny,
- pojistku nasazení od verze 0.95 zajišťuje `common.E002` (bod 252),
- vysypání maže položky po jedné; položky s přílohami nebo zdroji zůstanou
  v Koši s poznámkou, hláška uvede počty,
- admin vidí, kdo položku smazal; osoby v Koši mají jednotnou identifikaci,
- zdravotní záznamy jsou od verze 0.84 v témže Koši (bod 216).

## Stav verze 0.78

Verze 0.78 doplňuje smazání a osobní Koš událostí a vazeb osoby:

- smazání je nezávislé na archivaci (lze z aktivního stavu i z archivu) a
  přesune položku do osobního Koše na `/kos/`, který vidí jen ten, kdo ji
  smazal; koše všech vidí zatím jen admin (superuser),
- z Koše lze položku obnovit do stavu před smazáním, trvale smazat (nevratné;
  položka s přílohami nebo zdroji se nesmaže) nebo vysypat vlastní Koš
  (bod 212 v dokumentu 06),
- admin Koše je jen superuser (bod 252),
- nezahrnuje Koš osob, příloh a zdrojů ani automatický úklid; bez nového
  modelu, migrace, oprávnění či ACP.

## Stav verze 0.76

Verze 0.76 doplňuje archivaci a obnovu vztahů osoby:

- vazbu rodič, dítě a partner lze s `people.change_relationship` archivovat
  (nepovinný důvod) jako celek – skryje se u obou osob, obnovit ji lze z karty
  kterékoli z nich; archiv je samostatný seznam pod kartou Vztahy,
- archivované vazby se nevydávají v přehledu, odvozených sourozencích a PDF
  exportu (audit všech dotazů na vazby, bod 210 v dokumentu 06); pokus o
  vytvoření stejné vazby jako archivované vrací hlášku o archivu,
- nezahrnuje soft-delete a Koš, ostatní typy vztahů, souhrnnou stránku Archiv
  ani hromadné operace; bez nového modelu, migrace, oprávnění či ACP.

## Stav verze 0.75

Verze 0.75 doplňuje archivaci a obnovu událostí osoby:

- všechny podporované životní typy včetně narození a úmrtí lze s
  `events.change_event` archivovat (nepovinný důvod) a obnovit; archivovaná
  událost mizí z karty, detailu, PDF a odvozených údajů a je v samostatném
  seznamu Archiv pod kartou Události,
- kontrola duplicity u typů „jednou na osobu“ nepočítá archivované události;
  obnova je odmítnuta, pokud existuje aktivní událost téhož typu (bod 209 v
  dokumentu 06; mění pravidlo z řezu 1b),
- nezahrnuje archivaci vztahů, soft-delete a Koš, souhrnnou stránku Archiv,
  hromadné operace ani zobrazení autora archivace; bez nového modelu, migrace,
  oprávnění či ACP.

## Stav verze 0.74

Verze 0.74 rozšiřuje úzký zápis životních událostí osoby o křest, pohřeb,
vzdělání, absolvování, vojenskou službu a zaměstnání:

- jednou na osobu jsou narození, úmrtí, křest a pohřeb; vzdělání, absolvování,
  vojenská služba a zaměstnání jsou opakovatelné a vyžadují název,
- datum od–do nabízejí jen typy s `supports_date_range` (vzdělání, vojenská
  služba, zaměstnání),
- konfigurace typů je v `events/life_events.py`; karta Události má jednu
  nabídku „Přidat událost“, věk a životní stav dál odvozují jen narození a
  úmrtí; rozhodnutí 208 v dokumentu 06,
- nezahrnuje správu účastníků, ochranu proti dvojímu odeslání, nové řazení ani
  typy marriage, divorce, relocation a other; bez nového modelu, migrace,
  oprávnění či ACP.

## Stav verze 0.73

Verze 0.73 doplňuje read-only detail události v person-centric shellu:

- `/osoby/<person_id>/udalosti/<event_id>/` se otevírá z karty Události, funguje
  full-page i HTMX a vždy leží pod osobou, ze které byl otevřen,
- zobrazuje typ, název, datum, bezpečný text místa, popis a účastníky, jejichž
  osoba je pro actora viditelná; skrytí účastníci nezanechají stopu,
- neexistující, skrytá, archivovaná, smazaná událost i osoba, která není
  účastníkem, končí stejným 404; bod 207 v dokumentu 06,
- nezahrnuje DeathDetail, poznámky účastníků, materiály, historii změn, zápis
  ostatních typů událostí ani správu účastníků; bez nového modelu, migrace,
  oprávnění či ACP.

## Stav verze 0.72

Verze 0.72 dává skupině Správce všechna zápisová oprávnění Editora
(`people.add_person`, `events.add_event`, `events.change_event`,
`people.add_relationship`, `people.change_relationship`) datovou migrací
`accounts.0009`; rozhodnutí je prozatímní (bod 206 v dokumentu 06). Nahrazuje
v níže uvedených starších odstavcích formulaci, že Správce tato oprávnění
automaticky nezískává.

## Stav verze 0.68

Verze 0.68 dokončuje základní UI vytvoření osoby:

- aktivní člen systémové skupiny Editor získává standardní Django oprávnění
  `people.add_person` přes datovou migraci; Čtenář ani Správce je tímto
  rozhodnutím automaticky nezískávají,
- oprávněný uživatel otevře z person-centric seznamu formulář v pravém panelu
  a vytvoří osobu přes existující atomickou službu `create_person()`,
- formulář přijímá titul před a za jménem, jméno, příjmení, pohlaví, aktivní
  kategorii, poznámku a actorovi dostupnou access úroveň; alespoň jedna část
  jména je povinná,
- HTMX po úspěchu bez obnovení stránky vybere nový detail a nahradí celý seznam,
  aby zůstalo správné řazení i odvozené římské pořadí,
- narození, úmrtí, vztahy, přílohy, ověření, životopis a lifecycle nejsou
  součástí tohoto formuláře; nevzniká nový model, obecný permission framework
  ani ACP.
- cílené permission/create testy prošly 29/29, přímo dotčená regrese 101/101,
  Django system check i kontrola migračního driftu jsou čisté a izolovaný
  browser smoke ověřil úplný Editor HTMX průchod i přímý POST Čtenáře s 403.

## Stav verze 0.67

Verze 0.67 dokončuje person-centric Materials UI řezy M3.5a a M3.5b:

- karta Materiály zobrazuje pouze actor-aware dostupné vazby a bezpečná metadata
  a otevírá či stahuje soubor výhradně přes kontextové M3.4 URL,
- aktivní uživatel s aktuálním `people.change_person` může u běžně viditelné
  aktivní osoby otevřít full-page/HTMX formulář a nahrát novou přílohu pouze do
  vlastního Vaultu,
- `upload_person_attachment()` nastaví stejný povolený access na Attachment i
  PersonAttachment a drží upload i vazbu v jedné DB transakční a kompenzační
  hranici,
- selhání po vytvoření blobu rollbackne databázi a best-effort odstraní pouze
  nový blob; cleanup nepřekryje původní chybu a crash reconciliation zůstává
  známým budoucím provozním krokem,
- nevznikl model, migrace, nové oprávnění, obecný permission framework,
  privacy/grant management, editace ani lifecycle UI příloh.
- cílená regrese M3.5b prošla 68/68 testy a Django system checkem; reálný
  browser ověřil anonymní odmítnutí, oprávněný formulář, výsledný seznam a M3.4
  otevření i stažení. Dostupný in-app browser neumí automatizovat nativní výběr
  souboru, proto je samotný multipart upload v browseru doložen integračním
  HTTP/HTMX testem, nikoli úplným automatizovaným browser POST průchodem.

## Stav verze 0.66

Verze 0.66 dokončuje backendový řez **M3.4 – Kontextové doručení příloh**:

- dvě GET cesty dovolují autorizované otevření inline nebo stažení přes
  konkrétní typ kontextu, jeho ID a ID explicitní přílohové vazby,
- doručení znovu vyhodnotí target, link a Attachment access/lifecycle,
  `FileStatus.AVAILABLE` a u private přílohy aktivního ownera nebo grant,
- blob se otevírá výhradně přes `ProtectedAttachmentStorage`; storage key,
  fyzická cesta ani veřejná storage URL se do HTTP kontraktu nedostávají,
- neplatný kontext, změněná URL, nedostupný blob i chybějící private právo
  končí jednotnou 404 a podporované MIME zůstávají PDF/JPEG/PNG,
- lokální DEBUG-only `bootstrap_attachment_delivery` vytvoří ze zadaného
  bezpečného souboru skutečný person-context průchod a vypíše pouze kontextové
  open/download cesty pro ruční ověření,
- stabilní M3.4 diff prošel plnou sadou 1 681/1 681 testů a Django system
  checkem,
- nevzniká Materials management UI, lifecycle orchestrace, audit downloadu,
  reconciliation, šifrování, model, migrace ani nové oprávnění.

## Stav verze 0.65

Verze 0.65 dokončuje řez **M3.3 – Soukromé přílohy: žádosti a granty
přístupu**:

- historické `AttachmentAccessRequest` a `AttachmentAccessGrant` chrání
  pending/active jedinečnost a konzistenci rozhodovacích a revokačních metadat,
- actor-aware request odvozuje Attachment z viditelného aktivního kontextového
  linku; approve/deny/revoke používají čerstvý request či grant a owner-only
  rozhodování bez staff nebo superuser bypassu,
- plná bezpečná metadata private přílohy získá pouze aktivní owner nebo aktivní
  grantee; ostatní v jinak viditelném kontextu dostanou jen `Soukromý dokument`,
- download, doručení, HTTP/UI a lifecycle orchestrace zůstávají mimo M3.3;
  dalším plánovaným, nikoli autorizovaným řezem je **M3.4 – Kontextové doručení
  příloh**.

## Stav verze 0.64

Verze 0.64 dokončuje řez **M3.2 – Chráněné storage a bezpečný upload**:

- `ProtectedAttachmentStorage` ukládá blob v privátním Vault namespace bez
  veřejného URL nebo path API; root je konfigurovatelný v settings,
- actor-aware upload zapisuje pouze do vlastního Vaultu, normalizuje filename,
  přijímá PDF/JPEG/PNG do 25 MiB a kombinuje MIME, signaturu a hlubší kontrolu
  pomocí připnutých Pillow 12.3.0 a pypdf 6.10.0,
- každý upload dostane nový opaque key a neunikátní SHA-256 bez deduplikace;
  metadata přejdou z `pending` na `available` až po zápisu blobu,
- známé chyby používají rollback a kompenzační cleanup; crash může zanechat
  orphan blob nebo stale `pending` pro budoucí samostatnou reconciliation,
- download, granty, Materials UI a šifrování nevznikají a další M3.x řez není
  tímto řezem určen ani schválen.

## Stav verze 0.63

Verze 0.63 dokončuje řez **M3.1 – Vault a vlastnictví příloh** nad schváleným
návrhem M3.0:

- `Vault` poskytuje jednoznačný vlastnický kontext uživatele a každý nový
  `Attachment` na něj povinně odkazuje,
- owner přílohy je výhradně `attachment.vault.owner`; `created_by` zůstává
  autorstvím záznamu,
- `privacy_status` rozlišuje `standard` a `private` nezávisle na
  `access_level`; private metadata vydá současná actor-aware hranice pouze
  aktivnímu vlastníkovi, nikoli cizímu staffovi nebo superuserovi,
- ACP-012 určuje dlouhodobý storage/access kontrakt; storage, upload, download,
  request/grant, Materials UI, společný Koš a šifrování nejsou implementované,
- původně uvažovaný M3.2 legacy ownership mezikrok nevzniká, protože vývojová
  databáze může být bezpečně vytvořena znovu ze seedu.

## Stav verze 0.62

Verze 0.62 doplňuje dokumentační řez **M2.9 – Kořenový README pro GitHub**:

- kořenový `README.md` stručně uvádí milestone RC 0.2, dokončené person-centric
  funkce a technologický základ a odkazuje sem na detailní dokumentaci,
- další etapou je **M3 – Materials a bezpečné soubory** a posledním dokončeným
  návrhovým řezem je **M3.0 – Návrh Materials/File Storage architektury**,
- aktivní vývojové větve používají jediný standardní kořenový README bez
  branch-specific variant a bez duplikace podrobné dokumentace.

## Stav verze 0.61

Verze 0.61 doplňuje samostatný actor-aware PDF/A4 export osoby v RC 0.2:

- běžná akce v záhlaví osoby vede na GET
  `/osoby/<person_id>/export/pdf/` a vrací serverem vytvořené PDF A4,
- tenký `PersonPdfExport` skládá pouze data vydaná existujícími actor-aware
  prezentacemi vztahů, bydlišť, hrobových míst, událostí a odvozených životních
  údajů; skrytá data ani interní identifikátory nevydává,
- export obsahuje základní identifikaci, životopisné údaje a dostupné
  person-centric sekce; Health, Materials, přílohy, zdroje a alternativní
  `PersonName` bez veřejného actor-aware read kontraktu jsou vynechány,
- skutečné PDF vytváří serverový ReportLab 4.4.9 s přenosným Unicode fontem
  Roboto a vícestránkovým A4 layoutem bez dočasného veřejného souboru; pypdf
  6.10.0 zajišťuje deterministickou regresní kontrolu struktury a textu PDF,
- nevznikl model, migrace, permission ani ACP.

## Stav verze 0.60

Verze 0.60 doplňuje čtvrtý samostatně schválený read-only řez RC 0.2:

- nový lazy actor-aware `get_visible_person_events(*, person, actor)` vydává
  pouze aktivní události viditelné přes účast běžně viditelné osoby,
- karta Události osoby funguje ve full-page i HTMX režimu a zobrazuje typ,
  neúplné datum, název, popis a bezpečný textový kontext místa,
- jiné participanty selector ani UI nenačítají; skryté participanty, události a
  místa nezanechávají jméno, ID, odkaz, metadata ani odlišný empty state,
- Event write/detail/lifecycle, participant write, Place UI a Materials UI
  zůstávají mimo schválený rozsah,
- aktuální ověřený baseline po řezu je 1 573/1 573 testů,
- nevznikl model, migrace, permission ani ACP.

## Stav verze 0.59

Verze 0.59 doplňuje třetí samostatně schválený read-only řez RC 0.2:

- karta Hrobová místa osoby používá existující actor-aware selector vazeb ve
  full-page i HTMX režimu,
- zobrazuje typ, roli, bezpečný textový kontext hřbitova, lokality a Place,
  identifikaci hrobu, fyzický stav a poznámku vazby bez detailových odkazů,
- archivované vazby a archivovaná či zaniklá místa zůstávají historicky
  viditelná; soft-deleted vazby a místa selector nevydává,
- GraveSite a PersonGraveSite write/lifecycle, Place UI, Materials UI a další
  person taby zůstávají mimo schválený rozsah,
- aktuální ověřený baseline po řezu je 1 553/1 553 testů,
- nevznikl model, migrace, permission ani ACP.

## Stav verze 0.58

Verze 0.58 doplňuje druhý samostatně schválený read-only řez RC 0.2:

- karta Bydliště osoby používá existující actor-aware Residence selector ve
  full-page i HTMX režimu,
- zobrazuje typ, bezpečný kontextový název Place, adresní text, období a
  poznámku bez Place odkazu nebo dalších Place metadat,
- archivovaná bydliště zůstávají historicky viditelná, soft-deleted bydliště
  selector nevydává a jednotný empty state neprozrazuje skryté záznamy,
- Residence write/lifecycle, Place UI, Materials UI a další person taby
  zůstávají mimo schválený rozsah,
- nevznikl model, migrace, permission ani ACP.

## Stav verze 0.57

Verze 0.57 zahajuje RC 0.2 prvním výslovně schváleným funkčním řezem:

- RC 0.1 zůstává uzavřeným baseline na `agent/rc-0.1` a aktivní vývoj pokračuje
  na `agent/rc-0.2`,
- karta Vztahy osoby nově nabízí bezpečný actor-aware read-only přehled ve
  full-page i HTMX režimu,
- skrytý vztah ani protějšek nezanechá jméno, odkaz, ID, metadata nebo odlišný
  prázdný stav,
- relationship write/lifecycle a Materials UI ani další plánované person taby
  nejsou tímto řezem autorizované ani implementované,
- aktuální ověřený baseline po řezu je 1 526/1 526 testů,
- nevznikl model, migrace, permission ani ACP.

## Stav verze 0.56

Verze 0.56 sjednocuje aktivní stavové dokumenty po dokončení Health řezu:

- povinná acceptance kritéria RC 0.1 A–H zůstávají dokončená bez otevřeného
  blockeru a další funkční rozvoj je výslovně post-RC,
- roadmapa nově rozlišuje dokončený UI základ a Health vertikálu od
  backendově připravených, ale uživatelsky dosud nezpřístupněných domén,
- funkční specifikace viditelně odděluje implementovaný stav od cílových a
  plánovaných funkcí,
- současný přijatý testovací baseline je 1 514/1 514; starší počty testů
  zůstávají zachovány pouze jako historická evidence tehdejších bran,
- file upload, fyzické storage a download a auditní historie zůstávají
  neimplementované; tehdy neimplementovaný PDF/A4 export osoby doplnila až
  verze 0.61,
- nebyl určen nový milestone ani změněna architektura, aplikace nebo chování.

## Stav verze 0.55

Verze 0.55 zpřístupňuje backend ACP-011 v existujícím Health UI:

- samostatný actor-aware Koš vydává pouze nearchivované `SOFT_DELETED` záznamy
  aktivní dostupné osoby actorovi s `health.delete_healthrecord` a odpovídajícím
  content accessem,
- aktivní detail nabízí oprávněnému actorovi potvrzovaný soft-delete s povinným
  důvodem a Koš potvrzovanou obnovu odstraněného záznamu,
- full-page i HTMX tok zachovávají person-centric shell a kanonické URL; běžné
  a archivní čtení odstraněné záznamy nadále nevydává,
- Koš nečte Materials a oba lifecycle přechody je nemění kaskádou,
- nevzniká hard delete, model, migrace, DB constraint, permission, Group ani
  nový ACP.

## Stav verze 0.54

Verze 0.54 implementuje backendový kontrakt ACP-011 bez transportního nebo UI
rozšíření:

- actor-aware `soft_delete_health_record()` provádí pouze
  `ACTIVE -> SOFT_DELETED` a `restore_soft_deleted_health_record()` pouze
  `SOFT_DELETED -> ACTIVE`,
- obě služby vyžadují existující `health.delete_healthrecord`, úplnou Health
  content policy, aktivní osobu a typ a čerstvý uzamčený stav s opakovanou
  autorizací,
- soft-delete ukládá povinný oříznutý důvod a delete metadata; restore je
  vyčistí, přičemž autorství a business data zůstávají zachované,
- přílohy, zdroje a vazby se nemění kaskádou a běžná read API odstraněný záznam
  nadále nevydávají,
- v tomto řezu nevzniklo HTTP/UI, deleted-management read API, hard delete, model, migrace,
  DB constraint, permission ani nový ACP.

## Stav verze 0.53

Verze 0.53 schvaluje v ACP-011 přesný backendový kontrakt měkkého odstranění a
obnovy odstraněného `HealthRecord` bez produkční implementace:

- povoluje pouze `ACTIVE -> SOFT_DELETED -> ACTIVE` přes jednoznačné operace
  `soft_delete_health_record()` a `restore_soft_deleted_health_record()`;
  přechody mezi `ARCHIVED` a `SOFT_DELETED` zůstávají zakázané,
- obě operace použijí existující `health.delete_healthrecord`, plnou actor-aware
  Health policy, aktivní osobu a typ, fresh locked state a fail-closed chybovou
  hranici,
- soft-delete vyžaduje povinný oříznutý důvod, restore delete metadata vyčistí a
  obě operace zachovají autorství i business data,
- lifecycle zůstává non-cascade vůči přílohám, zdrojům a vazbám; produktový hard
  delete HealthRecord je zakázán,
- nevzniká executable změna, migrace, DB constraint ani nová permission; backend
  a teprve následně HTTP/UI budou samostatné řezy.

## Stav verze 0.52

Verze 0.52 zpřístupňuje existující Health archive/restore backend v bezpečném
person-centric HTTP/UI toku:

- aktivní detail nabízí potvrzovanou POST archivaci s volitelným důvodem a
  archivovaný management seznam nabízí potvrzovanou POST obnovu,
- samostatné actor-aware read use-cases vydávají pouze archivované,
  neodstraněné záznamy aktivní dostupné osoby actorovi s existujícím
  `health.change_healthrecord` a odpovídajícím content access,
- full-page i HTMX tok po archivaci vrací běžný Health seznam a po obnově běžný
  Health detail; standardní list/detail archivované záznamy nadále nevydávají,
- Materials se nemění kaskádou a archivní seznam je nenačítá,
- soft-delete a undelete zůstávají neimplementované; nevzniká model, migrace,
  permission ani nové ACP.

## Stav verze 0.51

Verze 0.51 implementuje backendový kontrakt ACP-010 bez transportního rozšíření:

- actor-aware `archive_health_record()` provádí pouze `ACTIVE -> ARCHIVED` a
  `restore_archived_health_record()` pouze `ARCHIVED -> ACTIVE`,
- service i delegující use-case přijímají explicitní zdravotní záznam, osobu a
  actora; archive navíc volitelný důvod,
- operace používají existující `health.change_healthrecord`, fresh locked stav,
  centrální content policy a neprozrazující chybovou hranici,
- archive metadata se nastaví nebo vyčistí, `updated_at` se aktualizuje a
  `created_by`, business data, přílohy i zdroje zůstávají beze změny,
- soft-delete, undelete a HTTP/HTMX/UI lifecycle nadále nejsou implementovány;
  nevzniká model, migrace, permission ani nové ACP.

## Stav verze 0.50

Verze 0.50 schvaluje přesný kontrakt archivace a obnovení archivovaného
zdravotního záznamu bez
produkční implementace:

- ACP-010 rozlišuje vzájemně výlučné stavy `ACTIVE`, `ARCHIVED` a
  `SOFT_DELETED`; nyní schvaluje pouze `ACTIVE -> ARCHIVED` a jednoznačné
  `ARCHIVED -> ACTIVE`,
- obě budoucí ne-idempotentní operace použijí existující
  `health.change_healthrecord`, úplnou actor-aware health policy, aktivní osobu
  a typ a čerstvý uzamčený stav,
- fail-closed kontrakt rozlišuje `PermissionDenied`, neprozrazující
  `HealthRecord.DoesNotExist` a až po autorizaci stabilní validační kódy
  `health_record_not_active` a `health_record_not_archived`,
- archive metadata popisují jen aktuální stav, při obnovení se čistí;
  `created_by`, business data, přílohy a zdroje zůstávají beze změny,
- soft-delete, undelete a HTTP/HTMX/UI transport zůstávají odloženy; nevzniká
  executable změna, migrace ani nové permission.

## Stav verze 0.49

Verze 0.49 zavádí invalidačně řízenou vývojovou bránu bez změny aplikace:

- ACP-009 upřesňuje validační a review orchestraci ACP-006; úspěšná kontrola
  zůstává platná do změny relevantního vstupu a drahé kontroly běží nad
  stabilním diffem,
- `AGENTS.md` definuje úrovně 0–5, invalidační matici a dopadovou review matici
  při zachování všech bezpečnostních hranic a finální RC acceptance brány,
- opravuje se zastaralá current mission, evidence plánované aplikace `audit/` a
  povinnost vypisovat Git či shellové příkazy po každém dokumentačním balíčku,
- samostatný dokument 13 nevzniká, protože workflow je jednoznačně pokryto
  `AGENTS.md`, ACP registrem a existujícími procesními dokumenty,
- nástroje gate, CI, test tags, Ruff ani nový test runner nejsou implementovány;
  zůstávají pouze možnými budoucími optimalizacemi.

## Stav verze 0.48

Verze 0.48 přidává samostatný create/update řez zdravotních záznamů:

- oprávněný actor může v existující kartě Zdraví vytvořit záznam a upravit
  viditelný aktivní záznam v režimu full-page i HTMX,
- HTTP vrstva deleguje výhradně na existující actor-aware
  `create_health_record()` a `update_health_record()`; osoba pochází z URL,
  update zachovává místo, autorství i lifecycle,
- formulář neobsahuje správu příloh, zdrojů, souborů ani lifecycle operace a
  nevydává storage URL,
- DEBUG-only bootstrap přiděluje existující add/change oprávnění přímo pouze
  lokálnímu demo Správci; skupinová produkční policy se nemění,
- nevzniká model, migrace, permission, API ani ACP.

## Stav verze 0.47

Verze 0.47 přidává první read-only Health UI do existujícího detailu osoby:

- karta Zdraví používá stávající person shell, HTMX fragmenty i full-page
  fallback a zobrazuje pouze actor-visible zdravotní záznamy,
- detail záznamu získává záznam, přílohy a zdroje výhradně přes existující
  actor-aware health use-cases; skrytý, chybějící i cizí cíl končí stejnou 404,
- přílohy zobrazují pouze bezpečná metadata bez storage klíče, URL, downloadu či
  čtení fyzického souboru a dotazový profil neroste s počtem položek,
- lokální `seed_demo_data` doplňuje označený syntetický restricted health záznam
  s metadaty přílohy a zdroje pro ruční ověření Správcem; health záznam a jeho
  vazby vznikají přes existující actor-aware write use-cases pod stabilním
  neinteraktivním actorem bez použitelného hesla a pouze s nutnými existujícími
  permissions; nevzniká migrace, permission, zápisové UI, API ani ACP.

## Stav verze 0.46

Verze 0.46 zpřístupňuje bezpečné health materiály aplikační vrstvě:

- `list_health_record_attachments(*, health_record, actor)` deleguje výhradně na
  `get_visible_health_record_attachment_links()`,
- `list_health_record_sources(*, health_record, actor)` deleguje výhradně na
  `get_visible_health_record_source_links()`,
- oba use-cases zachovávají původní lazy `QuerySet`, access, lifecycle i chybové
  chování selectoru a nečtou reverse relations,
- nevzniká storage URL, doručení souboru, zápis, permission, model, migrace,
  HTTP, API ani UI.

## Stav verze 0.45

Verze 0.45 uzavírá actor-aware zápis vazeb zdravotních zdrojů:

- `create_health_record_source(*, health_record, data, actor)` a
  `update_health_record_source(*, link, health_record, data, actor)` vyžadují
  čerstvého aktivního actora se standardním Django add/change oprávněním,
- zdravotní záznam vždy prochází centralizovanou health policy a update načítá
  současnou vazbu stejným dostupným querysetem jako bezpečné čtení,
- vazba i zdroj musí být actorovi dostupné a aktivní, role musí být aktivní;
  create odvozuje autora z actora a update zachovává autorství i lifecycle,
- stejnojmenné funkce v `health.use_cases` pouze delegují; nevzniká nový
  permission, model, migrace, HTTP, API, formulář, admin ani UI.

## Stav verze 0.44

Verze 0.44 uzavírá actor-aware zápis vazeb zdravotních příloh:

- `materials.create_health_record_attachment(*, health_record, data, actor)` a
  `update_health_record_attachment(*, link, health_record, data, actor)` vyžadují
  čerstvého aktivního actora se standardním Django add/change oprávněním,
- zdravotní záznam vždy prochází centralizovanou health policy a update načítá
  současnou vazbu stejným vydatelným querysetem jako bezpečné čtení,
- vazba i příloha musí být actorovi dostupné a aktivní; příloha navíc vyžaduje
  `FileStatus.AVAILABLE`, create odvozuje autora z actora a update zachovává
  autorství i lifecycle,
- stejnojmenné funkce v `health.use_cases` pouze delegují; nevzniká nový
  permission, model, migrace, HTTP, API, formulář, admin ani UI.

## Stav verze 0.43

Verze 0.43 uzavírá actor-aware aplikační zápis zdravotních záznamů:

- doménové `create_health_record(*, data, actor)` a
  `update_health_record(*, health_record, data, actor)` nově samy autorizují
  čerstvého aktivního actora existujícími standardními Django permissions
  `health.add_healthrecord` a `health.change_healthrecord`,
- obsahový přístup dál používá obecný access helper a centralizovanou health
  policy; update načítá zamčený aktuální cíl přes úplný health visibility filtr,
- create nastavuje autora na actora, update zachovává autorství i lifecycle a
  neaktivní typ nelze použít v žádném zápisu,
- stejnojmenné aplikační use-cases pouze delegují na tyto služby; nevzniká nový
  permission, model, migrace, HTTP, API, formulář, admin ani UI.

## Stav verze 0.42

Verze 0.42 přidává první transportně neutrální aplikační čtení zdravotních
záznamů:

- `list_health_records(*, person, actor)` deleguje kolekci výhradně na
  `get_visible_health_records()`,
- `get_health_record_detail(*, health_record_id, actor)` deleguje detail
  výhradně na `get_visible_health_record()` a beze změny zachovává
  `HealthRecord.DoesNotExist`,
- aplikační modul nemá vlastní ORM visibility filtr a nepřipojuje zdroje,
  přílohy ani reverse relations,
- nevzniká migrace, permission, zápis, HTTP, API ani UI.

## Stav verze 0.41

Verze 0.41 doplňuje explicitní zdroje zdravotních záznamů:

- `HealthRecordSource` rozšiřuje společný `SourceLinkModel` a propojuje jeden
  zdravotní záznam s jednou existující položkou `Source`,
- create/update používají stávající generickou transakční source service a
  tabulku přidává strukturální migrace `materials.0008`,
- jediný veřejný read selector je kontextový a actor-aware; kombinuje úplnou
  health policy s access a lifecycle vazby i zdroje,
- znalost ID sdíleného zdroje či vazby health policy neobchází a nevzniká HTTP,
  UI, obecný ID selector ani nové zdravotní oprávnění.

## Stav verze 0.40

Verze 0.40 přidává bezpečné explicitní přílohy zdravotních záznamů:

- `HealthRecordAttachment` rozšiřuje společný `AttachmentLinkModel` a ukládá
  jedinou explicitní vazbu mezi zdravotním záznamem a existující přílohou,
- create/update používají stávající generickou transakční službu přílohových
  vazeb; nový link vzniká ve strukturální migraci `materials.0007`,
- jediný veřejný read selector je actor-aware a současně vynucuje health policy,
  access a lifecycle vazby i přílohy a `FileStatus.AVAILABLE`,
- nevzniká obecné čtení podle ID přílohy či vazby, storage URL, obsah souboru,
  HTTP, UI, health permission ani vazba na zdroj.

## Stav verze 0.39

Verze 0.39 přidává actor-aware čtení zdravotních záznamů:

- centralizovaná health policy skládá access záznamu i osoby a lifecycle
  osoby, záznamu a jeho typu do jediného databázového filtru,
- kolekční `get_visible_health_records()` a detailní
  `get_visible_health_record()` používají stejný viditelný queryset,
- archivované či měkce odstraněné záznamy, neaktivní typy a neaktivní nebo
  nepřístupné osoby se nevydávají,
- skryté, chybějící i chybně identifikované detailní cíle končí jednotně jako
  nedostupné; nevzniká HTTP, serializace, admin ani nová permission.

## Stav verze 0.38

Verze 0.38 přidává transakční zápis zdravotních záznamů:

- frozen slotted `HealthRecordInput` nese úplný editovatelný snapshot,
- `create_health_record()` a `update_health_record()` pracují s čerstvými FK,
  validují celý model a vracejí přednačtený aktuální záznam,
- nový záznam nepřijme neaktivní typ; update může zachovat stejný neaktivní
  typ, ale nepřejde na jiný, a měkce odstraněný záznam nelze měnit,
- služby jsou permissionless doménová hranice, nikoli actor autorizace; UI,
  API a actor-aware selector stále nevznikají.

## Stav verze 0.37

Verze 0.37 přidává strukturální základ zdravotního záznamu:

- `HealthRecord` váže jednu osobu a typ, podporuje volitelné místo, neúplné
  datum, obsah, lékaře či zařízení, ověření, autorství a lifecycle,
- výchozí access je `restricted`; modelová validace i databázový constraint
  zakazují širší `public` a `authenticated`, ale dovolují přísnější
  `admin_only`,
- M2 nepřidává zdravotní permission a actor-aware rozhodnutí vede jediná
  `health.permissions.can_view_health_record_access()` nad obecným mechanismem,
- citlivý model zůstává mimo admin, služby, selectory, API a UI.

## Stav verze 0.36

Verze 0.36 zahajuje doménu zdravotních informací bezpečným scaffoldem:

- založena a registrována Django aplikace `health`,
- `HealthRecordType` je prázdný uživatelsky rozšiřitelný katalog nad společným
  `LookupModel`,
- strukturální migrace `health.0001_health_record_types` nevkládá žádné
  neschválené systémové hodnoty a katalog chrání společný admin guard,
- citlivý `HealthRecord`, přístupová policy, vazby na materiály, služby,
  selectory, API a UI zatím záměrně nevznikají.

## Stav verze 0.35

Verze 0.35 přidává actor-aware zdroje konkrétního `GraveSite`:

- cesta kontroluje hrobové místo, zdrojovou vazbu i zdroj,
- archivované hrobové místo zůstává historicky čitelné a odstraněné cestu
  uzavře i superuserovi,
- status místa ani připojené `Place` nejsou samostatnou autorizační vrstvou a
  sdílený zdroj neodhalí chráněné místo.

## Stav verze 0.34

Verze 0.34 přidává actor-aware přílohy konkrétního `GraveSite`:

- cesta kontroluje hrobové místo, přílohovou vazbu i přílohu,
- archivované hrobové místo zůstává historicky čitelné a odstraněné cestu
  uzavře i superuserovi,
- vydají se pouze aktivní přílohy ve stavu `available`; status místa ani
  připojené `Place` nejsou samostatnou autorizační vrstvou.

## Stav verze 0.33

Verze 0.33 přidává actor-aware zdroje konkrétního `Residence`:

- cesta kontroluje bydliště, jeho osobu, zdrojovou vazbu i zdroj,
- archivované bydliště zůstává historicky čitelné a lifecycle osoby respektuje
  její explicitní oprávnění,
- sdílený zdroj neodhalí chráněné bydliště a připojené místo není samostatnou
  autorizační vrstvou.

## Stav verze 0.32

Verze 0.32 přidává actor-aware přílohy konkrétního `Residence`:

- cesta kontroluje bydliště, jeho osobu, vazbu přílohy i přílohu,
- archivované bydliště zůstává historicky čitelné, odstraněné nikoli; lifecycle
  osoby respektuje její explicitní oprávnění,
- vydají se pouze aktivní přílohy ve stavu `available` a sdílená příloha
  neodhalí chráněné bydliště.

## Stav verze 0.31

Verze 0.31 přidává actor-aware přílohy konkrétního `Relationship`:

- cesta kontroluje vztah, obě propojené osoby, vazbu přílohy i přílohu,
- archivovaný vztah zůstává historicky čitelný, odstraněný vztah nebo osoba
  cestu uzavře a archivovaná osoba vyžaduje explicitní permission,
- vydají se pouze aktivní přílohy ve stavu `available` a sdílená příloha
  neodhalí vztah se skrytým účastníkem.

## Stav verze 0.30

Verze 0.30 přidává actor-aware zdroje konkrétního `Relationship`:

- cesta kontroluje vztah, obě propojené osoby, zdrojovou vazbu i zdroj,
- archivovaný vztah zůstává historicky čitelný, odstraněný nikoli; archivovaná
  osoba vyžaduje explicitní permission a odstraněná osoba cestu vždy uzavře,
- sdílený zdroj neodhalí vztah se skrytým účastníkem.

## Stav verze 0.29

Verze 0.29 rozšiřuje kontextové actor-aware čtení zdrojů na `Event`:

- permissionless historie vrací nesmazané vazby konkrétní události,
- autorizovaná varianta vyžaduje viditelnou aktivní událost a filtruje access
  i lifecycle vazby a zdroje,
- sdílený zdroj nezpřístupní chráněnou událost a celý kontext se načítá bez
  N+1.

## Stav verze 0.28

Verze 0.28 přidává první actor-aware čtení zdrojů v kontextu `PersonName`:

- permissionless selector zachovává interní historii nesmazaných vazeb,
- actor-aware selector současně kontroluje osobu, konkrétní jméno, vazbu a
  zdroj včetně access a lifecycle celé cesty,
- jiná viditelná vazba ke stejnému zdroji nezpřístupní ani nepotvrdí chráněné
  jméno; obecný selector podle `Source.id` nevzniká.

## Stav verze 0.27

Verze 0.27 doplňuje interní transakční zápisy zdrojových vazeb:

- typované create/update služby pokrývají všech šest explicitních cílů,
- endpointy, zdroj, role i autor se načítají znovu a zápis respektuje jejich
  lifecycle a aktivitu role,
- služby samy neudělují actor oprávnění; případné budoucí aplikační volání
  musí autorizovat původní kontext i každý měněný endpoint.

## Stav verze 0.26

Verze 0.26 přidává integritní základ explicitních zdrojových vazeb:

- šest samostatných modelů propojuje `Source` s `PersonName`, `Event`,
  `Relationship`, `Residence`, `GraveSite` a `Attachment`,
- vazba ukládá `SourceRole`, citovanou část, úryvek, výklad a povinnou pevnou
  sílu podpory; nevzniká generický vztah,
- migrace `materials.0006_source_links` neobsahuje seed data a vazby zatím
  nejsou vystavené adminem, službou, selectorem ani UI.

## Stav verze 0.25

Verze 0.25 přidává konkrétní metadata znovupoužitelného zdroje:

- `Source` vyžaduje pouze `SourceType` a neprázdný název; ostatní
  bibliografická pole mohou zůstat neúplná,
- historický nebo publikační údaj používá společný model neúplného data a
  zdroj nese vlastní access, autorství a lifecycle bez globálního hodnocení
  důvěryhodnosti,
- migrace `materials.0005_sources` vytváří jedinou tabulku `Source` bez seed
  dat, vazeb nebo nových systémových hodnot,
- model zatím není registrován v adminu ani vystaven v UI; bezpečné čtení
  vznikne až kontextem explicitní vazby na cílový doménový objekt.

## Stav verze 0.24

Verze 0.24 zahajuje zdroje dvěma prázdnými rozšiřitelnými katalogy:

- `SourceType` klasifikuje druh znovupoužitelného informačního pramene a
  `SourceRole` význam zdroje vůči konkrétnímu propojenému objektu,
- migrace `materials.0004_source_lookups` je čistě strukturální a nevkládá
  neschválené systémové hodnoty,
- globální důvěryhodnost zdroje se v této etapě nemodeluje a kontextová vazba
  nesmí přes jiný přístupný cíl prozradit chráněný objekt,
- konkrétní `Source`, bibliografická pole a explicitní vazby následují v
  samostatných řezech.

## Stav verze 0.23

Verze 0.23 rozšiřuje bezpečné kontextové čtení příloh na události:

- permissionless selector vrací interní historii nesmazaných vazeb události,
- actor-aware selector vyžaduje viditelnou, nearchivovanou a nesmazanou
  událost a současně access a lifecycle vazby i přílohy se stavem `available`,
- osoba i událost používají stejné centrální actor semantics a výsledkové
  dotazy přednačítají související metadata bez N+1,
- selector nevydává soubor ani storage URL a budoucí doručení musí konkrétní
  kontext znovu autorizovat.

## Stav verze 0.22

Verze 0.22 přidává první bezpečné kontextové čtení příloh osoby:

- permissionless selector zpřístupňuje interní historii vazeb bez produktové
  URL a actor-aware selector kombinuje access osoby, vazby a přílohy,
- běžný výsledek vyžaduje nearchivovanou a měkce neodstraněnou vazbu i
  přílohu a fyzický stav `available`; lifecycle vstupní osoby zachovává
  existující oprávnění,
- šest explicitních vazeb příloh ke stávajícím doménám má strukturální migraci
  a transakční create/update služby,
- zdroje, ostatní actor-aware kontexty, upload, doručení a UI zůstávají
  navazujícími řezy.

## Stav verze 0.21

Verze 0.21 přidává explicitní vazby příloh ke stabilnímu M2 jádru:

- šest modelů propojuje `Attachment` s osobou, událostí, vazbou, bydlištěm,
  hrobovým místem nebo místem bez generického vztahu,
- vazby mají vlastní access, autorství a lifecycle a používají `PROTECT`,
- transakční služby vynucují schválená create/update lifecycle pravidla z
  čerstvého databázového stavu,
- osoba smí mít nejvýše jednu primární vazbu s `deleted_at IS NULL`; příznak
  sám neprohlašuje přílohu za fotografii,
- nevzniká doručovací URL, selector, admin, UI ani katalogová seed hodnota.

## Stav verze 0.20

Verze 0.20 přidává schválený metadata model jedné fyzické přílohy:

- pevný `FileStatus` rozlišuje `pending`, `available`, `missing` a
  `quarantined`; pouze `available` smí být v budoucnu doručován,
- `Attachment` ukládá kategorii, popisná metadata, unikátní neprůhledný
  `storage_key`, MIME typ, velikost, indexovaný neunikátní SHA-256, technická
  JSON metadata, neúplné datum, access, autorství a lifecycle,
- konkrétní storage backend, upload služba, přímé doručení, vazby, selectory,
  admin a UI v tomto řezu nevznikají,
- strukturální migrace `materials.0002_attachments` a cílené testy ověřují
  pole, validaci, constrainty, nezávislost file statusu a lifecycle i
  fail-closed absenci adminu.

## Stav verze 0.19

Verze 0.19 zahajuje navazující infrastrukturní milník bezpečným scaffoldem:

- založena a registrována Django aplikace `materials`,
- `AttachmentCategory` a `AttachmentRole` jsou prázdné, uživatelsky
  rozšiřitelné katalogy nad společným `LookupModel`,
- strukturální migrace `materials.0001_attachment_lookups` nevkládá žádné
  neschválené systémové hodnoty a oba katalogy spravuje admin se společnou
  ochranou identity systémových řádků,
- cílené testy hlídají registraci, přesnou strukturu, migraci a admin guard,
- aplikace zatím záměrně neobsahuje přílohu, zdroj, vazby, služby, selectory,
  souborové úložiště ani UI.

## Stav verze 0.18

Verze 0.18 zaznamenává skutečné uzavření infrastrukturního milníku M2:

- audit konkrétních modelů, číselníků, migrací, constraintů, modelové
  validace, služeb, selectorů a testů potvrdil jádro Person, Place,
  Event/EventParticipant/DeathDetail a Relationship,
- všechny existující aplikační zápisy M2 entit procházejí doménovou hranicí;
  nepřipravené business admin plochy zůstávají read-only nebo fail-closed,
- aplikační čtení osob a odvozených údajů používá centrální actor-aware
  access/lifecycle policy a žádná slabší paralelní veřejná cesta nebyla
  nalezena,
- poslední skutečnou mezeru uzavřel `DeathDetail` v commitu `21c5cc1`; plná
  brána poté prošla 1 083 testy, kontrolou systému a kontrolou migrací,
- nejbližším dalším infrastrukturním milníkem jsou jednou ukládané přílohy a
  zdroje s explicitními vazbami na stabilní M2 jádro; jejich implementace v
  tomto stavovém řezu nezačíná.

## Stav verze 0.17

Verze 0.17 zavádí schválený UI foundation podle ACP-008:

- kořenová URL zobrazuje actor-specific Přehled a sekce Osoby se přesouvá na
  `/osoby/` při zachování stávajících detailových URL,
- stabilní globální navigace odděluje konkrétní pracovní sekci od kontextového
  list/detail pohledu uvnitř Osob,
- budoucí Rodokmen, Dokumenty, Místa, Materiály / zdroje a Můj prostor jsou
  pouze jasně označené plánované oblasti bez falešných dat nebo funkčnosti,
- výchozí je tmavý modrošedý motiv; light mode zůstává plnohodnotný a lokální
  preference se zachovává mezi návštěvami,
- browser review ověřil nový shell na desktopu 1440×900, tabletovém mezistupni
  768×900 a mobilu 390×844, oba motivy, samostatné drawery a absenci
  horizontálního overflow,
- úplná projektová brána prošla 1020 testy, systémovou kontrolou, kontrolou
  migrací a nezávislými QA, security a UI/dokumentačními review,
- datový model, oprávnění, selector/service kontrakty ani existující ACP se
  nemění.

## Stav verze 0.16

Verze 0.16 uzavírá kontrolní bránu experimentálního RC 0.1:

- skutečný browser průchod ověřil anonymní stav, Čtenáře a Editora,
  actor-specific seznam/detail, login, serverovou validaci, HTMX uložení a
  logout,
- desktop 1280×720 i mobil 390×844 prošly list/detail tokem, mobilním panelem
  bez horizontálního overflow a světlým i tmavým motivem,
- Čtenář nemá editační akci a jeho přímý pokus o editační URL končí 403,
- projektová brána prošla 1012 testy, systémovou kontrolou, kontrolou migrací,
  nezávislým QA a security review i kontrolou diffu a artefaktů,
- RC 0.1 je připraven pouze na `agent/rc-0.1`; produkční nasazení ani merge
  do `feature/mvp` nebo `main` tím nejsou schváleny.

## Stav verze 0.15

Verze 0.15 doplňuje bezpečné odvozené údaje seznamu a detailu osoby:

- schválený ACP-007 zakazuje odvozovat prezentovaný údaj ze zdroje, který
  aktuální actor sám nevidí,
- selector za běhu počítá viditelné narození, úmrtí, spolehlivý věk, životní
  stav a římské pořadí bez ukládání těchto hodnot na osobu,
- neúplná data nezískávají falešnou přesnost, duplicitní životní události se
  neřeší náhodným výběrem a skrytý jmenovec nevytváří mezeru v pořadí,
- `seed_demo_data` poskytuje dvě shodně pojmenované osoby a tři životní
  události pro ruční ověření data, věku, stavu a římských číslic.

## Stav verze 0.14

Verze 0.14 doplňuje reprodukovatelný lokální bootstrap rolových identit:

- interaktivní příkaz `bootstrap_demo_accounts` funguje pouze s `DEBUG=True`,
- vytvoří nebo resetuje vyhrazeného Čtenáře, Editora a Správce a opraví jim
  přesné skupiny, přímá oprávnění i neprivilegované stavové příznaky,
- heslo zadává tester skrytě a potvrzuje je; příkaz je nevypisuje ani neukládá
  v otevřené podobě do zdrojů a používá standardní Django validátory,
- opakované spuštění nevytváří duplicity a slouží jako jednoznačný lokální
  reset přihlašovacích údajů.

## Stav verze 0.13

Verze 0.13 doplňuje jednoduchou editaci osoby pro RC 0.1:

- Editor a Správce mohou z viditelného detailu otevřít formulář základních
  údajů a uložit jej přes transakční doménovou službu,
- server znovu vynucuje viditelnost objektu, aktuální stav účtu,
  `people.change_person`, CSRF a povolené HTTP metody,
- RC formulář nemění přístupovou úroveň, stav ověření, lifecycle ani údaje
  narození a úmrtí; klientsky podstrčené hodnoty se ignorují,
- HTMX po uložení aktualizuje detail i odpovídající položku seznamu,
  validace zůstává u formuláře a rozpracované změny jsou chráněné varováním,
- úplný browser průchod zůstává před závěrečným uzavřením oblastí D, E a G.

## Stav verze 0.12

Verze 0.12 doplňuje autentizační a rolový základ RC 0.1:

- horní lišta nabízí anonymnímu uživateli přihlášení a přihlášenému účtu
  identitu a bezpečné POST odhlášení,
- přihlášení zachovává pouze bezpečný lokální návratový cíl a neaktivní účet
  se nemůže přihlásit,
- role Čtenář zůstává pouze pro čtení, zatímco Editor a Správce získávají
  konkrétní `people.change_person` pro navazující editační průchod,
- seznam po přihlášení okamžitě respektuje centrální obsahovou policy;
  úplné browser ověření login–edit–logout zůstává součástí dokončení RC.

## Stav verze 0.11

Verze 0.11 doplňuje reprodukovatelné lokální spuštění RC 0.1:

- čistý checkout má jednoznačný návod pro Python 3.14, `venv`, závislosti,
  lokální tajný klíč, migrace a vývojový server,
- bezpečný lokální `seed_demo_data` poskytuje syntetická data pro ověření
  tří přístupových úrovní bez účtů, hesel nebo jiných tajemství,
- příkaz podporuje náhled bez zápisu, nepřepisuje ani nemaže existující data
  a mimo lokální režim `DEBUG=True` selže,
- celý Windows postup prošel v izolovaném čistém snapshotu včetně instalace,
  migrací, opakovaného seedu, systémové kontroly a HTTP 200 vývojového serveru.

## Stav verze 0.10

Verze 0.10 zaznamenává první skutečný uživatelský vertikální řez RC 0.1:

- autorizovaný seznam a detail osoby čtou skutečná databázová data,
- přímá URL, HTMX i Django Admin respektují centrální access policy,
- neexistující a neviditelný cíl mají jednotnou bezpečnou 404 odpověď,
- vznikl responzivní dvousloupcový základ, mobilní vysouvací seznam,
  funkční světlý a tmavý motiv a běžné empty/loading/error stavy,
- HTMX 2.0.10 je uložen lokálně v projektové statice včetně licence,
- desktopový i mobilní list/detail průchod byl ověřen ve skutečném browseru,
- B, C a G zůstávají dílčí, dokud nejsou doplněny odvozené údaje,
  login, editace a úplné browser ověření navazujícího RC průchodu.

## Stav verze 0.9

Verze 0.9 zavádí experimentální autonomní vývojový režim pro první skutečně použitelný průřez aplikace:

- zachovává `feature/mvp` jako původní non-agentní vývojový základ,
- používá `backup/pre-agent-2026-08-17` jako neměnný návratový bod před experimentem,
- zavádí aktivní experimentální větev `agent/rc-0.1`,
- schvaluje ACP-006 pro autonomní agentní workflow pouze na této větvi,
- definuje RC 0.1 jako měřitelný end-to-end průchod: spuštění, skutečný seznam osob, detail osoby, login/logout, jednoduchá editace, serverová oprávnění a použitelné UI,
- umožňuje hlavnímu agentovi samostatně volit malé vertikální řezy, testovat, používat nezávislé review role, opravovat chyby, commitovat a pushovat ověřené řezy na `agent/rc-0.1`,
- zachovává povinnou eskalaci při změně architektury, ACP, bezpečnostní policy, destruktivním zásahu, produkčním nasazení nebo skutečném rozporu dokumentace,
- dokončení RC 0.1 samo neznamená dokončení celé Stemmy ani povolení produkčního nasazení.

## Stav verze 0.8

Verze 0.8 zaznamenává dokončení milníku M1 a přechod k jádru domény:

- potvrzuje založení a registraci aplikace `common`,
- eviduje pět pevných `TextChoices` a sedm abstraktních modelů,
- zaznamenává validaci neúplných a nejistých dat bez falešné přesnosti,
- potvrzuje automatické odvozování technických mezí `sort_date` a `sort_date_end`,
- eviduje 26 testů aplikace `common` a 28 testů celého projektu,
- potvrzuje, že M1 nevytvořil vlastní databázovou tabulku ani migraci,
- označuje M2 – jádro Osoba, Místo, Událost a Vazba – jako následující implementační krok,
- přidává editovatelný zdroj a PDF stavového A4 sheetu.

## Stav verze 0.7

Verze 0.7 zaznamenává zahájení implementace MVP a dokončení milníku M0:

- potvrzuje Python 3.14 a Django 5.2 LTS,
- zaznamenává ověřené vývojové prostředí Python 3.14.6, Django 5.2.16 a SQLite 3.50.4,
- potvrzuje použití `venv` a `pip`,
- zaznamenává založení Django projektu s konfiguračním balíčkem `config`,
- potvrzuje vlastní uživatelský model `accounts.User` od první projektové migrace,
- zaznamenává bezpečnou lokální konfiguraci mimo Git, základní testy a zahájení práce ve větvi `feature/mvp`.

## Stav verze 0.6

Verze 0.6 dokončuje databázovou a technickou návrhovou etapu:

- uzavírá logický databázový model a katalog polí,
- definuje společný model neúplných a nejistých dat,
- stanovuje kardinality, integritní pravidla, indexy a audit,
- potvrzuje explicitní propojení příloh a zdrojů,
- navrhuje strukturu Django aplikací, doménové služby a selektory,
- určuje pořadí migrací a připravuje projekt k implementaci.

## Stav verze 0.3

Verze 0.3 doplňuje:

- první ucelený návrh UI/UX,
- strukturu seznamu a detailu osoby,
- responzivní chování pro počítač, tablet a telefon,
- pravidla editace, upozornění a prázdných stavů,
- světlý a tmavý motiv včetně konkrétních barevných proměnných,
- kategorie osob v datovém modelu.

## Stav verze 0.1

Verze 0.1 sjednocuje dosavadní návrh, odstraňuje rozpory verze 0.0 a doplňuje zejména:

- trvale viditelný seznam osob a detail osoby,
- narození a úmrtí jako události,
- automatický výpočet věku a stavu žijící/zemřelý,
- automatické římské číslování osob se shodným jménem,
- obousměrné vazby mezi osobami,
- zdravotní informace,
- hrobová místa,
- univerzální přílohy,
- architektonické principy,
- pravidla kontroly konzistence,
- roli projektového architekta Marcus.

## Technologické rozhodnutí

- Python 3.14
- Django 5.2 LTS
- serverově renderované Django šablony
- HTMX pro dílčí aktualizace rozhraní
- SQLite pro vývoj a první provozní verzi
- minimum vlastního JavaScriptu
- žádná SPA architektura

Django bylo zvoleno jako kompromis mezi rychlostí výsledné aplikace, rychlostí vývoje, spolehlivostí a možností používat Python také pro importy, exporty, automatizaci a budoucí práci s dokumenty.

## Repozitář

Oficiální GitHub repozitář projektu:

`https://github.com/manicap/Stemma`

## Reprodukovatelné lokální spuštění

Požadovaným základem je Python 3.14. Všechny příkazy se spouštějí v kořeni
čistého checkoutu. Lokální databáze a tajný klíč se do Gitu neukládají.

### Windows PowerShell

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item config\settings_local.example.py config\settings_local.py
.\.venv\Scripts\python.exe -c "from secrets import token_urlsafe; print(token_urlsafe(50))"
```

Poslední příkaz vypíše náhodný lokální klíč. V novém
`config/settings_local.py` jím nahraďte text
`replace-with-a-random-secret-key` a pokračujte:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo_data
.\.venv\Scripts\python.exe manage.py bootstrap_demo_accounts
.\.venv\Scripts\python.exe manage.py runserver
```

### Linux a macOS

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp config/settings_local.example.py config/settings_local.py
python -c "from secrets import token_urlsafe; print(token_urlsafe(50))"
```

V `config/settings_local.py` nahraďte stejný zástupný text vypsaným klíčem
a spusťte:

```bash
python manage.py migrate
python manage.py seed_demo_data
python manage.py bootstrap_demo_accounts
python manage.py runserver
```

Aplikace je poté dostupná na `http://127.0.0.1:8000/`.

`seed_demo_data` vytváří pět jednoznačně označených syntetických osob pro
veřejnou, přihlášenou a omezenou úroveň. Dvě veřejné osoby jménem Josef
Dvořák mají tři označené životní události, takže v seznamu a detailu lze
ověřit římské pořadí, narození, úmrtí, stav i spolehlivě odvozený věk.
Demo Editor je autorem čtyř míst (kraj, okres, obec, hřbitov), dvou bydlišť a
jednoho hrobu, u kterého jsou Josef Dvořák I. a Anna Nováková.
Omezený profil Kláry obsahuje také jeden syntetický zdravotní záznam s
bezpečnými metadaty přílohy a zdroje. Základní seed záměrně nevytváří fyzický
soubor; samostatný lokální delivery bootstrap je popsán níže.
Příkaz funguje pouze s lokálním
`DEBUG=True`; mimo tento režim selže bez zápisu. Opakované spuštění při
zachování klíčů nevytváří duplicity; starší ukázkové záznamy s viditelnými
značkami opraví na čitelné texty a autora, uživatelské úpravy nepřepisuje a nic
nemaže. Vyžaduje existující účet `stemma-demo-editor` (spusťte nejdřív
`bootstrap_demo_accounts`); událost narození mladšího Josefa Dvořáka je
záměrně bez autora. Plán lze bez zápisu zkontrolovat příkazem
`python manage.py seed_demo_data --dry-run`.

`bootstrap_demo_accounts` následně interaktivně vyžádá jedno nové lokální
heslo a jeho potvrzení. Heslo se při psaní nezobrazuje, nepatří do argumentu
příkazu ani do repozitáře a musí projít standardními Django validátory. Příkaz
vytvoří nebo resetuje tyto lokální identity:

- Čtenář: `stemma-demo-reader`,
- Editor: `stemma-demo-editor`,
- Správce: `stemma-demo-administrator`.

Každé další spuštění stejným postupem bezpečně nastaví nové heslo všem třem
účtům a opraví jejich skupiny, systémovou oprávňovací matici i přímá oprávnění.
Příkaz funguje pouze s lokálním
`DEBUG=True`; vyhrazená uživatelská jména ani zadané heslo se nesmějí používat
v produkčním prostředí.

### Ruční ověření M3.4 delivery

Po seedu a vytvoření demo účtů vyberte v lokálním UI aktivní osobu a její ID z
URL. Připravte vlastní bezpečný PDF, JPEG nebo PNG soubor a spusťte lokální
bootstrap s cestou k souboru, uživatelským jménem vlastníka a ID osoby:

```powershell
.\.venv\Scripts\python.exe manage.py bootstrap_attachment_delivery `
  C:\temp\doklad.pdf --owner stemma-demo-administrator --person-id 1
```

```bash
python manage.py bootstrap_attachment_delivery /tmp/doklad.pdf \
  --owner stemma-demo-administrator --person-id 1
```

Příkaz funguje pouze při `DEBUG=True`, soubor zvaliduje stejným upload
allowlistem jako M3.2, vytvoří private Attachment ve Vaultu zvoleného aktivního
účtu a aktivní vazbu osoby přes stávající služby. Nevypisuje storage key ani
fyzickou cestu; vrátí pouze kontextové cesty pro otevření a stažení. Po
přihlášení stejného vlastníka lze obě cesty vložit do browseru. Každé spuštění
vytvoří nový lokální Attachment a nic nemaže; nejde o produkční seed ani
Materials UI.

## Aktuální fáze projektu

- Připraveno je první nasazení do domácí sítě včetně záloh a obnovy. Provede ho
  majitel podle `13_NASAZENI_A_ZALOHY.md`; do té doby aplikace v produkci neběží.
- Dokončeno je nové rozhraní karty osoby v šesti řezech (body 264 až 271
  v dokumentu 06): datum v jednom poli a otevřené období,
  základ vzhledu, karta osoby na jedné stránce, boční panel pro zápis,
  rychlé přidání rodiny a výchozí číselníky příloh.
- Návrh UI/UX je uzavřen jako schválený pracovní základ.
- Databázový a technický návrh je dokončen jako schválený pracovní základ.
- M0, M1 a M2 jsou na uzavřeném `agent/rc-0.1` skutečně dokončené; `feature/mvp`
  zůstává nedotčeným pre-agentním integračním základem.
- Aktivní vývoj pokračuje jako RC 0.2 na `agent/rc-0.2-dev` (vytvořena
  25. 11. 2026 z `9f596f7`); `agent/rc-0.2` je pozastavená větev s prací na
  nástrojích Cezar/swarm, uchovaná pro pozdější použití. Dokončené jsou karty
  Vztahy, Události, Bydliště a Hrobová místa se zápisem, archivem a Košem,
  sekce Místa se zápisem a archivem a actor-aware PDF/A4 export osoby. Validační a review workflow
  upřesňuje ACP-009; baseline 1 587/1 587 patřil stavu RC 0.2 před následnými
  M3 změnami; M3.4 baseline byl 1 681/1 681 a navazující M3.5a/M3.5b jsou
  cíleně ověřované samostatnými HTTP, upload a bezpečnostními testy.
- RC 0.1 je na experimentální větvi dokončené a připravené podle
  `07_ROADMAPA.md`; tento stav ani dokončení M2 nepovolují produkční nasazení
  nebo merge.
- Všechna acceptance kritéria RC 0.1 A–H jsou uzavřená bez otevřeného
  blockeru. Historický post-RC baseline před zahájením RC 0.2 byl 1 514/1 514.
- Kompletní uživatelský vertikální průchod má vedle základního UI osoby doména
  Health. Vztahy, životní události, bydliště a vazby na hrob mají zápis, archiv
  a Koš, události i správu účastníků; chybí Materials UI těchto domén. Materials poskytují
  metadata, explicitní vazby, chráněný upload/storage, granty a backendové
  kontextově autorizované doručení; karta osoby navíc umí bezpečný seznam a
  oprávněný upload nové přílohy přímo k osobě, nikoli obecnou správu Materials.
- `backup/pre-agent-2026-08-17` je návratový bod před zahájením agentního experimentu a neslouží k vývoji.
- Hlavním technickým dokumentem zůstává `11_DATABAZOVY_NAVRH.md` a exekuční pravidla agentní větve určuje kořenový `AGENTS.md`.

## Autoritativní úložiště

Jediným autoritativním úložištěm projektu je GitHub:

`https://github.com/manicap/Stemma`

Projektové zdroje v ChatGPT jsou pracovní kopií aktuální dokumentace pro právě řešenou etapu. Historii, platné soubory a konečný stav projektu uchovává GitHub.

## Architektonická rozhodnutí

Významná a dlouhodobá rozhodnutí jsou evidována v dokumentu:

`12_ARCHITEKTONICKA_ROZHODNUTI.md`

Každé takové rozhodnutí má označení ACP, důvod, dopady a stav.
