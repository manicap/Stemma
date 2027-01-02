# Rozhodnutí a otevřené otázky

**Dokument:** 06  
**Verze:** 1.32
**Stav:** průběžně doplňovaný dokument  
**Datum revize:** 2. 1. 2027

## 1. Přijatá rozhodnutí

Rozhodnutí 1–70 z verze 0.5 zůstávají v platnosti.

### Databázová etapa

71. Logický databázový návrh je uzavřen jako schválený pracovní základ.
72. Pohlaví osoby má hodnoty muž, žena a neznámé.
73. Hlavní jméno a příjmení zůstávají přímo na osobě; další, historická a alternativní jména se ukládají samostatně.
74. Neúplné a nejisté datum používá společný strukturovaný model bez falešných hodnot typu 1. 1. daného roku.
75. Technický řadicí bod data se může ukládat jako automaticky odvozená hodnota kvůli indexům a řazení.
76. Typy událostí a role účastníků jsou spravovatelné číselníky. `AllowedEventRole` konfiguruje pro jedinečnou dvojici typu a role minimální a maximální počet, pořadí, aktivitu a systémový příznak. Neomezené maximum se ukládá jako `NULL`; manželský partner používá jedinou genderově neutrální roli `spouse`.
77. Událost může být propojena s více přílohami, například se snímkem matriky, a s více zdroji.
78. Příčina a okolnosti úmrtí se ukládají ve specializovaném detailu události úmrtí.
79. Jedna osoba smí mít nejvýše jednu aktivní událost narození a jednu aktivní událost úmrtí prostřednictvím systémové role účastníka.
80. Symetrické vazby se ukládají v normalizovaném pořadí; směrové vazby zachovávají význam osob A a B.
81. Biologické sourozenectví se primárně odvozuje ze společných biologických rodičů a běžně se neukládá.
82. Genealogicky nemožné vazby jsou tvrdé chyby; nepravděpodobné nebo rozporné údaje vyvolávají varování.
83. Místo je znovu použitelný objekt; detailní adresa může zůstat u konkrétního bydliště nebo události.
84. Bydliště, pohřební událost a hrobové místo jsou rozdílné skutečnosti.
85. Jedna osoba může být spojena s více hrobovými nebo pamětními místy a jedno hrobové místo s více osobami.
86. Přílohy a zdroje používají explicitní spojovací tabulky, nikoli generické Django vztahy.
87. Hlavní fotografie osoby je role spojení Osoba–Příloha; osoba nemá druhý přímý odkaz na soubor.
88. Zdroj a příloha jsou rozdílné objekty: zdroj popisuje původ informace, příloha konkrétní digitální soubor.
89. Zdroje se v první verzi vážou ke strukturovaným záznamům, nikoli univerzálně ke každému poli.
90. Zdravotní záznam je samostatná entita a zdravotní skutečnost se neukládá současně jako obecná událost.
91. Významný zdravotní záznam se může zobrazit v obecné časové ose bez vytvoření kopie.
92. Přístupová úroveň je pevný výčet: veřejné, pouze přihlášení, omezené, pouze správce.
93. Základní role se realizují prostřednictvím Django Groups a konkrétní oprávnění prostřednictvím Django Permissions.
94. Hlavní entity rozlišují archivaci a měkké odstranění; číselníky používají aktivitu a systémový příznak.
95. Audit eviduje jednu operaci a její jednotlivé změny polí.
96. Audit používá generickou identifikaci typu a ID objektu; obchodní vazby nadále používají skutečné cizí klíče.
97. Významné zápisy se provádějí prostřednictvím transakčních doménových služeb, nikoli sérií přímých volání `save()` ve views.
98. Složitější čtecí dotazy a optimalizace se soustředí v selektorech.
99. Django projekt bude rozdělen na aplikace `accounts`, `common`, `people`, `places`, `events`, `materials`, `health` a `audit`.
100. Vlastní uživatelský model vznikne v první migraci; volitelné propojení účtu s osobou až v pozdější migraci.
101. Databázová etapa neodhalila potřebu nového ACP.
102. Databázový návrh je připraven k implementaci Django modelů, migrací a testů integrity.

### Zahájení implementace MVP

