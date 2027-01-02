# Funkční specifikace

**Dokument:** 02  
**Verze:** 0.99
**Stav:** pracovní návrh; implementovaný a cílový stav jsou rozlišeny
**Datum revize:** 2. 1. 2027

## 0. Jak číst stav funkcí

Tento dokument popisuje současnou implementaci i dlouhodobý cílový stav.
Požadavek uvedený ve specifikaci proto sám o sobě neznamená, že je již
uživatelsky dostupný.

**Implementováno:** globální shell a Přehled, actor-aware seznam, vyhledávání,
filtrování, řazení a detail osob,
omezená editace osoby, session autentizace a role, odvozené údaje osoby,
karta Vztahy s vytvořením, úpravou, archivací a Košem vazeb rodičů (všechny
čtyři typy), dětí, partnerů, poručenství, sourozenců, rodinného přátelství a
jiné vazby a s manželstvím a kmotrovstvím odvozeným z událostí,
sekce Místa se zápisem a archivem, karty Bydliště a Hrobová místa se zápisem,
archivem a Košem, karta Události se zápisem životních událostí (narození, úmrtí,
křest, pohřeb, vzdělání, absolvování, vojenská služba, zaměstnání, sňatek, rozvod,
jiná událost), detailem, správou vedlejších účastníků,
archivem a Košem, actor-aware PDF/A4
export osoby, read-only karta Materiály osoby a kompletní Health vertikála
včetně archivu a Koše. Webové
průchody podporují full-page i HTMX režim podle svého kontraktu; export je
samostatný běžný GET odkaz na PDF.

**Implementováno jen zčásti:** zápis, archiv a Koš vztahů a událostí osoby
jsou úplné kromě typu stěhování, který se nenabízí. Vztahy, události,
bydliště a hrobová místa nemají vlastní Materials UI a hrobové místo nemá
samostatný detail.

**Backend Materials implementován, produktové UI plánováno:** Materials
obsahují přílohy, zdroje, explicitní vazby, služby, kontextové selectory,
privátní Vault-aware filesystem, actor-aware server-side upload PDF/JPEG/PNG a
backendový request/grant workflow soukromých příloh včetně bezpečné redigované
presentation. Kontextové endpointy bezpečně otevírají nebo stahují podporované
soubory a read-only karta Materiály osoby zobrazuje pouze actor-aware dostupné
vazby, základní metadata a odkazy na tyto endpointy. Health detail bezpečně
zobrazuje pouze dostupná metadata. Browser upload, request/grant UI a obecné
management UI Materials neexistují.

**Plánováno / cílový stav:** obecné vyhledávání a filtry,  Materials UI událostí, fotografie jako souborový
průchod a auditní historie. Tyto požadavky zůstávají
součástí návrhu, ale nejsou podmínkou již uzavřeného RC 0.1.

## 1. Globální aplikační shell a Přehled

Kořenová URL zobrazuje Přehled jako vstupní bod celé rodinné databáze.
Stabilní globální navigace odděluje celorodinné oblasti Přehled, Osoby,
Rodokmen, Dokumenty, Místa (kapitola 1.2), Materiály / zdroje a Můj prostor od kontextové
navigace uvnitř jednotlivých sekcí. Neimplementované oblasti jsou jasně
označené jako plánované a neprezentují falešná data ani funkce.

Přehled používá pouze data skutečně viditelná aktuálnímu actorovi. V tomto
řezu zobrazuje počet a malý výběr dostupných osob; rodokmen, dokumenty,
zdroje a osobní pracovní prostor mají pouze poctivé plánované stavy.

Horní lišta obsahuje značku Stemma, mobilní vstup do globální navigace,
přepínač světlého a tmavého režimu a přihlášení nebo identitu účtu. Přihlášený
uživatel má v navigaci **Změnu hesla** (`/ucet/heslo/`, bod 253 v dokumentu 06).

Stránky 400, 403, 404 a 500 mají český text bez technických podrobností.
`/stav/` odpoví bez přihlášení `ok`, nebo stavem 503, nejde-li číst databáze.

### 1.1 Pracovní sekce Osoby

Desktopová sekce Osoby používá uvnitř globálního shellu dvousloupcový model:

- vlevo je trvale viditelný seznam osob,
- vpravo je detail právě vybrané osoby,
- kliknutí na osobu změní pouze detail vpravo,
- vybraná osoba je v seznamu zřetelně zvýrazněna,
- změny se po uložení bez obnovení stránky promítnou do všech souvisejících částí rozhraní.

Na tabletu zůstává dvousloupcové rozhraní, ale seznam lze sbalit. Na telefonu
jsou globální navigace i seznam osob samostatné vysouvací vrstvy; detail se
používá samostatně a seznam se po výběru osoby automaticky zavře.

### 1.2 Sekce Místa

**Stav:** implementováno (seznam, hledání, detail, vytvoření, úprava, archiv,
obnova).

Sekce `/mista/` ukazuje místa podle přístupové úrovně, bez smazaných. Hledání
podle názvu nerozlišuje diakritiku ani velikost písmen. Detail zobrazuje typ,
nadřazené místo, zemi, souřadnice s přesností, ověření a popis. Neviditelné
nadřazené místo se vynechá beze stopy. Seznam osob ani počet použití se
nezobrazuje, protože by mohl prozradit skryté záznamy.

Vytvoření vyžaduje `places.add_place`, úprava, archiv a obnova
`places.change_place`. Normalizovaný název počítá server, hierarchie se
kontroluje proti cyklu pod zámkem. Shodný název s viditelným místem vyžaduje
potvrzení „Přesto vytvořit“ (body 222 až 225 v dokumentu 06). Místo nelze
smazat, jen archivovat.

### 1.3 Zálohy

**Stav:** implementováno (záloha na NAS, stažení do počítače, přehled).

Stránku `/zalohy/` má jen superuser. **Zálohovat na NAS** vytvoří a ověří zálohu
v nastavené složce, **Stáhnout zálohu do počítače** po zadání hesla odešle
dočasnou zálohu a její kopii na serveru smaže. Stránka ukazuje zálohy na NASu
s velikostí a stavem ověření, volné místo, SHA-256 posledního odeslaného souboru
a důvod posledního neúspěchu. Obnova je jen v příkazové řádce (body 254 až 259
v dokumentu 06). Každá záloha je šifrovaná; bez šifrovacího klíče skončí chybou
(body 262 a 263). Postup popisuje dokument 13.

## 2. Seznam osob

**Stav:** Implementován je actor-aware seznam skutečných osob, bezpečný empty
state, základní identifikační údaje a odvozené datum či rok života, kategorie,
římské pořadí, oprávněné vytvoření osoby, vyhledávání s našeptávačem, filtr
kategorie a volby řazení. Fotografie a zvláštní lifecycle filtr archivovaných
osob představují plánovaný cílový stav.

Každý záznam osoby obsahuje:

- malou fotografii nebo výchozí bustu vlevo přes dva textové řádky,
- jméno a příjmení,
- automatickou římskou číslici u shodných jmen,
- datum nebo rok narození a úmrtí,
- kategorii osoby.

Nad seznamem jsou:

- vyhledávání s našeptávačem,
- filtr kategorie,
- rozbalovací nabídka řazení,
- pro oprávněného uživatele tlačítko + Přidat osobu.

Výchozí řazení je Od nejmladších. Další možnosti:

- Od nejstarších,
- Příjmení A–Z,
- Příjmení Z–A,
- Jméno A–Z,
- Jméno Z–A.

Osoby bez známého data narození se při řazení podle věku zobrazují až za osobami se známým datem.

Vyhledávání pracuje minimálně s:

- jménem,
- příjmením,
- rodným příjmením,
- dalšími jmény,
- přezdívkou,
- rokem narození,
- odvozeným římským pořadím jmenovců.

Vyhledávání nerozlišuje velikost písmen a je tolerantní k diakritice.

Dotaz se dělí na tokeny a každý token musí něco najít. Token, který vypadá
jako římská číslice (`i`, `ii`, `iii`, `iv`… s tečkou i bez ní), se navíc
porovnává s odvozeným pořadím osoby **přesně**: „I.“ nenajde „II.“ a „II“
nenajde „III.“. Platí-li token zároveň jako část jména (např. `i` v „Marie“),
tato shoda zůstává. Kombinace jako „dvorak ii“ nebo „josef dvorak ii.“ proto
fungují; pořadí se počítá jen z osob viditelných actorovi, skrytá osoba jej
neovlivní. Tokeny bez písmene a číslice (např. samotná „.“) se ignorují;
dotaz složený jen z nich nefiltruje a nenabízí našeptávač. Stejné pravidlo
používá klientský filtr výběru osoby u vztahu.

Implementované hledání používá úzký actor-aware person browser nad
`get_visible_people(*, actor)` a odvozenými prezentacemi. Porovnává částečné
tokeny v základním jménu a příjmení, ve všech actorovi viditelných aktivních
`PersonName` záznamech bez ohledu na jejich typ a ve zobrazeném roce či textu
jednoznačné viditelné události narození. Alternativní jméno s neviditelným
`access_level`, archivované nebo měkce odstraněné jméno se do hledání
nezapočítá. Veřejný dotaz je omezen na 200 znaků. Našeptávač vrací nejvýše osm výsledků a přes samostatný GET HTMX
fragment `/osoby/vysledky/` nikdy neobchází serverovou autorizaci detailu.

Filtr nabízí všechny aktivní kategorie a navíc neaktivní kategorii, pokud je
přiřazena alespoň jedné právě viditelné osobě. Neznámý nebo neplatný parametr
kategorie se bezpečně normalizuje na výchozí volbu Všechny osoby; nevytváří se
paralelní číselník ani nový permission kontrakt.

Řazení podle věku používá pouze technické meze `sort_date` a `sort_date_end`
jediné actorovi viditelné události narození ve správné roli. Rok, měsíc a
rozmezí proto zachovávají svoji neúplnost a nevytvářejí falešné přesné datum.
Chybějící, skryté nebo nejednoznačné narození se považuje pro řazení za
neznámé a je vždy až za známými hodnotami. Shody jsou deterministicky dořazeny
normalizovaným jménem a PK. Parametry `q`, `category` a `sort` lze kombinovat;
HTMX výměna levého výsledkového fragmentu zachová pravý detail. Pokud vybraná
osoba z výsledků vypadne, detail zůstane otevřený, ale žádná položka seznamu se
neoznačuje jako aktuální.

Archivované osoby se ve výchozím seznamu nezobrazují. Oprávněný uživatel je může zobrazit zvláštní volbou filtru.

### Zadávání a zobrazení data

Události, bydliště, vztahy, další jména a zdravotní záznamy mají jedno textové
pole „Datum“, u typů s podporou období „Datum nebo období“. Stemma z textu
určí přesnost, upřesnění a části data; struktura v databázi se nemění.

| Zápis | Význam |
| --- | --- |
| prázdné pole, `neznámé` | neznámé datum |
| `1872`, `3/1872`, `březen 1872`, `12. 3. 1872`, `1872-03-12` | rok, měsíc, den |
| `asi`, `cca`, `kolem`, `okolo`, `přibližně`, `~` | přibližně |
| `před 1872`, `po 1872` | před, po |
| `1924–1980`, `od 1924 do 1980`, `mezi 1924 a 1980` | období |
| `od 1990`, `1990–`, `do 1990`, `–1990` | období s jednou uvedenou mezí |

