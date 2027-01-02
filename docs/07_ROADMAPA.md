# Roadmapa projektu

**Dokument:** 07  
**Verze:** 0.96
**Stav:** zápis, archiv a Koš všech nabízených vztahů a událostí, bydlišť a vazeb na hrob a sekce Místa implementovány
**Datum revize:** 2. 1. 2027

## Fáze 1 – Konsolidace návrhu ✅

- uzavřen funkční a základní datový model,
- uzavřeny hlavní entity a architektonické principy.

## Fáze 2 – Návrh UI/UX ✅

- uzavřen schválený pracovní základ hlavního rozhraní,
- definovány světlý a tmavý motiv,
- definována responzivita, editace a ochrana neuložených změn.

## Fáze 3 – Databázový a technický návrh ✅

### Dokončené výstupy

- katalog entit a jejich odpovědností,
- přesný katalog polí,
- kardinality a povinné vazby,
- společný model neúplného data,
- pravidla integrity a unikátnosti,
- pravidla archivace a měkkého odstranění,
- přílohy a zdroje s explicitními vazbami,
- ochrana zdravotních údajů,
- návrh auditního modelu,
- návrh indexů,
- ER diagram,
- struktura Django aplikací,
- rozdělení validace mezi databázi, modely a služby,
- návrh pořadí migrací,
- architektonická revize.

### Implementační milníky

#### M0 – založení Django projektu ✅

- potvrzen Python 3.14 a Django 5.2 LTS,
- založeno reprodukovatelné prostředí `venv` + `pip`,
- založen Django projekt s balíčkem `config`,
- vytvořena aplikace `accounts`,
- vytvořen vlastní model `accounts.User` a migrace `accounts.0001_initial`,
- doplněna registrace v Django Adminu a základní testy,
- nastavena SQLite, čeština, časové pásmo `Europe/Prague` a lokální tajná konfigurace mimo Git,
- změny commitnuty a pushnuty do `feature/mvp`.

#### M1 – společný základ ✅

- založena a registrována aplikace `common`,
- vytvořeny pevné výčty pro pohlaví, přístup, ověření a neúplná data,
- vytvořeno sedm abstraktních modelů společných polí a číselníků,
- doplněna validace neúplných a nejistých dat,
- doplněn výpočet technických mezí `sort_date` a `sort_date_end`,
- doplněny testy; M1 nevytváří vlastní databázovou tabulku ani migraci,
- změny implementovány a ověřeny ve větvi `feature/mvp`.

#### M2 – jádro Osoba, Místo, Událost a Vazba ✅

1. založit doménové aplikace potřebné pro jádro,
2. implementovat základní číselníky a model Osoba,
3. implementovat Místo,
4. implementovat Událost a účastníky události,
5. implementovat Vazbu mezi osobami,
6. vytvářet malé strukturální a datové migrace,
7. doplňovat testy databázové integrity a doménových pravidel.

Audit skutečné implementace z 30. 8. 2026 potvrzuje dokončení M2:

- `Person`, `Place`, `Event`, `EventParticipant`, `DeathDetail` a
  `Relationship` včetně souvisejících číselníků mají konkrétní modely,
  strukturální a datové migrace a cílené integritní testy,
- navazující `Residence`, `GraveSite` a `PersonGraveSite` mají rovněž
  servisní a selectorové hranice; nejde jen o historický roadmapový status,
- existující aplikační zápisy M2 entit procházejí transakčními doménovými
  službami a business admin cesty, které by hranici obcházely, jsou read-only
  nebo fail-closed,
- aplikační čtení osob a odvozených údajů používá centrální actor-aware
  access/lifecycle policy; autorizované selectory existují také pro vazby,
  bydliště a hrobová místa,
- obecný `Place` v době auditu neměl produktový zápisový ani čtecí use-case;
  od prosince 2026 je má v sekci Místa (body 222 až 225 v dokumentu 06),
- závěrečná brána po doplnění `DeathDetail` prošla 1 083 testy,
  `manage.py check`, kontrolou migrací a nezávislým QA, security a
  dokumentačním review.

#### Dokončené navazující infrastrukturní řezy

Po dokončení M2 navázala doména materiálů: jednou uložené přílohy a zdroje a
jejich explicitní propojení se stabilním M2 jádrem.
Registrovaná aplikace `materials` a prázdné katalogy `AttachmentCategory` a
`AttachmentRole` ve strukturální migraci `materials.0001_attachment_lookups`
tvoří první samostatný řez. Nevznikají systémové hodnoty, přílohy, zdroje,
vazby, souborové úložiště ani aplikační rozhraní.

Druhý řez přidává pevný `FileStatus`, metadata model `Attachment` a migraci
`materials.0002_attachments`. Model je backendově neutrální a pouze připravuje
integritní základ; upload, doručení, explicitní vazby, služby, selectory,
admin a UI zůstávají pro samostatné navazující řezy.

Třetí řez přidává šest explicitních vazeb ke stávajícím doménám, migraci
`materials.0003_attachment_links` a transakční create/update služby. Vazby na
zdravotní záznam a zdroj zůstávají záměrně odložené do příslušných domén.
Nevzniká generická vazba, selector, admin, doručovací URL ani produktové UI.

Čtvrtý řez zahajuje bezpečné čtení materiálů kontextem osoby a události.
Permissionless selectory poskytují interní historii vazeb a actor-aware
varianty vynucují současně access cíle, vazby i přílohy, lifecycle a stav
fyzického souboru `available`. Měkce odstraněné vazby ani přílohy nevydávají,
historické archivované záznamy zachovávají pouze v interním permissionless
přehledu a související metadata načítají bez N+1. Ostatní kontexty, zdroje,
storage URL, upload a UI zůstávají navazujícími řezy.

Pátý řez zahajuje zdroje prázdnými rozšiřitelnými katalogy `SourceType` a
`SourceRole` ve strukturální migraci `materials.0004_source_lookups` bez seed
hodnot. Schválený kontrakt rozlišuje znovupoužitelný pramen, jeho typ a význam
jednotlivé explicitní vazby; globální důvěryhodnost se nemodeluje a jiná
přístupná vazba nesmí prozradit chráněný cíl. Konkrétní `Source` a vazby
zůstávají samostatnými navazujícími řezy.