103. Podporovaným základem implementace je Python 3.14 a Django 5.2 LTS.
104. Milník M0 byl ověřen s Pythonem 3.14.6, Django 5.2.16 a SQLite 3.50.4.
105. Vývojové prostředí používá standardní `venv` a `pip`; přímé závislosti se evidují v `requirements.txt`.
106. Konfigurační balíček Django projektu se jmenuje `config` a doménové aplikace jsou umístěny přímo v kořeni repozitáře.
107. Vlastní uživatelský model `accounts.User` založený na `AbstractUser` vznikl v migraci `accounts.0001_initial` před prvním provozním použitím databáze.
108. Lokální `SECRET_KEY`, `DEBUG` a `ALLOWED_HOSTS` jsou uloženy v ignorovaném souboru `config/settings_local.py`; v repozitáři je pouze vzor.
109. Implementace MVP probíhá ve větvi `feature/mvp`.
110. Dokončení M0 nevyžaduje nové ACP; jde o realizaci a konkretizaci ACP-001, ACP-004 a schváleného databázového návrhu.
111. Aplikace `common` je společným technickým základem a nevlastní obchodní entity.
112. V M1 bylo implementováno pět aktuálně potřebných pevných výčtů: pohlaví, přístupová úroveň, stav ověření, přesnost data a kvalifikátor data; další systémové výčty vzniknou v příslušných doménových milnících.
113. Společná pole poskytují abstraktní modely `TimestampedModel`, `AuthoredModel`, `AccessControlledModel`, `VerifiableModel`, `LifecycleModel`, `PartialDateModel` a `LookupModel`.
114. Neúplné datum se validuje společnou čistou logikou; historické části data zůstávají zdrojem pravdy a `sort_date` a `sort_date_end` jsou pouze automaticky odvozené technické meze.
115. Přímé `save()` nevolá `full_clean()`; validaci zajišťují formuláře, explicitní `full_clean()` nebo doménové služby, zatímco uložení pouze přepočítá technické řadicí hodnoty.
116. Milník M1 je dokončen bez nové projektové migrace a bez potřeby nového ACP. Následujícím krokem je M2 – jádro Osoba, Místo, Událost a Vazba.
117. `EventType.default_access_level` a `EventType.default_show_in_overview` jsou snapshotové návrhy pro novou událost. Doménová služba je při založení zkopíruje, pokud uživatel neuvede vlastní hodnotu; změna typu ani jeho defaultů existující `Event` zpětně nepřepisuje. Model, `clean()` ani `save()` tuto automatizaci neprovádějí. Implementační stav služby doplňuje rozhodnutí 148.
118. `EventParticipant` je minimalistický spojovací model bez common mixinů a s jedinečnou trojicí událost, osoba a role. Aktuální `AllowedEventRole`, aktivita role a minimální či maximální počty se kontrolují při vytvoření nebo změně účasti v transakční doménové službě; model je dynamicky nekontroluje a změna konfigurace sama zpětně nezneplatňuje historické účasti. Implementační stav služby doplňují rozhodnutí 119 a 148.
119. Účastníci jedné události se mění atomickou náhradou celé sady pomocí `replace_event_participants()`. Aktivita a povolenost rolí, duplicity a `max_count` se kontrolují při každé změně; `min_count` pouze při `require_complete=True`. Nová výsledná sada se striktně ověřuje proti aktuální konfiguraci bez grandfatheringu, ale samotná změna konfigurace existující historické účasti automaticky nemění ani nemaže.
120. `RelationshipType` je uživatelsky rozšiřitelný číselník odvozený pouze z `LookupModel`; kategorie vztahů jsou pevný doménový výčet. Uložený směr A → B popisuje osobu B podle jejího genderu a opačný směr osobu A podle jejího genderu. Symetrický typ vyžaduje shodu všech genderových názvů obou směrů. `supports_date_range` pouze povoluje přesnost `RANGE` budoucí konkrétní vazby a `is_derivable` samo nic neodvozuje. V první sadě čtrnácti systémových typů je odvoditelné pouze biologické sourozenectví. Konkrétní `Relationship`, normalizace dvojice osob a algoritmus odvození vzniknou v dalších krocích M2.5. Tato konkretizace nevyžaduje nové ACP.
121. Jeden `Relationship` představuje jedno souvislé období vztahu a používá úplný `PartialDateModel`. Stejné osoby mohou mít více období stejného typu. U symetrického typu je kanonické pořadí podle PK `person_a_id < person_b_id`; model je pouze validuje a budoucí služba bude vstup normalizovat. Vztah osoby k sobě zakazuje model i databáze. Aktivní unikátnost znamená `deleted_at IS NULL`: archivovaný záznam zůstává součástí unikátnosti, měkce odstraněný nikoli. Zvláštní podmíněné constrainty rozlišují neznámý a známý čas. Odvoditelný typ lze explicitně uložit. M2.5b neřeší grafové cykly, překryvy období ani automatické vztahy z událostí a nevyžaduje nové ACP.
122. Veřejné vytvoření a změnu jednotlivého `Relationship` zajišťují `create_relationship()` a `update_relationship()` v `people/services.py` nad frozen dataclass `RelationshipInput`. Služba používá aktuální databázový stav, `transaction.atomic()`, při update `select_for_update()`, normalizaci symetrických osob podle PK a `full_clean()`. Create může nastavit `created_by`, update autora ani lifecycle pole nemění. Neaktivní typ nelze použít pro nový vztah ani na něj přejít; stávající neaktivní typ lze zachovat. Archivovaný vztah lze upravit, měkce odstraněný nikoli. Potvrzený souběžný konflikt se převádí na `duplicate_relationship`, ostatní `IntegrityError` se nemaskují. M2.5c nevytváří migraci ani nové ACP a neřeší cykly, překryvy či odvozování vztahů.
123. Rodičovský graf M2.5d tvoří společně kódy `biological_parent`, `adoptive_parent`, `step_parent` a `foster_parent`; `guardian` patří do péče a poručenství a do grafu nevstupuje. Hrana vede od `person_a` k `person_b`. Zahrnují se všechny vztahy s `deleted_at IS NULL` bez ohledu na archivaci, aktivitu typu a časové vymezení. Navrhovaná hrana A → B je neplatná pouze při existující cestě B → A. Update vylučuje vlastní řádek a validuje výsledný stav, takže může starší cyklus odstranit a nesouvisející nekonzistence jinde změnu neblokuje. Chyba používá `person_b` a kód `relationship_parent_cycle`. Kontrola je transakční servisní pravidlo bez modelové změny, migrace nebo nového ACP; zámky SQLite ani běžné řádkové zámky neposkytují absolutní ochranu proti všem souběžným phantom scénářům.
124. `get_biological_siblings(*, person)` v `people/selectors.py` odvozuje lazy `QuerySet[Person]` pouze z měkce neodstraněných vztahů `biological_parent` ke společnému rodiči; jeden společný rodič stačí a plní či poloviční sourozenci se nerozlišují. Archivace, aktivita typu ani čas rodičovského vztahu se neposuzují. Archivovaná výsledná osoba se zahrne, měkce odstraněná nikoli; vstup může být archivovaný i měkce odstraněný, ale musí mít existující řádek, jinak vznikne `person_unsaved`. Explicitní sourozenecké vztahy se neslučují. Selector nic nezapisuje, zachovává pořadí `Person` a neřeší oprávnění; vyšší aplikační vrstva musí před zveřejněním výsledku vynutit `access_level` a viditelnost. M2.5e nemění modely, migrace ani ACP.
125. `get_sibling_overview(*, person)` vrací tuple frozen slotted položek `SiblingOverviewItem(person, relationship_codes)` a seskupuje každou osobu podle PK. Zachovává všechny důvody v pořadí `biological`, `sibling`, `adoptive_sibling`, `step_sibling`, `social_sibling`; první kód je odvozený, ostatní jsou explicitní typy vztahů vyhodnocené na obou stranách. Zahrnují se měkce neodstraněné vztahy bez ohledu na archivaci, aktivitu typu a čas a měkce neodstraněné výsledné osoby bez ohledu na archivaci. Výsledek se řadí podle příjmení, jména a PK a vzniká třemi konstantními dotazy bez N+1. Selector nic neukládá ani neřeší oprávnění; vyšší vrstva musí filtrovat osoby i explicitní důvody. M2.5f nemění modely, migrace ani ACP.
126. `get_relationship_overview(*, person)` poskytuje celkový permissionless read model vztahů osoby jako tuple frozen slotted položek `RelationshipOverviewItem(person, reasons)`. Každý `RelationshipOverviewReason(category, relationship_code, label, relationship_ids, is_derived)` zachovává vlastní kategorii, směrový genderovaný název a provenance všech sloučených explicitních období. Biologický sourozenec používá kód `biological`, genderovaný český název, prázdná ID a příznak odvození. Přehled zahrnuje všechny systémové i uživatelské typy, seskupuje podle druhé osoby, používá stabilní pořadí kategorií, důvodů a osob a konstantní pětidotazový profil bez N+1. Zahrnuje měkce neodstraněné vztahy bez ohledu na archivaci, aktivitu typu a čas a vylučuje měkce odstraněné výsledné osoby. Selector nic nezapisuje ani neřeší oprávnění; vyšší vrstva musí filtrovat osoby, explicitní vztahy podle `relationship_ids` i biologicky odvozený důvod. M2.5g nemění modely, systémová data, migrace ani ACP.
127. Permission základ M2.5h-1 určuje přesný význam čtyř `AccessLevel` a zavádí obecný helper `can_view_access_level(*, actor, access_level)`. `public` vidí každý, `authenticated` pouze aktivní existující přihlášený uživatel, `restricted` vyžaduje `accounts.view_restricted_content` a `admin_only` `accounts.view_admin_only_content`; aktivní superuser má plný přístup a `is_staff` sám nestačí. Neaktivní actor se posuzuje jako anonymní. Model `Person` deklaruje `people.view_archived_person` a `people.view_deleted_person`. Datová migrace vytváří skupiny Čtenář, Editor a Správce; pouze Správce získává všechna čtyři nová zvýšená oprávnění, nikoli ostatní modelová práva nebo uživatelské příznaky. M2.5h-1 nemění pole modelů ani neimplementuje autorizovaný přehled vztahů; ten následuje v M2.5h-2. Konkretizace používá schválené Django Groups a Permissions a nevyžaduje ACP.
128. `get_visible_relationship_overview(*, person, actor)` je autorizovaná čtecí vrstva nad nezměněným permissionless M2.5g. Ověřuje aktuálního actora a vstupní osobu, kombinuje `access_level` s lifecycle oprávněními, tiše odstraňuje neviditelné výsledné osoby a z explicitních důvodů zachovává pouze viditelná měkce neodstraněná `relationship_ids`. Biologický důvod vyžaduje kompletní viditelnou cestu přes jednoho stejného společného rodiče a dvě orientované hrany `biological_parent`; měkce odstraněný rodič ani hrana se nepoužijí. Pořadí a frozen read model M2.5g se nemění, dotazy jsou dávkové bez N+1 a krok nic nezapisuje, nemění modely, systémová data ani migrace a nevyžaduje ACP.
129. Blok M2.6 začíná rozšiřitelným číselníkem `places.ResidenceType`, který přímo dědí z `LookupModel` a nepřidává vlastní pole. Systémové kódy jsou `primary_residence`, `temporary_residence`, `official_residence`, `institutional_residence` a `other`; uživatelské typy jsou povolené. Hlavní bydliště znamená faktické obvyklé bydliště, úřední bydliště administrativně evidovanou adresu a kódy `permanent` ani `permanent_residence` se nepoužívají. Při kolizi systémového kódu s uživatelským záznamem datová migrace selže před prvním zápisem; reverse odstraní pouze schválené kódy, které jsou stále systémové. M2.6a používá oddělené migrace `places.0003` a `places.0004`, neimplementuje `Residence` a nevyžaduje ACP.
130. Jeden `places.Residence` představuje jeden souvislý pobyt povinné osoby a povinného uživatelsky rozšiřitelného typu. Volitelné strukturované místo a textový detail `address_text` délky 500 lze použít samostatně i současně, ale alespoň jedna lokalizace musí být neprázdná. Všechny tři vazby používají `PROTECT`. Historický čas poskytuje úplný `PartialDateModel`; lifecycle časy jej nenahrazují. Model dále dědí timestamp, access, verification a author metadata, toleruje neaktivní typ, nemá vlastní unikátnost ani dodatečné indexy a řadí podle osoby, technických mezí data, pořadí typu a PK. M2.6b vytváří pouze strukturální `places.0005_residence`; služby, selectory a oprávněné čtení následují později a konkretizace nevyžaduje ACP.
131. Veřejné zápisové API bydlišť tvoří frozen slotted úplný snapshot `ResidenceInput` a keyword-only služby `create_residence()` a `update_residence()` v `places/services.py`. Update může opravit osobu, typ i místo, ale nemění `created_by` ani lifecycle. Služby načítají čerstvý databázový stav všech FK, textová pole stripují, používají `transaction.atomic()`, `full_clean()` před `save()` a při update `select_for_update()` nad Residence. Nový záznam ani přechod nesmí použít neaktivní typ, stejný neaktivní typ lze zachovat. Archivovaný Residence lze upravit, měkce odstraněný nikoli; lifecycle existující osoby a místa se na této permissionless zápisové vrstvě nefiltruje. Služba nededuplikuje ani nemapuje obecný `IntegrityError`. M2.6c nemění model, migrace nebo permission policy, neimplementuje selectory a nevyžaduje ACP.
132. Permissionless `get_person_residences(*, person)` v `places/selectors.py` vrací lazy `QuerySet[Residence]` úplné historie jedné existující osoby. Zahrnuje archivované, neveřejné, historické a budoucí Residence i neaktivní nebo uživatelské typy, ale vylučuje `deleted_at IS NOT NULL`. Vstupní osoba může být archivovaná i měkce odstraněná; neuložená nebo fyzicky chybějící používá `person_unsaved`. Výsledek se bez zvláštního NULL pravidla řadí podle `sort_date`, `sort_date_end`, pořadí a názvu typu a PK. `select_related()` pro osobu, typ, místo a autora drží profil na jednom validačním `exists()` a jednom lazy SELECT bez N+1. Selector neřeší access ani permissions a nesmí být přímo veřejně použit; autorizovaná vrstva následuje v M2.6e. M2.6d nemění modely, služby, migrace ani ACP.
133. `get_visible_person_residences(*, person, actor)` je autorizovaná lazy `QuerySet[Residence]` vrstva nad nezměněným M2.6d. Přes centrální `can_view_access_level()` ověřuje aktuálního actora a podle čerstvého databázového stavu vstupní osoby kombinuje její `access_level` s `people.view_archived_person` a `people.view_deleted_person`; neviditelný vstup odmítá obecnou `PermissionDenied`. Výsledek databázově filtruje pouze podle povolených `AccessLevel`, zachovává archivované a vylučuje měkce odstraněné Residence, nezavádí vlastní Residence lifecycle permission ani policy pro Place a nemění typ, ověření či historickou platnost. Zachovává řazení, `select_related()`, lazy vyhodnocení a konstantní dotazový profil bez N+1. M2.6e nic nezapisuje, nemění modely, služby, systémová data ani migrace a nevyžaduje ACP.
134. M2.7a potvrzuje budoucí modely `GraveSite` a `PersonGraveSite`, ale implementuje jen pevný `GraveSiteStatus(existing, destroyed, unknown)` a rozšiřitelné přímé `LookupModel` katalogy `GraveSiteType` a `PersonGraveSiteRole`. Typy jsou `grave`, `tomb`, `urn_site`, `ossuary`, `scattering_place`, `memorial`, `cenotaph`, `other`; role `buried`, `urn_placed`, `ashes_scattered`, `commemorated`, `remains_relocated_from`, `remains_relocated_to`, `other`. Kenotaf je typ objektu a `commemorated` role osoby. Přemístění není status a směrové role zatím nejsou automaticky párovány. Fyzický status je nezávislý na `VerificationStatus` i `LifecycleModel`; `destroyed` samo nemění archivaci, soft delete ani ověření. Strukturální migrace `places.0006_grave_site_lookups` a datová `places.0007_initial_grave_site_lookups` používají společnou předzápisovou kontrolu kolizí obou katalogů a bezpečný reverse. Hlavní objekt ani vazba, služby, selectory a permissions nevznikají a konkretizace nevyžaduje ACP.
135. Jeden `places.GraveSite` představuje konkrétní hrobové, pohřební nebo pamětní místo odlišné od obecného `Place`, události a budoucí vazby `PersonGraveSite`. Dědí timestamp, access, verification, author a lifecycle metadata, ale nikoli `PartialDateModel`. Má povinný chráněný typ, fyzický status s defaultem `unknown`, volitelný chráněný `Place`, textovou lokalitu, název hřbitova, oddíl, řadu, číslo, nápis, přesné souřadnice a poznámku. Alespoň jedna lokalizace musí být přítomna; souřadnice tvoří úplnou dvojici v zeměpisných mezích. Textová i strukturovaná lokalizace se mohou kombinovat. Model neomezuje neaktivní nebo uživatelský typ, nemá unikátnost, deduplikaci ani explicitní index a řadí podle hřbitova, oddílu, řady, čísla a PK. Status, ověření a lifecycle jsou nezávislé. Strukturální migrace `places.0008_gravesite` obsahuje legitimní swappable dependency na User; `PersonGraveSite`, služby, selectory a permissions následují později a M2.7b nevyžaduje ACP.
136. Jeden `places.PersonGraveSite` je explicitní samostatné tvrzení o povinné osobě, povinném hrobovém místě a povinné rozšiřitelné roli. Všechny tři FK používají `PROTECT` a reverzní relace `grave_site_links`, `person_links` a `person_grave_site_links`. Vazba dědí timestamp, access, verification, author a lifecycle metadata, ale nikoli `PartialDateModel`; pohřeb, rozptyl a přesun se datují jako události. Model dovoluje neaktivní i uživatelskou roli, různé role stejné osoby u stejného místa i více shodných tvrzení. Nemá unikátnost, deduplikaci, explicitní index ani validační matici role a typu a řadí podle osoby, místa, pořadí a názvu role a PK. Strukturální migrace `places.0009_persongravesite` závisí na `places.0008_gravesite`, aktuální migraci Person a swappable User; služby, selectory, autorizované čtení, události a automatické párování přesunových rolí následují později a M2.7c nevyžaduje ACP.
137. M2.7d-1 zavádí frozen slotted úplný snapshot `GraveSiteInput` a keyword-only `create_grave_site()` a `update_grave_site()` v `places/services.py`. Služby v `transaction.atomic()` načítají čerstvý `GraveSiteType`, volitelný `Place`, při create volitelného autora a při update zamčený aktuální `GraveSite`, texty stripují a volají `full_clean()` před `save()`. Create odmítá neaktivní typ; update dovoluje zachovat stejný neaktivní typ, přejít na aktivní a změnit nebo odebrat `Place` a souřadnice, ale odmítá jiný neaktivní typ a měkce odstraněný záznam. Archivovaný `GraveSite` lze upravit a archivovaný nebo měkce odstraněný `Place` použít. Update zachovává čerstvé autorství a lifecycle metadata. Služba nededuplikuje, nemapuje obecný `IntegrityError`, nemění modely ani migrace; služby `PersonGraveSite`, selectory a autorizované čtení následují později a krok nevyžaduje ACP.
138. M2.7d-2 zavádí frozen slotted úplný snapshot `PersonGraveSiteInput` a keyword-only `create_person_grave_site()` a `update_person_grave_site()` v `places/services.py`. Update může opravit osobu, hrobové místo i roli. Služby v `transaction.atomic()` načítají čerstvé FK a autora, při update zamykají aktuální vazbu, stripují poznámku a volají `full_clean()` před `save()`. Create odmítá neaktivní roli; update dovoluje stejnou neaktivní roli nebo přechod na aktivní, ale ne jinou neaktivní. Archivovanou vazbu lze upravit, měkce odstraněnou nikoli; archivovaná nebo měkce odstraněná osoba a `GraveSite` i libovolný fyzický status místa jsou přípustné. Update zachovává čerstvé autorství a lifecycle. Služby nekontrolují kompatibilitu typu s rolí, nepárují přesuny, nededuplikují ani nemapují obecný `IntegrityError`; nevzniká migrace, selector, autorizované čtení ani ACP.
139. Permissionless `get_grave_sites()` v `places/selectors.py` je bezparametrový lazy `QuerySet[GraveSite]` úplného interního katalogu s jediným filtrem `deleted_at IS NULL`. Zahrnuje archivované, zaniklé, neveřejné, neověřené i historicky nevalidní záznamy a aktivní, neaktivní, systémové i uživatelské typy. Zachovává modelové řazení podle hřbitova, oddílu, řady, čísla a PK a přes `select_related()` pro typ, `Place` a autora používá jeden konstantní SELECT bez N+1. Neřeší actor, permissions, status, ověření ani vazby osob, nic neprefetchuje a nic nezapisuje; nesmí být přímo veřejným výstupem. Krok nemění modely ani migrace, selectory `PersonGraveSite` a autorizovaná vrstva následují později a nevyžaduje ACP.
140. M2.7e-2 zavádí permissionless `get_person_grave_site_links(*, person)` a `get_grave_site_person_links(*, grave_site)` vracející lazy `QuerySet[PersonGraveSite]`. Vstup musí mít PK a existující řádek; jinak se použije `person_unsaved` nebo `grave_site_unsaved`, zatímco archivace, měkké odstranění a status existujícího vstupu se nefiltrují. Oba selectory vylučují pouze vazby s `deleted_at IS NOT NULL`; zahrnují archivované vazby, archivované či měkce odstraněné protistrany, všechny access a verification hodnoty, aktivní, neaktivní, systémové i uživatelské role a duplicitní tvrzení. Přehled osoby se řadí podle lokality místa, ID místa, role a PK, přehled místa podle ID osoby, role a PK. `select_related()` načítá osobu, místo, typ místa, `Place`, roli a autora; po jednom validačním `exists()` dotazu zůstává jeden lazy SELECT bez N+1. Selectory nemají actor, nevolají permissions ani `full_clean()`, nededuplikují, nic nezapisují a nesmějí být přímo veřejným výstupem. Krok nemění modely ani migrace, autorizované varianty vzniknou v M2.7f a nové ACP není potřeba.
141. M2.7f-1 zavádí `get_visible_grave_sites(*, actor)` jako autorizovanou lazy `QuerySet[GraveSite]` vrstvu nad `get_grave_sites()`. Každý známý `AccessLevel` vyhodnotí nejvýše jednou centrálním `can_view_access_level()` a povolené hodnoty přidá databázovým filtrem `access_level__in`; zachovává proto `actor_invalid`, `actor_unsaved` a čerstvý databázový stav uloženého actora. AnonymousUser a neaktivní uživatel vidí jen `public`, běžný aktivní také `authenticated`, `is_staff` přístup nerozšiřuje, obě vyšší úrovně mají oddělená oprávnění a aktivní superuser vidí všechny. Archivované `GraveSite` se vracejí bez lifecycle permission, soft-deleted nikoli ani superuserovi. Status, verification, typ ani připojené `Place` se samostatně neautorizují. Původní ordering a `select_related()` zůstávají zachovány, výsledný SELECT je lazy a dotazový profil neroste s počtem míst. Nevzniká migrace, permission codename, změna centrální policy ani ACP; autorizované `PersonGraveSite` selectory následují v M2.7f-2.
142. M2.7f-2 zavádí `get_visible_person_grave_site_links(*, person, actor)` a `get_visible_grave_site_person_links(*, grave_site, actor)` jako autorizované lazy vrstvy nad permissionless selectory M2.7e-2. Konkrétní vstup je chráněný cílový objekt: neuložený nebo fyzicky chybějící vstup zachovává `person_unsaved` či `grave_site_unsaved`, ale existující neviditelný vstup vyvolá obecnou `PermissionDenied`, nikoli prázdný QuerySet. Čerstvá vstupní osoba používá `access_level` a nezávislá `people.view_archived_person` a `people.view_deleted_person`; vstupní `GraveSite` používá `access_level`, dovoluje archivaci a všechny statusy, ale odmítá soft-delete i superuserovi. Každý výsledný řádek musí současně splnit viditelnost access úrovně vazby, osoby a hrobového místa; neviditelný řádek či protistrana se tiše databázově odfiltrují. Výsledná osoba používá stejná lifecycle oprávnění, archivovaná vazba a archivované či zaniklé místo zůstávají zahrnuté a soft-deleted vazba či místo vyloučené. Status, verification, typ, role ani připojené `Place` se samostatně neautorizují. Zachovává se ordering, `select_related()`, laziness, legitimní duplicity a konstantní dotazový profil bez N+1. Nevzniká zápis, migrace, nový permission codename, obecný permission framework ani ACP.

### Agentní experiment RC 0.1