Na velikosti písmen, diakritice a mezerách nezáleží. Nejednoznačný zápis
(`12. 3. 72`, `1872-12`, `1872-75`, `1870?`), neexistující den a období u typu,
který ho nepodporuje, se odmítne s radou u pole. Slovní údaj patří do pole
„Původní zápis v prameni“, které je s poznámkou k datu sbalené v části „Další
údaje“.

Pod polem se po pauze v psaní ukáže, jak Stemma zápisu rozumí. Odpovídá server
na `POST /datum/`: jen přihlášeným, bez ukládání a bez čtení dat osob.

Datum se všude zobrazuje stejně: `12. 3. 1872`, `3/1872`, `1872`, `asi 1872`,
`před 1872`, `po 1872`, `1924–1980`, `od 1990`, `do 1990`. Původní zápis se na
kartě a v PDF ukáže jen místo chybějícího data; vedle známého data je v detailu
události a zdravotního záznamu.

## 3. Detail osoby

**Stav:** Implementována je karta osoby na jedné stránce, editace osoby,
PDF/A4 export a stránky Zdraví, Přílohy, detail události a archivy. Hlavní
fotografie, rodokmen, zmenšeniny fotografií a správa příloh jsou plánované.

Karta nemá záložky. Pod záhlavím (jméno, narození a úmrtí s místem, věk, akce)
jsou části:

- **Rodina:** rodiče, partneři, děti a další vazby,
- **Život:** společná časová osa událostí, bydlišť a hrobových míst s filtry,
- **Fotografie a dokumenty**, **O osobě** a **Zdraví** (jen počet a odkaz).

Adresy bývalých záložek zůstávají platné a otevřou kartu u příslušné části.
Karta nikde nenaznačuje skryté záznamy: počty, filtry i prázdná políčka
vycházejí jen z viditelných dat.

**Rychlé přidání rodiny** (implementováno) založí novou osobu rovnou jako matku,
otce, dítě, manžela nebo sourozence. Osoba, vazba a vyplněné rodné příjmení,
narození s místem, úmrtí a sňatek vzniknou v jedné transakci; selže-li
cokoli, neuloží se nic. Je potřeba `people.add_person` a právo na danou vazbu
(`people.add_relationship`, u sňatku `events.add_event`). Pole událostí, nového
místa a rodného příjmení se řídí oprávněními `events.add_event`,
`places.add_place` a `people.add_personname`; podvrženou hodnotu server odmítne.
Všechny vzniklé záznamy mají úroveň přístupu nové osoby.

Podrobný vzhled a chování rozhraní definuje `10_UI_UX_NAVRH.md`.

Souhrnný PDF/A4 export je samostatný tiskový profil, nikoli kopie webového UI.
Obsahuje základní identifikaci a bezpečně dostupné odvozené životní údaje,
životopis, poznámky, vztahy, bydliště, hrobová místa a události. Každý export
vzniká pro aktuálního actora z existujících actor-aware read kontraktů. Health,
Materials, přílohy, zdroje, storage údaje, interní ID a alternativní jména bez
veřejného actor-aware selectoru se neexportují. Prázdné person-centric sekce se
vynechávají.

## 4. Osoba

Základní údaje osoby:

- jméno,
- příjmení,
- rodné příjmení,
- další používaná jména,
- přezdívka,
- pohlaví,
- tituly,
- stručná poznámka,
- životopisný text,
- hlavní fotografie.

Narození a úmrtí nejsou uloženy jako běžná pole osoby, ale jako speciální typy událostí.

### Další jména

**Implementováno.** Část O osobě má seznam **Další jména** (`PersonName`):
hodnota, typ (rodné příjmení, další křestní jméno, alternativní jméno,
přezdívka, jazyková podoba jména), poznámka a neúplné období. Typ „Jazyková podoba jména“ slouží pro slovenskou, maďarskou nebo anglickou podobu jména (např. Szabó / Szabová, Ján / John). Seznam je actor-aware podle přístupové
úrovně jména; archivovaná jména jsou jen v **Archivu jmen**. Uživatel s
`people.add_personname` jméno přidá, s `people.change_personname` ho upraví; obě oprávnění má systémová skupina Editor (migrace `accounts.0010`), Čtenář je nemá,
archivuje (nepovinný důvod) a obnoví z archivu. Anonym vidí jen veřejná jména veřejné osoby, stejně jako vyhledávání; akce ani archiv mu nejsou dostupné (404). `normalized_value` počítá
vždy server, takže vyhledávání najde jméno s diakritikou i bez ní. Římské
pořadí jmenovců se počítá dál jen z hlavního jména. URL:
`/osoby/<id>/jmena/pridat/`, `/osoby/<id>/jmena/<id>/upravit/`,
`/osoby/<id>/jmena/<id>/archivovat/`, `/osoby/<id>/jmena/archiv/` a
`/osoby/<id>/jmena/archiv/<id>/obnovit/`. Nezahrnuto: Koš jmen, zdroje a
přílohy u jmen.


## 5. Automatický stav a věk

- Osoba je považována za zemřelou, pokud existuje událost typu Úmrtí.
- Pokud událost Úmrtí neexistuje, osoba je považována za žijící.
- Věk žijící osoby se počítá k aktuálnímu datu.
- Věk zemřelé osoby se počítá k datu úmrtí.
- Při neúplném datu se zobrazí pouze údaj, který lze spolehlivě odvodit.
- Prezentační stav a věk se podle ACP-007 odvozují pouze z událostí, které
  aktuální actor smí vidět; skrytá událost nesmí být nepřímo prozrazena.

## 6. Římské číslování

Pokud existuje více osob se stejným jménem a příjmením:

- aplikace je chronologicky seřadí podle narození,
- přidělí jim římské číslice I., II., III. atd.,
- číslice se neukládá ručně,
- zobrazuje se v seznamu i v detailu,
- při doplnění starší osoby se pořadí automaticky přepočítá.

Osoby bez známého data narození se zařadí za osoby s datem narození.

Pro prezentační účely se kohorta i pořadí podle ACP-007 počítají pouze z osob
a narození viditelných aktuálnímu actorovi. Číslice se proto může mezi rolemi
lišit a nesmí mezerou prozradit skrytého jmenovce.

U osoby bez viditelného aktivního narození smí pořadí vycházet z jediného
viditelného narození v archivu nebo koši, jen pro řazení (doplněk A k ACP-007
v dokumentu 12).

## 7. Události

**Stav:** Datový model, agregátní zápisové služby, bezpečné odvození narození
a úmrtí i actor-aware person-centric seznam jsou implementované. Karta navíc
umožňuje oprávněné vytvoření a úpravu životních událostí narození, úmrtí,
křest, pohřeb, vzdělání, absolvování, vojenská služba a zaměstnání. Read-only
detail jedné události pod osobou je implementovaný (viz níže). Sňatek a rozvod
mají vlastní založení s oběma manžely. Typ `relocation` se k zápisu nenabízí
(bod 241). Jiná událost (`other`)
má povinný název a může mít období od–do (bod 247).

**Vedlejší účastníci.** `events/participant_use_cases.py` přidává, upravuje a
odebírá účastníky mimo hlavní roli (bod 246). Každá změna uloží celou sadu
účastníků v jedné transakci, takže ostatní i s poznámkami zůstanou. Adresy jsou
`/osoby/<id>/udalosti/<event_id>/ucastnici/pridat/` a
`.../ucastnici/<participant_id>/upravit|odebrat/`; hlavní, cizí i neexistující
účastník končí stejným 404.

**Sňatek a rozvod.** Jsou to společné události dvou hlavních osob v roli
`spouse` (`LifeEventKind.shared`). Zakládají je `create_person_marriage()` a
`create_person_divorce()` v `events/marriage_use_cases.py`, vždy s oběma
účastníky v jedné transakci; adresy `/osoby/<id>/udalosti/snatek/pridat/` a
`/osoby/<id>/udalosti/rozvod/pridat/`. Další sňatek dvojice vyžaduje potvrzení,
rozvod jen viditelný sňatek a nerozvedenou dvojici (body 236 a 237). Úprava,
archiv, Koš a obnova používají obecné use-cases životních událostí a platí pro
oba manžele; manžele vyměnit nelze. Viditelné sňatky a rozvody čte
`get_visible_spouse_facts()` v `events/family_facts.py`.

**Popisky.** `annotate_event_labels()` v `people/event_labels.py` doplní jedním
dotazem nadpis podle role osoby (bod 239) pro kartu, detail, archiv, potvrzení
i PDF. Jména jsou jen z osob viditelných pro uživatele.

**Zápis životních událostí osoby.** Jediná konfigurace typů je v
`events/life_events.py` (kód typu, role, český název, URL slug, opakovatelnost,
povinný název); používají ji selectory, služby, use-cases, formulář, views i
URL. Role: birth→born_person, death→deceased_person, baptism→baptized_person,
funeral→deceased_person, ostatní→subject. Jednou na osobu jsou birth, death,
baptism a funeral (duplicita se odmítá jednotně jako u narození);
opakovatelné jsou education, graduation, military_service a employment, u
nichž je povinný název. Datum je jedno textové pole (bod 264). Období server
přijímá jen u typů s `EventType.supports_date_range` (education,
military_service, employment, other), validaci provádí
`common/partial_dates.py`. URL mají tvar
`/osoby/<id>/udalosti/<slug>/pridat/` a
`/osoby/<id>/udalosti/<slug>/<event_id>/upravit/` (slugy narozeni, umrti,
krest, pohreb, vzdelani, absolvovani, vojenska-sluzba, zamestnani); událost
otevřená přes slug jiného typu dává 404. Oprávnění zůstávají `events.add_event`
a `events.change_event`. Věk a životní stav se odvozují jen z birth a death;
křest ani pohřeb je neovlivní.

**Archivace a obnova událostí.** Archiv uchovává informaci, která už nepatří
k aktuálnímu pohledu na osobu, ale má se zachovat; není to smazání (měkké
odstranění a Koš jsou samostatný pozdější řez). Všechny podporované životní
typy včetně narození a úmrtí lze archivovat (`archive_event`,
`archive_person_life_event`) a obnovit (`restore_archived_event`,
`restore_person_life_event`) s oprávněním `events.change_event`; nepovinný
důvod se ukládá do `archive_reason`. Archivovaná událost se nevydává v
seznamech, detailu, PDF exportu ani odvozených údajích (věk a životní stav se
z archivovaného narození či úmrtí přestanou odvozovat); běžný detail a úprava
dávají 404. Kontrola duplicity u typů „jednou na osobu“ (narození, úmrtí,
křest, pohřeb) nepočítá archivované události, takže po archivaci lze zadat
novou; obnova je odmítnuta, pokud osoba už má aktivní událost téhož typu
(kontrola pod zámkem). Archiv osoby je dostupný na
`/osoby/<id>/udalosti/archiv/` jen s `events.change_event` (jinak 404), řazení
podle času archivace sestupně, s důvodem a datem archivace bez jména
archivujícího. Potvrzení archivace a obnovy:
`/osoby/<id>/udalosti/<event_id>/archivovat/` a
`/osoby/<id>/udalosti/archiv/<event_id>/obnovit/`. Nezahrnuto: samostatná souhrnná stránka Archiv, hromadné operace a zobrazení autora archivace. Dříve platilo, že archivované narození nebo úmrtí duplicitu stále blokuje; toto pravidlo se mění.