Šestý řez přidává samotný `Source` a strukturální migraci
`materials.0005_sources`. Povinné jsou pouze typ a neprázdný název; zbývající
bibliografická metadata jsou volitelná a neúplné datum používá společný
`PartialDateModel`. Model nese access, autorství a lifecycle, ale žádné globální
hodnocení důvěryhodnosti ani verification. Explicitní vazby, služby, selectory,
admin a UI zůstávají oddělenými navazujícími řezy.

Sedmý řez přidává pevnou sílu podpory a šest explicitních zdrojových vazeb ke
stávajícím strukturovaným cílům v migraci `materials.0006_source_links`.
Každá cesta má vlastní model a chráněné cizí klíče; generický vztah ani vazba
přímo na celou osobu nevznikají. Zápisové služby, actor-aware selectory, admin
a UI zůstávají samostatnými navazujícími řezy.

Osmý řez doplňuje interní transakční create/update služby všech šesti vazeb.
Služby pracují s čerstvým databázovým stavem, chrání lifecycle endpointů a
aktivitu role a validují úplný model. Nejsou však actor autorizační hranicí;
budoucí aplikační volající musí oprávnění ověřit kontextově. Actor-aware
selectory, admin, API a UI zůstávají dalšími řezy.

Devátý řez zavádí permissionless historii a actor-aware čtení zdrojových vazeb
konkrétního `PersonName`. Autorizovaná varianta vynucuje access a lifecycle
osoby, jména, vazby i zdroje, znovu filtruje lazy výsledek proti změněnému
databázovému stavu a přednačítá celý kontext bez N+1. Jiná vazba ke stejnému
zdroji chráněné jméno neodhalí; selector podle samotného zdroje nevzniká.

Desátý řez rozšiřuje stejný kontrakt na `EventSource`. Permissionless historie
filtruje odstraněné vazby a actor-aware varianta vyžaduje viditelnou aktivní
událost a současně access a lifecycle vazby i zdroje. Lazy výsledkový dotaz
odolává změně databázového stavu, přednačítá kontext bez N+1 a sdílený zdroj
neodhalí chráněnou událost.

Jedenáctý řez přidává kontextové čtení `RelationshipSource`. Actor-aware
varianta chrání vztah i obě osoby a zachovává existující význam lifecycle:
archivovaný vztah je historicky čitelný, archivovaná osoba vyžaduje permission
a odstraněný vztah či osoba cestu uzavře. Vazba a zdroj musí být aktivní a
sdílený zdroj neodhalí skrytý vztah.

Dvanáctý řez přidává kontextové čtení `RelationshipAttachment`. Zachovává
stejnou ochranu vztahu a obou osob a navíc vydává pouze viditelné, aktivní
přílohové vazby s aktivní přílohou a fyzickým stavem `available`. Selector
nevydává storage URL a sdílená příloha neodhalí skrytý vztah.

Třináctý řez přidává kontextové čtení `ResidenceAttachment`. Actor-aware
varianta chrání bydliště i jeho osobu podle existující residence policy,
zachovává archivovanou historii a vydává pouze aktivní přílohy ve stavu
`available`. Připojené místo se samostatně neautorizuje a sdílená příloha
neodhalí chráněné bydliště.

Čtrnáctý řez přidává kontextové čtení `ResidenceSource`. Používá stejnou
ochranu bydliště a jeho osoby, zachovává archivovanou historii a vyžaduje
aktivní viditelnou zdrojovou vazbu i zdroj. Připojené místo se samostatně
neautorizuje a sdílený zdroj neodhalí chráněné bydliště.

Patnáctý řez přidává kontextové čtení `GraveSiteAttachment`. Actor-aware
varianta zachovává archivovaná hrobová místa, odmítá odstraněná a vydává pouze
aktivní viditelné přílohy ve stavu `available`. Status místa a připojené
`Place` nejsou samostatnou autorizační vrstvou a sdílená příloha neodhalí
chráněné hrobové místo.

Šestnáctý řez přidává kontextové čtení `GraveSiteSource`. Používá stejnou
ochranu hrobového místa, zachovává jeho archivaci a vyžaduje aktivní viditelnou
zdrojovou vazbu i zdroj. Status, typ a připojené místo se samostatně
neautorizují a sdílený zdroj neodhalí chráněné hrobové místo.

Sedmnáctý řez zahajuje doménu `health` samostatným prázdným katalogem
`HealthRecordType` a strukturální migrací `health.0001_health_record_types`.
Katalog je uživatelsky rozšiřitelný, nepřidává neschválené systémové kódy a
admin chrání identitu případných systémových hodnot. Samotný citlivý
`HealthRecord`, jeho přístupová policy, materiálové vazby, služby, selectory,
API a UI zůstávají samostatnými navazujícími řezy.

Osmnáctý řez přidává `HealthRecord` a migraci
`health.0002_health_records`. Záznam má dokumentovaná zdravotní metadata,
výchozí `restricted` a databázově nesmí být širší než `restricted`;
`admin_only` zůstává možné. M2 nepřidává zdravotní permission a doménová
actor-aware policy centralizovaně deleguje na obecný access mechanismus.
Tento strukturální řez ponechal model mimo admin a bez služeb, selectorů, API,
UI a materiálových vazeb.

Devatenáctý řez přidává frozen `HealthRecordInput` a atomické create/update
služby. Čerstvě načítá FK, chrání aktivitu typu a soft-delete záznamu,
validuje celý model a zachovává autora i lifecycle při update. Jde o
permissionless doménovou hranici; actor-aware selector, admin, API a UI
nevznikají.

Dvacátý řez přidává kolekční a detailní actor-aware read selectory
`HealthRecord`. Oba používají jediný centralizovaný health visibility filtr,
který kombinuje access osoby i záznamu a lifecycle osoby, záznamu a typu.
Skrytý detail nelze odhalit znalostí ID, kontext je přednačten bez N+1 a
nevzniká HTTP, UI, serializace ani nová permission.

Dvacátý první řez přidává explicitní `HealthRecordAttachment`, jeho
strukturální migraci, create/update přes společnou attachment service a jediný
actor-aware kontextový selector. Čtení vynucuje centralizovanou health policy,
access a aktivní lifecycle vazby i přílohy a `FileStatus.AVAILABLE`; nevydává
soubor ani URL a nevytváří obecnou cestu podle ID.

Dvacátý druhý řez přidává explicitní `HealthRecordSource`, strukturální migraci
`materials.0008`, create/update přes společnou source service a jediný
kontextový actor-aware selector. Health policy se znovu vynucuje v lazy SQL a
sdílený zdroj ani znalost ID vazby chráněný zdravotní kontext neodhalí.