143. Pro experimentální větev `agent/rc-0.1` je schválen ACP-006. Hlavní agent smí v rámci existující architektury sám volit malé vertikální řezy, implementovat je, testovat, použít nezávislé review role, opravovat nálezy a po úspěšném ověření commitovat a pushovat na `origin/agent/rc-0.1` bez schvalování každého dílčího kroku. `feature/mvp` zůstává původním non-agentním základem a `backup/pre-agent-2026-08-17` návratovým bodem, který se neposouvá.
144. Cílem agentní větve je RC 0.1 definované měřitelnými acceptance kritérii v `07_ROADMAPA.md`: reprodukovatelné spuštění, skutečný seznam osob, bezpečný detail osoby, login/logout a role, jednoduchá editace základních údajů `Person`, autorizační/security brána, použitelné desktopové a mobilní UI a úplná kontrolní brána projektu. Dokončení RC 0.1 neznamená dokončení celé roadmapy ani povolení produkčního nasazení.
145. Agentní autonomie nekryje změnu schválené architektury, ACP, významu systémových hodnot nebo přístupové policy, destruktivní zásahy, produkční nasazení, force-push ani integraci do `feature/mvp` nebo `main`; tyto situace se vždy eskalují uživateli.
146. ACP-007 zavádí dlouhodobé neprozrazující odvozování: prezentační derived údaj smí pro konkrétního actora vycházet pouze z osob, událostí a dalších zdrojů, které jsou mu samy viditelné podle aktuální access a lifecycle policy. Skrytý zdroj nesmí být prozrazen věkem, stavem žijící/zemřelý, římským pořadím ani jinou agregací. Římské pořadí se počítá ve viditelné kohortě a může se podle oprávnění lišit; hodnoty se neukládají na osobu.
147. ACP-008 schvaluje globální aplikační shell: kořenová URL patří Přehledu, stabilní globální navigace odděluje budoucí celorodinné oblasti a Osoby zůstávají samostatnou person-centric sekcí s kontextovým list/detail pohledem. Neimplementované oblasti jsou pouze jasně plánované. Výchozí motiv je tmavý, lokální volba dark/light se zachovává v prohlížeči a později přejde do uživatelského Nastavení.
148. Zápisový agregát události tvoří frozen slotted `EventInput` a transakční `create_event()` a `update_event()`, které načtou čerstvé FK, při vytvoření snapshotují neuvedené defaulty typu, volají `full_clean()` a atomicky zapisují událost i úplnou sadu účastníků. Update i samostatná náhrada účastníků dovolují archivovaný, ale nikoli měkce odstraněný záznam. Již schválená jedinečnost životních událostí z rozhodnutí 79 se vynucuje pro přesné dvojice `birth` / `born_person` a `death` / `deceased_person`: osoba nesmí mít druhou účast v jiné události s `deleted_at IS NULL`. Archivace záznam nezneplatňuje, měkké odstranění ano; kontrola zamyká dotčené osoby v deterministickém pořadí a používá stabilní kód `duplicate_person_life_event`. `Event` ani `EventParticipant` nejsou do vzniku servisně napojeného rozhraní zapisovatelné přes Django admin. Nejde o nové ACP ani databázový constraint, protože invariant prochází normalizovanými tabulkami a transakční servisní hranicí.
149. `Place`, `Residence`, `GraveSite` a `PersonGraveSite` nejsou do vzniku servisně a autorizačně napojeného rozhraní registrovány v Django adminu. Výchozí `ModelAdmin` obcházel existující doménové služby a actor-aware selectory bydlišť a hrobových míst; obecný `Place` takovou úplnou schválenou hranici zatím nemá. Bezpečnou náhradou proto není neomezený read-only seznam. Číselníky `PlaceType`, `ResidenceType`, `GraveSiteType` a `PersonGraveSiteRole` zůstávají spravovatelné v adminu a podléhají Django formulářové a modelové validaci. Jde o fail-closed uzavření aplikačních cest, nikoli změnu modelu, permission policy nebo nové ACP.
150. `create_relationship()` i `update_relationship()` používají jednotný lock protokol: prvním doménovým zámkem je společný coarse-grained relationship mutation mutex nad prvním schváleným rodičovským typem s `is_system=True`, poté update zamkne cílový vztah a obě cesty načtou osoby jedním dotazem s rostoucím pořadím PK. Chybějící systémový sentinel selže uzavřeně kódem `relationship_configuration_invalid`. Protokol omezuje deadlocky z rozdílného pořadí zámků na databázích se skutečnými řádkovými zámky. Na SQLite je `select_for_update()` no-op, takže testy dokazují pořadí dotazů, nikoli skutečnou serializaci; známé phantom omezení rodičovského grafu zůstává. Existující validační kódy, orientace směrových vztahů a normalizace symetrických vztahů se jinak nemění; nevzniká migrace ani nové ACP.
151. Systémové číselníkové a konfigurační řádky mají v Django adminu chráněnou technickou identitu a nelze je fyzicky odstranit. Společný guard zamyká `code`; u systémového `AllowedEventRole` zamyká dvojici typu události a role účastníka. U systémového `RelationshipType` jsou vedle kódu neměnné také `category`, `is_symmetric`, `supports_date_range` a `is_derivable`, protože přímo určují orientaci, normalizaci a validaci vazeb. Ochrana se znovu vynucuje při uložení a při přímém i hromadném odstranění, takže podstrčený POST ani bulk action pravidlo neobejdou. Názvy, popisy, pořadí a aktivita zůstávají spravovatelné. Snapshotové defaulty `EventType` podle rozhodnutí 117, jeho validační konfigurace `supports_date_range` a `allows_place` a konfigurační počty `AllowedEventRole` jsou nadále měnitelným systémovým nastavením; uživatelské řádky lze měnit i odstranit. Jde o vynucení existující neměnnosti významu systémových hodnot, nikoli o novou permission policy, modelovou změnu, migraci nebo ACP.
152. `DeathDetail` je 1:1 specializovaný potomek výhradně systémové události typu `death`. Obsahuje volitelné texty příčiny a okolností, z nichž alespoň jeden musí být neprázdný, a nemá vlastní access, lifecycle, verification ani author metadata; viditelnost a lifecycle vždy beze zbytku dědí z rodičovského `Event`. Vytvoření, změna a samostatné explicitní odstranění procházejí transakčními službami, které zamykají rodičovskou událost; změna události s detailem na jiný typ se odmítá a detail se při změně typu nikdy automaticky nemaže. Při fyzickém odstranění rodičovského `Event` detail zaniká přes `CASCADE` jako součást zděděného lifecycle. Oprávnění musí případné budoucí aplikační rozhraní ověřit nad rodičovskou událostí, v této etapě nevzniká UI, API ani admin. Toto uživatelsky schválené zpřesnění naplňuje existující databázový návrh a nevyžaduje nové ACP.
153. Audit skutečného kódu po commitu `21c5cc1` potvrzuje dokončení M2 pro Person, Place, Event a jeho účastníky i detail úmrtí, Relationship a související číselníky, migrace, integritu, servisní zápisy a autorizované aplikační čtení. Obecný `Place` nemá současný produktový use-case ani neomezený business admin; před jeho budoucím zpřístupněním musí vzniknout odpovídající servisní a actor-aware hranice, což neblokuje M2, protože dnes neexistuje cesta, která by ji obcházela. Nejbližším dalším infrastrukturním milníkem jsou přílohy, zdroje a jejich explicitní propojení se stabilním jádrem. Stavové uzavření nic nového neimplementuje a nevyžaduje ACP.
154. Navazující infrastrukturní milník začíná registrovanou aplikací `materials` a prázdnými uživatelsky rozšiřitelnými katalogy `AttachmentCategory` a `AttachmentRole`, které přímo dědí ze společného `LookupModel`. Strukturální migrace `materials.0001_attachment_lookups` nevkládá žádné systémové hodnoty; oba katalogy používají v adminu společnou ochranu systémové identity. Tento první řez ještě nevytváří `Attachment`, zdroj, vazby, služby, selectory, fyzické úložiště ani UI a nepředjímá neurčené hodnoty číselníků nebo file-state kontraktu. Jde o realizaci schváleného ER modelu, pořadí migrací a rozdělení aplikací, nikoli o nové ACP.
155. `FileStatus` je pevný provozní výčet nezávislý na access a lifecycle: `pending` znamená existující databázový záznam bez potvrzené připravenosti fyzického souboru, `available` soubor dostupný pro běžné použití, `missing` nedostupný očekávaný soubor a `quarantined` záměrné vyřazení z bezpečnostní nebo integritní kontroly. Výchozí je `pending` a pouze `available` smí budoucí doručovací vrstva zpřístupnit, vždy navíc podle nejpřísnější kombinace policy přílohy, vazby a cílového objektu. `Attachment` představuje metadata jednoho fyzického souboru, dědí timestamp, neúplné datum, access, autorství a lifecycle bez verification, ukládá unikátní neprůhledný storage key, indexovaný neunikátní lowercase SHA-256 a technický JSON objekt. Hash není identita záznamu. Strukturální migrace `materials.0002_attachments` neurčuje storage backend a nevzniká upload, doručení, vazba, služba, selector, admin ani UI. Toto uživatelsky schválené zpřesnění konkretizuje existující návrh a nevyžaduje ACP.
156. Explicitní vazby příloh ke stávajícím doménám tvoří `PersonAttachment`, `EventAttachment`, `RelationshipAttachment`, `ResidenceAttachment`, `GraveSiteAttachment` a `PlaceAttachment`; jde o rozsah tohoto řezu, nikoli konečný katalog, protože vazby ke zdravotním záznamům a zdrojům vzniknou až s těmito doménami. Každý model přes společný abstraktní základ používá timestamp, access, autorství a lifecycle bez verification a neúplného data; chráněnými FK propojuje cíl, `Attachment` a `AttachmentRole` a ukládá popis kontextu, pořadí a `is_primary`. Duplicity se mimo jediný schválený constraint dodatečně nezakazují. `PersonAttachment` dovoluje nejvýše jednu primární vazbu na osobu při `deleted_at IS NULL`; archivace slot neuvolní. `is_primary` zatím znamená pouze primární přílohu reprezentující osobu a bez schváleného kontraktu role, kategorie a MIME se z něj nesmí odvozovat ověřená hlavní fotografie. Stav přílohy vazbu automaticky nemění; budoucí UI vyžaduje `available` a autorizaci všech vrstev, jinak siluetu. Create odmítá archivovaný nebo měkce odstraněný cíl či přílohu. Update smí zachovat stejný mezitím archivovaný endpoint, nesmí přejít na jiný archivovaný ani žádný měkce odstraněný endpoint; archivovanou vazbu lze upravit, měkce odstraněnou nikoli. Neaktivní roli nelze nově použít, ale update ji smí zachovat. Služby vše znovu načítají v transakci. Před jejich budoucím aplikačním voláním musí create autorizovat cíl, přílohu i vytvoření kontextu; update nejprve existující vazbu v dosavadním kontextu a poté každý měněný endpoint i mutaci. Neexistuje obecná URL podle `Attachment.id`; budoucí doručení musí být přes konkrétní vazbu a autorizovat cíl, vazbu, přílohu i `FileStatus.AVAILABLE`. Přímý FK hlavní fotografie na `Person`, generický vztah, seed role, selector, admin, doručení a UI nevznikají. Jde o uživatelsky schválenou konkretizaci rozhodnutí 86, 87 a 155 bez nového ACP.
157. První actor-aware čtení příloh tvoří permissionless `get_person_attachment_links(*, person)` a autorizovaný `get_visible_person_attachment_links(*, person, actor)`. Oba vracejí lazy `QuerySet[PersonAttachment]`, ověřují existenci vstupní osoby z aktuální databáze, zachovávají modelové řazení a přes `select_related()` načítají osobu, přílohu, kategorii, roli a autory bez N+1. Permissionless varianta představuje interní historii všech měkce neodstraněných vazeb bez filtrování access, lifecycle přílohy nebo file statusu. Autorizovaná varianta chrání vstupní osobu její access úrovní a oprávněními `people.view_archived_person` a `people.view_deleted_person`; každý výsledek současně vyžaduje viditelnost access úrovně osoby, vazby i přílohy, nearchivovanou a měkce neodstraněnou vazbu i přílohu a přesně `FileStatus.AVAILABLE`. Dokud nevznikne explicitní lifecycle oprávnění materiálů, je actor-aware výsledek pro archivované vazby a přílohy konzervativně fail-closed; neaktivní kategorie a role se samostatně neautorizují. Selector nic nezapisuje, nevydává storage URL, neslouží jako autorizační hranice budoucího doručení a nevytváří migraci, permission codename, UI ani ACP. Ostatní cílové domény budou dostávat samostatné kontextové selectory až nad svou existující nebo výslovně určenou target policy; obecný `Place` se tímto řezem nezpřístupňuje.
158. Kontext události doplňují permissionless `get_event_attachment_links(*, event)` a actor-aware `get_visible_event_attachment_links(*, event, actor)`. Oba ověřují čerstvou existenci vstupní události, vracejí lazy `QuerySet[EventAttachment]`, zachovávají modelové řazení a přednačítají typ a místo události, přílohu, kategorii, roli a autory bez N+1. Permissionless varianta filtruje pouze měkce odstraněnou vazbu. Autorizovaná varianta navazuje na běžnou event visibility: vstupní událost musí projít centrální access policy a nesmí být archivovaná ani měkce odstraněná. Každý výsledek databázově vyžaduje viditelnou access úroveň události, vazby i přílohy, nearchivované a měkce neodstraněné všechny tři vrstvy a `FileStatus.AVAILABLE`. Neaktivní typ události, kategorie ani role nejsou samostatnou autorizační vrstvou. Selector nic nezapisuje, nevydává storage URL, není autorizační hranicí budoucího doručení a nevytváří migraci, oprávnění, UI ani ACP.
159. `Source` reprezentuje znovupoužitelný informační pramen. `SourceType` klasifikuje jeho druh a `SourceRole` popisuje význam zdroje vůči jednomu konkrétnímu propojenému doménovému objektu; oba jsou uživatelsky rozšiřitelné katalogy nad `LookupModel`. Kromě povinného názvu a typu smějí být bibliografické údaje neúplné. Globální hodnocení důvěryhodnosti zdroje se v této etapě nemodeluje. Access policy cílového doménového objektu je pro každou vazbu povinná; případná vlastní access úroveň vazby nebo zdroje ji smí pouze zpřísnit a lifecycle se vyhodnocuje na všech objektech konkrétní cesty. Jiná přístupná vazba ke stejnému zdroji nesmí zpřístupnit ani prozradit chráněný cíl. První implementační řez vytváří pouze prázdné katalogy `SourceType` a `SourceRole`, registruje je v adminu se společnou ochranou systémové identity a přidává čistě strukturální migraci `materials.0004_source_lookups` bez seed hodnot. Konkrétní `Source`, bibliografická pole, vazby, služby, selectory a UI vzniknou v navazujících řezech. Jde o uživatelem schválené zpřesnění existujícího návrhu bez změny ACP.
160. Samotný `Source` dědí timestamp, neúplné datum, access, autorství a lifecycle bez `VerifiableModel`. Povinný chráněný FK `source_type` a oříznutím neprázdný `title` doplňují volitelné bibliografické hodnoty úplné citace, instituce, fondu, signatury, svazku, inventárního čísla, původce, publikačních údajů, URL, přesného data přístupu, externího identifikátoru a poznámky; žádná z nich nezavádí deduplikační unikátnost. Strukturální migrace `materials.0005_sources` vytváří jediný model bez seed dat. `Source` zatím není registrován v adminu ani vystaven službou, selectorem, API nebo UI; obecný lookup podle jeho ID by nebyl bezpečnou autorizační hranicí. Explicitní vazby a jejich kontextové vyhodnocení access a lifecycle zůstávají samostatným navazujícím řezem. Jde o přímou implementaci rozhodnutí 159 bez nového ACP.
161. Explicitní vazby zdrojů ke stávajícím strukturovaným doménám tvoří `PersonNameSource`, `EventSource`, `RelationshipSource`, `ResidenceSource`, `GraveSiteSource` a `AttachmentSource`; budoucí zdravotní cíl vznikne až se svou doménou. Společný abstraktní `SourceLinkModel` dědí timestamp, access, autorství a lifecycle bez verification a chráněnými FK propojuje `Source`, uživatelsky rozšiřitelný `SourceRole` a jediný konkrétní cíl. Ukládá volitelný `cited_part`, `excerpt` a `interpretation` a povinný `support_strength` s pevnými hodnotami `confirms`, `suggests`, `supplements` a `contradicts`; nevzniká default, generický vztah ani dodatečná unikátnost. Strukturální migrace `materials.0006_source_links` je bez seed dat. Modely nejsou registrované v adminu ani vystavené službou, selectorem, API nebo UI, takže tento integritní řez ještě netvoří aplikační autorizační hranici. Jde o implementaci rozhodnutí 86 a 159 bez nového ACP.
162. Interní zápisovou hranici zdrojových vazeb tvoří frozen slotted `SourceLinkInput` a typované create/update služby pro všech šest explicitních modelů. Každý zápis běží v `transaction.atomic()`, načítá z databáze cíl, `Source`, `SourceRole` a volitelného autora a validuje celý model. Create odmítá archivovaný nebo měkce odstraněný cíl či zdroj a neaktivní roli. Update odmítá odstraněnou vazbu a každý odstraněný endpoint; stejný mezitím archivovaný cíl nebo zdroj a stejnou mezitím neaktivní roli smí zachovat, ale nesmí na takový jiný endpoint přejít. Archivovanou vazbu lze upravit. Textový kontext se ořezává. Služba sama neprovádí actor autorizaci; před budoucím aplikačním voláním musí create autorizovat cíl, zdroj i vznik kontextu a update nejprve dosavadní konkrétní cestu a potom všechny měněné endpointy i mutaci. Admin, API, UI a actor-aware selectory nevznikají. Jde o realizaci stávající servisní a bezpečnostní architektury bez nového ACP.
163. První kontextové čtení zdrojů tvoří permissionless `get_person_name_source_links(*, person_name)` a actor-aware `get_visible_person_name_source_links(*, person_name, actor)`. Oba ověřují čerstvou existenci vstupního `PersonName`, vracejí lazy `QuerySet[PersonNameSource]`, zachovávají modelové řazení a přednačítají osobu, jméno a jeho typ, vazbu, zdroj a jeho typ, roli a autory bez N+1. Permissionless varianta filtruje pouze měkce odstraněnou vazbu a slouží interní historii. Actor-aware varianta nejprve ověří access a lifecycle rodičovské osoby a access i aktivní lifecycle konkrétního jména; archivované nebo odstraněné jméno vždy odmítne. Výsledek databázově znovu vynucuje access osoby, jména, vazby a zdroje, lifecycle celé cesty a respektuje explicitní permissions rodičovské osoby. Jiná viditelná vazba ke stejnému zdroji nesmí ovlivnit výsledek ani potvrdit chráněné jméno. Obecný selector podle `Source.id`, admin, API a UI nevznikají. Jde o první konkrétní realizaci rozhodnutí 159 bez nového ACP.
164. Kontext události doplňují permissionless `get_event_source_links(*, event)` a actor-aware `get_visible_event_source_links(*, event, actor)`. Oba ověřují čerstvou existenci vstupního `Event`, vracejí lazy `QuerySet[EventSource]`, zachovávají modelové řazení a přednačítají událost, typ, místo, vazbu, zdroj a typ, roli a autory bez N+1. Permissionless varianta filtruje pouze odstraněnou vazbu. Actor-aware varianta vyžaduje viditelnou, nearchivovanou a neodstraněnou vstupní událost a ve výsledném SQL znovu vynucuje access a lifecycle události, vazby i zdroje. Jiná viditelná vazba ke stejnému `Source` nesmí ovlivnit výsledek ani potvrdit chráněnou událost. Obecný selector podle zdroje, admin, API a UI nevznikají. Jde o další realizaci rozhodnutí 159 bez nového ACP.
165. Kontext vztahu tvoří permissionless `get_relationship_source_links(*, relationship)` a actor-aware `get_visible_relationship_source_links(*, relationship, actor)`. Oba vracejí lazy `QuerySet[RelationshipSource]` omezený konkrétním vztahem, zachovávají řazení a přednačítají vztah, typ, obě osoby, zdroj a typ, roli a autory bez N+1. Permissionless historie filtruje pouze odstraněnou zdrojovou vazbu. Actor-aware varianta vyžaduje viditelný, neodstraněný vztah a obě viditelné osoby; archivace vztahu sama cestu nezavírá, archivovaná osoba vyžaduje `people.view_archived_person` a odstraněná osoba se nevydá ani superuserovi. Výsledné SQL znovu filtruje access a lifecycle celé cesty a vyžaduje aktivní zdrojovou vazbu i zdroj. Jiná vazba ke sdílenému zdroji nesmí potvrdit chráněný vztah nebo účastníka. Obecný selector podle zdroje, admin, API a UI nevznikají. Jde o realizaci rozhodnutí 159 v souladu se stávající relationship policy bez nového ACP.
166. Kontext příloh vztahu tvoří permissionless `get_relationship_attachment_links(*, relationship)` a actor-aware `get_visible_relationship_attachment_links(*, relationship, actor)`. Oba vracejí lazy `QuerySet[RelationshipAttachment]` omezený konkrétním vztahem, zachovávají řazení a přednačítají vztah, typ, obě osoby, přílohu a kategorii, roli a autory bez N+1. Permissionless historie filtruje pouze odstraněnou vazbu přílohy. Actor-aware varianta používá stejnou access a lifecycle policy vztahu a obou osob jako rozhodnutí 165; výsledné SQL navíc vyžaduje viditelnou, nearchivovanou a neodstraněnou vazbu i přílohu a `FileStatus.AVAILABLE`. Sdílená příloha nesmí potvrdit chráněný vztah nebo účastníka. Selector nevydává storage URL a není autorizační hranicí budoucího doručení; obecný selector podle přílohy, admin, API a UI nevznikají. Jde o realizaci rozhodnutí 156 v souladu se stávající relationship policy bez nového ACP.
167. Kontext příloh bydliště tvoří permissionless `get_residence_attachment_links(*, residence)` a actor-aware `get_visible_residence_attachment_links(*, residence, actor)`. Oba vracejí lazy `QuerySet[ResidenceAttachment]` omezený konkrétním bydlištěm, zachovávají řazení a přednačítají bydliště, jeho osobu, typ, místo a autora, přílohu a kategorii, roli a autory bez N+1. Permissionless historie filtruje pouze odstraněnou vazbu. Actor-aware varianta navazuje na rozhodnutí 133: vyžaduje viditelné a měkce neodstraněné bydliště a viditelnou rodičovskou osobu, jejíž archivaci a soft-delete řídí existující lifecycle permissions. Archivované bydliště se zachovává a `Place` není samostatnou autorizační vrstvou. Výsledné SQL znovu filtruje access a lifecycle této cesty a vyžaduje viditelnou aktivní vazbu, viditelnou aktivní přílohu a `FileStatus.AVAILABLE`. Sdílená příloha nesmí potvrdit chráněné bydliště. Selector nevydává storage URL a není autorizační hranicí doručení; obecný selector podle přílohy, admin, API a UI nevznikají. Jde o realizaci rozhodnutí 156 nad schválenou residence policy bez nového ACP.
168. Kontext zdrojů bydliště tvoří permissionless `get_residence_source_links(*, residence)` a actor-aware `get_visible_residence_source_links(*, residence, actor)`. Oba vracejí lazy `QuerySet[ResidenceSource]` omezený konkrétním bydlištěm, zachovávají řazení a přednačítají bydliště, osobu, typ, místo a autora, zdroj a typ, roli a autory bez N+1. Permissionless historie filtruje pouze odstraněnou vazbu. Actor-aware varianta používá stejnou schválenou residence policy jako rozhodnutí 167: chrání bydliště i rodičovskou osobu, zachovává archivované bydliště, respektuje lifecycle permissions osoby a neautorizuje samostatně `Place`. Výsledné SQL znovu filtruje celou cestu a vyžaduje viditelnou, nearchivovanou a neodstraněnou vazbu i zdroj. Sdílený zdroj nesmí potvrdit chráněné bydliště. Obecný selector podle zdroje, admin, API a UI nevznikají. Jde o realizaci rozhodnutí 159 nad schválenou residence policy bez nového ACP.
169. Kontext příloh hrobového místa tvoří permissionless `get_grave_site_attachment_links(*, grave_site)` a actor-aware `get_visible_grave_site_attachment_links(*, grave_site, actor)`. Oba vracejí lazy `QuerySet[GraveSiteAttachment]` omezený konkrétním hrobovým místem, zachovávají řazení a přednačítají místo, typ, připojené `Place` a autora, přílohu a kategorii, roli a autory bez N+1. Permissionless historie filtruje pouze odstraněnou vazbu. Actor-aware varianta navazuje na rozhodnutí 141: vyžaduje viditelné měkce neodstraněné hrobové místo, zachovává jeho archivaci a neautorizuje samostatně status, verification, typ ani `Place`. Výsledné SQL znovu filtruje access a lifecycle místa a vyžaduje viditelnou aktivní vazbu, viditelnou aktivní přílohu a `FileStatus.AVAILABLE`. Sdílená příloha nesmí potvrdit chráněné místo. Selector nevydává storage URL a není autorizační hranicí doručení; obecný selector podle přílohy, admin, API a UI nevznikají. Jde o realizaci rozhodnutí 156 nad schválenou GraveSite policy bez nového ACP.
170. Kontext zdrojů hrobového místa tvoří permissionless `get_grave_site_source_links(*, grave_site)` a actor-aware `get_visible_grave_site_source_links(*, grave_site, actor)`. Oba vracejí lazy `QuerySet[GraveSiteSource]` omezený konkrétním hrobovým místem, zachovávají řazení a přednačítají místo, typ, připojené `Place` a autora, zdroj a typ, roli a autory bez N+1. Permissionless historie filtruje pouze odstraněnou vazbu. Actor-aware varianta používá stejnou schválenou GraveSite policy jako rozhodnutí 169: vyžaduje viditelné měkce neodstraněné místo, zachovává jeho archivaci a neautorizuje samostatně status, verification, typ ani `Place`. Výsledné SQL znovu filtruje access a lifecycle místa a vyžaduje viditelnou, nearchivovanou a neodstraněnou vazbu i zdroj. Sdílený zdroj nesmí potvrdit chráněné hrobové místo. Obecný selector podle zdroje, admin, API a UI nevznikají. Jde o realizaci rozhodnutí 159 nad schválenou GraveSite policy bez nového ACP.
171. Doména `health` začíná samostatným uživatelsky rozšiřitelným číselníkem `HealthRecordType`, který přímo dědí z `LookupModel` a nepřidává vlastní pole. Strukturální migrace `health.0001_health_record_types` katalog ponechává prázdný, protože dokumentované konceptuální typy zatím neurčují schválené stabilní systémové kódy. Admin používá společnou ochranu identity systémových hodnot. Samotný citlivý `HealthRecord`, jeho actor-aware policy, materiálové vazby, služby, selectory, API a UI nevznikají; jejich konkretizace musí zachovat výchozí omezený přístup a nesmí předběhnout přesný datový a bezpečnostní kontrakt. Tento reverzibilní scaffold nemění ACP.
172. `health.HealthRecord` patří povinné osobě a povinnému rozšiřitelnému typu, volitelně odkazuje chráněným FK na `Place` a ukládá neúplný čas, název nebo popis, volitelného poskytovatele, poznámku, ověření, autorství a lifecycle. Výchozí a nejširší povolený access je `restricted`; modelová validace i databázový constraint odmítají `public` a `authenticated`, zatímco přísnější `admin_only` zůstává dovolené. V M2 nevzniká samostatná zdravotní permission. Actor-aware rozhodnutí musí procházet centralizovaným `health.permissions.can_view_health_record_access()`, který nyní deleguje na obecný `can_view_access_level()` a tvoří rozšiřitelný bod pro budoucí samostatnou zdravotní autorizaci bez změny doménového modelu. Strukturální migrace je `health.0002_health_records`; tento strukturální řez model neregistroval v adminu ani nevystavil službou, selectorem, API či UI a materiálové vazby zůstávají odložené. Jde o uživatelem schválenou konkretizaci M2 bez nového ACP.
173. Zápisové API zdravotních záznamů tvoří frozen slotted úplný `HealthRecordInput` a keyword-only `create_health_record()` a `update_health_record()`. Obě služby atomicky načítají čerstvé vstupní FK se zámky, update navíc zamyká měněný záznam; ořezávají vnější whitespace, volají `full_clean()` a vracejí přednačtený aktuální objekt. Nový záznam vyžaduje aktivní typ; update smí zachovat stejný mezitím neaktivní typ, ale ne přejít na jiný neaktivní. Archivovaný záznam lze upravit, měkce odstraněný nikoli; při update se `created_by` a lifecycle vstupem nemění. Lifecycle osoby a místa tato permissionless vrstva nefiltruje. Služby nejsou actor autorizací a budoucí aplikační volající musí samostatně použít centralizovanou health policy. Řez nemění model, migrace, permission nebo ACP a nevystavuje admin, selector, API ani UI.
174. Actor-aware čtení `HealthRecord` tvoří `get_visible_health_records(*, person, actor)` a `get_visible_health_record(*, health_record_id, actor)`. Oba veřejné selectory používají stejný interní lazy queryset a jediný centralizovaný `get_health_record_visibility_filter(*, actor)`. Filtr současně vyžaduje access aktivní osoby podle obecné policy, access záznamu přes `can_view_health_record_access()`, nearchivovaný a neodstraněný záznam a aktivní `HealthRecordType`; archivovaná nebo odstraněná osoba se nevydává. Detail skrytého, neaktivního, chybějícího či chybně identifikovaného záznamu používá stejné `HealthRecord.DoesNotExist`, takže znalost ID policy neobchází. Výsledek je doménový objekt nebo `QuerySet` s přednačtenou osobou, typem, místem a autorem, bez HTTP, serializace či UI. Nevzniká permissionless read selector, nový permission ani paralelní autorizační mechanismus; budoucí health oprávnění lze doplnit uvnitř centralizované policy bez změny veřejných selectorů. Řez nemění model, migrace ani ACP.