Dále nezahrnuto (zápis událostí): ochrana proti dvojímu odeslání u opakovatelných typů, chronologické řazení karty nad rámec stávajícího.

Čtecí část karty používá `get_visible_person_events(*, person, actor)` a
zobrazuje jen aktivní viditelné události propojené účastí vybrané osoby. Typ,
neúplné datum, název, popis, lokalizační detail a bezpečný text Place jsou
prezentační údaje; z jiných účastníků se vydávají jen jména viditelných
hlavních osob v nadpisu. Počty účastníků, přílohy a zdroje se nevydávají. Full-page i HTMX režim sdílejí jednotný empty state bez existence
leaku.

**Detail události.** Endpoint
`/osoby/<person_id>/udalosti/<event_id>/` (`people:event-detail`) se otevírá
z karty Události a vždy leží pod osobou, ze které byl otevřen. Používá
`get_visible_person_event(*, person, actor, event_id)` postavený nad
`get_visible_person_events`, takže filtr access, archivace a smazání zůstává
na jednom místě. Neexistující, skrytá, archivovaná či smazaná událost i
událost, jejíž účastník osoba není, končí stejným 404. Detail zobrazuje typ,
název, datum, bezpečný text Place, lokalizační detail, popis a seznam
účastníků. Účastníci se vybírají přes
`get_visible_event_participants(*, event, actor)`: zobrazí se jen ti, jejichž
osoba je pro actora běžně viditelná; ostatní se vynechají bez zástupného
řádku, počtu či stopy v HTML. U účastníka je jméno (odkaz na kartu osoby) a
název role v pořadí rolí; poznámka účastníka se nezobrazuje. Akce **Upravit**
je dostupná za stejných podmínek jako na kartě, spolu s ní i správa vedlejších
účastníků.
**Nezahrnuto:** DeathDetail, autor, časová razítka, access úroveň, poznámky
účastníků, materiály a historie změn.

Úzké person-centric zápisové use-cases `create_person_life_event()` a
`update_person_life_event()` přijímají pouze systémové typy `birth`/`death`
a pevné role `born_person`/`deceased_person`. Vytvoření vyžaduje aktuální
`events.add_event`, úprava `events.change_event`; obě standardní permissions
získává systémová skupina Editor datovou migrací. Server při každém zápisu
znovu načte aktivního actora i cílové záznamy. Osoba i upravovaná událost musí
být viditelné, nearchivované a měkce neodstraněné a událost musí být s osobou
propojena přesně požadovanou rolí.

Actor musí smět zobrazit současnou i navrženou access úroveň události a
současné i navržené strukturované místo. Formulář dovoluje neúplné datum bez
falešné přesnosti, původní text a poznámku data, místo, lokalizační detail,
název, popis, access a ověření; typ, hlavní role, participanty, autorství a
lifecycle metadata nemění. Aktualizace zachovává identitu události a všechny
ostatní participanty; před změnou společných údajů zároveň vyžaduje, aby actor
směl vidět všechny jejich aktivní osoby, a deleguje na existující atomickou
agregátní službu.
Nadále platí nejvýše jedna nesmazaná událost narození a jedna úmrtí na osobu.
Skrytá duplicita ani chybný kontext se nezpřístupní odlišnou odpovědí nebo
metadaty.

Událost může být spojena s jednou nebo více osobami.

Podporované typy zahrnují:

- narození,
- křest,
- sňatek,
- rozvod,
- stěhování,
- studium,
- maturitu,
- vojenskou službu,
- zaměstnání,
- úmrtí,
- pohřeb,
- jinou vlastní událost.

Úraz, operace, očkování a další zdravotní skutečnosti se ukládají jako
zdravotní záznamy, nikoli současně jako obecné události.

Událost může obsahovat:

- přesné, neúplné nebo přibližné datum,
- období od–do,
- název,
- typ,
- místo,
- popis,
- účastníky a jejich role,
- přílohy,
- zdroje,
- přístupovou úroveň.

Příčina a okolnosti úmrtí se ukládají ve specializovaném detailu
`DeathDetail` propojeném jedna ku jedné výhradně se systémovou událostí
úmrtí. Alespoň jeden z obou textů musí být vyplněn. Detail nemá vlastní
přístupová, lifecycle, ověřovací ani autorská metadata; veškerou viditelnost
a životní cyklus beze zbytku dědí z nadřazené události. V této etapě nemá
produktové ani admin rozhraní a mění se pouze explicitními transakčními
službami. Událost s detailem nelze převést na jiný typ a detail se nikdy
automaticky neodstraňuje při změně typu.

## 8. Vazby mezi osobami

**Stav:** Model, doménové create/update služby, odvození sourozenců a actor-aware
čtecí přehled jsou implementované a testované. Endpoint
`/osoby/<person_id>/vztahy/` jej zobrazuje read-only ve full-page i HTMX režimu.
UI používá pouze bezpečně vydané jméno protějšku a směrový popisek; skrytý vztah
nebo osoba nezanechá odkaz, ID, metadata ani odlišný empty state.

Zápis z karty Vztahy má akce **Přidat rodiče**, **Přidat dítě**, **Přidat
partnera**, **Přidat poručníka / svěřence**, **Přidat sourozence**, **Přidat
rodinného přítele** a **Přidat jinou vazbu**. U rodiče a dítěte se volí typ:
Biologický (výchozí), Adoptivní, Nevlastní nebo Pěstounský
(`biological_parent`, `adoptive_parent`, `step_parent`, `foster_parent`),
vždy orientovaně rodič → dítě. Jiný kód server odmítne. U poručenství se volí
směr (tato osoba je poručník, nebo svěřenec) a vzniká `guardian` poručník →
svěřenec. Partner je symetrická vazba `partner` uložená jednou v kanonickém
pořadí. Orientaci určuje akce a směr. Protistranu lze vybrat jen z aktivních osob, které
actorovi vydá autorizovaný person browser, a nesmí jít o tutéž osobu. Formulář
dále přijímá datum v jednom textovém poli (období jen u právě zvoleného typu se
`supports_date_range`:
`step_parent`, `foster_parent`, `guardian`, `partner`, `step_sibling`,
`social_sibling`, `family_friend`, `other`),
původní zápis a poznámku k datu, poznámku k vazbě, dostupný access a
stav ověření. Úprava mění tyto údaje; účastníky změnit nelze a typ jen mezi čtyřmi
rodičovskými, nebo jen mezi čtyřmi sourozeneckými typy (po změně se znovu kontroluje duplicita a cyklus). `guardian`
a `partner` zůstávají. Upravit jde jen měkce neodstraněnou a nearchivovanou
vazbu těchto typů, kterou actor vidí a jejíž obě osoby jsou
aktivní a viditelné. Duplicitní vazba a rodičovský cyklus se odmítnou
srozumitelnou chybou. Archivace, Koš, obnova a trvalé smazání platí pro všechny tyto typy. Cyklus
se kontroluje jen mezi rodičovskými typy, ne u poručenství. Sourozenci se
odvozují jen z `biological_parent`. Relationship Materials UI je
plánované.

U sourozence se volí typ `sibling`, `adoptive_sibling`, `step_sibling` nebo
`social_sibling`; `sibling` se odmítne, když už viditelně vyplývá ze společného
rodiče (bod 248). Rodinné přátelství ukládá `family_friend`, jiná vazba `other`
s povinnou poznámkou, kterou zobrazuje karta, archiv, Koš i PDF (bod 249).

**Manželství.** Vztah manžel nebo manželka se neukládá;
`get_visible_relationship_overview()` ho doplní z viditelných sňatků a rozvodů
(`events/family_facts.py`, body 242 až 244). Důvod nese v poli `events` sňatky,
karta z nich dělá odkazy na detail se známým rokem a PDF rok uvede v závorce.
Uložená vazba `spouse` téže dvojice se s odvozenou sloučí.
**Kmotrovství** se stejně odvozuje z role `godparent` u křtu (bod 245).

Vazby jsou univerzální a ukládají se pouze jednou.

Příklady:

- biologický rodič,
- adoptivní rodič,
- nevlastní rodič,
- pěstoun,
- dítě,
- partner,
- manžel,
- sourozenec,
- kmotr,
- poručník,
- vlastní typ vazby.

Aplikace automaticky odvodí opačný směr vazby.

Příklad:

- Jan je otcem Petra,
- Petr je synem Jana.

Název opačné vazby se přizpůsobí pohlaví osoby, pokud je známé.

Typy vazeb jsou uživatelsky rozšiřitelným číselníkem. Každý typ určuje
zobrazené názvy obou směrů ve variantě pro muže, ženu a neznámý gender,
pevnou kategorii, symetrii, podporu časového rozmezí a možnost odvození
z jiných strukturovaných údajů.

Základní systémový katalog obsahuje biologického, adoptivního, nevlastního
a pěstounského rodiče, poručníka, manželství, partnerství, biologické,
adoptivní, nevlastní a sociální sourozenectví, kmotrovství, rodinné
přátelství a jinou vazbu. Samostatné typy dítě, syn a dcera nevznikají;
jejich označení poskytuje opačný směr rodičovské vazby.

Uložený směr A → B je významový: osoba A je výchozí a osoba B cílová.
Název směru A → B popisuje osobu B a vybírá se podle jejího genderu;
název opačného směru popisuje osobu A a vybírá se podle genderu osoby A.
Při neznámém nebo chybějícím genderu se použije neutrální varianta.
U symetrické vazby pořadí osob význam nemění a názvy obou směrů jsou pro
každou genderovou variantu shodné.

Jeden záznam vazby představuje jedno souvislé období vztahu. Stejné osoby
mohou mít více záznamů stejného typu s odlišným časovým vymezením, například
dvě samostatná manželství. Překrývající se, ale neidentická období se v této
etapě nezakazují.

Čas vztahu používá společný model neúplného data:

- `UNKNOWN` znamená neznámý čas vztahu,
- `EXACT` přesné datum vzniku vztahu,
- `MONTH` měsíc vzniku vztahu,
- `YEAR` rok vzniku vztahu,
- `RANGE` období platnosti; uveden musí být začátek, konec, nebo obojí.

Prázdný konec znamená „konec není uveden“, ne „trvá dodnes“ (bod 265).
Dvojí stejné otevřené období téže dvojice a typu je duplicita.

Technická horní mez u přesného data, měsíce nebo roku neznamená konec
vztahu; slouží pouze k řazení a porovnání. Rozmezí je možné jen u typu
vztahu, který je podporuje.

Biologické sourozenectví se odvozuje čtecím doménovým selectorem
`get_biological_siblings(*, person)` v `people/selectors.py`. Dvě různé
osoby jsou biologickými sourozenci, sdílejí-li alespoň jednoho biologického
rodiče prostřednictvím měkce neodstraněných vztahů typu
`biological_parent`. Plní a poloviční biologičtí sourozenci se zatím
nerozlišují a počet společných rodičů se nevrací.