Dvacátý třetí řez přidává transportně neutrální aplikační list/detail use-case
zdravotních záznamů. Obě keyword-only funkce pouze delegují na existující
actor-aware health selectory, nemají vlastní ORM visibility logiku a zachovávají
jejich výsledky i bezpečné `HealthRecord.DoesNotExist`. Zdroje ani přílohy tento
minimální kontrakt nepřipojuje; nevzniká HTTP, API, UI, zápis ani migrace.

Dvacátý čtvrtý řez uzavírá actor-aware health write kontrakt. Doménové služby
nově vyžadují čerstvého aktivního actora se stávající standardní Django
add/change permission, obsahový access osoby i zdravotního záznamu a aktivní
typ; update zamyká pouze cíl procházející úplným health visibility filtrem.
Create odvozuje autora z actora a update zachovává autorství i lifecycle.
Aplikační create/update jsou pouze delegující wrappery bez ORM či vlastní
policy; nevzniká migrace, nový permission subsystem, HTTP, API, formulář ani UI.

Dvacátý pátý řez uzavírá actor-aware zápis `HealthRecordAttachment`. Materials
služby pro tuto konkrétní vazbu vyžadují čerstvého aktivního actora se
standardním add/change oprávněním, centrální health policy, vydatelnou současnou
vazbu a dostupnou aktivní přílohu ve stavu `FileStatus.AVAILABLE`. Create nastaví
autora z actora, update zachová autorství a lifecycle a aplikační use-cases pouze
delegují. Obecné attachment write kontrakty ostatních kontextů se nemění;
nevzniká migrace, nový permission, HTTP, API, formulář, admin ani UI.

Dvacátý šestý řez uzavírá actor-aware zápis `HealthRecordSource`. Source služby
pro tuto konkrétní vazbu vyžadují čerstvého aktivního actora se standardním
add/change oprávněním, centrální health policy, dostupnou současnou vazbu,
dostupný aktivní zdroj a aktivní `SourceRole`. Create nastaví autora z actora,
update zachová autorství a lifecycle a aplikační use-cases pouze delegují.
Obecné source write kontrakty ostatních kontextů se nemění; nevzniká migrace,
nový permission, HTTP, API, formulář, admin ani UI.

Dvacátý sedmý řez zpřístupňuje aplikační vrstvě bezpečné read-only seznamy
příloh a zdrojů jednoho zdravotního záznamu. Keyword-only use-cases pouze
delegují na existující contextual actor-aware materials selectory, zachovávají
jejich lazy `QuerySet`, lifecycle, access i výjimky a nevytvářejí reverse ORM
cestu. Nevzniká storage URL, doručení souboru, zápis, permission, model,
migrace, HTTP, API ani UI.

Dvacátý osmý řez přidává první read-only Health UI přímo do existujícího
person-centric shellu. Karta Zdraví a detail záznamu podporují full-page i
stávající HTMX režim a získávají seznam, detail, přílohy i zdroje výhradně přes
actor-aware aplikační use-cases. Přímé ID skrytého nebo cizího záznamu vrací
stejnou 404 jako chybějící cíl; příloha nemá storage URL ani download. Seznam a
detail mají konstantní dotazový profil bez N+1. DEBUG-only seed přidává
syntetický health průchod bez fyzického souboru. Nevzniká migrace, permission,
write UI, API ani ACP.

Dvacátý devátý řez přidává samostatné create/update Health UI nad existujícími
actor-aware write use-cases. Oprávněný actor vytváří záznam osoby určené URL a
upravuje pouze viditelný aktivní záznam; full-page i HTMX režim používají
stávající person shell. Formulář nemění osobu, místo, autorství, lifecycle,
přílohy ani zdroje. Lokální demo Správce získává potřebné existující add/change
permissions přímo na účtu bez změny skupinové policy. Nevzniká migrace, nové
oprávnění, Materials zápis, download, API ani ACP.

Třicátý řez je pouze architektonický a dokumentační. ACP-010 schvaluje pro
`HealthRecord` stavy `ACTIVE`, `ARCHIVED` a `SOFT_DELETED`, ale k navazující
implementaci uvolňuje jen ne-idempotentní `ACTIVE -> ARCHIVED` a
`ARCHIVED -> ACTIVE`. Archive i jednoznačně pojmenované restore archived použijí
existující `health.change_healthrecord`, úplnou actor-aware health policy,
aktivní osobu a typ, fresh locked state a neprozrazující chybovou hranici.
Přílohy a zdroje se nemění kaskádou. Soft-delete, undelete a transportní/UI
kontrakt zůstávají samostatnými budoucími řezy. V tomto kroku nevzniká kód,
migrace ani permission.

Třicátý první řez implementuje backend ACP-010. Actor-aware service a přesně
delegující use-case vrstva poskytují pouze `archive_health_record()` a
`restore_archived_health_record()` s explicitním kontextem osoby. Operace
vyžadují stávající `health.change_healthrecord`, fresh locked target, aktivní a
dostupnou osobu i typ a zachovávají fail-closed error kontrakt. Archive metadata
a `updated_at` se mění bez zásahu do autorství, business dat, příloh nebo zdrojů.
Soft-delete, undelete, HTTP, HTMX a UI nejsou implementovány; nevzniká model,
migrace, permission ani ACP.

Třicátý druhý řez zpřístupňuje backend ACP-010 v existujícím person-centric
Health UI. Přidává potvrzovanou POST archivaci aktivního detailu, samostatný
actor-aware seznam archivovaných záznamů osoby a potvrzovanou POST obnovu.
Full-page i HTMX tok používají stávající shell a po změně vracejí kanonický
aktivní seznam nebo detail. Archivní read API vyžaduje aktivního actora,
`health.change_healthrecord`, dostupnou aktivní osobu a content access každého
záznamu; běžný Health list/detail archivované cíle nadále nevydává. Materials se
nemění kaskádou ani se v archivu nenačítají. Soft-delete a undelete zůstávají
odloženy; nevzniká model, migrace, permission ani ACP.

Třicátý třetí řez je pouze architektonický a dokumentační. ACP-011 schvaluje
budoucí actor-aware `soft_delete_health_record()` pro
`ACTIVE -> SOFT_DELETED` a `restore_soft_deleted_health_record()` pro
`SOFT_DELETED -> ACTIVE`. Obě operace použijí existující
`health.delete_healthrecord`, úplnou Health content policy, aktivní osobu a typ,
fresh locked state a fail-closed hranici. Soft-delete vyžaduje povinný oříznutý
důvod; restore delete metadata vyčistí. Přechody mezi archivovaným a odstraněným
stavem jsou zakázané, Materials se nemění kaskádou a produktový hard delete
HealthRecord nevznikne. V tomto řezu není backend, HTTP/UI, model, migrace, DB
constraint ani nová permission.