175. Upřesnění rozhodnutí 174: volitelné `HealthRecord.place` je stejně jako připojené `Place` u ostatních strukturovaných domén kontextem, nikoli samostatnou autorizační či lifecycle vrstvou. Viditelnost zdravotního záznamu proto nerozšiřuje ani neomezuje; rozhodující zůstávají výslovně určené vrstvy osoby, `HealthRecord` a `HealthRecordType`. Jde o zdokumentování hranice dvacátého řezu, nikoli o nový permission mechanismus nebo ACP.

176. Přílohu zdravotního záznamu propojuje `materials.HealthRecordAttachment`, konkrétní potomek společného `AttachmentLinkModel` s chráněnými FK na `HealthRecord`, `Attachment` a `AttachmentRole`; strukturální migrace je `materials.0007_health_record_attachment`. Permissionless create/update služby používají stávající generickou transakční hranici a odmítají nově připojit archivovaný či odstraněný endpoint. Jediným veřejným čtením této vazby je kontextový actor-aware `get_visible_health_record_attachment_links(*, health_record, actor)`: vstupní záznam i SQL výsledek procházejí centralizovaným health visibility filtrem, vazba i příloha musí projít obecný access, nesmí být archivované ani odstraněné a příloha musí mít `FileStatus.AVAILABLE`. Neaktivní role a kategorie nejsou samostatnou read autorizační vrstvou. Znalost ID přílohy nebo vazby neposkytuje obecný selector ani neobchází health policy. Selector vrací `QuerySet[HealthRecordAttachment]`, nevydává storage URL ani obsah souboru a není autorizační hranicí budoucího fyzického doručení. Nevzniká Source vazba, HTTP, UI, nový health permission ani ACP.