Archivace, neaktivita typu ani časové vymezení rodičovského vztahu odvození
neovlivňují; měkce odstraněný vztah se nezapočítává. Výsledek může obsahovat
archivovanou, nikoli však měkce odstraněnou osobu. Vstupní osoba může být
archivovaná i měkce odstraněná, pokud její databázový řádek existuje.
Explicitně uložené sourozenecké vztahy se s výsledkem neslučují.

Selector vrací lazy `QuerySet[Person]` ve standardním pořadí osoby a nic
neukládá. Jde o nízkoúrovňový doménový dotaz bez uživatelského kontextu;
před zveřejněním ve view, API, šabloně nebo exportu musí vyšší aplikační
vrstva uplatnit přístupovou úroveň a pravidla viditelnosti.

Agregovaný přehled `get_sibling_overview(*, person)` spojuje biologicky
odvozené sourozence s explicitními vztahy `sibling`, `adoptive_sibling`,
`step_sibling` a `social_sibling`. Každou osobu vrací jednou a zachovává
všechny zjištěné důvody ve stabilním pořadí: `biological`, `sibling`,
`adoptive_sibling`, `step_sibling`, `social_sibling`. Odvozený kód
`biological` není typem uloženého vztahu.

Výsledkem je tuple neměnných položek `SiblingOverviewItem`, které obsahují
osobu a tuple kódů důvodů. Explicitní vztah se vyhodnocuje na obou stranách,
musí být měkce neodstraněný a může být archivovaný, neaktivního typu nebo
historicky ukončený. Výsledná osoba může být archivovaná, ale nesmí být
měkce odstraněná. Položky se řadí podle příjmení, jména a PK.

Agregovaný selector nic neukládá a pracuje bez uživatelského kontextu.
Vyšší aplikační vrstva musí před zveřejněním ověřit viditelnost osoby i
jednotlivých explicitních důvodů; permissionless výsledek nesmí přímo
obcházet oprávnění ve view, API ani exportu.

Celkový čtecí přehled `get_relationship_overview(*, person)` sjednocuje
všechny explicitní vazby osoby s biologicky odvozenými sourozenci. Každou
druhou osobu vrací jednou a její vztahy popisuje tuple neměnných položek
`RelationshipOverviewReason`. Jeden důvod obsahuje kategorii, technický kód,
směrový genderovaný název, ID všech odpovídajících explicitních vazeb a
příznak odvození.

Explicitní vztahy používají aktuální kategorii, pořadí a názvy svého
`RelationshipType`, včetně uživatelsky vytvořených typů. Název se vybírá
podle skutečné strany vztahu a genderu druhé osoby. Biologicky odvozený
sourozenec používá kategorii `sibling`, kód `biological`, nemá přímé ID
`Relationship` a zobrazuje se jako „Biologický bratr“, „Biologická sestra“
nebo „Biologický sourozenec“ podle genderu druhé osoby.

Více historických řádků stejného typu a stejného směrového názvu se sloučí
do jednoho důvodu; všechna jejich ID zůstanou zachována ve vzestupném
pořadí. Důvody se stabilně řadí podle kategorie, odvozený biologický důvod
před ostatními sourozeneckými důvody a dále podle pořadí typu, kódu a
názvu. Osoby se řadí podle příjmení, jména a PK.

Přehled zahrnuje archivované, neaktivní a historické explicitní vztahy,
nikoli měkce odstraněné. Archivovaná výsledná osoba se zahrne, měkce
odstraněná nikoli. Archivovaný nebo měkce odstraněný vstup lze zpracovat,
pokud jeho databázový řádek existuje. Selector má konstantní dotazový
profil bez N+1, nic neukládá a nevytváří migraci.

`relationship_ids` zachovávají provenance pro následnou aplikační kontrolu
přístupu, ověření a historických údajů. Selector sám nemá uživatelský
kontext a nefiltruje oprávnění. Vyšší vrstva musí před zveřejněním ověřit
výslednou osobu, všechny explicitní vztahy i viditelnost biologicky
odvozeného důvodu a odstranit položky bez viditelného důvodu.

Autorizovaný přehled poskytuje
`get_visible_relationship_overview(*, person, actor)`. Nejprve ověří
actora a aktuální databázový stav vstupní osoby. Neviditelný vstup odmítne
obecnou `PermissionDenied`, zatímco neuložená nebo fyzicky chybějící osoba
zachová `person_unsaved`. Viditelnost osoby vždy kombinuje její
`access_level` s lifecycle pravidly; archivovaná osoba vyžaduje
`people.view_archived_person` a měkce odstraněný vstup
`people.view_deleted_person`.

Selector filtruje permissionless výsledek bez jeho změny. Neviditelné nebo
měkce odstraněné výsledné osoby odstraní; archivované výsledné osoby
zobrazí jen s oprávněním. U explicitního důvodu ponechá pouze viditelná,
měkce neodstraněná `relationship_ids`; prázdný důvod a následně i položku
bez důvodu odstraní. Archivace vztahu, časová platnost ani aktivita typu
viditelnost nemění.

Biologický důvod vyžaduje alespoň jednoho stejného společného rodiče,
který je actorovi viditelný a má k oběma osobám viditelnou, měkce
neodstraněnou hranu `biological_parent`. Hrany od různých rodičů nelze
kombinovat. Měkce odstraněný rodič cestu nikdy neautorizuje; archivovaný
rodič vyžaduje lifecycle oprávnění. Pořadí osob, důvodů i ID zůstává podle
permissionless přehledu. Dávkové dotazy zajišťují konstantní profil bez
N+1 a selector nic nezapisuje ani nevytváří migraci.

**Archivace a obnova vztahů osoby.** Archiv uchovává vazbu, která už nepatří
k aktuálnímu pohledu na osobu, ale má se zachovat; není to smazání (soft-delete
a Koš jsou samostatný pozdější řez). Archivuje se vazba jako celek – skryje se
u obou osob a obnovit ji lze z karty kterékoli z nich (`archive_relationship`,
`restore_archived_relationship`, use-cases `archive_person_relationship`,
`restore_person_relationship`, oprávnění `people.change_relationship`).
Archivovat lze jen typy, které UI umí upravovat (rodičovské typy, partner, guardian; dítě a svěřenec jsou opačný pohled); odvozené sourozence nelze archivovat samostatně, mizí s
archivací rodičovské vazby. Archivované vazby se nevydávají v přehledu vztahů,
odvození sourozenců (`get_biological_siblings`, `get_sibling_overview`,
viditelnostní ověření sourozenců), PDF exportu ani kartě; čtení příloh a zdrojů
vazby v Materials zůstává historicky čitelné. Archivovaná vazba nadále
obsazuje databázovou unikátnost, proto pokus o vytvoření stejné vazby vrátí
hlášku „Taková vazba existuje v archivu; obnovte ji.“ a obnova nevytvoří
duplicitu. Archivovaná rodičovská hrana se do kontroly cyklu nepočítá (archiv
slouží i k opravě omylem zadaného směru); cyklus se kontroluje při obnově
proti aktivním hranám a při konfliktu se obnova odmítne hláškou „Obnova by
vytvořila cyklus v rodičovských vazbách; nejdřív archivujte konfliktní vazbu.“ Archiv osoby je na
`/osoby/<id>/vztahy/archiv/` jen s `people.change_relationship` (jinak 404);
protistrana musí být viditelná, řazení podle času archivace sestupně, zobrazuje
důvod a datum archivace bez jména archivujícího. Potvrzení:
`/osoby/<id>/vztahy/<relationship_id>/archivovat/` a
`/osoby/<id>/vztahy/archiv/<relationship_id>/obnovit/`. Nezahrnuto: samostatná souhrnná stránka Archiv a hromadné operace.

**Smazání a osobní Koš událostí a vazeb.** Smazání je nezávislé na archivaci
a lze ho provést u aktivní i archivované události či vazby (`trash_event`,
`trash_relationship`, use-cases `trash_person_life_event`,
`trash_person_relationship`; oprávnění `events.change_event`,
`people.change_relationship`; potvrzení na `/osoby/<id>/udalosti/<id>/smazat/`
a `/osoby/<id>/vztahy/<id>/smazat/` s nepovinným důvodem). Smazaná položka
(`deleted_at`, `deleted_by`) zmizí z karet, archivu, detailu, PDF i odvozených
údajů a je jen v osobním Koši na `/kos/`, který vidí jen ten, kdo ji smazal
(admin vidí všechny). Z Koše lze položku obnovit do stavu před smazáním (aktivní,
nebo Archiv; s kontrolou duplicity a cyklu), trvale smazat (nevratné) a
vysypat vlastní Koš. Admin Koše je jen superuser.
Smazat smí jen autor položky a admin Koše (bez autora jen admin); Koš
zobrazuje osoby s identifikací (římské pořadí, rok narození), admin vidí,
kdo položku smazal.

**Trvalé smazání a materiály.** Spolu s položkou se odstraní všechna její
napojení na přílohy a zdroje (i archivovaná nebo smazaná); samotné přílohy,
zdroje, soubory a napojení na jiné objekty zůstávají. Potvrzení uvede počet
odpojovaných příloh a zdrojů. Vede-li na položku napojení, které uživatel
nesmí vidět, položka zůstane v Koši s hláškou „Položku nelze trvale smazat,
protože je napojena na materiály, ke kterým nemáte přístup.“ bez počtu a
druhu; platí to i pro admina Koše a pro vysypání.
**Zdravotní záznamy v Koši.** Koš ukazuje i smazané zdravotní záznamy (typ,
osoba, datum, důvod a čas smazání, u admina „Smazal“). Vidí je jen ten, kdo je
smazal, a admin Koše, oba s `health.delete_healthrecord` a Health content
policy; záznam bez `deleted_by` jen admin. Jediná akce je **Obnovit**; trvalé
smazání neexistuje („Zdravotní záznam nelze trvale smazat.“). Vysypání je
přeskočí a hláška je uvede zvlášť; „Vysypat můj koš (N)“ počítá jen položky,
které lze smazat. Odkaz Koš v navigaci vidí i uživatel jen s
`health.delete_healthrecord`.

Nezahrnuto: Koš osob, příloh a zdrojů, automatický úklid po lhůtě a hromadný
výběr položek.

Identifikace osoby ve vztazích (karta Vztahy, výběr protistrany, formulář
úpravy, archiv vztahů a jeho potvrzení) používá jednotný tvar jméno, římské
pořadí a „(nar. rok)“ z actor-aware odvozených faktů; jmenovec bez viditelného
roku narození má „(bez data narození)“. Pravidlo výpočtu římského pořadí
(kohorty podle přesného jména a příjmení) se nemění.

### Souhrnný archiv osoby

**Implementováno.** Stránka `/osoby/<id>/archiv/` spojuje sekce
**Archivované události** a **Archivované vztahy** s počtem položek, od
posledního archivování. Používá selektory a pravidla viditelnosti dílčích
archivů: sekci vidí jen ten, kdo smí příslušný dílčí archiv, bez přístupu
k oběma stránka vrací 404. Položky mají stejné akce **Obnovit** a **Smazat**;
po akci se uživatel vrací tam, odkud ji spustil. Karta osoby má odkaz
**Archiv (N)** s počtem viditelných položek a oba dílčí archivy odkaz
**Celý archiv osoby**. Zdravotní archiv do souhrnu nepatří.

## 9. Bydliště