Třicátý čtvrtý řez implementuje backend ACP-011 bez transportního rozšíření.
Actor-aware služby a přesně delegující use-cases poskytují pouze
`ACTIVE -> SOFT_DELETED` s povinným oříznutým důvodem a
`SOFT_DELETED -> ACTIVE`. Používají existující
`health.delete_healthrecord`, úplnou Health content policy, aktivní osobu a typ,
fresh locked state a opakovanou autorizaci po zámcích. Zachovávají fail-closed
error kontrakt, business data a striktně non-cascade Materials chování. Běžná
read API odstraněný záznam nevydají. Nevzniká HTTP/UI, deleted-management read,
hard delete, model, migrace, DB constraint, permission ani nový ACP.

Třicátý pátý řez zpřístupňuje ACP-011 v existujícím person-centric Health UI.
Samostatné actor-aware read API poskytuje Koš pouze pro nearchivované
`SOFT_DELETED` záznamy aktivní dostupné osoby a vyžaduje
`health.delete_healthrecord` i content access. Aktivní detail nabízí potvrzovaný
soft-delete s povinným důvodem; Koš nabízí potvrzovaný restore soft-deleted.
Full-page i HTMX tok vrací kanonický běžný seznam nebo detail. Běžné a archivní
selectory zůstávají active/archive-only, Koš nenačítá Materials a lifecycle je
nemění kaskádou. Nevzniká hard delete, editace odstraněného záznamu, model,
migrace, permission, Group ani nový ACP.

#### Následující implementační kroky

1. průběžně rozšiřovat testy databázové integrity a bezpečnostních hranic,
2. další health UI rozšiřovat pouze samostatnými řezy nad existujícími
   bezpečnými aplikačními kontrakty; Materials zápisy a odkazy na backendové
   doručení zůstávají mimo dokončené Health UI řezy.

`PlaceAttachment` a `AttachmentSource` zůstávají fail-closed bez obecného
veřejného selectoru. První z nich čeká na schválený produktový read use-case a
actor-aware policy obecného `Place`; druhý musí být čten pouze v autorizovaném
kontextu konkrétního cíle, aby sdílená příloha nebo zdroj neobcházely ochranu
tohoto cíle.

## Experimentální cílový průřez – RC 0.1 ✅ připraven na `agent/rc-0.1`

RC 0.1 je pracovní označení prvního skutečně použitelného kandidáta aplikace. Neznamená dokončení celé roadmapy ani schválení produkčního nasazení. Jeho účelem je co nejdříve ověřit jeden úplný uživatelský průchod od databáze přes oprávnění až po skutečné UI.

Na experimentální větvi `agent/rc-0.1` smí hlavní agent podle ACP-006 volit nejmenší bezpečné vertikální řezy přes více níže uvedených fází, pokud zachová schválené závislosti, datový model, oprávnění a UI/UX principy. ACP-009 upřesňuje průběžnou validační a review gate podle skutečného dopadu změny. Stav původních milníků se tím nemění, dokud nejsou jejich vlastní podmínky skutečně splněny.

### RC 0.1 – povinná acceptance kritéria

RC 0.1 lze označit za dokončené pouze tehdy, když jsou splněny **všechny** následující oblasti a stav je ověřen automatickými testy i skutečným uživatelským průchodem v prohlížeči.

#### A. Reprodukovatelné spuštění

- čistý checkout lze zprovoznit podle aktuální dokumentace bez znalosti historie chatu,
- instalace závislostí, migrace a běžné spuštění vývojového serveru mají jednoznačný postup,
- projekt nevyžaduje commitnutá tajemství ani lokální databázi,
- existuje jednoduchý dokumentovaný způsob vytvoření nebo načtení bezpečných ukázkových dat pro ověření UI.

#### B. Skutečný seznam osob

- pracovní sekce Osoby čte skutečné osoby z databáze, nikoli mocky nebo pevně zapsaná demonstrační data v šabloně,
- seznam vrací pouze osoby viditelné pro aktuálního actora podle existujících pravidel přístupové úrovně a lifecycle,
- výběr osoby otevře její skutečný detail,
- prázdný seznam a neexistující výsledek mají použitelné uživatelské sdělení.

#### C. Skutečný detail osoby

- detail pracuje se skutečným modelem `Person` a schválenými odvozenými údaji,
- minimálně zobrazuje dostupné základní identifikační údaje osoby a respektuje schválený návrh záhlaví a rozvržení,
- neexistující a neviditelná osoba jsou bezpečně zpracovány bez úniku chráněných údajů,
- přímé zadání URL nesmí obejít autorizaci, kterou uplatňuje seznam nebo UI.

#### D. Přihlášení a role v uživatelském průchodu

- funguje přihlášení a odhlášení,
- lze prakticky ověřit alespoň anonymního návštěvníka, přihlášeného čtenáře a editora,
- UI zobrazuje akce podle oprávnění, ale skutečné vynucení práv probíhá vždy na serveru,
- neaktivní uživatel, `is_staff`, superuser a zvýšená obsahová oprávnění zachovávají již zdokumentovanou centrální policy.

#### E. Jednoduchá editace osoby

- oprávněný editor může z detailu otevřít formulář pro základní údaje entity `Person`,
- formulář vychází z existujícího modelu a schválených pravidel; nevytváří pole narození, úmrtí ani jiné údaje, které patří do samostatných událostí nebo entit,
- změna probíhá přes servisní/doménovou hranici odpovídající architektuře projektu, nikoli přímým nekontrolovaným zápisem ve view,
- validace je serverová a chybové stavy se zobrazí uživateli,
- po úspěšném uložení se změna skutečně zapíše do databáze a projeví v aktuálním UI bez nutnosti ručního obnovení celé stránky tam, kde je podle schváleného návrhu vhodné HTMX.

#### F. Bezpečnostní a autorizační brána

Musí existovat cílené automatické testy a nezávislý security review alespoň pro relevantní kombinace:

- anonymní návštěvník,
- aktivní běžný autentizovaný uživatel,
- editor,
- neaktivní uživatel,
- `is_staff` bez obsahových oprávnění,
- aktivní superuser,
- objekt s `public`, `authenticated`, `restricted` a `admin_only` přístupem,
- archivovaná a měkce odstraněná osoba tam, kde se jejich lifecycle vztahuje k danému průchodu,
- pokus o přímé otevření nebo změnu chráněného objektu přes URL nebo ručně sestavený HTTP požadavek.

RC nesmí oslabit existující selector, service ani permission kontrakty jen proto, aby UI prošlo testy.

#### G. Použitelné skutečné UI

- globální shell obsahuje Přehled a stabilní navigaci oddělenou od sekce Osoby,
- sekce Osoby odpovídá uvnitř shellu dvousloupcovému konceptu seznam/detail na desktopu,
- mobilní zobrazení je funkčně použitelné bez nutnosti zoomu a bez funkcí dostupných pouze hoverem,
- základní vizuální systém vychází ze schváleného UI/UX návrhu,
- světlý i tmavý motiv jsou alespoň funkčně použitelné; RC nevyžaduje finální kosmetické vyladění,
- běžné loading, empty, validation a permission stavy nejsou nahrazeny debug výstupem nebo Django Adminem,
- výsledný průchod musí být ověřen v reálném browseru, nikoli pouze testovacím klientem.

#### H. Kontrolní brána projektu

Před označením RC 0.1 za hotové musí projít minimálně:

```text
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

Dále musí být ověřeno:

- cílené testy nového uživatelského průchodu,
- nezávislý QA review,
- nezávislý security/access-control review,
- UI/UX review v prohlížeči pro desktop a mobilní šířku,
- konzistence implementace s aktuální dokumentací,
- čistý diff bez tajemství, lokální databáze, cache a nesouvisejících změn.

### RC 0.1 – co do cíle záměrně nepatří

Pokud následující funkce nejsou nutné jako závislost výše uvedeného průchodu, jejich dokončení **není podmínkou RC 0.1**:

- kompletní UI všech událostí,
- kompletní editace vztahů,
- kompletní UI bydlišť a hrobových míst,
- materiály, fotografie a zdroje v plném rozsahu,
- kompletní zdravotní UI,
- PDF export osoby,
- samostatný rodokmen,
- kompletní časová osa,
- pokročilé vyhledávání a všechny filtry,
- finální auditní UI,
- kompletní archivace a obnova přes UI,
- finální vizuální polish a všechny budoucí možnosti personalizace.

Existující backendové funkce z těchto oblastí se nesmějí odstranit, obejít nebo účelově oslabit. Agent má používat a zachovávat již implementované části a regresní testy.

### Aktuální ověřený stav RC 0.1

Oblast A má implementovaný reprodukovatelný lokální postup:

- dokumentace vede čistý checkout od Python 3.14 přes izolovaný `venv`,
  instalaci deklarovaných přímých balíčků, lokální tajný klíč a migrace až
  ke spuštění serveru,
- lokální konfigurace, databáze a launcher artefakty zůstávají mimo Git,
- lokálně omezený `seed_demo_data` vytvoří syntetické osoby pro tři
  přístupové úrovně, při zachování markerů je idempotentní, podporuje
  `--dry-run`, nic nemaže ani nepřepisuje a neobsahuje demo hesla nebo jiná
  tajemství; při `DEBUG=False` selže bez zápisu.
- stejný seed poskytuje jeden restricted zdravotní záznam a bezpečná metadata
  přílohy a zdroje bez fyzického souboru pro reprodukovatelný Health UI průchod;
  health business zápisy vedou existující actor-aware use-cases pod stabilním
  neinteraktivním actorem bez použitelného hesla a bez zvýšené role,
- dvě další veřejné demo osoby a tři označené životní události umožňují ručně
  ověřit narození, úmrtí, věk, stav a viditelné římské pořadí,
- interaktivní `bootstrap_demo_accounts` vytvoří nebo resetuje lokálního
  Čtenáře, Editora a Správce s přesnými skupinami; heslo zadává tester skrytě,
  příkaz je nevypisuje ani neukládá v otevřené podobě a mimo `DEBUG=True`
  selže bez zápisu,
- izolovaný Windows clean-snapshot smoke test prošel vytvořením nového
  Python 3.14 `venv`, instalací z `requirements.txt`, všemi migracemi,
  dry-runem, prvním i opakovaným seedem, `manage.py check` a HTTP 200 ze
  skutečně spuštěného vývojového serveru; POSIX varianta byla zkontrolována
  staticky proti stejným projektovým vstupům.

Oblast A je tím pro RC 0.1 splněna. Její regresní brána zůstává součástí
závěrečného ověření celého kandidáta.

Oblast D má implementovaný autentizační a rolový základ:

- funguje standardní session login, bezpečný lokální návrat a CSRF chráněný
  POST logout; neaktivní účet se nepřihlásí,
- topbar rozlišuje anonymní a přihlášený stav a po změně session se seznam
  přepočítá podle aktuální centrální access policy,
- Čtenář zůstává bez editace, Editor a Správce dostávají konkrétní
  `people.change_person`; `is_staff`, superuser a zvýšená obsahová permission
  zachovávají samostatný dokumentovaný význam,
- cílené testy pokrývají anonymního uživatele, neplatný i neaktivní login,
  bezpečný `next`, logout/CSRF a praktický obsahový rozdíl rolí.
- lokální tester může všechny tři role reprodukovatelně vytvořit nebo jim
  resetovat přihlašovací údaje bez commitnutého či vypsaného hesla.

Oblast D je pro RC 0.1 splněna. Skutečný browser průchod ověřil
přihlášení Editora i Čtenáře, změnu viditelné kohorty podle role, POST
odhlášení a návrat do anonymního stavu.

Oblast E má implementovanou jednoduchou editaci základních údajů osoby:

- oprávněný actor otevře formulář přímo z detailu, zatímco UI i server
  respektují `people.change_person` a viditelnost konkrétní osoby,
- jméno, příjmení, pohlaví, kategorie a poznámka se ukládají přes
  transakční `update_person_basic()` s validací a zámkem aktuálního řádku;
  služba mění jen rozsah formuláře a ostatní údaje zachová z čerstvého řádku,
- přístup, ověření, lifecycle, autorství, narození a úmrtí formulář nemění;
  klientsky podstrčená pole jsou ignorována,
- HTMX po úspěchu obnoví detail i položku seznamu bez reloadu, zobrazí
  potvrzení a nastaví detailovou URL; validační chyby a zadané hodnoty
  zůstávají ve formuláři,
- cílené testy pokrývají service rollback, permission matice, neaktivního
  actora, skrytý cíl, CSRF, metody, tampering, validaci a OOB fragment.

Oblast E je pro RC 0.1 splněna. Browser ověřil otevření formuláře z
detailu, serverovou validační chybu, platný HTMX zápis bez reloadu, potvrzení
v UI i následnou obnovu demo záznamu. Čtenář editační akci nevidí a
přímá editační URL mu vrací 403.

Vertikální řez B+C+G a navazující UI foundation jsou implementovány:

- kořenová URL zobrazuje Přehled pouze ze skutečných actor-visible dat a
  globální navigace odděluje Přehled, Osoby a jasně plánované budoucí oblasti,
- sekce Osoby čte skutečné, pro actora viditelné osoby z databáze,
- výchozí seznam i detail bezpečně vylučují archivované a měkce odstraněné
  osoby a jednotně skrývají existenci neviditelného přímého cíle,
- detail se načítá jako plná stránka i HTMX fragment a používá lokálně
  verzovaný HTMX asset,
- existuje dvousloupcový desktopový základ, mobilní vysouvací seznam,
  světlý a tmavý motiv a použitelné empty, loading a 404 stavy; výchozí je
  tmavý motiv a lokální preference se zachovává mezi návštěvami,
- desktopový i mobilní list/detail průchod včetně opakované HTMX výměny,
  výběru osoby, motivu a mobilního zavření panelu prošel reálným browserem,
- Person a navazující jména a vztahy v Django Adminu respektují stejnou
  čtecí policy a zůstávají pouze pro čtení; zápis osoby vede aplikační
  editační průchod přes doménovou službu,
- seznam a detail podle ACP-007 zobrazují pouze z viditelných zdrojů odvozené
  narození, úmrtí, životní stav, spolehlivě určitelný věk a římské pořadí ve
  viditelné kohortě; neúplná ani duplicitní data nezískávají falešnou přesnost,
- cílené automatické testy pokrývají access matice, čerstvý stav actora,
  lifecycle, přímou URL, HTMX, admin bypass a neprozrazující odvození.

Závěrečný browser průchod na desktopu 1280×720 a mobilu 390×844
ověřil list/detail, výběr osoby, actor-specific odvozené údaje, mobilní
panel bez horizontálního overflow a světlý i tmavý motiv. Sekvenční UI/UX
review hlavního agenta nenašel blocker; samostatné subagent browser review
nebylo v jeho izolovaném prostředí technicky dostupné.

Navazující browser průchod UI foundation ověřil na desktopu 1440×900 globální
navigaci, Přehled i zachovaný HTMX list/detail v sekci Osoby, na tabletu
768×900 globální drawer vedle použitelného dvousloupcového pohledu Osob a na
mobilu 390×844 samostatné globální a person-list drawery bez horizontálního
overflow. Světlý i tmavý motiv zůstaly použitelné a explicitní volba přežila
reload; zavřené drawery jsou vyřazeny z focus a accessibility toku a Escape
vrací focus na jejich ovládací prvek.

Oblasti B, C a G jsou tím pro RC 0.1 splněny. Bezpečnostní oblast F je
doložena cílenými testy a nezávislým security review bez blockeru. Historická
closure brána H tehdy prošla `manage.py check`,
`makemigrations --check --dry-run`, 1 020 automatickými testy, cílenými testy
průchodu, nezávislým QA a security review, kontrolou dokumentace, diffu,
tajemství a lokálních artefaktů.

Před zahájením RC 0.2 byl přijatý post-RC baseline 1 514/1 514 testů. Tento
údaj nenahrazuje historickou evidenci původní closure brány; popisuje stav
uzavřeného RC 0.1 po dokončení Health vertikály.

Všechna povinná acceptance kritéria A–H jsou splněna a RC 0.1 nemá otevřený
acceptance blocker. RC 0.1 je připraven
na větvi `agent/rc-0.1`; nejde o schválení produkčního nasazení, merge do
`feature/mvp` nebo `main` ani o dokončení pozdějších fází roadmapy. Další
funkční rozvoj pokračuje samostatně jako RC 0.2 na nové větvi.

ACP-009 nemění výše uvedenou finální bránu ani její důkazy. Invalidačně řízená
gate optimalizuje pouze průběžné řezy: PASS zůstává platný do změny relevantního
vstupu a kompletní release kontrola se nadále provede vždy, když ji acceptance
kontrakt vyžaduje.

## RC 0.2 – schválené person-centric řezy

RC 0.2 probíhá od 25. 11. 2026 na `agent/rc-0.2-dev`, vytvořené z `9f596f7`;
`agent/rc-0.2` s prací na nástrojích Cezar/swarm je pozastavená. První samostatně schválené řezy byly
read-only přehledy Vztahů, Bydliště, Hrobových míst a Událostí osoby ve
stávajícím person-centric shellu. Používají actor-aware selectory, podporují
full-page i HTMX režim a jednotný empty state bez existence leaku. Navazující
schválené řezy doplnily Materials prohlížení a upload, vytvoření osoby,
vyhledávání, úzké vytvoření a úpravu narození a úmrtí a úzký zápis vztahů
rodič, dítě a partner, read-only detail události a zápis dalších životních
událostí (křest, pohřeb, vzdělání, absolvování, vojenská služba, zaměstnání).
Pozdější řezy doplnily archiv a osobní Koš událostí a vztahů, adoptivní,
nevlastní a pěstounské rodiče a poručenství. Prosincové řezy 2026
přidaly sňatek, rozvod a jinou událost, správu účastníků, manželství a
kmotrovství odvozené z událostí, sourozenecké vazby, rodinné přátelství a jinou
vazbu (body 236 až 249 v dokumentu 06). Stěhování se nenabízí.

Tento milestone sám nepovoluje další Relationship, Residence, GraveSite ani
PersonGraveSite write/lifecycle UI, obecný Event detail nebo obecné Event a
participant write/lifecycle UI, Place management ani obecné Materials UI.
Každý další funkční řez vyžaduje samostatné explicitní schválení.

## M3 – Materials a bezpečné soubory

Návrhový řez **M3.0 – Návrh Materials/File Storage architektury** určil
bezpečnostní směr. Implementační řez **M3.1 – Vault a vlastnictví příloh** nyní
zavádí Vault, povinné vlastnictví každého Attachmentu, privacy stav oddělený od
`access_level`, bezpečný textový fallback a databázový lifecycle invariant.
Autoritativní dlouhodobý kontrakt je ACP-012.

Původně uvažovaný pracovní M3.2 mezikrok pro legacy ownership byl zrušen:
vývojová databáze se bezpečně znovu vytvořila ze seedu. Označení M3.2 je nyní
výslovně přiděleno schválenému řezu **M3.2 – Chráněné storage a bezpečný
upload**. Ten implementuje privátní Vault-aware filesystem a server-side upload
PDF/JPEG/PNG do 25 MiB s opaque klíčem, SHA-256, přechodem
`pending -> available` a kompenzačním cleanupem.

Řez **M3.3 – Soukromé přílohy: žádosti a granty přístupu** implementuje
historické request/grant modely, request/approve/deny/revoke use-cases,
owner-or-active-grant private policy a bezpečný redigovaný placeholder. Staff,
superuser ani obecná permission nejsou private bypass a grant nenahrazuje
target/link/access/lifecycle/FileStatus policy. Download/doručení, HTTP/UI,
Materials Koš, lifecycle delete/cancel/revoke orchestrace, reconciliation a
šifrování zůstávají samostatnými budoucími capability.

Řez **M3.4 – Kontextové doručení příloh** přidává dvě serverově autorizované
GET cesty pro otevření a stažení. URL vždy nese podporovaný typ a ID kontextu a
ID explicitní vazby; neexistuje obecné doručení podle Attachment ID, filename
nebo storage key. Doručení znovu vynutí target/link/Attachment access a
lifecycle, `FileStatus.AVAILABLE` a private owner/grant policy, poté otevře blob
výhradně přes chráněnou Vault-aware storage. Neplatná či změněná URL,
neautorizovaný actor a fyzicky nedostupný blob končí stejnou 404 bez úniku
metadat. Podporované jsou kontexty osoby, události, zdravotního záznamu,
vztahu, bydliště a hrobového místa; obecný `PlaceAttachment` zůstává
fail-closed. Produktové Materials UI, lifecycle orchestrace, audit downloadu,
reconciliation a šifrování nejsou součástí řezu.
DEBUG-only `bootstrap_attachment_delivery` používá existující upload a person
link služby k vytvoření jednoho skutečného lokálního blobu a vypíše bezpečné
kontextové URL pro ruční ověření bez storage key nebo hesla. Nejde o Materials
UI ani produkční seed. Stabilní diff prošel 1 681/1 681 testů, Django system
checkem a nezávislým QA, security a dokumentačním/HTTP review.

Řez **M3.5a – Uživatelské rozhraní pro prohlížení příloh** aktivuje read-only
kartu Materiály v detailu osoby ve full-page i HTMX režimu. Seznam používá
stávající actor-aware person attachment selector, takže do HTML vydá pouze
dostupné vazby a jejich oprávněná metadata. Otevření a stažení vede výhradně na
kontextové M3.4 URL s typem `person`, ID osoby a ID vazby; fyzický blob ani
storage cesta se z UI nezpřístupňují. Prázdný a pouze skrytý seznam používají
stejný bezpečný stav. Upload, propojování, editace, mazání, grant management,
náhledy, galerie a obecné Materials management UI zůstávají plánované.

Řez **M3.5b – Nahrávání a připojování příloh k osobě** přidává oprávněnému
actorovi formulář přímo z karty Materiály. Server z čerstvého stavu vyžaduje
aktivního uživatele s `people.change_person`, běžně viditelnou aktivní osobu,
vlastní Vault a požadovanou access úroveň v rozsahu existující policy. Úzký
`upload_person_attachment()` ukládá název, popis a shodný access přílohy i vazby;
upload a person link uzavírá v jedné DB transakci a při pozdějším selhání
best-effort odstraní pouze nový blob přes chráněné Storage API. Full-page i HTMX
tok po úspěchu zobrazí novou položku s M3.4 open/download akcemi. Privacy/grant
management, připojení existující přílohy, editace, lifecycle, obecná reconciliace
a obecné Materials management UI zůstávají mimo řez.

Cílená závěrečná regrese M3.5b prošla 68/68 testy a Django system checkem.
Reálný browser smoke ověřil skrytou akci a 403 pro anonymního uživatele,
oprávněný formulář a jeho chybu bez souboru, následné zobrazení položky a M3.4
open/download odpovědi 200. Dostupný in-app browser nepodporuje automatizaci
nativního file chooseru, takže fyzický multipart POST z browseru zůstává
nahrazen cíleným HTTP/HTMX integračním testem; nejde o produktové omezení
formuláře, ale o známé omezení této validační relace.

Navazující řez **UI vytváření osoby** zpřístupňuje v person-centric shellu akci
**+ Přidat osobu** uživateli s `people.add_person`. Nová datová migrace přiděluje
toto standardní Django oprávnění skupině Editor; Čtenář ani Správce je tímto
řezem automaticky nezískávají a zvýšené obsahové permission se nemění. Formulář
zapisuje přes existující `create_person()`, vyžaduje alespoň jméno nebo příjmení
a omezuje access na centrální policy aktuálního aktivního actora. HTMX úspěch
vybere nový detail a obnoví celý seznam bez reloadu. Narození, úmrtí, vztahy,
přílohy, životopis, ověření a lifecycle zůstávají mimo formulář; nevzniká nový
model, obecný permission framework ani ACP.

Cílené permission/create testy prošly 29/29 a přímo dotčená regrese person
shellu, editace, odvozených údajů a autentizačního zobrazení 101/101. Django
system check i kontrola migračního driftu jsou čisté. Izolovaný reálný browser
smoke ověřil běžného člena skupiny Editor bez individuální permission v toku
seznam → formulář → HTMX uložení → vybraný detail a aktualizovaný seznam;
přímý browser POST Čtenáře skončil 403.

Navazující úzký řez **narození a úmrtí osoby** přidává samostatné vytvoření a
úpravu těchto dvou systémových Event typů. Vytvoření vyžaduje
`events.add_event`, úprava `events.change_event`; datová migrace přiděluje obě
existující permissions pouze skupině Editor. Actor-aware use-cases z čerstvého
databázového stavu chrání osobu, událost, současný i navržený access, místo a
všechny participanty. Typ a hlavní role zůstávají pevné, ostatní participanti
se zachovají a zápis deleguje na existující atomické agregátní služby. Obecný
Event detail, ostatní typy, participant management, lifecycle a Materials
událostí nejsou součástí řezu.

## Fáze 4 – Interaktivní prototyp — implementovaný základ, širší obsah částečný

**Dokončeno:**

- layout nad skutečnými Django views a šablonami,
- skutečný actor-aware seznam a detail osob,
- přepínání detailu a kontextových karet pomocí HTMX i full-page režimu,
- základ person-centric záložek, responzivní shell a světlý i tmavý motiv,
- formuláře a uživatelské průchody vytvoření a editace osoby a kompletní Health
  vertikály,
- karta Vztahy ve full-page i HTMX režimu se zápisem rodičů, dětí,
  partnerů, poručenství, sourozenců, přátel a jiných vazeb a s manželstvím a
  kmotrovstvím odvozeným z událostí,
- karta Bydliště ve full-page i HTMX režimu se zápisem, archivem a Košem,
- karta Hrobová místa ve full-page i HTMX režimu se zápisem, archivem a Košem
  vazeb a úpravou společného hrobu,
- karta Události ve full-page i HTMX režimu s úzkým vytvořením a úpravou
  narození a úmrtí, dalších životních událostí, sňatku a rozvodu, detail
  události se správou účastníků a archivace s obnovou událostí osoby (samostatný
  Archiv), karta Vztahy s archivací a obnovou těchto vazeb
  a osobní Koš smazaných událostí, vazeb osob, bydlišť, vazeb na hrob a
  zdravotních záznamů s obnovou, trvalým smazáním a
  vysypáním (Koš osob, příloh a zdrojů zůstává plánovaný),
- sekce Místa v hlavní navigaci: seznam s hledáním, detail, vytvoření,
  úprava, archiv a obnova,
- karta Materiály osoby s prohlížením, otevřením, stažením a oprávněným uploadem
  nové přílohy přímo k osobě,
- testy použitelnosti a browser smoke pro implementované průchody.

**Plánováno:**

- připojování již existujících příloh, editace, lifecycle a management grantů,
- další uživatelské průchody Materials.

Fáze proto není prohlášena za kompletní v celém původně zamýšleném rozsahu,
přestože její UI základ je skutečně používán.

## Fáze 5 – MVP — částečně dokončeno

**Dokončeno:**

- přihlášení, odhlášení, základní role a centrální access policy,
- skutečný seznam, detail a omezená editace osoby,
- actor-aware vyhledávání osob a alternativních jmen s HTMX našeptávačem,
  filtrem existující kategorie a šesti stabilními volbami řazení včetně
  viditelného odvozeného narození,
- bezpečná prezentace narození, úmrtí, věku a životního stavu z událostí,
- karta Vztahy se zápisem všech nabízených vazeb, s odvozeným manželstvím a
  kmotrovstvím, s archivem a Košem,
- karta Události se zápisem životních událostí osoby (narození, úmrtí, křest,
  pohřeb, vzdělání, absolvování, vojenská služba, zaměstnání, sňatek,
  rozvod, jiná událost), s detailem, správou účastníků, archivem a Košem,
- sekce Místa se zápisem, hierarchií a archivem,
- karta Bydliště se zápisem, archivem a Košem,
- karta Hrobová místa se zápisem vazeb i společného hrobu, s archivem a Košem
  vazeb; pohřeb a hrob se nepropojují (bod 233 v dokumentu 06).

**Částečně dokončeno:**

- vztahy a události nemají Materials UI,
- bydliště a hrobová místa nemají Materials UI; hrobové místo nemá samostatný
  detail,
- fotografie mají metadata, explicitní přílohovou infrastrukturu a backendové
  doručení, nikoli produktové zobrazení nebo galerii.

**Plánováno:**

- širší globální vyhledávání mimo person-centric seznam a lifecycle filtr
  archivovaných osob,
- Materials UI vztahů, událostí, bydlišť a hrobových míst,
- auditní historie změn.

## Fáze 6 – První použitelná verze — dílčí doménové vertikály

**Dokončeno:**

- kompletní Health vertikála: list, detail, create/update, archiv/obnova,
  soft-delete/Koš/obnova odstraněného a bezpečná metadata příloh a zdrojů,
- vztahy mají modely, služby, actor-aware čtení a person-centric UI se
  zápisem, archivem a Košem,
- místa mají vlastní sekci se zápisem a archivem,
- bydliště a vazby na hrob mají person-centric UI se zápisem, archivem a
  Košem,
- životní události osoby mají person-centric UI se zápisem, detailem, archivem
  a Košem,
- osoba má actor-aware serverový PDF/A4 export základních údajů a již
  implementovaných bezpečných person-centric přehledů.

**Backendově připraveno, UI plánováno:**

- Materials mají metadata, zdroje, explicitní vazby, služby a kontextové
  selectory; produktové management UI neexistuje a Health detail zobrazuje
  pouze bezpečná read-only metadata.

**Plánováno nebo odloženo:**

- produktové Materials UI a lifecycle orchestrace příloh,
- správa a lifecycle UI dokumentů a zdrojů,
- rodokmen, časová osa a další produktové exportní formáty,
- auditní historie a její UI.

**Příprava provozu:** produkční režim, kontrola běhu a změna vlastního hesla
jsou hotové (body 250 až 253 v dokumentu 06), stejně jako záloha a obnova
z příkazové řádky a stránka Zálohy (body 254 až 259), šifrování záloh (body 262 a 263)
a soubory pro Docker s návodem (dokument 13). Zbývá samotné nasazení, které
provede majitel, a zkouška obnovy na Funboxu.

**Nové rozhraní (leden 2027, body 264 až 271):** šest řezů podle schváleného
zadání je hotových: datum v jednom poli a otevřené období,
základ vzhledu, karta osoby na jedné stránce, boční panel pro zápis,
rychlé přidání rodiny a výchozí číselníky příloh.
Rodokmen, zmenšeniny fotografií a správa příloh přijdou samostatně.

## Fáze 7 – Testování v rodině

- ověření s méně technickými uživateli,
- kontrola formulářů,
- kontrola čitelnosti,
- kontrola oprávnění,
- kontrola zálohování,
- úpravy podle používání.

## Fáze 8 – Budoucí rozšíření

- import/export GEDCOM,
- mapa míst,
- pokročilý rodokmen,
- návrhy duplicit,
- veřejné sdílení vybraných částí,
- pokročilé vyhledávání,
- univerzální model tvrzení,
- automatizované zpracování dokumentů.