177. Zdroj zdravotního záznamu propojuje `materials.HealthRecordSource`, konkrétní potomek společného `SourceLinkModel` s chráněnými FK na `HealthRecord`, `Source` a `SourceRole`; strukturální migrace je `materials.0008_health_record_source`. Permissionless create/update používají stávající generickou transakční source service. Jediným veřejným čtením je kontextový actor-aware `get_visible_health_record_source_links(*, health_record, actor)`: vstup i lazy SQL procházejí centralizovaným health visibility filtrem a vazba i zdroj musí projít obecný access a být nearchivované a neodstraněné. Neaktivní `SourceType` a `SourceRole` nejsou samostatnou read autorizační vrstvou. Sdílený zdroj ani znalost ID zdroje či vazby neobcházejí health policy. Nevzniká obecný ID selector, admin, HTTP, API, UI, nové zdravotní oprávnění ani ACP.

178. První transportně neutrální aplikační health read kontrakt tvoří keyword-only `list_health_records(*, person, actor)` a `get_health_record_detail(*, health_record_id, actor)` v `health.use_cases`. Obě funkce jsou doslovnou delegací na existující `get_visible_health_records()` a `get_visible_health_record()`: nevytvářejí ORM dotaz, access/lifecycle podmínku ani novou permission a detail beze změny propouští `HealthRecord.DoesNotExist`. Zdroje a přílohy tento minimální use-case nepřipojuje a reverse relations nečte. Nevzniká model, migrace, zápis, admin, HTTP, API, UI ani ACP.

179. Actor-aware write kontrakt nahrazuje permissionless a lifecycle části rozhodnutí 173. Doménové `create_health_record(*, data, actor)` a `update_health_record(*, health_record, data, actor)` nejprve znovu načtou autentizovaného aktivního actora a vyžadují existující standardní Django permission `health.add_healthrecord`, respektive `health.change_healthrecord`; nejde o nové zdravotní oprávnění. Create autorizuje čerstvou aktivní cílovou osobu přes obecný access helper a požadovanou úroveň přes centralizovanou health access policy, vyžaduje aktivní typ a nastaví autora na actora. Update načte zamčený současný cíl přes úplný `get_health_record_visibility_filter()`, takže skrytý, archivovaný, odstraněný, chybějící záznam nebo záznam s neaktivním typem končí jednotně `HealthRecord.DoesNotExist`; cílová osoba a access se znovu autorizují a neaktivní typ je odmítnut bez dřívější výjimky. Update zachovává čerstvé autorství a lifecycle. Stejnojmenné funkce v `health.use_cases` pouze delegují a zachovávají service výjimky. Nevzniká custom permission, model, migrace, materiálová vazba, HTTP, API, formulář, admin, UI ani ACP.
180. Actor-aware write kontrakt `HealthRecordAttachment` nahrazuje permissionless write část rozhodnutí 176 pouze pro tuto zdravotní vazbu; obecné attachment služby ostatních kontextů se nemění. Doménové `create_health_record_attachment(*, health_record, data, actor)` a `update_health_record_attachment(*, link, health_record, data, actor)` vyžadují čerstvého aktivního actora se standardní Django permission `materials.add_healthrecordattachment`, respektive `materials.change_healthrecordattachment`. Současný i navržený `HealthRecord` procházejí zamčeným centrálním health visibility filtrem; update načítá současnou vazbu přes tentýž interní vydatelný queryset jako actor-aware selector, a proto známé ID skryté vazby, přílohy nebo záznamu policy neobchází. Vazba i příloha musí projít obecný access a aktivní lifecycle a příloha musí mít `FileStatus.AVAILABLE`; FK a role se načítají čerstvě. Create nastaví autora na actora, update zachová autorství a lifecycle. Funkce v `health.use_cases` pouze delegují a zachovávají výjimky. Nevzniká nové oprávnění, model, migrace, HTTP, API, formulář, admin, UI, storage URL, obsah souboru ani ACP.
181. Actor-aware write kontrakt `HealthRecordSource` nahrazuje permissionless write část rozhodnutí 177 pouze pro tuto zdravotní vazbu; obecné source služby ostatních kontextů se nemění. Doménové `create_health_record_source(*, health_record, data, actor)` a `update_health_record_source(*, link, health_record, data, actor)` vyžadují čerstvého aktivního actora se standardní Django permission `materials.add_healthrecordsource`, respektive `materials.change_healthrecordsource`. Současný i navržený `HealthRecord` procházejí zamčeným centrálním health visibility filtrem; update načítá současnou vazbu přes tentýž interní dostupný queryset jako actor-aware selector, a proto známé ID skryté vazby, zdroje nebo záznamu policy neobchází. Vazba i zdroj musí projít obecný access a aktivní lifecycle, FK se načítají čerstvě a `SourceRole` musí být aktivní při create i update. Create nastaví autora na actora, update zachová autorství a lifecycle. Funkce v `health.use_cases` pouze delegují a zachovávají výjimky. Nevzniká nové oprávnění, model, migrace, HTTP, API, formulář, admin, UI ani ACP.

182. Aplikační read-only kontrakt zdravotních materiálů tvoří keyword-only `list_health_record_attachments(*, health_record, actor)` a `list_health_record_sources(*, health_record, actor)` v `health.use_cases`. Funkce doslovně delegují na existující contextual actor-aware `get_visible_health_record_attachment_links()` a `get_visible_health_record_source_links()`, zachovávají identitu a laziness vráceného `QuerySet` i původní výjimky a nevytvářejí ORM dotaz, reverse-relation cestu ani vlastní autorizaci. Attachment use-case nevydává storage URL, obsah ani cestu k fyzickému doručení. Nevzniká zápis, permission, model, migrace, HTTP, API, UI ani ACP.

183. První read-only Health UI používá schválený person-centric shell a tabový model: `/osoby/<person_id>/zdravi/` zobrazuje actor-visible seznam a `/osoby/<person_id>/zdravi/<health_record_id>/` bezpečný detail s přílohami a zdroji. Views pouze orchestrují existující health use-cases, podporují plnou stránku i stávající HTMX target a nečtou health ani materials modely přes ORM či reverse relations. Skrytý, chybějící, lifecycle-neplatný a k jiné osobě patřící záznam končí jednotnou 404. Příloha nemá veřejnou URL ani download; šablona nevydává `storage_key` nebo obsah. Lokální DEBUG-only seed doplňuje syntetická metadata bez fyzického souboru; health záznam a vazby vytváří přes actor-aware use-cases pod stabilním neinteraktivním actorem bez použitelného hesla, bez `is_staff`/`is_superuser` a pouze s nutnými existujícími permissions. Nevzniká model, migrace, permission, write UI, API ani ACP.

184. Samostatný Health create/update UI řez používá existující person-centric shell, HTMX target a actor-aware `create_health_record()` a `update_health_record()`. Create URL určuje osobu a nepřijímá ji z formuláře; obecný actor-aware výběr míst neexistuje, proto create místo nenastavuje a update zachovává dosavadní místo. Formulář mění pouze obsahová, access, verification a neúplná časová pole, nabízí aktivní typy a nejvýše takovou zdravotní access úroveň, kterou actor smí vidět. Server vyžaduje existující standardní `health.add_healthrecord` nebo `health.change_healthrecord` spolu s centralizovaným obsahovým přístupem; skrytý, cizí a lifecycle-neplatný update cíl zůstává jednotně nedostupný. Přílohy, zdroje, soubory, autorství a lifecycle nejsou součástí zápisu. Lokální DEBUG-only demo Správce získává tato dvě existující modelová oprávnění přímo na účtu, nikoli změnou systémové skupiny. Nevzniká model, migrace, nové oprávnění, API ani ACP.

185. ACP-009 mění validační a review orchestraci ACP-006 na stupňovitou invalidačně řízenou gate. PASS zůstává platný do změny relevantního vstupu, drahé kontroly běží nad stabilním diffem a klasifikace dopadu určuje testy i review; nejasný nebo shared dopad používá přísnější bránu. Přísné security oblasti a finální acceptance gate RC 0.1 se nemění. Závazné úrovně 0–5 a matice jsou v `AGENTS.md`; samostatný dokument 13 ani automatizační nástroje v tomto řezu nevznikají.

186. ACP-010 schvaluje pro `HealthRecord` vzájemně výlučné aplikační stavy `ACTIVE`, `ARCHIVED` a `SOFT_DELETED`, ale nyní pouze ne-idempotentní přechody `ACTIVE -> ARCHIVED` přes `archive_health_record()` a `ARCHIVED -> ACTIVE` přes `restore_archived_health_record()`. Obě operace použijí existující `health.change_healthrecord`, centrální actor/content policy, aktivní osobu a typ, čerstvý uzamčený stav a fail-closed rozhraní; nesprávný stav po bezpečné autorizaci nese kód `health_record_not_active` nebo `health_record_not_archived`. Metadata archivace se při obnovení čistí, `created_by` se nemění a přílohy ani zdroje se nemění kaskádou. Soft-delete, undelete a transport zůstávají odloženy; nevzniká migrace ani nové oprávnění.

187. Backendový řez implementuje ACP-010 v `health.services` a přesných delegacích `health.use_cases`. Veřejné keyword-only signatury jsou `archive_health_record(*, health_record, person, actor, reason="")` a `restore_archived_health_record(*, health_record, person, actor)`. Obě operace vyžadují `health.change_healthrecord`, zamykají fresh target, osobu a typ, zachovávají fail-closed pořadí a non-cascade Materials kontrakt a mění pouze aktuální archive metadata a `updated_at`. Soft-delete, undelete, HTTP a UI nevznikají; model, migrace, permission ani ACP se nemění.

188. Health lifecycle HTTP/UI používá existující person-centric shell a ACP-010 backend. `/osoby/<person_id>/zdravi/<health_record_id>/archivovat/` potvrzuje a POSTem archivuje aktivní cíl, `/osoby/<person_id>/zdravi/archiv/` zobrazuje samostatný management seznam a `/osoby/<person_id>/zdravi/<health_record_id>/obnovit/` potvrzuje a POSTem obnovuje archivovaný cíl. Actor-aware `list_archived_health_records(*, person, actor)` a `get_archived_health_record_for_management(*, health_record_id, person, actor)` vydají jen archivované, neodstraněné záznamy aktivní dostupné osoby actorovi s `health.change_healthrecord` a odpovídajícím content accessem. GET nemění stav, POST chrání CSRF a deleguje na schválené use-cases; full-page i HTMX tok po archivaci vrací běžný Health seznam a po obnově běžný detail. Běžné selectory zůstávají active-only, archivní seznam nečte Materials a lifecycle operace je nemění kaskádou. Soft-delete a undelete zůstávají odloženy; nevzniká model, migrace, permission ani nové ACP.

189. ACP-011 schvaluje přesný backendový kontrakt ne-idempotentních operací `soft_delete_health_record()` pro `ACTIVE -> SOFT_DELETED` a `restore_soft_deleted_health_record()` pro `SOFT_DELETED -> ACTIVE`; přechody mezi `ARCHIVED` a `SOFT_DELETED` jsou zakázané a kombinovaný stav je neplatný. Obě operace používají existující `health.delete_healthrecord`, čerstvého aktivního actora, centrální Health content policy, aktivní a dostupnou osobu, aktivní typ a fresh locked stav s opakovanou autorizací po zámcích. Soft-delete vyžaduje povinný oříznutý důvod a nastaví delete metadata; restore je vyčistí. `created_by` a business data zůstávají zachované, `updated_at` se mění a Materials zůstávají striktně non-cascade. Běžné, archivní a related-data selectory odstraněný záznam nevydají; budoucí deleted management musí mít samostatnou actor-aware hranici. Produktový hard delete HealthRecord je zakázán. Stabilní kódy jsou `health_record_not_active`, `health_record_not_soft_deleted`, `health_record_lifecycle_invalid` a `health_record_deletion_reason_required`. V tomto řezu nevzniká executable změna, model, migrace, DB constraint, nová permission ani HTTP/UI.

190. Backendový řez implementuje ACP-011 v `health.services` a přesně delegujících `health.use_cases`. Veřejné keyword-only operace provádějí pouze `ACTIVE -> SOFT_DELETED` s povinným oříznutým důvodem a `SOFT_DELETED -> ACTIVE`; používají existující `health.delete_healthrecord`, čerstvého aktivního actora, úplnou content policy, aktivní osobu a typ a uzamčený čerstvý stav s opakovanou autorizací. Zachovávají fail-closed rozhraní, stabilní lifecycle kódy, autorství a business data a jsou striktně non-cascade vůči Materials. Běžná read API odstraněný záznam nadále nevydají. Nevzniká HTTP/UI, deleted-management read, hard delete, model, migrace, DB constraint, permission ani nový ACP.

191. Produkční systémové skupiny Čtenář, Editor ani Správce automaticky nezískávají `health.delete_healthrecord`. Deletion management zůstává citlivou explicitně delegovanou pravomocí aktivního superusera, individuálně oprávněného uživatele nebo člena administrátorem samostatně upravené skupiny. Lokální DEBUG-only `stemma-demo-administrator` dostává tuto existující permission přímo pouze pro reprodukovatelné browser/UI testování; skupina Správce se tím nemění. Permission podle ACP-011 společně zahrnuje soft-delete, budoucí actor-aware čtení Koše a restore soft-deleted. Nevzniká nová role, permission, produkční skupinová migrace, ACP ani UI a význam backendového kontraktu ACP-011 se nemění.

192. Health deletion-management HTTP/UI zpřístupňuje ACP-011 v existujícím person-centric shellu. Samostatný actor-aware Koš `/osoby/<person_id>/zdravi/kos/` vydává pouze nearchivované `SOFT_DELETED` záznamy aktivní dostupné osoby actorovi s `health.delete_healthrecord` a odpovídajícím content accessem. Aktivní detail vede přes potvrzení s povinným důvodem a POST endpoint `odstranit/` do existujícího soft-delete use-case; Koš vede přes oddělené potvrzení a `obnovit-odstraneny/` do restore-soft-deleted use-case. Full-page a HTMX odpovědi vracejí kanonický běžný Health seznam nebo detail. Běžné a archivní selectory zůstávají beze změny, Koš nečte Materials a lifecycle je nemění kaskádou. Archivace a Koš zůstávají oddělené; nevzniká hard delete, editace odstraněného záznamu, model, migrace, permission, Group ani nový ACP.

193. RC 0.1 je uzavřeným baseline na `agent/rc-0.1`; aktivní vývoj pokračuje
jako RC 0.2 na `agent/rc-0.2`. Prvním a zatím jediným schváleným funkčním řezem
RC 0.2 je read-only person-centric karta Vztahy nad existujícím actor-aware
selectorem. Relationship create/update, lifecycle, Materials UI a ostatní
plánované person taby vyžadují samostatné explicitní schválení. Jde o běžné
milestone rozhodnutí bez změny architektury a bez nového ACP.

194. Druhý samostatně schválený RC 0.2 řez zpřístupňuje read-only Bydliště
osoby na `/osoby/<person_id>/bydliste/`. HTTP vrstva používá existující
`get_visible_person_residences(*, person, actor)`, zachovává jeho lazy řazení,
archivovanou historii, vyloučení soft-deleted záznamů a policy, ve které Place
není samostatnou autorizační vrstvou. UI z Place vydává pouze kontextový název
a nevytváří Place detail; Residence write/lifecycle, Place management,
Materials a další taby zůstávají mimo rozsah. Nevzniká nový model, migrace,
permission ani ACP.