**Stav:** Implementováno čtení, přidání, úprava, archivace a obnova na
`/osoby/<person_id>/bydliste/` ve full-page i HTMX režimu (body 226 až 228
v dokumentu 06). Karta zobrazuje typ, název Place jako kontext, adresní text,
období a poznámku; Place detail neodkazuje. Skrytý Residence nezanechá Place
data ani odlišný empty state. Karta a PDF ukazují jen nearchivované záznamy,
ostatní jsou v Archivu pod kartou a v souhrnném archivu osoby. Smazané
bydliště je v osobním Koši s obnovou a trvalým smazáním (bod 229). Residence
Materials UI je plánované.

Formulář obsahuje typ, místo (výběr, nebo název a typ nového), adresu, datum
nebo období v jednom poli, poznámku, přístup a ověření. Vyplněné musí být místo nebo
adresa. Shodný název nového místa vyžaduje potvrzení „Přesto vytvořit“.

Osoba může mít libovolný počet záznamů bydliště.

Typ bydliště je uživatelsky rozšiřitelný číselník `ResidenceType`.
Systémový katalog rozlišuje hlavní, dočasné, úřední, institucionální a jiné
bydliště. `primary_residence` označuje faktické hlavní nebo obvyklé
bydliště, zatímco `official_residence` administrativně evidovanou adresu;
tyto významy nejsou zaměnitelné. Kódy `permanent` a
`permanent_residence` se nepoužívají, aby se katalog nezaměňoval s českým
právním pojmem trvalého pobytu.

M2.6b zavádí konkrétní model `Residence` pro jeden souvislý pobyt jedné
osoby. Povinně odkazuje na `Person` a `ResidenceType`; volitelně na
strukturované `Place`. Adresní nebo historický lokalizační detail ukládá do
`address_text` o délce nejvýše 500 znaků a poznámku do `note`. Musí být
vyplněno alespoň `Place` nebo neprázdný `address_text`, přičemž obě hodnoty
mohou být použity současně.

Období používá společný `PartialDateModel` a podporuje neznámý, přesný,
částečný i rozsahový údaj podle aktuálních projektových voleb. Residence
rovněž přebírá přístupovou úroveň, stav ověření, autora, lifecycle a časová
razítka. Vazby na osobu, typ i místo používají `PROTECT`. Překryvy i více
samostatných nebo zdánlivě duplicitních pobytů jsou povoleny; model nemá
vlastní unikátní constraint ani dodatečný explicitní index.

Neaktivní existující typ je na modelové vrstvě přípustný. Samotný krok
M2.6b ještě neimplementoval pravidla zápisu, služby, selectory, oprávněné
čtení, zdroje, přílohy ani uživatelské rozhraní.

M2.6c zavádí v `places.services` transakční zápisové API
`create_residence()` a `update_residence()` nad frozen slotted
`ResidenceInput`. Vstup je úplný snapshot editovatelných údajů, nikoli
částečný patch. Při aktualizaci lze opravit osobu, typ, místo, texty,
přístup, ověření i historické datum; `place=None` strukturované místo
odstraní. Autor vytvoření a lifecycle metadata se nemění.

Služby načítají aktuální databázový stav osoby, typu, volitelného místa,
autora a při update samotného Residence. Nový záznam ani přechod nesmí
použít neaktivní typ, ale existující neaktivní typ lze zachovat. Archivované
i měkce odstraněné stále existující osoby a místa jsou na této zápisové
vrstvě přípustné; oprávnění se zde neposuzují. Archivovaný Residence lze
upravit, měkce odstraněný nikoli.

Okrajové mezery se odstraňují z `address_text`, `note`,
`original_date_text` a `date_note`. Každý zápis probíhá v
`transaction.atomic()`, používá `full_clean()` před `save()` a update zamyká
aktuální Residence pomocí `select_for_update()`. Služba nededuplikuje a
obecný `IntegrityError` nepřevádí.

M2.6d přidává permissionless selector
`get_person_residences(*, person)` vracející lazy `QuerySet[Residence]` s
úplnou historií jedné osoby. Zahrnuje neznámé, historické, budoucí a
přibližné údaje, archivované Residence, neaktivní i uživatelské typy a
všechny přístupové úrovně. Vylučuje pouze měkce odstraněné Residence.
Archivovanou i měkce odstraněnou vstupní osobu lze zpracovat, pokud její
řádek stále existuje.

Výsledek se řadí podle `sort_date`, `sort_date_end`, pořadí a názvu typu a
PK. Selector používá `select_related()` pro osobu, typ, místo a autora;
provedení tvoří jeden validační `exists()` dotaz a jeden SELECT při
vyhodnocení QuerySet bez N+1. Nevyhodnocuje dnešní datum, aktuální nebo
hlavní bydliště, přístup ani oprávnění. Výsledek proto nesmí být přímo
zveřejněn ve view, API nebo exportu. Autorizovaný selector vznikne v M2.6e.

M2.6e přidává veřejný autorizovaný selector
`get_visible_person_residences(*, person, actor)`. Vrací lazy
`QuerySet[Residence]` odvozený z permissionless selectoru. Actor se ověřuje
podle společné `AccessLevel` policy a vstupní osoba podle svého aktuálního
databázového stavu. Archivovaná osoba vyžaduje
`people.view_archived_person`, měkce odstraněná
`people.view_deleted_person` a osoba v obou stavech obě oprávnění.
Neviditelný vstup vyvolá obecnou `PermissionDenied`; neuložená nebo fyzicky
chybějící osoba zachovává `person_unsaved`.

Po autorizaci osoby se Residence databázově filtrují pouze přes
`access_level__in`. Archivované Residence zůstávají zahrnuté bez
samostatného lifecycle oprávnění, měkce odstraněné zůstávají vyloučené.
Typ, místo, stav ověření ani historická či budoucí platnost viditelnost
nemění. Pořadí a `select_related()` z M2.6d se zachovávají; SELECT Residence
zůstává lazy a počet validačních, permission i výsledných dotazů je
konstantní vzhledem k počtu pobytů. M2.6e nevytváří migraci, UI, API ani
export.

## 10. Fotografie

**Stav:** Jde o cílový uživatelský stav. Existující Materials backend poskytuje
metadata a explicitní vazbu přílohy k osobě, ale neurčuje fotografii pouze
příznakem primární přílohy a neposkytuje upload, storage, download ani
fotografické UI.

Každá osoba může mít:

- jednu hlavní fotografii,
- libovolný počet dalších fotografií.

Pokud hlavní fotografie neexistuje, zobrazí se silueta busty.

Každá fotografie může obsahovat:

- název,
- popis,
- datum nebo přibližný rok,
- autora,
- původ,
- osoby na fotografii,
- místo,
- zdroj,
- přístupovou úroveň.

## 11. Dokumenty a přílohy

**Stav:** Vedle metadat, Vault ownership, explicitních vazeb, actor-aware read
selectorů, privátního filesystemu, server-side uploadu a backendového
request/grant workflow jsou implementovány kontextové endpointy pro otevření a
stažení. Karta Materiály v detailu osoby poskytuje read-only seznam dostupných
příloh ve full-page i HTMX režimu. Health detail zobrazuje pouze bezpečná
metadata. Request/grant UI, browser upload a obecné management UI jsou
plánované.

Příloha je univerzální objekt pro:

- obrázky,
- PDF,
- textové dokumenty,
- tabulky,
- audio,
- video,
- ZIP a další soubory.

Stejná příloha může být propojena s více osobami, událostmi, zdroji nebo hrobovými místy.

Příloha má samostatný fyzický stav souboru: `pending` znamená dosud
nepotvrzenou připravenost, `available` běžnou dostupnost, `missing` chybějící
očekávaný soubor a `quarantined` záměrné vyřazení kvůli bezpečnostní nebo
integritní kontrole. Pouze `available` může být později přímo doručován.
Ostatní stavy doručení zakazují bez ohledu na oprávnění uživatele. Nejde o
přístupovou úroveň a stav souboru je nezávislý na archivaci a soft-delete.

Každý `Attachment` povinně patří právě jednomu `Vault`, jehož chráněný owner je
jediným vlastníkem přílohy; `created_by` vlastnictví neurčuje. Pevný
`privacy_status` má nezávislé hodnoty `standard` a `private`. Současné
actor-aware selectory vydají private přílohu pouze aktivnímu vlastníkovi nebo
aktivnímu uživateli s platným grantem; samotné staff nebo superuser postavení
cizí private obsah neotevře.

Řez **M3.3 – Soukromé přílohy: žádosti a granty přístupu** přidává historické
žádosti se stavy `pending`, `approved`, `denied`, `cancelled` a nerevokované či
revokované granty. Aktivní přihlášený ne-owner může požádat pouze přes jeden ze
šesti již schválených actor-aware kontextových linků; znalost Attachment ID,
skrytý link nebo skrytý target nestačí. Aktuální aktivní owner Vaultu smí žádost
schválit či zamítnout a grant odvolat. Schválení vytvoří grant atomicky,
zamítnutí grant nevytvoří a revokace nemaže historii. Grant nenahrazuje target,
link ani Attachment access/lifecycle policy a neobchází `FileStatus.AVAILABLE`.

Actor bez owner/grant práva dostane v jinak viditelném kontextu pouze immutable
placeholder `Soukromý dokument`; nevydává filename, MIME, velikost, SHA-256,
`storage_key`, autora, vlastníka, technická metadata ani workflow informace.
`storage_key` se nevydává ani v běžné plné presentation. M3.3 nevytvořil
download, doručení, HTTP endpoint, UI, notifikace ani lifecycle
delete/cancel/revoke orchestrace; doručení doplnil až následující řez M3.4.

Řez **M3.4 – Kontextové doručení příloh** poskytuje serverově autorizované GET
otevření a stažení pouze přes podporovaný typ kontextu, jeho ID a ID explicitní
vazby. Při každém požadavku znovu uplatní target/link/Attachment access,
lifecycle, `FileStatus.AVAILABLE` a private owner/grant policy a blob otevírá
výhradně přes chráněné storage. Neautorizovaný, změněný nebo fyzicky nedostupný
cíl končí jednotnou 404 bez úniku metadat.

Řez **M3.5a – Uživatelské rozhraní pro prohlížení příloh** aktivuje kartu
Materiály v detailu osoby. Endpoint `/osoby/<person_id>/materialy/` autorizuje
osobu přes stávající person policy a seznam získává výhradně z
`get_visible_person_attachment_links()`. U dostupné vazby zobrazuje název,
kategorii, MIME typ, velikost, popis a roli; akce Otevřít a Stáhnout vedou na
kontextové endpointy M3.4 s typem `person`, ID osoby a ID vazby. Neviditelná
příloha nevydá do HTML žádná metadata a prázdný nebo pouze skrytý výsledek má
stejný bezpečný stav. Karta nevytváří upload, propojování, editaci, mazání,
grant management, náhledy ani obecné Materials UI.

M3.2 přijímá pouze PDF (`.pdf`, `application/pdf`), JPEG (`.jpg`/`.jpeg`,
`image/jpeg`) a PNG (`.png`, `image/png`) do 25 MiB. Aktivní přihlášený actor
nemůže zvolit cizí Vault. Původní filename je po Unicode normalizaci a odstranění
cesty pouze metadata; fyzický objekt používá nový opaque klíč. Server kombinuje
příponu, deklarovaný MIME, signaturu a hlubší Pillow/pypdf kontrolu. Odmítá
poškozené obrázky, decompression bomb rozměry, šifrované PDF, vložené soubory,
formuláře, JavaScript a actions.

SHA-256 se počítá ze stejného validovaného obsahu, který se ukládá. Zůstává
neunikátní: stejný soubor vytvoří nový Attachment i blob bez deduplikace.
Metadata vzniknou jako `pending`, blob se zapíše za Vault-aware storage boundary
a teprve potom se stav změní na `available`. Známé selhání rollbackne DB a
pokusí se odstranit blob; neočekávaný crash může zanechat orphan blob nebo stale
`pending`, jejichž reconciliation není součástí řezu.

Současná infrastruktura používá samostatné explicitní vazby přílohy k osobě,
události, vazbě osob, bydlišti, hrobovému místu, místu a zdravotnímu záznamu.
Vazba nese roli,
popis kontextu, pořadí, příznak primární přílohy a vlastní access/lifecycle.
`PersonAttachment.is_primary` zatím označuje pouze primární reprezentaci osoby;
bez schválené role, kategorie a MIME kontraktu sám nedokazuje, že jde o
fotografii. Budoucí zobrazení vyžaduje také `available` a autorizaci přílohy,
vazby i osoby, jinak používá siluetu.

## 12. Zdravotní informace

**Stav:** Implementována je kompletní současná Health vertikála: actor-aware
list/detail/create/update, archivace a obnova, soft-delete, samostatný Koš a
obnova odstraněného záznamu ve full-page i HTMX režimu. Přílohy a zdroje jsou
na detailu pouze read-only metadata bez editace nebo doručení souboru.

Zdravotní informace mají samostatnou stránku, na kartě je jen jejich počet.

Každý záznam může obsahovat:

- datum,
- název,
- typ,
- popis,
- lékaře nebo zařízení,
- přílohy,
- poznámku,
- přístupovou úroveň.

Typy zahrnují:

- očkování,
- diagnózu,
- vyšetření,
- operaci,
- úraz,
- alergii,
- léky,
- jiný zdravotní záznam.

Implementovaný `HealthRecord` vyžaduje jednu osobu a jeden rozšiřitelný typ.
Název nebo popis musí obsahovat skutečný text; místo, lékař či zařízení a
poznámka jsou volitelné a datum používá společný model neúplného času.

V M2 používají zdravotní záznamy pouze existující obecný access-control.
Výchozí a nejširší povolená viditelnost je `restricted`; přísnější
`admin_only` je možné, ale `public` ani `authenticated` model nepřijme.
Nevzniká samostatné zdravotní oprávnění. Každý současný i budoucí aplikační
čtecí vstup musí rozhodnutí vést přes centralizované
`health.permissions.can_view_health_record_access()`, které dnes deleguje na
`common.permissions.can_view_access_level()` a dovoluje pozdější rozšíření
health policy bez změny doménového modelu. Model není vystaven adminem ani API;
produktové read-only UI jej čte výhradně přes actor-aware selectory a na ně
navázané aplikační use-cases.

Zápisové API tvoří frozen slotted `HealthRecordInput` a keyword-only
`create_health_record(*, data, actor)` a
`update_health_record(*, health_record, data, actor)`. Služby nejprve znovu
načtou autentizovaného aktivního actora a vyžadují existující standardní Django
permission `health.add_healthrecord`, respektive `health.change_healthrecord`.
Nejde o nové zdravotní oprávnění. Create nastaví `created_by` na čerstvého
actora. Update zamkne aktuální záznam omezený úplným centralizovaným health
visibility filtrem; skrytý, archivovaný, odstraněný, chybějící záznam nebo
záznam s neaktivním typem je jednotně nedostupný.

Obě služby znovu načítají cílovou osobu, typ a volitelné místo, ořezávají pouze
vnější whitespace a před uložením volají úplnou modelovou validaci. Cílová osoba
musí být aktivní a actorovi dostupná, požadovaný access záznamu musí projít
centralizovanou health access policy a typ musí být aktivní při create i update.
Update zachovává čerstvé autorství a lifecycle. Aplikační
`create_health_record()` a `update_health_record()` pouze předávají argumenty
těmto službám a nemají vlastní ORM, authorization ani validation logiku.

Actor-aware read API tvoří `get_visible_health_records(*, person, actor)` a
`get_visible_health_record(*, health_record_id, actor)`. Oba používají jeden
interní queryset filtrovaný výhradně přes centralizovaný
`get_health_record_visibility_filter()`. Ten vyžaduje současně viditelnou
aktivní osobu, access zdravotního záznamu schválený health policy, aktivní
nearchivovaný a neodstraněný záznam a aktivní `HealthRecordType`.

Kolekce a detail proto mají stejné visibility semantics. Skrytý, neaktivní,
chybějící nebo chybně identifikovaný detail vyvolá jednotné
`HealthRecord.DoesNotExist`; znalost ID policy neobchází. Selector vrací model
nebo lazy `QuerySet`, přednačítá doménový kontext a neobsahuje HTTP,
serializaci ani UI. Nová permission nevzniká.

Volitelné `Place` je kontext zdravotního záznamu a není další autorizační ani
lifecycle vrstvou; viditelnost zdravotního záznamu proto neodvozuje ani
nerozšiřuje.

Přílohy zdravotního záznamu používají explicitní `HealthRecordAttachment` nad
společným attachment modelem. Actor-aware
`get_visible_health_record_attachment_links(*, health_record, actor)` vydá jen
vazby, jejichž zdravotní záznam projde úplnou centralizovanou health policy a
jejichž vazba i příloha jsou viditelné, nearchivované a neodstraněné; soubor
musí být ve stavu `available`. Selector je pouze kontextový, nevydává storage
URL ani obsah a nenabízí obecné čtení podle ID přílohy nebo vazby.

Zápis této vazby tvoří keyword-only
`create_health_record_attachment(*, health_record, data, actor)` a
`update_health_record_attachment(*, link, health_record, data, actor)`.
Doménové služby vyžadují čerstvého aktivního actora se standardními Django
permissions `materials.add_healthrecordattachment`, respektive
`materials.change_healthrecordattachment`. Samotná modelová permission nestačí:
současný i navržený zdravotní kontext musí projít centralizovanou health policy,
vazba a příloha obecný access a aktivní lifecycle a příloha také stav
`FileStatus.AVAILABLE`. Create nastavuje autora na actora, update zachovává
autorství a lifecycle. Stejnojmenné aplikační use-cases pouze delegují a
neobsahují ORM, authorization ani validation logiku.

Zdroje zdravotního záznamu používají explicitní `HealthRecordSource` nad
společným source-link modelem. Kontextový actor-aware
`get_visible_health_record_source_links(*, health_record, actor)` nejprve
vyžaduje celý centralizovaný health řetězec a následně viditelnou,
nearchivovanou a neodstraněnou vazbu i `Source`. Sdílený zdroj ani znalost ID
vazby neodhalí nepřístupný zdravotní záznam. Obecný selector podle zdroje či
vazby, HTTP, serializace a UI nevznikají.

Zápis této vazby tvoří keyword-only
`create_health_record_source(*, health_record, data, actor)` a
`update_health_record_source(*, link, health_record, data, actor)`.
Doménové služby vyžadují čerstvého aktivního actora se standardními Django
permissions `materials.add_healthrecordsource`, respektive
`materials.change_healthrecordsource`. Samotná modelová permission nestačí:
současný i navržený zdravotní kontext musí projít centralizovanou health policy,
současná vazba i zdroj obecný access a aktivní lifecycle a navržená
`SourceRole` musí být aktivní a platná. Create nastavuje autora na actora,
update zachovává autorství a lifecycle. Stejnojmenné aplikační use-cases pouze
delegují a neobsahují ORM, authorization ani validation logiku.

První transportně neutrální aplikační kontrakt tvoří keyword-only
`list_health_records(*, person, actor)` a
`get_health_record_detail(*, health_record_id, actor)`. Funkce pouze vracejí
výsledek odpovídajícího existujícího health selectoru, neprovádějí vlastní ORM
dotaz ani access či lifecycle filtr a detail nepřekládá
`HealthRecord.DoesNotExist`. Kolekce a detail proto zachovávají přesně stejnou
visibility jako doménové read API. Tento minimální use-case nepřipojuje zdroje
ani přílohy přímo a nečte reverse relations. Samostatné
`list_health_record_attachments(*, health_record, actor)` a
`list_health_record_sources(*, health_record, actor)` pouze vracejí původní
lazy `QuerySet` odpovídajícího contextual actor-aware selectoru. Nepřidávají
ORM, další autorizaci, storage URL ani cestu k doručení souboru. Stejný modul
obsahuje i výše uvedené čistě delegující write use-cases; nevytváří HTTP, API
ani UI.

První read-only Health UI je součástí stávajícího person-centric detailu. URL
osoby zpřístupňuje kartu Zdraví se seznamem dostupných záznamů a kontextový
detail jednoho záznamu; oba endpointy podporují plnou stránku i stejný HTMX
fragmentový kontrakt jako Přehled. Views volají pouze výše uvedené aplikační
use-cases. Detail přílohy neexistuje a UI z přílohy zobrazuje pouze bezpečná
metadata bez `storage_key`, storage URL, obsahu nebo download odkazu. Skrytá
osoba, záznam jiné osoby, neviditelný a neexistující záznam se zvenčí chovají
stejně jako nenalezený obsah. UI nic nezapisuje a nepřidává permission ani API.

Navazující samostatný write řez zpřístupňuje oprávněnému actorovi vytvoření a
úpravu zdravotního záznamu. URL určuje osobu a podstrčený formulář ji nemůže
změnit. Formulář nabízí aktivní typy, obsahová pole, omezenou nebo podle actora
administrátorskou viditelnost, ověření a neúplné datum. Místo se při create
nenastavuje a při update se zachová, protože obecný actor-aware selector míst
zatím neexistuje. Autorství, lifecycle, přílohy a zdroje nejsou editovatelné.
Full-page úspěch přesměruje na detail; HTMX vrátí stejný detailní fragment a
kanonickou URL. Zápis vždy používá existující actor-aware health use-cases a
stávající standardní modelová oprávnění; nevzniká permission, API ani lifecycle
operace.

Implementovaný backendový lifecycle kontrakt rozlišuje vzájemně výlučné stavy
`ACTIVE`, `ARCHIVED` a `SOFT_DELETED`; nové API nesmí vytvořit současně
archivovaný a měkce odstraněný záznam. Veřejné service i use-case API tvoří
`archive_health_record(*, health_record, person, actor, reason="")` pro
`ACTIVE -> ARCHIVED` a
`restore_archived_health_record(*, health_record, person, actor)` pro
`ARCHIVED -> ACTIVE`. Obě operace jsou
ne-idempotentní, používají existující `health.change_healthrecord`, čerstvý
uzamčený stav a úplnou actor-aware health policy včetně aktivní osoby a typu.
Skrytý, cizí nebo jinak neautorizovatelný cíl zůstává nerozlišitelný od
neexistujícího; teprve autorizovaný nesprávný stav vrací `ValidationError` s
kódem `health_record_not_active` nebo `health_record_not_archived`.