195. Třetí samostatně schválený RC 0.2 řez zpřístupňuje read-only Hrobová
místa osoby na `/osoby/<person_id>/hrobova-mista/`. HTTP vrstva používá
existující `get_visible_person_grave_site_links(*, person, actor)` a zachovává
jeho lazy ordering, actor-aware ochranu osoby, vazby i GraveSite a historický
lifecycle kontrakt. Archivované vazby a archivovaná nebo zaniklá místa se
vydávají, soft-deleted vazby a místa nikoli. Place zůstává pouze textovým
kontextem bez samostatné autorizace či detailu. GraveSite a PersonGraveSite
write/lifecycle, Materials a další taby zůstávají mimo rozsah. Nevzniká nový
model, migrace, permission ani ACP.

196. Čtvrtý samostatně schválený RC 0.2 řez zavádí
`get_visible_person_events(*, person, actor)` jako lazy actor-aware přehled
událostí běžně viditelné aktivní osoby a zpřístupňuje jej na
`/osoby/<person_id>/udalosti/`. Selector používá centrální access policy,
vydává pouze nearchivované a měkce neodstraněné Eventy propojené účastí vstupní
osoby a zachovává modelové řazení bez N+1. Jiné participanty nenačítá ani
nevydává. Place poskytuje pouze anotovaný text názvu, a to jen při vlastní
viditelné access úrovni a aktivním lifecycle; jeho ID, odkaz ani další metadata
se nevydávají. UI přidává pouze person-centric seznam ve full-page a HTMX
režimu; Event detail/write/lifecycle, participant write, Place UI a Materials
zůstávají mimo rozsah. Nevzniká model, migrace, permission ani ACP.

197. PDF/A4 export osoby je samostatný actor-aware GET na
`/osoby/<person_id>/export/pdf/`. Frozen slotted `PersonPdfExport` skládá
existující bezpečné read kontrakty osoby, odvozených životních údajů, vztahů,
bydlišť, hrobových míst a událostí do textové prezentace bez interních ID.
Health, Materials, přílohy, zdroje, storage údaje a alternativní `PersonName`
bez veřejného actor-aware read API nejsou součástí. HTTP view neprovádí ORM ani
vlastní autorizaci; neviditelná a chybějící osoba končí stejnou 404. PDF se
generuje přímo v paměti serveru pomocí ReportLab 4.4.9, přenosného fontu Roboto
a vícestránkového A4 portrait layoutu. ReportLab, Apache 2.0 `font-roboto`
0.0.1 a čistě pythonový pypdf 6.10.0 pro regresní čtení struktury a textu jsou
reprodukovatelně připnuté v `requirements.txt`; nevzniká browserový renderer,
externě konfigurovaná systémová služba ani nový deploymentový subsystém.
Nevzniká model, migrace, permission, dočasný veřejný soubor ani ACP.
198. ACP-012 schvaluje vlastnictví příloh přes právě jeden Vault každého
uživatele a odděluje soukromí přílohy od její obecné access úrovně. Private
přílohu smí číst a použít v Health vazbě pouze její aktivní vlastník; `is_staff`,
superuser ani modelová permission tuto hranici neobcházejí a budoucí explicitní
grant patří do samostatného řezu. Vývojová větev používá schválený reset bez
převodu legacy příloh, takže původně plánovaný mezikrok M3.2 odpadá. M3.1 neimplementuje
fyzické úložiště, upload, download, granty, Materials UI ani šifrování.
199. Schválené označení M3.2 je nově přiděleno řezu **Chráněné storage a
bezpečný upload**; dříve zrušený pracovní legacy mezikrok se neimplementuje.
Privátní Vault-aware filesystem nemá veřejné URL ani path API. Actor-aware
upload používá výhradně vlastní Vault, přijímá PDF/JPEG/PNG do 25 MiB a
ověřuje filename metadata, příponu, MIME, signaturu a hlubší Pillow/pypdf
strukturu. Vytváří nový opaque klíč a neunikátní SHA-256 bez deduplikace a stav
mění z `pending` na `available` až po zápisu blobu. Známé selhání používá DB
rollback a kompenzační cleanup; reconciliation po crashi zůstává budoucím
řezem. Nevzniká download, UI, grant, šifrování, permission, model ani ACP.
200. Řez **M3.3 – Soukromé přílohy: žádosti a granty přístupu** realizuje
předvídaný grant kontrakt ACP-012 bez nového ACP. Historické
`AttachmentAccessRequest` a `AttachmentAccessGrant` používají `PROTECT`,
podmíněnou jedinečnost pending requestu a aktivního grantu a konzistentní
resolution/revocation metadata. Request vzniká jen přes jeden z existujících
šesti actor-aware kontextových linků; `PlaceAttachment` zůstává bez schválené
read policy fail-closed. Aktuální aktivní owner Vaultu výhradně schvaluje,
zamítá a revokuje bez staff/superuser bypassu. Plný private read vyžaduje ownera
nebo aktivní validní grant navíc ke všem target/link/Attachment access,
lifecycle a file-status podmínkám. Neautorizovaná presentation v jinak
viditelném kontextu obsahuje pouze `Soukromý dokument` a nevydává ORM objekt ani
citlivá metadata. Download, delivery, HTTP/UI, notifikace a lifecycle
orchestrace nevznikají; další plánovaný řez je **M3.4 – Kontextové doručení
příloh**.
201. Řez **M3.4 – Kontextové doručení příloh** realizuje předvídanou delivery
hranici ACP-012 bez nového architektonického rozhodnutí. Veřejné HTTP API tvoří
GET otevření a stažení pod `/materialy/<context_type>/<context_id>/vazby/
<link_id>/...`; obecná cesta podle Attachment ID, storage key, filename nebo
fyzické cesty neexistuje. Podporované kontexty jsou `person`, `event`,
`health-record`, `relationship`, `residence` a `grave-site`; `PlaceAttachment`
zůstává bez actor-aware target policy fail-closed. Služba znovu ověří shodu
kontextu a vazby, veškerou stávající target/link/Attachment access a lifecycle
policy, `FileStatus.AVAILABLE` a u private přílohy aktivního ownera nebo platný
aktivní grant. Standardní public příloha zachovává existující anonymní public
policy; neaktivní účet nezískává authenticated práva. Jen po autorizaci se blob
otevře přes `ProtectedAttachmentStorage`. Povolené delivery MIME jsou stejné
PDF/JPEG/PNG jako u uploadu. Jakákoli neautorizovatelnost nebo storage chyba se
na HTTP hranici normalizuje na 404 bez storage klíče, filename nebo rozlišení
existence. Odpověď používá inline nebo attachment `Content-Disposition`,
`nosniff`, `private, no-store` a `no-referrer`. Nevzniká UI, model, migrace,
permission, audit, lifecycle orchestrace, reconciliation, šifrování ani ACP.
202. Řez **M3.5b – Nahrávání a připojování příloh k osobě** používá jediný
actor-aware use-case `upload_person_attachment()`. Server v něm z čerstvého
databázového stavu vyžaduje aktivního actora s existujícím oprávněním
`people.change_person` a běžně viditelnou aktivní, nearchivovanou a měkce
neodstraněnou cílovou osobu. Nový `Attachment` vždy vzniká ve vlastním Vaultu
actora a jedna požadovaná access úroveň, kterou actor podle stávající policy smí
vidět, se ukládá shodně na přílohu i `PersonAttachment`. Zobrazovaný název a
popis jsou kompatibilním rozšířením existujícího upload vstupu. Upload, přechod
souboru do `available` a vytvoření vazby probíhají v jedné databázové transakci;
selhání po vytvoření blobu transakci vrátí zpět a přes Django Storage API se
best-effort odstraní výhradně nově vytvořený blob. Selhání kompenzace nepřekryje
původní chybu. Procesní pád může nadále zanechat orphan blob nebo stale
`pending`; obecná reconciliace zůstává mimo M3.5b. Nevzniká obecný permission
framework, nový model, migrace, oprávnění ani ACP.
203. Základní UI vytvoření osoby používá existující atomickou službu
`create_person()` a standardní Django permission `people.add_person`, kterou
datová migrace automaticky přiděluje pouze systémové skupině Editor. Čtenář ani
Správce ji tímto rozhodnutím automaticky nezískávají a význam access úrovní se
nemění. Server načítá aktuálního aktivního actora při každém požadavku a
formulář připustí jen access úroveň, kterou actor podle centrální policy smí
vidět. Full-page a HTMX tok zpřístupňují pouze tituly, jméno, příjmení, pohlaví,
aktivní kategorii, poznámku a access; alespoň jedna část jména je povinná.
Narození, úmrtí, vztahy, přílohy, životopis, ověření a lifecycle jsou mimo řez.
Nevzniká vlastní permission, obecný permission framework ani nový ACP.
204. Person-centric UI vytvoření narození a úmrtí používá existující standardní
permissions `events.add_event`, úprava `events.change_event`; obě datová migrace
automaticky přiděluje pouze systémové skupině Editor. Zápisová hranice vždy
znovu načte aktivního actora, vyžaduje viditelnou aktivní osobu a u úpravy také
viditelnou aktivní událost propojenou s touto osobou rolí `born_person`,
respektive `deceased_person`. Actor musí smět zobrazit současnou i navrženou
access úroveň a každé současné nebo navržené strukturované místo. Typy `birth`
a `death` i jejich hlavní role jsou v tomto UI neměnné. `EventParticipant` nemá
vlastní access úroveň; jeho ochrana se odvozuje od osoby a události. Úprava
zachovává identitu události i všechny ostatní účastníky a deleguje na stávající
agregátní Event služby. Změnu společných údajů dovolí jen tehdy, když actor smí
vidět také všechny aktivní osoby ostatních participantů; skrytá osoba tak
nemůže být nepřímo měněna přes sdílenou událost. Nadále platí nejvýše jedna
měkce neodstraněná událost daného životního typu na osobu; archivace tento slot
neuvolňuje. Nevzniká nová permission, obecný permission framework ani nový ACP.
205. Person-centric zápis vztahů používá existující standardní permissions
`people.add_relationship` pro vytvoření a `people.change_relationship` pro
úpravu; datová migrace `accounts.0008` je přiděluje pouze systémové skupině
Editor. Úzké use-cases v `people/use_cases.py` vždy znovu načtou aktivního
actora, vyžadují aktivní viditelnou osobu i protistranu a actor musí smět
zobrazit navrženou access úroveň. Podporované akce jsou rodič a dítě (typ
`biological_parent`, orientace rodič → dítě daná akcí) a partner (symetrický typ
`partner`, uložený jednou). Úprava nikdy nemění typ ani účastníky a dovolí jen
měkce neodstraněnou, nearchivovanou systémovou vazbu těchto dvou typů, kterou
actor vidí a jejíž obě osoby jsou aktivní a viditelné; jinak selže jednotně jako
nenalezená. Zápis deleguje na existující atomické služby `create_relationship`
a `update_relationship` včetně serializace zápisů, kontroly rodičovského cyklu a
duplicity. Obecná hláška porušeného omezení duplicity se převádí na českou
zprávu. Nevzniká nová permission, obecný permission framework ani nový ACP.
206. Skupina Správce získává všechna zápisová oprávnění Editora:
`people.add_person`, `events.add_event`, `events.change_event`,
`people.add_relationship` a `people.change_relationship` (datová migrace
`accounts.0009`, bootstrap demo účtu `stemma-demo-administrator`). Rozhodnutí
uživatele z 25. 11. 2026 je prozatímní („prozatím, možná časem změníme“).
Nahrazuje formulace „Správce je automaticky nezískává“ v bodech 203–205
(osoby, události, vztahy); Správce už měl `people.change_person`. Use-cases,
views ani autorizační logika se nemění, protože kontrolují jen permission.
Čtenář a Editor se nemění; nevzniká nová permission ani ACP.
207. Read-only detail události pod osobou zobrazuje účastníky jen tehdy, je-li
jejich osoba pro actora viditelná podle stávající centrální viditelnosti osob
(`get_visible_people`). Skrytí účastníci se vynechávají bez zástupného řádku,
počtu a stopy v HTML; poznámka účastníka se nezobrazuje. Událost, která
neexistuje, je skrytá nebo jejíž účastník osoba není, končí jednotným 404.
Rozhodnutí uživatele z 29. 11. 2026 (zadání řezu); nevzniká nový model,
migrace, permission ani ACP.
208. Zápis dalších životních událostí osoby (křest, pohřeb, vzdělání,
absolvování, vojenská služba, zaměstnání) používá stejné use-cases a
permissions jako narození a úmrtí. Rozhodnutí uživatele z 29. 11. 2026:
(1) jednou na osobu jsou birth, death, baptism a funeral, opakovatelné jsou
education, graduation, military_service a employment; (2) datum od–do jen u
typů s `EventType.supports_date_range` (education, military_service,
employment), jinde ho server odmítá; (3) název je povinný u opakovatelných
typů, u birth, death, baptism a funeral zůstává nepovinný. Konfigurace typů je
na jednom místě (`events/life_events.py`). Bez nového modelu, migrace,
permission a ACP.
209. Archivace a obnova událostí osoby. Archiv uchovává informaci, která už
nepatří k aktuálnímu pohledu na osobu, ale má se zachovat; není to smazání a
nezaměňuje se s Košem (měkké odstranění a Koš pro události a vztahy jsou
samostatný pozdější řez). Rozhodnutí uživatele z 30. 11. 2026: (1) archivovat
a obnovit lze všechny podporované životní typy včetně narození a úmrtí,
archivace narození a úmrtí vyžaduje potvrzení s upozorněním na odvozené
údaje; (2) archivované události jsou v samostatném seznamu „Archiv“ pod kartou
Události, selectory a use-cases na kartu nejsou vázané; (3) archivované
události se do odvozených údajů nezapočítávají; (4) kontrola duplicity u typů
„jednou na osobu“ (birth, death, baptism, funeral) nepočítá archivované
události v use-cases ani v `events/services.py` — mění pravidlo, podle něhož
dříve archivované narození či úmrtí duplicitu blokovalo (řez 1b, bod 208
zůstává jinak v platnosti) — a obnova je odmítnuta, pokud existuje aktivní
událost téhož typu; (5) archivace, obnova i čtení archivu vyžadují
`events.change_event`, Čtenář a anonym archiv nevidí (jednotné 404);
(6) archivace má nepovinný důvod, archiv jej zobrazuje s datem archivace a
jméno archivujícího nezobrazuje. Bez nového modelu, migrace, permission a ACP.
210. Archivace a obnova vztahů osoby (stejný význam archivu jako v bodě 209,
nezaměňuje se s Košem). Rozhodnutí uživatele z 30. 11. 2026: (1) archivace se
týká vazby jako celku a skryje ji u obou osob, obnovit lze z karty kterékoli z
nich; (2) archivovat lze jen biological_parent a partner (dítě je opačný
pohled), odvozené sourozence ne; (3) samostatný seznam „Archiv“ pod kartou
Vztahy; (4) oprávnění `people.change_relationship`, Čtenář a anonym archiv
nevidí (404); (5) nepovinný důvod, archiv zobrazuje důvod a datum archivace bez
jména archivujícího; (6) archivovaná vazba nadále obsazuje databázovou
unikátnost (podmínka modelu se nemění), pokus o vytvoření stejné vazby vrací
„Taková vazba existuje v archivu; obnovte ji.“; (7) čtení příloh a zdrojů
vztahu v Materials se nemění. Důsledek: všechny dotazy „současného pohledu“
na vazby (přehled, odvození sourozenců, PDF) nově vylučují archivované vazby,
což mění dřívější chování, kdy archivovaná vazba zůstávala v přehledu. Pravidlo
cyklu viz bod 211. Bez nového modelu, migrace, permission a ACP.
211. Archiv a kontrola cyklu rodičovských vazeb. Rozhodnutí uživatele z
30. 11. 2026 (řez 2c): archivovaná rodičovská hrana se do kontroly cyklu
nepočítá, protože archiv slouží i k opravě omylem zadaného směru vazby; vznik i
úprava vazby se řídí tímto pravidlem. Při obnově archivované vazby se kontrola
cyklu provede pod zámkem proti aktivním hranám (s vyloučením obnovované vazby)
a při cyklu se obnova odmítne českou hláškou, vazba zůstane archivovaná. Mění
dřívější pravidlo z řezu 2b (archivovaná hrana cyklus blokovala). Unikátní
omezení a pravidlo duplicity z bodu 210 zůstávají. Bez nového modelu, migrace,
permission a ACP.
212. Archivace, smazání a osobní Koš (události a vazby osoby). Rozhodnutí
uživatele z 30. 11. 2026 (řez 3): (1) archivovat a smazat jsou dvě nezávislé
akce: archiv uchovává, smazání přesune položku do osobního Koše; smazat lze
aktivní i archivovanou položku; (2) Koš je osobní: položku vidí a spravuje jen
ten, kdo ji smazal (`deleted_by`), ostatní uživatelé ji nevidí a akce nad ní
selžou jednotně jako 404; koše všech smí zatím vidět jen admin; (3) admin =
superuser (dřívější výjimku pro demo správce zrušil bod 252).
(4) smazání nemění stav archivace, takže obnova z Koše vrátí položku do stavu
před smazáním (aktivní, nebo Archiv); u aktivní položky se při obnově znovu
kontroluje duplicita a u rodičovské vazby cyklus a obnova se při konfliktu
odmítne českou hláškou; (5) z Koše lze položku obnovit, trvale smazat, nebo
vysypat celý vlastní Koš (admin vysypává jen vlastní Koš, cizí položky maže
po jedné); (6) trvalé smazání je nevratné a kaskádou odstraní účastníky události
a detail úmrtí; položku s připojenými přílohami nebo zdroji nelze trvale smazat
(vazby jsou chráněné), zůstane v Koši a uživatel dostane českou hlášku;
(7) smazaná položka se nevydává nikde mimo Koš. Databázová unikátnost smazanou
vazbu neobsazuje, proto se duplicita při obnově hlídá proti aktivním i
archivovaným vazbám. Koš zdravotních záznamů (samostatný, vázaný na osobu)
zůstává beze změny. Bez nového modelu, migrace, permission a ACP.
213. Koš: kdo smí mazat, vysypání a pojistka nasazení. Rozhodnutí uživatele
z 1. 12. 2026 (doplňuje bod 212): (1) do Koše smí položku (událost, vazbu)
přesunout jen její autor (`created_by`) a admin Koše; položku bez autora
(např. demo data) smí smazat jen admin; archivace se nemění a cizí položku
smí dál archivovat Editor; zákaz se vynucuje v use-casech (`PermissionDenied`
= 403 nad viditelnou položkou, stejně jako odepřená akce bez oprávnění) a UI
skryje akci „Smazat“; (2) pojistku nasazení nahradil bod 252; (3) „Vysypat můj koš“ maže každou položku ve vlastní transakci;
položky s přílohami nebo zdroji zůstanou v Koši (v seznamu s poznámkou a bez
akce „Smazat trvale“, obnovit lze), ostatní se smažou a hláška uvede počty;
server odmítne trvalé smazání takové položky i přímým POST; (4) admin vidí u
položky, kdo ji smazal; důvod smazání vidí vlastník i admin; (5) osoby v Koši
mají stejnou identifikaci jako jinde (`people/identity.py`, jeden cachovaný
zdroj, počet dotazů nezávisí na počtu položek). Bez modelu, migrace,
permission a ACP.
214. Stabilní pořadí jmenovců po smazání nebo archivaci narození. Rozhodnutí
majitele projektu (prosinec 2026): schválen doplněk A k ACP-007 (dokument 12).
Osoba bez viditelného aktivního narození se řadí podle jediného narození, které
actor vidí v archivu nebo v koši; slouží jen k řazení a nic se z něj
nezobrazuje. Cizí koš pořadí ostatních neovlivňuje. Bez modelu, migrace a
permission.