Archivace nastaví aktuální archive metadata a volitelný oříznutý důvod, obnova
je všechna vyčistí; obě aktualizují `updated_at`, zachovávají `created_by` i
veškerá business data a nemění kaskádou přílohy, zdroje ani jejich vazby.
Archivovaný, odstraněný nebo neviditelný rodičovský `Person` operaci blokuje.
HTTP/UI vrstva zpřístupňuje tyto dvě existující lifecycle operace uvnitř
person-centric Health sekce. Aktivní detail vede přes potvrzení a POST do
archivace, samostatný archivní seznam přes potvrzení a POST do obnovy. Full-page
tok po archivaci přesměruje na běžný Health seznam a po obnově na běžný detail;
HTMX vrací stejné fragmenty a nastavuje jejich kanonické URL. GET nikdy stav
nemění a POST podléhá CSRF ochraně.

Archivní management čte přes actor-aware
`list_archived_health_records(*, person, actor)` a úzce zaměřený
`get_archived_health_record_for_management(*, health_record_id, person, actor)`.
Vydává jen `ARCHIVED`, nikoli
soft-deleted záznamy konkrétní aktivní a dostupné osoby, vyžaduje aktivního
actora s `health.change_healthrecord` a u každého výsledku znovu uplatňuje
centrální content policy. Nečte přílohy ani zdroje. Běžné Health list/detail API
archivované záznamy nadále nevydává.

Implementovaný backend ACP-011 poskytuje ne-idempotentní
`soft_delete_health_record()` pouze pro `ACTIVE -> SOFT_DELETED` a
`restore_soft_deleted_health_record()` pouze pro `SOFT_DELETED -> ACTIVE`.
Obě operace vyžadují existující `health.delete_healthrecord`, aktivního actora,
aktivní a dostupnou osobu, content access, aktivní typ a čerstvý uzamčený stav.
Soft-delete vyžaduje povinný oříznutý důvod; restore vyčistí všechna delete
metadata. Přechody mezi archivovaným a odstraněným stavem jsou zakázané a
kombinovaný stav je neplatný. Operace zachovají business data i `created_by`,
aktualizují `updated_at` a nemění kaskádou přílohy, zdroje ani vazby.

Transportní vrstva ACP-011 používá samostatné actor-aware read API
`list_soft_deleted_health_records(*, person, actor)` a
`get_soft_deleted_health_record_for_management(*, health_record_id, person,
actor)`. Vydává pouze čistý `SOFT_DELETED` stav konkrétní aktivní a dostupné
osoby actorovi s `health.delete_healthrecord` a odpovídajícím content accessem;
archivovaný, kombinovaný, cizí nebo skrytý záznam se nevydá. Běžné a archivní
Health selectory zůstávají beze změny.

Aktivní Health detail vede přes potvrzení s povinným důvodem a POST do
soft-delete. Samostatný Koš osoby zobrazuje pouze bezpečné identifikační údaje
odstraněných záznamů a vede přes vlastní potvrzení a POST do restore
soft-deleted. Full-page tok po odstranění vrací běžný Health seznam a po obnově
běžný detail; HTMX vrací stejné fragmenty a nastavuje jejich kanonické URL. Koš
nenačítá Materials a lifecycle operace je nemění kaskádou. Archiv a Koš jsou
oddělené management cesty; produktový hard delete ani editace odstraněného
záznamu nevznikají.

Odstraněný záznam se nevydává běžným listem, detailem, archivním managementem,
editací ani related-data API. Běžné selectory se kvůli Koši nerozšiřují a
produktová aplikační vrstva HealthRecord fyzicky nemaže. Auditní historie
zatím implementována není.

Archivní URL jsou `/osoby/<person_id>/zdravi/archiv/`,
`/osoby/<person_id>/zdravi/<health_record_id>/archivovat/` a
`/osoby/<person_id>/zdravi/<health_record_id>/obnovit/`. Deletion-management
URL je `/osoby/<person_id>/zdravi/<health_record_id>/odstranit/`. Smazané
záznamy se spravují v osobním Koši `/kos/` (doplněk A k ACP-011); karta Zdraví
na něj odkazuje textem „Smazané zdravotní záznamy najdete v Koši“. Samostatný
seznam u osoby a URL obnovy u osoby byly zrušeny.

## 13. Hrobová místa

**Stav:** Implementováno čtení, přidání, úprava, archivace a obnova vazeb na
`/osoby/<person_id>/hrobova-mista/` ve full-page i HTMX režimu (body 227 a 230
až 233 v dokumentu 06). Karta ukazuje typ a stav místa, roli osoby, textový
kontext hřbitova, lokality a Place, oddíl, řadu, číslo hrobu a poznámku vazby.
Karta a PDF ukazují jen nearchivované vazby; zaniklá místa zůstávají viditelná,
smazané vazby a místa se nevydávají.

Osobu lze připojit k novému hrobu, nebo k existujícímu vybranému z hledání.
Úprava vazby a úprava společného hrobu jsou oddělené formuláře. Smazaná vazba
je v osobním Koši s obnovou a trvalým smazáním, hrob zůstává (bod 234). Samostatný
GraveSite detail a Materials UI jsou plánované.

Hrobové místo je samostatný objekt, nikoli událost.

Může obsahovat:

- název,
- hřbitov,
- obec,
- oddíl,
- řadu,
- číslo hrobu,
- GPS souřadnice,
- fotografie,
- přepis nápisu,
- popis,
- stav existující/zaniklý,
- odkazy na externí databáze.

Jedno hrobové místo může být propojeno s více osobami.

M2.7a potvrzuje budoucí hlavní model `GraveSite` a samostatné propojení
`PersonGraveSite`, ale zatím je neimplementuje. Zavádí pouze rozšiřitelné
číselníky `GraveSiteType`, `PersonGraveSiteRole` a pevný výčet
`GraveSiteStatus`.

Systémové typy hrobového místa jsou `grave`, `tomb`, `urn_site`, `ossuary`,
`scattering_place`, `memorial`, `cenotaph` a `other`. Rodinné nebo společné
užití se vyjádří propojením více osob; celé kolumbárium může být později
samostatné `Place`, zatímco konkrétní schránka je `urn_site`.

Pevný fyzický stav místa má právě hodnoty `existing`, `destroyed` a
`unknown`. Přemístění ostatků není stav místa a důvěryhodnost záznamu řeší
společný `VerificationStatus`. Stav `destroyed` automaticky nearchivuje,
měkce neodstraňuje ani nemění ověření záznamu.

Systémové role propojení osoby jsou `buried`, `urn_placed`,
`ashes_scattered`, `commemorated`, `remains_relocated_from`,
`remains_relocated_to` a `other`. Typ `cenotaph` označuje povahu objektu,
zatímco role `commemorated` vztah konkrétní osoby k němu. Směrové role
přemístění rozlišují původní a cílové místo; samotné propojení konkrétního
přesunu v M2.7a nevzniká.

M2.7b implementuje `GraveSite` jako jeden konkrétní fyzický nebo pamětní
objekt. Není obecným `Place`, pohřební událostí ani vazbou osoby. Povinně
odkazuje na `GraveSiteType` a používá fyzický `GraveSiteStatus`; volitelný
`Place` představuje širší strukturovanou lokalitu.

Objekt může současně obsahovat textovou lokalitu, název hřbitova, oddíl,
řadu, číslo hrobu, přepis nápisu, přesné souřadnice a poznámku. Alespoň
jedna lokalizace musí být určena pomocí `Place`, neprázdného
`location_text`, neprázdného `cemetery_name` nebo úplné dvojice souřadnic.
Textové hodnoty tvořené jen whitespace se nepovažují za lokalizaci.
Zeměpisná šířka a délka musí být zadány společně a respektovat rozsahy
-90 až 90 a -180 až 180.

`GraveSite` používá přístup, ověření, autora, timestamp a lifecycle, ale
nemá vlastní `PartialDateModel`. Datum pohřbu, vzniku památníku nebo přesunu
není vlastností tohoto objektu. Fyzický status se nemění automaticky s
archivací nebo měkkým odstraněním. Model nepoužívá unikátnost lokalizačních
údajů ani deduplikaci; typ a `Place` jsou chráněny přes `PROTECT`.
M2.7c implementuje `PersonGraveSite` jako samostatné tvrzení o konkrétní
osobě, konkrétním hrobovém místě a významu propojení určeném povinnou
rozšiřitelnou rolí. Osoba, hrobové místo i role jsou chráněny přes
`PROTECT`; reverzní relace jsou `grave_site_links`, `person_links` a
`person_grave_site_links`.

Vazba má vlastní přístup, ověření, autora, timestamp a lifecycle, ale
nepoužívá `PartialDateModel`. Datum pohřbu, rozptylu nebo přemístění patří
do události. Jedna osoba může mít u jednoho místa více různých rolí i více
samostatných tvrzení stejné role. Model proto nemá unikátnost ani
deduplikaci a neověřuje kompatibilitu role s typem místa; dovoluje také
neaktivní a uživatelskou roli. Služby, selectory, autorizované čtení,
časové události a párování přesunových rolí vzniknou až v dalších krocích.

M2.7d-1 přidává keyword-only zápisové služby `create_grave_site()` a
`update_grave_site()` nad frozen slotted úplným snapshotem
`GraveSiteInput`. Snapshot obsahuje všechna editovatelná pole místa,
souřadnice přijímá jako `Decimal` nebo `None` a neumožňuje měnit autora,
čas vytvoření ani lifecycle metadata.

Služby načítají čerstvý databázový stav typu, volitelného `Place`, autora
a při změně také samotného `GraveSite`. Textová pole normalizují pouze
pomocí `strip()`, změna dovoluje nahradit nebo odebrat `Place` i
souřadnice a před uložením vždy volá modelové `full_clean()`. Nový záznam
ani přechod nesmí použít neaktivní typ, ale existující stejný neaktivní
typ lze zachovat. Archivované místo lze upravit, měkce odstraněné nikoli.
Create i update probíhají v `transaction.atomic()` a update používá
`select_for_update()` nad čerstvým řádkem. Služby nededuplikují ani
nemapují obecný `IntegrityError`. Služby `PersonGraveSite`, selectory a
autorizované čtení zůstávají pro další kroky.

M2.7d-2 přidává keyword-only `create_person_grave_site()` a
`update_person_grave_site()` nad frozen slotted úplným snapshotem
`PersonGraveSiteInput`. Snapshot obsahuje osobu, hrobové místo, roli,
poznámku, přístup a ověření; update smí opravit osobu, místo i roli, ale
nemění autora, čas vytvoření ani lifecycle metadata.

Služby v `transaction.atomic()` načítají čerstvou osobu, `GraveSite`,
`PersonGraveSiteRole`, volitelného autora a při update také zamčenou vazbu.
Poznámku normalizují pouze pomocí `strip()` a před uložením volají
`full_clean()`. Nová vazba ani přechod nesmí použít neaktivní roli, stejnou
neaktivní roli však lze zachovat. Archivovanou vazbu lze upravit, měkce
odstraněnou nikoli. Archivovaná nebo měkce odstraněná osoba a `GraveSite`
jsou přípustné a status místa možnost propojení neomezuje.

Služby nekontrolují kompatibilitu typu místa s rolí, nepárují směrové role,
nededuplikují a nemapují obecný `IntegrityError`. Selectory, autorizované
čtení, lifecycle služby a události zůstávají pro další kroky.

M2.7e-1 přidává bezparametrový `get_grave_sites()` jako nízkoúrovňový
interní permissionless selector. Vrací lazy `QuerySet[GraveSite]` všech
záznamů s `deleted_at IS NULL`, včetně archivovaných, zaniklých,
neověřených, neveřejných a záznamů s neaktivním nebo uživatelským typem.
Selector nemá actor, nevolá permission policy a nesmí být přímo použit
jako veřejný HTTP, API nebo exportní výstup.

Výsledek zachovává modelové řazení podle hřbitova, oddílu, řady, čísla a
PK. Pomocí `select_related()` načítá typ, volitelné `Place` a autora v
jednom konstantním dotazovém profilu. Nevaliduje historické řádky,
neprefetchuje `PersonGraveSite`, nepočítá osoby a nic nezapisuje.
Permissionless selectory vazeb doplňuje M2.7e-2 a autorizované selectory
vzniknou později.

M2.7e-2 přidává keyword-only
`get_person_grave_site_links(*, person)` a
`get_grave_site_person_links(*, grave_site)`. Oba vracejí lazy
`QuerySet[PersonGraveSite]` úplné interní historie nesmazaných vazeb
zadané osoby nebo místa. Vstup musí mít PK a existující databázový řádek;
jinak vznikne `person_unsaved` nebo `grave_site_unsaved`. Archivace,
měkké odstranění ani fyzický status existujícího vstupu nejsou důvodem k
odmítnutí.

Vazby se filtrují pouze přes `deleted_at IS NULL`. Archivované vazby,
vazby na archivovanou či měkce odstraněnou protistranu, všechny access a
verification hodnoty, aktivní, neaktivní, systémové i uživatelské role,
více rolí i duplicitní tvrzení zůstávají zahrnuté. Selectory nevolají
modelovou validaci ani permission policy a nesmějí být přímo veřejným
HTTP, API nebo exportním výstupem.

Přehled osoby se řadí podle hřbitova, oddílu, řady, čísla, ID místa,
pořadí a názvu role a PK vazby. Přehled místa se řadí podle ID osoby,
pořadí a názvu role a PK vazby. `select_related()` načítá osobu, místo,
typ místa, volitelné `Place`, roli a autora. Každé volání má jeden
validační `exists()` dotaz a jeden lazy SELECT při materializaci bez N+1.
Nevzniká deduplikace, zápis ani migrace; autorizované varianty následují
v M2.7f.

M2.7f-1 přidává veřejně bezpečnější
`get_visible_grave_sites(*, actor)`. Selector používá společný actor
kontrakt a `can_view_access_level()` pro každou známou úroveň nejvýše
jednou. Neplatný actor používá `actor_invalid`, neuložený nebo fyzicky
chybějící autentizovaný actor `actor_unsaved`. Uložený actor se vždy
posuzuje podle čerstvého databázového stavu; neaktivní uživatel se chová
jako anonymní, `is_staff` přístup nerozšiřuje a aktivní superuser vidí
všechny úrovně.

Viditelné hodnoty se přidají jako databázový filtr `access_level__in` nad
`get_grave_sites()`. Anonymní actor tak vidí pouze `public`, běžný aktivní
uživatel také `authenticated` a `restricted` či `admin_only` vyžadují
oddělená oprávnění. Neviditelná místa se tiše odfiltrují bez výjimky.

Permissionless lifecycle, ordering a optimalizace zůstávají zachovány:
archivovaná místa se vracejí, měkce odstraněná nikoli, a status, ověření
ani aktivita či systémovost typu výběr nemění. Připojené `Place` se
samostatně neautorizuje. Výsledný `QuerySet[GraveSite]` zůstává lazy a
zachovává `select_related()` pro typ, `Place` a autora; počet actor,
permission a výsledných dotazů neroste s počtem míst. Nevzniká lifecycle
permission, migrace ani změna centrální policy. Autorizované selectory
`PersonGraveSite` následují v M2.7f-2.

M2.7f-2 přidává veřejné keyword-only selectory
`get_visible_person_grave_site_links(*, person, actor)` a
`get_visible_grave_site_person_links(*, grave_site, actor)`. Konkrétní
vstupní osoba nebo hrobové místo je chráněný cílový objekt: neuložený či
fyzicky chybějící vstup zachovává `person_unsaved`, respektive
`grave_site_unsaved`, ale existující neviditelný vstup vyvolá
`PermissionDenied`, nikoli prázdný výsledek. U osoby se posuzuje čerstvý
`access_level` a oprávnění `people.view_archived_person` a
`people.view_deleted_person`. U hrobového místa se posuzuje čerstvý
`access_level`; archivace ani fyzický status jej neskrývají, soft-delete
jej odmítne i superuserovi.

Po autorizaci vstupu se jednotlivé řádky tiše filtrují v databázi.
Viditelný musí být současně `access_level` vazby, osoby i hrobového místa.
Archivovaná vazba a archivované či zaniklé hrobové místo zůstávají
zahrnuté, měkce odstraněná vazba nebo místo nikoli. Archivovaná a měkce
odstraněná výsledná osoba vyžadují příslušná existující lifecycle
oprávnění. Status, ověření, aktivita či systémovost typu a role výběr
nemění a připojené `Place` se samostatně neautorizuje.

Oba selectory navazují na permissionless vrstvu, a proto zachovávají její
přesné ordering, `select_related()`, legitimní duplicity a lazy
`QuerySet[PersonGraveSite]`. Nevzniká Python filtrování, N+1, zápis,
migrace, nový permission codename ani ACP.

## 14. Viditelnost a zamčený obsah

Navržené úrovně viditelnosti:

- veřejné,
- pouze přihlášení,
- omezené,
- pouze správce.

Pokud uživatel nemá oprávnění:

- aplikace může zobrazit, že sekce nebo záznam existuje,
- nezobrazí jeho obsah,
- zobrazí vysvětlení a případně výzvu k přihlášení.

Přesný obecný význam přístupových úrovní je:

- `public` vidí každý včetně anonymního a neaktivního uživatele,
- `authenticated` vidí pouze uložený, existující a aktivní přihlášený
  uživatel,
- `restricted` vidí aktivní uživatel s oprávněním
  `accounts.view_restricted_content` nebo aktivní superuser,
- `admin_only` vidí aktivní uživatel s oprávněním
  `accounts.view_admin_only_content` nebo aktivní superuser.

Příznak `is_staff` sám obsahový přístup nerozšiřuje. Neaktivní uživatel,
včetně neaktivního superusera, se pro přístupovou úroveň posuzuje jako
anonymní návštěvník. Obecné vyhodnocení poskytuje keyword-only helper
`can_view_access_level(*, actor, access_level)` v `common/permissions.py`.

Zobrazení archivované osoby vyžaduje oprávnění
`people.view_archived_person` a zobrazení měkce odstraněné osoby oprávnění
`people.view_deleted_person`. Tato lifecycle oprávnění nenahrazují kontrolu
`access_level`. Autorizovaný přehled vztahů je používá pro vstupní osobu,
výsledné osoby a společné biologické rodiče; měkce odstraněné výsledné
osoby ani rodiče nezveřejňuje.

Autorizovaný základ pracovního pohledu Osoby a osobního modulu Přehledu používá
`get_visible_people(*, actor)` a `get_visible_person(*, person_id, actor)`.
Výchozí seznam i detail zahrnují pouze nearchivované a měkce neodstraněné
osoby s viditelným `access_level`. Neexistující a neviditelný přímý cíl
vracejí v HTTP vrstvě stejný stav 404 a stejné uživatelské sdělení, aby
nebylo možné z odpovědi odvodit existenci chráněné osoby. Explicitní režim
pro oprávněné zobrazení archivovaných osob zůstává navazujícím krokem.

Vytvoření osoby používá `/osoby/nova/` ve full-page i HTMX režimu. Server z
aktuálního databázového stavu vyžaduje aktivního uživatele s
`people.add_person`; systémová skupina Editor toto oprávnění získává datovou
migrací; od migrace `accounts.0009` ji má i Správce, Čtenář ji nezískává.
Formulář
zpřístupňuje titul před a za jménem, jméno, příjmení, pohlaví, aktivní
kategorii, poznámku a pouze takový `access_level`, který actor smí podle
stávající obsahové policy zobrazit. Alespoň jméno nebo příjmení je povinné.
View deleguje zápis na existující atomickou službu `create_person()` a nastaví
čerstvého actora jako autora. Narození, úmrtí, vztahy, přílohy, životopis,
ověření a lifecycle nejsou součástí formuláře. HTMX úspěch vrátí vybraný detail
a celý aktuální seznam jako OOB fragment, aby se bez reloadu zachovalo řazení a
odvozené římské pořadí.

RC autentizační průchod používá standardní Django session autentizaci.
Anonymní horní lišta odkazuje na přihlášení s lokálním návratovým cílem;
externí `next` URL se ignoruje. Přihlášená lišta ukazuje identitu účtu a
odhlášení přijímá pouze CSRF chráněný POST. Neaktivní účet se nepřihlásí.
Po změně session se seznam i přímý detail vždy znovu autorizují proti
aktuálnímu databázovému stavu actora.

Jednoduchá RC editace osoby zpřístupňuje pouze jméno, příjmení, pohlaví,
kategorii a poznámku. Narození a úmrtí zůstávají samostatnými událostmi;
formulář nemění `access_level`, `verification_status`, autorství ani
lifecycle metadata a podstrčená pole ignoruje. Vstupní osoba musí být
actorovi viditelná a aktuální actor musí mít `people.change_person`.
Neviditelný a chybějící cíl zůstávají jednotnou 404; viditelný cíl bez
editační permission vrací 403.

Zápis koordinuje view přes `PersonForm` a transakční službu omezeného rozsahu
`update_person_basic()`, ne přímým `save()`. Služba mění pouze pět polí
formuláře a ostatní hodnoty zachová z čerstvě uzamčeného řádku. Serverová
validace zachová vyplněný formulář a chyby zobrazí
u pracovního místa. HTMX úspěch současně vymění detail a přes OOB fragment
aktualizuje jméno a kategorii v levém seznamu, nastaví URL zpět na detail a
zobrazí potvrzení. Rozpracovaná změna před opuštěním vyžaduje potvrzení.

## 15. Historie změn

**Stav:** Plánovaný cílový stav. Aplikace `audit` ani auditní operace a změny
polí zatím neexistují. Současná timestamps, autorství a metadata aktuální
archivace nebo soft-delete nejsou auditní historií.

U důležitých záznamů se eviduje:

- kdo změnu provedl,
- kdy,
- který objekt a pole změnil,
- původní a nová hodnota,
- případný komentář.

## 16. Mazání

**Stav:** Společný lifecycle datový základ je implementovaný. Health má
kompletní archive/restore a soft-delete/Koš/restore-soft-deleted UI. Obecný
lifecycle management ostatních domén není automaticky odvozen z existence
modelových metadat a zůstává podle konkrétní domény plánovaný.

Důležité záznamy se fyzicky nemažou okamžitě.

Použije se:

- archivace,
- měkké odstranění,
- možnost obnovy,
- varování při existujících vazbách.