215. Význam trvalého smazání z Koše a neprozrazování. Rozhodnutí majitele
projektu (prosinec 2026), nahrazuje v bodech 212 a 213 zákaz trvalého smazání
položky s přílohami nebo zdroji: (1) trvalé smazání události nebo vazby
v jedné transakci odstraní všechny její spojovací záznamy na přílohy a zdroje
v libovolném lifecycle stavu a pak položku; `Attachment`, `Source`, soubory
ve Vaultu a napojení na jiné objekty se nemění; (2) vede-li na položku
spojení, u něhož actor nevidí úroveň přístupu vazby nebo cíle, případně
nesplní privacy policy přílohy, smazání se zablokuje obecnou hláškou, která
neprozradí počet ani druh napojení; admin Koše nemá výjimku; lifecycle stav
vazby ani cíle viditelnost neovlivňuje; (3) rozhoduje stav po získání zámků;
(4) odpojení je součástí autorizovaného trvalého smazání, nové oprávnění
nevzniká. Bez modelu a migrace.

216. Zdravotní záznamy v osobním Koši. Rozhodnutí majitele projektu
(prosinec 2026): schválen doplněk A k ACP-011 (dokument 12). Smazané
zdravotní záznamy jsou v `/kos/`; vidí a obnoví je jen ten, kdo je smazal, a
admin Koše, oba při splnění všech podmínek ACP-011; záznam bez `deleted_by`
jen admin. Pravidlo je součástí jediné management hranice
(`get_soft_deleted_health_record_management_filter`), kterou používá Koš i
služba obnovy. Trvalé smazání neexistuje, vysypání záznamy přeskakuje.
Seznam smazaných u osoby a jeho URL obnovy jsou zrušeny. Uzavírá známý dluh
o dvou koších. Bez modelu, migrace a permission.

217. Alternativní jména osoby (prosinec 2026). Zápis `PersonName` jde přes
doménové služby a actor-aware use-cases (vytvořit, upravit, archivovat,
obnovit z archivu); `normalized_value` počítá vždy server. Oprávnění jsou
existující `people.add_personname` a `people.change_personname`; systémové skupiny je nedostávaly; od bodu 219 je dostává Editor. Podle bodu 184 je lokální DEBUG
demo Editor a Správce dostávají přímo na účtu. Čtení se řídí přístupovou
úrovní jména, archiv vidí jen držitel `change_personname`. Římské pořadí
jmenovců se počítá jen z hlavního jména. Bez modelu, migrace a ACP.

218. Viditelnost alternativních jmen pro anonyma (prosinec 2026). Schváleno
majitelem projektu: anonym vidí jen veřejná alternativní jména veřejné osoby
(konzistentně s vyhledáváním), nevidí akce ani archiv (404). Kód se nemění.

219. Oprávnění skupiny Editor pro alternativní jména (prosinec 2026). Schváleno:
systémová skupina Editor dostává `people.add_personname` a `people.change_personname`
datovou migrací `accounts.0010`, takže se projeví i v ostrém provozu po `migrate`.
Demo Editor je dostává jen přes skupinu, přímé přidělení na účtu bylo zrušeno.
Doplněk (prosinec 2026): skupina Správce dostává tytéž dvě oprávnění migrací
`accounts.0011`, protože podle dokumentu 04 má Správce všechna zápisová oprávnění
Editora. Přímé přidělení demo Správci bylo zrušeno, demo účty je mají jen přes skupiny.
Čtenář je nemá.

220. Typ „Jazyková podoba jména“ (prosinec 2026). Schváleno: nový řádek
`language_variant` v lookup tabulce `NameType` datovou migrací `people.0011`
(sort_order 35, hned za alternativním zápisem s 30; ostatní pořadí beze změny).
Bez změny modelu.

221. Vztahy péče a další typy rodičů v UI (prosinec 2026). Schváleno: u rodiče a
dítěte se volí biologický (výchozí), adoptivní, nevlastní nebo pěstounský typ z
whitelistu na serveru; nová akce poručník / svěřenec (`guardian`) s volbou směru
a obdobím. Typ lze měnit jen mezi rodičovskými typy, s opakovanou kontrolou
duplicity a cyklu. Sourozenci se dál odvozují jen z `biological_parent`.
`guardian` do kontroly cyklu nepatří: není to rodičovský (původový) vztah, takže
například dítě smí být později ustanoveno poručníkem svého rodiče. Bez změny
modelu a migrace.

222. Oprávnění pro místa, bydliště a hrobová místa (prosinec 2026). Schváleno
majitelem projektu: skupiny Editor a Správce dostávají datovými migracemi
standardní `add` a `change` pro `Place`, `Residence`, `GraveSite` a
`PersonGraveSite`, vždy v řezu, který je potřebuje (`Place`: `accounts.0012`).
Čtenář ani anonym nic nedostávají. Demo účty mají oprávnění jen přes skupiny.

223. Systémové typy míst (prosinec 2026). Schváleno: datová migrace
`places.0010` plní dosud prázdný katalog `PlaceType` kódy `region`, `district`,
`municipality`, `municipality_part`, `cemetery`, `church`, `building` a `other`.
Stát typem není, protože ho nese pole `country`.

224. Duplicitní místo (prosinec 2026). Schváleno: shodný normalizovaný název se
neblokuje. Existuje-li takové místo viditelné pro uživatele, formulář na něj
upozorní a vytvoření vyžaduje potvrzení „Přesto vytvořit“ (kontroluje i
use-case). Shoda s místem, které uživatel nevidí, se neoznamuje. Při úpravě
místa se shoda nekontroluje.

225. Archiv míst (prosinec 2026). Schváleno: místo se archivuje, ale nemaže;
Koš pro místa nevzniká. Archivovaná místa vidí jen držitel
`places.change_place`. Nenabízejí se k výběru, u existujících záznamů se jejich
název zobrazuje dál. Mění to bod 196 a zápisovou hranici z bodu 204 jen pro
archivovaná místa: událost jejich název dál ukazuje a lze ji upravit,
archivovat i smazat, aniž by o místo přišla. Skryté nebo smazané místo se
u události chová jako dosud. Neviditelné nadřazené místo se v detailu vynechá
beze stopy; úprava bez volby nadřazeného místa ho zachová.

226. Zápis bydlišť (prosinec 2026). Schváleno: Editor a Správce přidávají,
upravují, archivují a obnovují bydliště z karty osoby (`accounts.0013`). Osobu
určuje jen URL. Místo se vybere ze seznamu, nebo se zadá název a typ nového;
obojí najednou je chyba formuláře. Nové místo vznikne v téže transakci,
vyžaduje i `places.add_place` a přebírá úroveň přístupu ukládaného bydliště,
aby název místa skrytého záznamu neprozradila sekce Místa. Bydliště s místem,
které uživatel nevidí, se nedá upravit ani archivovat (404), stejně jako
životní událost.

227. Archiv bydlišť a vazeb na hrob (prosinec 2026). Schváleno: chová se jako
archiv událostí a vazeb osob, tedy samostatný Archiv pod kartou a oddíl
v souhrnném archivu osoby, důvod je nepovinný. Karta osoby a PDF ukazují jen
nearchivované záznamy; tím se mění chování z bodů 194 a 195. Kontrakt
historických selektorů zůstává, aktuální pohled je nad nimi jen filtrem.
Archiv vidí držitel oprávnění `change` pro daný záznam, ostatním vrací 404.
Pro vazby na hrob platí totéž od řezu, který přidá jejich zápis.

228. Překryv bydlišť (prosinec 2026). Schváleno: časově se překrývající
bydliště jsou dovolená a formulář na ně neupozorňuje.

229. Koš bydlišť (prosinec 2026). Schváleno: aktivní i archivované bydliště
smí do osobního Koše přesunout jen jeho autor a admin Koše (bod 213). Obnova
ho vrátí do stavu před smazáním. Trvalé smazání a vysypání odpojí přílohy a
zdroje podle bodu 215 a blokují je jen napojení, ke kterým uživatel nemá
přístup. Místo ze seznamu zůstává. Název místa, které uživatel nevidí, Koš
neukazuje.

230. Zápis hrobových míst (prosinec 2026). Schváleno: Editor a Správce
připojují osobu k novému, nebo existujícímu viditelnému nearchivovanému hrobu,
vždy s rolí (`accounts.0014`). Nový hrob, vazba a případné nové místo vznikají
v jedné transakci se stejným přístupem a ověřením; dál se upravují zvlášť.
Existující hrob se hledá bez diakritiky podle hřbitova, lokality, oddílu, řady
a čísla. Vazba (role, poznámka, přístup, ověření) se upravuje odděleně od
hrobu. Archivuje se jen vazba, hrob ne (bod 227).

231. Společný hrob (prosinec 2026). Schváleno: údaje hrobu smí měnit držitel
`places.change_gravesite`, který vidí všechny nesmazané osoby napojené
nesmazanou vazbou; archivovanou osobu vidí jen držitel
`people.view_archived_person`. Jinak se úprava odmítne obecnou hláškou bez
počtu a jmen. Formulář upozorní, že změna platí pro všechny osoby u hrobu. Hrob
s místem, které uživatel nevidí, upravit nelze (404).

232. Duplicitní vazba na hrob (prosinec 2026). Schváleno: druhou aktivní vazbu
téže osoby, hrobu a role odmítne use-case při vytvoření, změně role i obnově.
Je-li stejná vazba v archivu, hláška při vytvoření a změně role doporučí
obnovu. Kontrola nezávisí na viditelnosti vazby, stejně jako u vazeb osob.
Databázové omezení nevzniká.

233. Pohřeb a hrob (prosinec 2026). Schváleno: v databázi se nepropojují,
aby se fakt neukládal dvakrát. Formulář nového hrobu jen předvyplní místo
z viditelného aktivního pohřbu osoby, pokud ho uživatel vidí a není
archivované; uživatel ho může změnit. Tím je uzavřená otázka z 30. 11. 2026.

234. Koš vazeb na hrob (prosinec 2026). Schváleno: vazbu osoby na hrob smí do
osobního Koše přesunout jen její autor a admin Koše (bod 213). Obnova ji vrátí
do stavu před smazáním; mezi aktivní jen tehdy, když nevznikne aktivní
duplicita (bod 232). Trvalé smazání a vysypání smaže jen vazbu, hrob zůstává.

235. Skryté místo na kartě osoby a v PDF (prosinec 2026). Schváleno: karta
osoby ani PDF nesmí u viditelného bydliště nebo hrobu ukázat název místa,
které uživatel nevidí (neviditelná úroveň přístupu nebo smazané místo). Název
se vynechá beze stopy, stejně jako v Archivu a Koši; samotný záznam zůstává.
Nahrazuje tu část bodu 194 a 195, podle které Place není samostatnou
autorizační vrstvou. Archivované místo se dál zobrazuje (bod 224).

236. Další sňatek téže dvojice (prosinec 2026). Schváleno: je povolený,
například civilní a církevní obřad. Existuje-li už viditelný aktivní sňatek
dvojice, formulář upozorní a vyžaduje **Přesto vytvořit**. Skrytý ani
archivovaný sňatek upozornění nevyvolá.

237. Rozvod (prosinec 2026). Schváleno: lze ho zapsat jen k manželovi
z viditelného aktivního sňatku a vždy s oběma manžely. Dvojici už rozvedenou
podle bodu 242 server odmítne. Osobě bez sňatku se místo formuláře řekne, že je
nejdřív potřeba zapsat sňatek.

238. Manželé v hotové události (prosinec 2026). Schváleno: nelze je vyměnit.
Chybně zadaná událost se smaže a založí znovu, stejně jako u vztahů.

239. Popisky účastníků (prosinec 2026). Schváleno: událost na kartě vedlejšího
účastníka ukazuje jeho roli a jména viditelných hlavních osob, například
„Svědek · Sňatek: Jan Novák a Anna Nováková“; skrytá hlavní osoba se vynechá
beze stopy. Jména se neskloňují. U sňatku a rozvodu je na kartě manžela jméno
toho druhého („Sňatek · Jan Novák“). Stejně v detailu, archivu a PDF. Úprava,
archivace a smazání se nabízejí jen na kartě hlavní osoby.

240. Společné události manželů (prosinec 2026). Schváleno: úprava, archivace,
smazání i obnova sňatku a rozvodu platí pro oba manžele a potvrzení na to
upozorní. Smazat smí jen autor a admin Koše (bod 213).

241. Stěhování (prosinec 2026). Schváleno: k zápisu se nenabízí, změnu bydliště
vyjadřují období na kartě Bydliště. Uložené události `relocation` se dál
zobrazují.

242. Bývalé manželství (prosinec 2026). Schváleno: dvojice je rozvedená, když
mezi ní existuje viditelný rozvod a žádný její viditelný sňatek prokazatelně
nenásleduje po posledním rozvodu. Nejisté (přibližně, před, po) nebo neznámé
datum se za prokazatelné nepovažuje. Úmrtí na označení nemá vliv.

243. Manželství se odvozuje ze sňatku (prosinec 2026). Schváleno: vztah manžel
nebo manželka se neukládá, karta Vztahy a PDF ho odvodí u obou osob ze sňatku
se dvěma účastníky v roli `spouse`. Typ vazby `spouse` se k zápisu nenabízí;
už uložené vazby se dál zobrazují. Existuje-li vazba i sňatek, osoba se ukáže
jednou. Více sňatků dvojice je jedna položka s více odkazy. Sňatek bez známého
data se zapíše s neznámým datem.

244. Odvozování jen z viditelného (prosinec 2026). Schváleno: vstupem jsou
pouze viditelné, nearchivované a nesmazané události a viditelné osoby. Skrytý
manžel nebo kmotr se vynechá beze stopy, skrytý rozvod se nijak nenaznačuje.

245. Kmotrovství se odvozuje ze křtu (prosinec 2026). Schváleno: vztah vyplývá
z role `godparent` u události `baptism`; u křtěnce se zobrazí kmotr, u kmotra
kmotřenec. Typ vazby `godparent` se k zápisu nenabízí, uložené vazby se dál
zobrazují a s křtem téže dvojice se sloučí do jedné položky.

246. Správa vedlejších účastníků (prosinec 2026). Schváleno: nabízejí se role
z `AllowedEventRole` daného typu kromě hlavní role a role `parent`, u jiné
události navíc kromě `child`, `spouse` a `godparent`. Účastník uložený
s nenabízenou rolí zůstává zachován a lze ho jen odebrat. Spravuje držitel
`events.change_event` na kartě hlavní osoby za podmínek bodu 204; přidat lze
jen viditelnou aktivní osobu. Hlavní osobu nelze přidat do další role, osobu
u účastníka nelze vyměnit a poznámku ukazuje jen formulář správy.

247. Jiná událost (prosinec 2026). Schváleno: typ `other` má povinný název,
neúplné datum s možností období od–do a u osoby se může opakovat. Hlavní osoba
má roli `subject`.

248. Ruční sourozenecké vazby (prosinec 2026). Schváleno: nabízí se `sibling`
(biologické sourozenectví bez známých rodičů), `adoptive_sibling`,
`step_sibling` a `social_sibling`. Vazbu `sibling` server odmítne, když pro
uživatele viditelně vyplývá ze společného rodiče; skrytý rodič se nenaznačuje.
Typ lze změnit jen mezi sourozeneckými typy. Kontrola platí při vytvoření a
změně typu, ne při obnově nebo úpravě už uložené vazby.

249. Rodinné přátelství a jiná vazba (prosinec 2026). Schváleno: nabízí se
`family_friend` a `other`. U `other` je poznámka povinná, protože jen ona říká,
co vazba znamená; proto ji ukazuje karta, archiv, Koš i PDF. Poznámky ostatních
vazeb se dál nezobrazují.

250. Nastavení produkce (prosinec 2026). Schváleno: při `STEMMA_ENV=production`
se nastavení čte z proměnných prostředí. Povinné jsou `STEMMA_SECRET_KEY`,
`STEMMA_ALLOWED_HOSTS` a `STEMMA_DATA_DIR`; chybí-li některá, aplikace se
nespustí a vyjmenuje je. `DEBUG` v produkci zapnout nejde. Vývoj dál používá
`config/settings_local.py`. SQLite běží v režimu WAL, na zámek čeká 20 s a
zápisové transakce jsou `IMMEDIATE`.

251. HTTP a HTTPS (prosinec 2026). Schváleno: výchozí je HTTP v domácí síti.
`STEMMA_HTTPS=1` zapne zabezpečené cookies a důvěru v hlavičku
`X-Forwarded-Proto` reverzní proxy. Bez HTTPS jdou hesla po síti nešifrovaně.

252. Admin Koše je jen superuser (prosinec 2026). Schváleno: dočasná výjimka
pro lokálního demo správce z bodů 212 a 213 je zrušena. `check --deploy` selže
chybou `common.E002`, existuje-li v produkční databázi účet s předponou
`stemma-demo-` (i neaktivní), a chybou `common.E003`, nejde-li databáze přečíst.

253. Změna vlastního hesla (prosinec 2026). Schváleno: každý přihlášený uživatel
si smí změnit heslo na `/ucet/heslo/` po zadání současného. Ostatní přihlášení
téhož účtu tím skončí. Nová role ani oprávnění nevzniká.

254. Zálohy na vyžádání (prosinec 2026). Schváleno: hlavní záloha jde na NAS,
vedlejší se stáhne do počítače prohlížečem. Automatické spouštění nevzniká.
Zálohy se samy nemažou, mazání je na majiteli.

255. Obsah zálohy (prosinec 2026). Schváleno: jeden ZIP s konzistentní kopií
databáze, všemi přílohami, které databáze eviduje, a soupisem (verze formátu,
čas, commit aplikace, stav migrací, SHA-256 každého souboru). Tajný klíč ani
`.env` v záloze nejsou. Původní rozhodnutí zálohu nešifrovat nahradil bod 262.
Příloha ve stavu „Dostupný“ musí v záloze být; chybí-li na disku její soubor
nebo nesouhlasí-li jeho otisk, záloha skončí chybou s číslem přílohy.

256. Ověření a cíl zálohy (prosinec 2026). Schváleno: každá záloha se po zápisu
celá přečte z cíle. Dokud ověřená není, nemá platný název. Cílová složka musí
obsahovat značku `.stemma-zalohy`, kterou jednou vytvoří
`prepare_backup_target`; ten odmítne složku na stejném disku, jako jsou data,
pokud to majitel výslovně nedovolí. Bez značky záloha skončí chybou, protože
odpojený NAS by jinak vypadal jako úspěch.

257. Obnova (prosinec 2026). Schváleno: jen z příkazové řádky a při zastavené
aplikaci, v prohlížeči není. Do neprázdného cíle jde jen s přepínačem
a původní data přesune stranou. Zálohu z novější verze aplikace odmítne.
Přihlášení uložená v záloze se neobnovují, uživatelé se přihlásí znovu.

258. Kdo smí zálohovat (prosinec 2026). Schváleno: zálohu na stránce `/zalohy/`
vytváří a stahuje jen aktivní superuser, pro ostatní včetně Správce stránka
neexistuje (404). Záloha obsahuje i soukromé přílohy, ke kterým podle ACP-012
přístup v aplikaci nemá ani superuser, a otisky hesel; je to vědomá výjimka
provozní zálohy, aplikační přístup k přílohám se nemění. Stažení vyžaduje
znovu zadat heslo. Server zaznamená jen „odesláno“ a ukáže SHA-256 souboru.

259. Připomínka zálohy (prosinec 2026). Schváleno: superuser vidí na Přehledu
stáří poslední ověřené zálohy na NAS a posledního odeslání do počítače.
Upozornění se zvýrazní, když záloha na NAS chybí nebo je starší než 14 dní.
Údaj se bere ze souboru se stavem v datové složce, ne z NASu. Zálohu smazanou
z NASu stav zapomene při otevření stránky Zálohy.

260. Místo provozu (prosinec 2026). Schváleno: Stemma poběží na Funboxu
(Kubuntu, Docker Compose) jen v domácí síti. Vystavení do internetu schváleno
není. Schválena je příprava nasazení, samotné nasazení provede majitel podle
dokumentu 13; bod 145 jinak platí dál.

261. Umístění dat (prosinec 2026). Schváleno: databáze, přílohy a pracovní
soubory záloh leží mimo kontejner na místním disku Funboxu. Databáze nikdy
neběží přímo z NASu. NAS připojuje hostitel a jeho výpadek nebrání běhu
aplikace.

262. Šifrování záloh (prosinec 2026). Schváleno: každá záloha je šifrovaná, na
NAS, na místní disk i při stažení. Mění to bod 255. Důvod: přístupová práva
cílového NASu data neochrání. Formát je ZIP bez komprese s WinZip AES-256
(verze formátu 2), šifrovaná je každá položka včetně soupisu. Názvy položek
a velikosti ZIP nešifruje; prozradí počet příloh a náhodné klíče souborů, ne
názvy ani obsah. Nešifrovanou zálohu Stemma odmítne.

263. Šifrovací klíč (prosinec 2026). Schváleno: klíč je náhodný, 256 bitů, a jeho
zapsaný text je heslem ZIPu. Leží v datové složce v `zaloha.klic` s právy 0600
(cestu mění `STEMMA_BACKUP_KEY_FILE`). `create_backup_key` ho jednou vypíše
a existující nepřepíše, `check_backup_key` porovná opis. Majitel drží opis mimo
Funbox i NAS; bez klíče nejde zálohu otevřít. Bez klíče se nezálohuje
a `nasadit.sh` neaktualizuje. Ověření a obnova se na klíč zeptají
s přepínačem `--ask-key`.

264. Datum v jednom poli (leden 2027). Schváleno: datum je ve formulářích jedno
textové pole. Stemma z textu určí přesnost, upřesnění a části data, struktura
v databázi se nemění. Co nerozpozná, neuloží a vysvětlí proč; nikdy nehádá.

265. Otevřené období (leden 2027). Schváleno: `range` smí mít jen začátek
(„od 1990“), nebo jen konec („do 1990“), vždy aspoň jedno, a jen u typů
s podporou období. Prázdný konec znamená „konec není uveden“, ne „trvá dodnes“.
Hodnoty výčtu ani sloupce se nemění; duplicity hlídají dvě nová omezení vztahů.

266. Původní zápis nepřebíjí datum (leden 2027). Schváleno:
`original_date_text` je doslovný zápis z pramene. Zobrazuje se strukturované
datum, původní zápis samostatně jen tehdy, když strukturované datum chybí.

267. Vzhled bez zaoblených rohů (leden 2027). Schváleno: všechny plochy, tlačítka,
pole, čtverce s iniciálami a dialogy mají ostré rohy. Kulaté jsou jen značky
událostí na časové ose a ukazatel načítání. Hlavní navigace je na PC svislý pruh
84 px, horní lišta zůstává jen na tabletu a telefonu. Písma Inter a Source
Serif 4 jsou součástí aplikace.

268. Karta osoby nemá záložky (leden 2027). Schváleno: rodina, život, přílohy,
text o osobě a zdraví jsou na jedné stránce. Adresy bývalých záložek zůstávají
platné a otevřou kartu u příslušné části.

269. Časová osa Život (leden 2027). Schváleno: spojuje události, bydliště a
hrobová místa. Je to jen zobrazení, nic se neukládá podruhé. Neznámé datum je až
za známými, hrob poslední.

270. Boční panel pro zápis (leden 2027). Schváleno: přidání, úpravy a potvrzení
na kartě osoby se otevírají v panelu nad kartou. Přímé otevření adresy a
prohlížeč bez JavaScriptu dostanou celou stránku s kartou a otevřeným panelem.

271. Rychlé přidání rodiny (leden 2027). Schváleno: nová osoba vznikne
z políčka v části Rodina rovnou s vazbou, a to celá, nebo vůbec. Dítě má dvě
biologické vazby, manžel sňatek (bod 243), sourozenec vazby na společné rodiče
a bez nich vazbu `sibling` (bod 248). Shoda jména s viditelnou osobou vyžaduje
potvrzení. Vzniklé záznamy mají přístup nové osoby.

## 2. Otevřené otázky

### Rozpracované řezy

Žádná otevřená otázka. Propojení pohřbu s hrobem uzavírá bod 233.

### Kontrola před nasazením

Postup popisuje `13_NASAZENI_A_ZALOHY.md`.

- V produkci nesmí existovat demo účty (`bootstrap_demo_accounts`) ani
  demo data.
- Před nasazením musí projít `python manage.py check --deploy`; demo účet
  v produkční databázi vrací chybu `common.E002` (bod 252).

### Známý dluh

- Uzavřeno bodem 216: zdravotní záznamy jsou v osobním Koši (`/kos/`).

### Implementace a provoz

- Jak dlouho se bude uchovávat auditní historie?
- Bude podporován offline režim?

### Budoucí funkce

- Jak přesně se bude zobrazovat rodokmen?
- Jak bude řešeno slučování duplicit?
- Jaké další exportní formáty kromě PDF/A4 profilu osoby budou podporovány?
- Bude podporován GEDCOM?
- Zda bude „Příběh nebo vzpomínka“ samostatná entita, nebo typ dokumentu či poznámky.
- Zda bude později zaveden univerzální model tvrzení pro zdrojování jednotlivých polí.

## 3. Uzavřené dřívější otázky

- Podporovaným základem jsou Python 3.14 a Django 5.2 LTS; M0 byl ověřen na Pythonu 3.14.6 a Django 5.2.16.

- Aplikace, databáze i přílohy budou na Funboxu v domácí síti (body 260 a 261).
- Zálohování a obnova databáze i příloh jsou určeny (body 254 až 257); jednotlivé verze příloh se neuchovávají.
- První nasazení používá přihlášení jménem a heslem; heslo si uživatel mění sám (bod 253).
- Zdravotní záznam je samostatná entita.
- Typy částečných a nejistých dat pro první verzi jsou určeny.
- Základní role jsou Čtenář, Editor a Správce; návštěvník je anonymní uživatel.
- Přílohy a zdroje používají explicitní spojovací modely.
- Audit je na úrovni objektové operace i jednotlivých změněných polí.
- Technický návrh Django aplikací a pořadí migrací jsou určeny.
