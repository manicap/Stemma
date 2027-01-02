# Návrh UI/UX

**Dokument:** 10  
**Verze:** 0.52
**Stav:** schválený pracovní základ  
**Datum revize:** 2. 1. 2027

## 1. Účel dokumentu

Tento dokument definuje základní podobu, strukturu a chování uživatelského rozhraní aplikace **Stemma** pro první verzi a interaktivní prototyp.

Stemma není primárně genealogický program. Je to studijní a poznávací nástroj o předcích, doplněný o aktuální členy rodiny a další osoby významné pro rodinný příběh.

## 2. Základní charakter rozhraní

Rozhraní musí být:

- jednoduché a intuitivní na první pohled,
- vizuálně klidné a nepřeplácané,
- domácí a lidské, ale profesionálně zpracované,
- vhodné pro čtení a poznávání osoby, nikoli jen pro správu databázových polí,
- použitelné pro méně technicky zkušené uživatele,
- konzistentní napříč celou aplikací.

Pokročilé funkce nesmějí překážet běžnému prohlížení. Mají se zobrazovat až ve chvíli, kdy jsou potřeba a kdy k nim má uživatel oprávnění.

## 3. Responzivita a dotykové ovládání

Aplikace bude navržena pro:

- počítače,
- tablety,
- mobilní telefony.

Ovládání musí být plnohodnotně použitelné myší i dotykem.

Pravidla:

- tlačítka a klikací plochy budou dostatečně velké,
- mezi ovládacími prvky budou bezpečné rozestupy,
- žádná důležitá funkce nebude dostupná pouze po najetí myší,
- text bude čitelný bez nutnosti přibližování,
- formuláře budou vhodné pro dotykovou klávesnici,
- mobilní zobrazení zachová kontext právě vybrané osoby.

## 4. Designový systém a motivy

Rozhraní bude od začátku připraveno pro změnu vzhledu pomocí designových proměnných a znovu použitelných komponent. Budoucí podrobné nastavení vzhledu bude součástí profilu přihlášeného uživatele, ale v první verzi zůstane neaktivní.

Od první verze budou existovat dva rovnocenné základní motivy:

1. **Stemma světlý**
2. **Stemma tmavý**

Nejde o dvě odlišná rozhraní. Oba motivy používají:

- stejné rozložení,
- stejné komponenty,
- stejné ovládání,
- stejné významy stavů,
- stejné funkční chování.

Liší se pouze vizuálním zpracováním.

Přepínač světlého a tmavého režimu je v nabídce účtu, nepřihlášenému vedle tlačítka **Přihlásit se**. Volba nepřihlášeného uživatele se uloží lokálně v prohlížeči. Později ji bude možné ukládat i k uživatelskému profilu.

Výchozím vzhledem je tmavý motiv. Pokud prohlížeč ještě nemá uloženou volbu,
Stemma se otevře tmavě bez ohledu na systémové nastavení. Volba každého
uživatele se ukládá lokálně v prohlížeči; později bude patřit do uživatelského
Nastavení, nikoli do samostatného řešení vytvořeného pouze pro motiv.

### 4.1 Světlý motiv

Charakter:

- teplý,
- světlý,
- vzdušný,
- klidný,
- připomínající moderní rodinný archiv.

Základní barevné proměnné:

```css
:root,
[data-theme="light"] {
  --color-page: #EEF1F0;
  --color-surface: #FAFAF7;
  --color-surface-muted: #E8ECEB;

  --color-text: #202B30;
  --color-text-muted: #56646A;
  --color-border: #CFD7D8;

  --color-primary: #3F6473;
  --color-primary-hover: #3C5E6B;
  --color-primary-soft: #DCE7EA;

  --color-male: #1F56A8;
  --color-female: #A8322F;

  --color-success-bg: #E5F2DF;
  --color-success-text: #35602F;
  --color-info-bg: #E2EEF4;
  --color-info-text: #315C70;

  --color-danger: #B64242;
  --color-warning: #B07A2E;
  --color-shadow: rgba(38, 49, 53, 0.10);
}
```

### 4.2 Tmavý motiv

Charakter:

- grafitový,
- elegantní,
- klidný,
- vhodný pro večerní používání,
- bez čisté černé a bez neonových akcentů.

Základní barevné proměnné:

```css
[data-theme="dark"] {
  --color-page: #10171B;
  --color-surface: #172126;
  --color-surface-muted: #1E2B31;

  --color-text: #E7ECEC;
  --color-text-muted: #9BA9AE;
  --color-border: #304148;

  --color-primary: #88ADBC;
  --color-primary-hover: #9ABCC8;
  --color-primary-soft: #243B45;

  --color-male: #93BDF5;
  --color-female: #F2A7A2;

  --color-success-bg: #243B2A;
  --color-success-text: #A9D6A2;
  --color-info-bg: #263B46;
  --color-info-text: #A7CEDF;

  --color-danger: #E07B7B;
  --color-warning: #D6A352;
  --color-shadow: rgba(0, 0, 0, 0.32);
}
```

### 4.3 Použití barev

- Tlumená modrošedá je hlavní akcentní barva aplikace.
- Text má vůči všem plochám motivu kontrast nejméně 4,5 : 1.
- Odkazy mají akcentní barvu, nikdy výchozí barvu prohlížeče.
- Používá se pro hlavní tlačítka, vybranou osobu, ikony, odkazy a indikátor načítání.
- Jména mužů uvedená jako druhotné informace nebo odkazy se výchozím způsobem zobrazují modře.
- Jména žen uvedená jako druhotné informace nebo odkazy se výchozím způsobem zobrazují červeně.
- Barevné rozlišení pohlaví se nepoužívá na hlavní jméno osoby v záhlaví.
- Význam chyby, varování nebo zamčení nesmí být vyjádřen pouze barvou; vždy jej doplní text nebo ikona.

### 4.4 Tvary, písma a rozměry

- Plochy, tlačítka, pole, čtverce s iniciálami a dialogy mají ostré rohy.
  Kulaté jsou jen značky událostí na časové ose a ukazatel načítání (bod 267).
- Text je písmem Inter, nadpisy Source Serif 4. Soubory s českými znaky i jejich
  licence (SIL OFL 1.1) jsou v `people/static/people/fonts/`, nic se nenačítá
  z cizího serveru. Náhrada je `system-ui` a `Georgia, serif`.
- Základní text má 15 px, popisky 13 px, dotykové plochy nejméně 44 px. Výjimkou
  je slovo „Plánováno“ pod ikonou (11 px).
- Obsah využívá celou šířku okna. Souvislý text má řádek nejvýš asi 75 znaků,
  samostatný formulář nejvýš 48 rem.

## 5. Globální aplikační shell

Na PC (nad 64 rem) tvoří rámec svislý pruh široký 84 px s ikonou a textem pod
ní. Ikony jsou vložené SVG. Horní lišta tam není. Na tabletu a telefonu zůstává
lišta s tlačítkem **Menu**, které otevře tutéž navigaci jako vysouvací panel.
Zavřený panel není součástí focus ani accessibility toku.

Navigace obsahuje Přehled, Osoby, Rodokmen (neaktivní, „Plánováno“), Místa a podle
oprávnění Koš a Zálohy. Ostatní plánované oblasti jsou jen na stránce Přehled.
Aktivní sekce je zřetelně označená.

Od 44 rem výš se seznam osob a obsah posouvají samostatně, na telefonu se
posouvá celá stránka.

### 5.0 Sekce Místa

Jednosloupcová stránka: seznam s hledáním, detail a formuláře se vyměňují
v oblasti `#place-content` přes HTMX, bez JavaScriptu fungují jako celé
stránky. Upozornění na shodný název se ukáže až po odeslání, spolu s volbou
„Přesto vytvořit“. Archiv je samostatný seznam dostupný z tlačítka
„Archiv (N)“.

### 5.0a Stránka Zálohy

Dvě karty (NAS, počítač) a pod nimi seznam záloh. Superuser má odkaz v hlavní
navigaci a na Přehledu připomínku, která se po 14 dnech nebo bez zálohy
zvýrazní barvou chyby i textem.

### 5.1 Nabídka účtu

Je dole v pruhu, na tabletu a telefonu vpravo v liště. Otevírá ji čtverec
s iniciálami a obsahuje jméno, přepnutí motivu, **Změnu hesla** a **Odhlásit se**.
Nepřihlášený tam má přepnutí motivu a **Přihlásit se**. Na telefonu je v liště
i tlačítko **Osoby** pro seznam osob.

### 5.2 Nabídka „⋯“

Méně časté akce řádků (Upravit, Archivovat, Smazat) jsou v nabídce „⋯“. Je to
nativní `<details>`, funguje proto i bez JavaScriptu. Skript doplňuje zavření
klávesou Escape a kliknutím mimo, návrat fokusu, otevření nejvýš jedné nabídky
a otevření nahoru, kdyby se dolů nevešla.

## 6. Přehled a pracovní sekce Osoby

Kořenová obrazovka Přehled je budoucím vstupním bodem celé rodinné databáze.
Architektonicky počítá s osobami, rodokmenem, společnými dokumenty, kronikami,
matrikami, místy, dalšími zdroji a osobním prostorem. Zobrazuje pouze již
existující actor-visible data; ostatní moduly mají jasný plánovaný stav.

Sekce Osoby zachovává uvnitř globálního shellu dvousloupcový pracovní model:

- vlevo je seznam osob široký 292 px: nadpis a **+ Osoba** v jednom řádku, pod nimi hledání a filtry,
- vpravo je detail vybrané osoby.

Kliknutí na osobu změní detail vpravo bez opuštění sekce Osoby.

### Tablet

- globální navigace se přesune do vlastního vysouvacího panelu,
- sekce Osoby zachová dvousloupcové rozhraní seznam + detail, dokud pro ně
  zůstává dostatečná šířka.

### Telefon

- globální navigace se otevírá samostatným mobilním mechanismem,
- detail osoby se zobrazuje přes celou obrazovku,
- seznam osob se otevírá jako panel vysunutý zleva,
- panel zabírá přibližně 85 % šířky,
- lze jej zavřít tlačítkem, klepnutím mimo panel nebo klávesou Escape,
- po výběru osoby se panel automaticky zavře.

## 7. Seznam osob

### 7.1 Jeden záznam

Každá osoba zabírá přibližně dva textové řádky.

Vlevo:

- čtverec s iniciálami přes výšku obou řádků.

Vpravo nahoře:

- jméno,
- příjmení,
- případná automaticky dopočítaná římská číslice.

Jméno má barvu podle kapitoly 4.3, u vybrané osoby barvu textu.

Vpravo dole:

- datum nebo rok narození,
- datum nebo rok úmrtí, pokud existuje,
- kategorie osoby.

Příklad:

`Jan Novák II.  `  
`12. 3. 1842–6. 8. 1901 · Přímá rodina`

Vybraná osoba je podbarvená a má `aria-current`.

Římské pořadí a životní data se pro každého uživatele odvozují pouze
z osob, událostí a dalších zdrojů, které tento uživatel smí vidět podle
aktuální access a lifecycle policy. Římské pořadí se proto počítá ve
viditelné kohortě a může se podle oprávnění lišit.

### 7.2 Vyhledávání

Nad seznamem bude vyhledávací pole s našeptávačem.

**Implementovaný stav:** pole po krátké prodlevě aktualizuje přes HTMX návrhy i
seznam bez obnovení shellu. Návrhy jsou omezené na osm položek, ukazují jméno,
viditelný údaj narození a kategorii a lze je procházet Tab nebo šipkami a
potvrdit Enterem. Escape zavře návrhy a vrátí fokus do pole. Prázdný vstup
návrhy nezobrazuje a ponechá seznam řízený kategorií a řazením.

Vyhledávání pracuje minimálně s:

- jménem,
- příjmením,
- rodným příjmením,
- dalšími jmény,
- přezdívkou,
- rokem narození.

Pokud našeptávač nenajde shodu, zobrazí:

> Nebyla nalezena žádná odpovídající osoba.

Stejná informace se zobrazí také v prostoru seznamu. Editor a Správce mohou navíc vidět akci **+ Přidat novou osobu**.

### 7.3 Filtr kategorie

Pod vyhledáváním bude rozbalovací filtr:

- Všechny osoby,
- Přímá rodina,
- Ostatní rodina,
- Blízcí rodině,
- Duchovní,
- Další související osoby.

Aktivní filtr musí být stále zřetelně viditelný.

Implementované menu používá existující aktivní kategorie; již přiřazená
neaktivní kategorie zůstává dostupná pouze tehdy, pokud ji má některá viditelná
osoba. Výchozí volba je **Všechny osoby**.

### 7.4 Řazení

Rozbalovací nabídka řazení obsahuje:

- Od nejmladších – výchozí,
- Od nejstarších,
- Příjmení A–Z,
- Příjmení Z–A,
- Jméno A–Z,
- Jméno Z–A.

Osoby bez známého data narození se při řazení podle věku zobrazí až za osobami se známým datem.

Vyhledávání, filtr a řazení fungují současně.

Ovládací prvky tvoří jediný kombinovaný stav `q`, `category` a `sort`. HTMX mění
jen návrhy a levý seznam; otevřený pravý detail se nezahazuje. Pokud přestane
odpovídat filtru, zůstane srozumitelně otevřený bez aktivního zvýraznění v
seznamu. Odkazy detailu, karet, vytvoření a editace nesou aktuální stav dál.
Bez JavaScriptu lze stejný formulář odeslat běžným GET požadavkem.

### 7.4a Další jména

Na kartě **Přehled** je pod poznámkou sekce **Další jména**: karty s typem,
hodnotou, obdobím a poznámkou. Oprávněný uživatel vidí **Přidat jméno**,
**Archiv jmen** a u každého jména **Upravit** a **Archivovat** (potvrzení s
nepovinným důvodem). Archiv jmen ukazuje důvod a datum archivace a akci
**Obnovit**. Prázdná sekce: „Osoba nemá evidovaná další jména.“

### 7.5 Archivované osoby

- Archivované osoby se ve výchozím seznamu nezobrazují.
- Oprávněný uživatel je může zobrazit volbou **Zobrazit archivované osoby**.
- Archivované osoby mají tlumený vzhled a označení **Archivováno**.
- V detailu archivované osoby je dostupná akce **Obnovit osobu**.

## 8. Detail osoby

Detail osoby se skládá z trvale viditelného záhlaví, záložek a obsahu zvolené karty.

### 8.1 Záhlaví osoby

Záhlaví je první část karty osoby. Vidět je i na stránkách zdraví, příloh,
detailu události, archivů a formulářů. Obsahuje:

- čtverec s iniciálami (hlavní fotografie přijde později),
- jméno, příjmení a případné římské pořadí,
- narození a úmrtí i s viditelným místem, například
  „* 1. 1. 1900 Kolín · † 1. 1. 1980 Kutná Hora · 80 let“,
- „Žijící osoba“ nebo „Zemřelá osoba“, chybí-li datum úmrtí,
- úroveň přístupu osoby pro přihlášené,
- **+ Přidat** jen s akcemi, na které má uživatel právo a které jsou u osoby
  možné (druhé narození ne),
- **Upravit** podle oprávnění,
- nabídku **⋯**: Export PDF a Archiv (N).

Pohlaví a kategorie jsou textem v části O osobě. Historii zobrazených osob
obsluhují tlačítka prohlížeče, aplikace vlastní nemá.

Narození, úmrtí, místa, věk a stav vycházejí jen ze zdrojů viditelných
uživateli. Skrytá událost se nesmí projevit ani nepřímo, výsledek se proto
může podle oprávnění lišit.

### 8.2 Souhrnné PDF A4

PDF není snímkem obrazovky. Aplikace vytvoří samostatně formátovaný souhrnný profil osoby optimalizovaný pro A4.

**Stav:** Implementován je actor-aware textový profil na samostatném GET
endpointu. Akce **Export PDF** je běžný odkaz v záhlaví osoby, nikoli karta ani
HTMX tok. Výstup používá A4 portrait, tisknutelné okraje, Unicode písmo,
automatické pokračování na další stránky a kompaktně vynechává prázdné sekce.
PDF používá přenosné Roboto Regular/Bold z balíčku `font-roboto` s licencí
Apache 2.0; tato volba neurčuje typografii webového rozhraní.

Může obsahovat:

- základní údaje a hlavní fotografii,
- životopisný přehled,
- klíčové události,
- rodinné vztahy,
- vybrané materiály,
- zdroje,
- datum vytvoření dokumentu.

První implementace zahrnuje základní údaje, životopis a poznámky, odvozené
narození/úmrtí a actorovi dostupné Vztahy, Bydliště, Hrobová místa a Události.
Health, Materials, fotografie, přílohy a zdroje nejsou součástí. Rozsah může
být podle množství dat vícestránkový.

## 9. Karta osoby na jedné stránce

Karta nemá záložky (body 268 a 269 v `06`). Pod záhlavím jsou tři sloupce:
**Rodina**, **Život** a třetí sloupec s přílohami, textem o osobě a zdravím.
Při menší šířce se skládají pod sebe, na telefonu jsou v jednom sloupci.

| Adresa | Co otevře |
| --- | --- |
| `/osoby/<id>/` | kartu od začátku |
| `vztahy/` | kartu u části Rodina |
| `udalosti/`, `bydliste/`, `hrobova-mista/` | kartu u části Život |
| `zdravi/`, `materialy/`, detail události, archivy | vlastní stránku se záhlavím a odkazem zpět na kartu |
| formuláře a potvrzení | kartu s otevřeným bočním panelem (kapitola 17) |

Všechny počty, filtry a prázdná políčka vycházejí jen z viditelných záznamů.
Skrytý záznam vypadá stejně jako neexistující. Počet dotazů do databáze
nezávisí na počtu záznamů.

### 9.1 Rodina

- Nahoře rodiče, uprostřed právě prohlížená osoba s partnery, dole děti od
  nejstaršího. U každého je vztah, jméno a roky života.
- Pod nimi jako řádky sourozenci, kmotři, poručníci, přátelé a jiné vazby
  včetně povinné poznámky u jiné vazby.
- Úpravy uložené vazby jsou v nabídce **⋯**.
- Prázdná políčka **+ Přidat otce** a **+ Přidat matku** vidí jen ten, kdo smí
  zapisovat vztahy, a jen když chybí viditelný biologický rodič daného pohlaví.
  Má-li osoba rodiče, kterého uživatel nevidí, je stránka stejná, jako by
  zapsaný nebyl.
- Políčka **+ Přidat dítě**, **+ Přidat manžela nebo manželku** (jen bez
  zapsaného partnera) a **+ Přidat sourozence** otevřou stejný panel jako
  rodiče (kapitola 17.3).

### 9.2 Život

Časová osa spojuje události, bydliště a hroby. Je to jen zobrazení, nic se
neukládá podruhé.

| Druh | Značka |
| --- | --- |
| událost | plné kolečko |
| bydliště | prázdný čtverec |
| hrob | plný čtverec |

- Řadí se podle začátku, období jen s koncem podle konce. Neznámé datum je až
  za známými, hrob poslední. Druh záznamu je i textem pro čtečky.
- Filtry Vše, Události, Bydliště a Hroby jsou odkazy (`?zivot=udalosti`,
  `bydliste`, `hroby`) a fungují bez JavaScriptu.
- Nad 30 položek se zobrazí prvních 30 a **Zobrazit všech N** (`?vse=1`).

## 10. Přílohy, O osobě a Zdraví

- **Fotografie a dokumenty:** nejvýš tři obrázky s odloženým načítáním přes
  chráněnou adresu přílohy, nejvýš pět dalších souborů jako řádky s názvem
  a odkaz na všechny přílohy. Obrázky se načítají v plné velikosti, zmenšeniny
  přijdou samostatně.
- **O osobě:** pohlaví, kategorie, poznámka a další jména s odkazem na archiv
  jmen pro oprávněného.
- **Zdraví:** jen počet viditelných záznamů a odkaz, nikdy názvy. Kdo žádný
  nevidí, čte „Žádné záznamy, které můžete zobrazit.“ bez ohledu na to, zda
  nějaké existují.

Životopisný přehled s návrhem textu od AI zůstává plánovaný.

## 11. Vztahy

Vztahy jsou v části Rodina (kapitola 9.1). Níže uvedená „karta Vztahy“ znamená
tuto část.

**Identifikace osoby ve vztazích.** Osoba má na všech místech (výběr
protistrany, karta Vztahy, formulář úpravy vztahu, seznam Archiv, potvrzení
archivace a obnovy, seznam účastníků v detailu události) stejný identifikační
tvar: jméno (pořadí jména zůstává podle místa), římské pořadí (je-li) a rok
narození „(nar. 1921)“ včetně „asi/před/po“. Jmenovec bez viditelného roku
narození dostane „(bez data narození)“, protože pořadí je pak odvozeno jen z
interního pořadí; text je stejný pro skrytý i chybějící rok. Údaje se berou
jen z actor-aware odvozených faktů, tvar zajišťuje jedna funkce
(`people/identity.py`).

Zobrazují se jen bezpečně dostupné propojené osoby. U každé je jméno, roky
života a jeden nebo více směrových popisků, které vydal actor-aware overview. Pokud je protějšek
dostupný i v běžném person detailu, karta na něj bezpečně odkazuje.

Manžel, manželka a jejich „bývalé“ podoby jsou odvozené ze sňatku a rozvodu.
Místo úprav vazby mají odkaz na detail sňatku se známým rokem („Sňatek 1950“);
více sňatků téže dvojice je jedna položka s více odkazy. Kmotr a kmotřenec se
stejně odvozují ze křtu („Křest 1980“).

Full-page i HTMX režim zachovávají společný person header a navigaci. Skryté
vztahy ani osoby nezanechávají jméno, odkaz, počet nebo odlišný prázdný stav.
Seznam používá stávající responzivní karty a světlý i tmavý motiv.

Aktivní uživatel s `people.add_relationship` vidí u aktivní osoby akce
**Přidat rodiče**, **Přidat dítě**, **Přidat partnera**, **Přidat
poručníka / svěřence**, **Přidat sourozence**, **Přidat rodinného přítele** a
**Přidat jinou vazbu**. Formulář nabízí výběr
protistrany z osob dostupných v person browseru (bez vybrané osoby), neúplné
datum, poznámku, dostupný access a stav ověření; u rodiče a dítěte volbu
**Typ** (Biologický, Adoptivní, Nevlastní, Pěstounský), u sourozence (Biologický bez
známých rodičů, Adoptivní, Nevlastní, Sociální), u poručenství **Směr
poručenství**. Datum je jedno textové pole, období přijme jen u zvoleného
typu s jeho podporou. Popisky na kartě vycházejí z typu vazby a pohlaví
protistrany; poručenství, nevlastní a sociální sourozenectví, přátelství a jiná
vazba ukazují „Období: …“, je-li vyplněné, jiná vazba i svou povinnou poznámku.
U každé uložené vazby kromě `spouse` a `godparent` vidí uživatel s
`people.change_relationship` akci **Upravit vztah**; formulář uvádí typ a
protistranu; typ lze měnit jen mezi rodičovskými, nebo jen mezi
sourozeneckými typy. Uložení ve full-page režimu vrací
kartu Vztahy, HTMX uložení nahradí detail osoby a potvrdí uložení. Chyby
zůstávají ve formuláři a přímé URL jsou znovu autorizované na serveru. Materials vztahů
nejsou součástí řezu.

Výběr protistrany při vytvoření je běžný `<select>`, který funguje i bez
JavaScriptu. Se zapnutým JavaScriptem se nad ním zobrazí pole **Vyhledat osobu
v nabídce**, které filtruje už vydané volby podle jména bez ohledu na diakritiku
a velikost písmen (například „dvorak“ najde „Dvořáková“), a text „Vybraná
osoba: …“ oznamovaný přes `aria-live`. Filtrování nikdy neskryje právě vybranou
osobu, psaní do vyhledávání neoznačí formulář jako neuložený a nabídka osob ani
serverová autorizace se tím nemění. Při úpravě vztahu se výběr osoby
nezobrazuje.

Text volby rozlišuje jmenovce: za jménem následuje římské pořadí a rok
narození, například „Dvořák Josef II. (nar. 1921)“ (u nejistého data i s
upřesněním „asi“, „před“, „po“). Údaje se berou z odvozených faktů pro
aktuálního actora, takže skrytý rok narození ani pořadí v textu nikdy
nevznikne; nic se neukládá. Vyhledávání hledá i v tomto textu.

Karta nenahrazuje samostatný rodokmen.

**Archiv vztahů.** Uživatel s `people.change_relationship` vidí u upravitelných
vazeb na kartě akci **Archivovat** (potvrzovací stránka s nepovinným důvodem;
u rodičovské vazby s upozorněním, že se přestanou odvozovat sourozenci z této
vazby u obou osob) a odkaz **Archiv (N)**. Samostatný seznam Archiv ukazuje
protistranu (jméno jako odkaz), typ vazby, datum, důvod a datum archivace a
akci **Obnovit** (z karty kterékoli osoby). Odvozené sourozence nelze
archivovat samostatně. Nezahrnuto: hromadné
operace.

**Souhrnný archiv osoby.** Odkaz **Archiv (N)** je mezi akcemi v hlavičce
osoby (vedle Export PDF) a vidí ho jen uživatel s přístupem aspoň k jednomu
dílčímu archivu. Stránka má sekce **Archivované události** a **Archivované
vztahy** s počtem; prázdná sekce uvádí „Žádné archivované události“ nebo
„Žádné archivované vztahy“. Karta položky je sdílená s dílčím archivem.
Potvrzení akce spuštěné ze souhrnu se tam vrací i tlačítkem **Zrušit**.
Z dílčích archivů vede odkaz **Celý archiv osoby**.

**Smazat a Koš.** U aktivních vazeb a událostí (a v seznamech Archiv) je akce
**Smazat** s potvrzovací stránkou a nepovinným důvodem; položka se přesune do
osobního Koše a kromě správce ji nikdo jiný neuvidí. V hlavní navigaci je odkaz **Koš** (jen
pro uživatele s právem upravovat události nebo vztahy). Stránka `/kos/` ukazuje
smazané položky nejnověji smazané první: druh, název, osoby, datum, důvod, údaj
„byla v archivu“ a u admina i vlastníka. U každé položky je **Obnovit** (vrátí
do stavu před smazáním) a **Smazat trvale** (potvrzovací stránka s varováním,
že to nelze vrátit); nahoře **Vysypat můj koš (N)** s potvrzením. Chybu obnovy
(duplicita, cyklus) nebo trvalého smazání ukazuje chybový
rámeček. Potvrzení trvalého smazání uvede počet odpojovaných příloh a zdrojů;
položka napojená na materiály bez přístupu má místo tlačítka obecnou poznámku. Admin Koše je jen superuser.

## 12. Události

Události jsou na časové ose Život (kapitola 9.2). Níže uvedená „karta Události“
znamená tuto osu.

Zobrazují se jen bezpečně dostupné události. Každý
řádek může obsahovat typ, datum nebo období bez falešné přesnosti, název,
stručný popis, lokalizační detail a bezpečný textový název Place bez odkazu.
U sňatku a rozvodu je v nadpisu jméno druhého manžela („Sňatek · Jan Novák“).
Vedlejší účastník vidí svou roli a hlavní osoby („Svědek · Sňatek: Jan Novák a
Anna Nováková“). Vedlejší účastníci jsou v řádku s rolí
(„Kmotr nebo kmotra: Jan Novák“). Skrytá osoba se vynechá beze stopy. Přílohy a
zdroje události se na kartě nezobrazují.
Název každé položky odkazuje na detail události.

**Detail události.** Zobrazí se pod záhlavím osoby s odkazem „Zpět na
kartu osoby“. Obsahuje typ, název, datum,
bezpečný text místa, upřesnění místa, popis a seznam účastníků. Účastník je
jméno s odkazem na kartu osoby a název role; poznámka se nezobrazuje. Skrytí
účastníci se vynechávají beze stopy, bez počtu a zástupného řádku. Kdo smí
událost upravit, vidí na kartě hlavní osoby u seznamu **Přidat účastníka** a
u vedlejších účastníků **Upravit** (role a poznámka) a **Odebrat** s potvrzením. Full-page i HTMX režim se chovají jako
ostatní karty. Nezahrnuto: DeathDetail, autor, časová razítka, access úroveň,
materiály a historie změn.

Full-page i HTMX režim zachovávají person header, aktivní tab, URL/history a
světlý i tmavý motiv. Prázdný stav nerozlišuje chybějící a skryté události.
Archivované a soft-deleted události ani skryté, archivované či soft-deleted
Place se v běžném přehledu nevydávají.

Aktivní uživatel s `events.add_event` má podle aktuálního stavu ve výběru
**+ Přidat** akce Přidat narození, úmrtí,
křest, pohřeb, vzdělání, absolvování, vojenskou službu, zaměstnání, sňatek, rozvod a jinou
událost. Typy
„jednou na osobu“ (narození, úmrtí, křest, pohřeb) se v nabídce skryjí, jakmile
událost existuje; opakovatelné typy zůstávají. U každé dostupné životní
události vidí uživatel s `events.change_event` akci **Upravit** (stejně na
detailu události). Formulář u vzdělání, vojenské služby, zaměstnání a jiné události nabízí
pole „Datum nebo období“, ostatní jen „Datum“. Název
je povinný u opakovatelných typů kromě sňatku a rozvodu a jeho popisek odpovídá typu (např. „Škola nebo
obor“, „Zaměstnavatel nebo pozice“). Formulář v nadpisu
zobrazuje pevný typ a vysvětluje, že hlavní role osoby je daná akcí; klient
typ ani roli nemůže změnit. Umožňuje zadat
datum v jednom poli s okamžitým potvrzením, původní zápis a poznámku k datu, strukturované místo,
lokalizační detail, název, popis, dostupný access a stav ověření. Jiní
participanti se ve formuláři nezobrazují ani nemění.

Full-page uložení vrací kartu Události osoby. HTMX uložení bez reloadu nahradí
detail osoby i celý filtrovaný seznam jako OOB fragment, aby se ihned
aktualizovalo záhlaví, věk, životní stav, rok v seznamu a odvozené římské
pořadí. Chyby zůstávají ve formuláři a přímé URL jsou znovu autorizované na
serveru; neexistující, skrytý nebo jinak nesprávný kontext nesmí prozradit
událost.

**Sňatek a rozvod.** Formulář navíc nabízí druhého manžela stejným výběrem s
hledáním jako u vztahů. Už zapsaný sňatek dvojice vyvolá upozornění a volbu
**Přesto vytvořit**. Rozvod nabízí jen manžele ze zapsaných sňatků; bez sňatku
je místo formuláře vysvětlení a odkaz **Přidat sňatek**. Úprava ukazuje druhého
manžela jen jako text. Potvrzení archivace, smazání a obnovy upozorní, že akce
platí i pro druhého manžela.

**Archiv událostí.** Uživatel s `events.change_event` vidí u každé události na
kartě i detailu akci **Archivovat** (potvrzovací stránka s nepovinným důvodem;
u narození a úmrtí s upozorněním, že se věk a životní stav z události přestanou
odvozovat) a v nabídce záhlaví odkaz **Archiv (N)**. Samostatný seznam Archiv ukazuje
typ, název, datum, místo, důvod a datum archivace a akci **Obnovit**
(potvrzovací stránka; obnova se odmítne, pokud osoba už má aktivní událost
téhož typu „jednou na osobu“). Archivovaná událost nemá detail ani úpravu.
Texty používají „Archivovat“, nikoli „Smazat“. Nezahrnuto: hromadné operace a zobrazení autora archivace. Dále nezahrnuto (zápis událostí): ochrana proti dvojímu odeslání u opakovatelných typů, chronologické řazení karty nad rámec stávajícího.

## 13. Bydliště

Časová osa zobrazuje nearchivovaná bydliště podle času, bez data až za známými.

Každý záznam obsahuje:

- datum nebo období,
- místo nebo adresu,
- krátkou poznámku, pokud existuje.

Název Place je pouze textový kontext bez odkazu na neexistující Place detail.
Smazané ani skryté záznamy se nezobrazují a empty state jejich existenci
nerozlišuje. Oprávněný uživatel má ve výběru **+ Přidat** „Přidat bydliště“,
u záznamu „Upravit“, „Archivovat“ a pro autora „Smazat“; potvrzení archivace nabízí nepovinný důvod.
Formulář má výběr místa a pod ním název a typ nového místa. Upozornění na
shodný název se ukáže až po odeslání. Karta podporuje full-page i HTMX režim ve
společném responzivním shellu. Materials UI není implementované.

## 14. Hrobová místa

Na konci časové osy jsou bezpečně dostupné nearchivované vazby osoby k
hrobovým a pamětním místům. Řádek uvádí stav místa, roli osoby, textový kontext hřbitova, lokality a Place, oddíl, řadu,
číslo hrobu a případnou poznámku vazby. Place je pouze text bez odkazu a
souřadnice, nápis ani další metadata se v tomto řezu nezobrazují.

Archivované vazby jsou v Archivu osoby, zaniklá místa na kartě zůstávají.
Oprávněný uživatel má ve výběru **+ Přidat** „Přidat nový hrob“ a „Připojit k existujícímu
hrobu“ (seznam s hledáním), u záznamu „Upravit vazbu“, „Upravit
hrob“, „Archivovat“ a pro autora „Smazat“. Úprava hrobu upozorní, že platí pro všechny osoby
u hrobu. Soft-deleted nebo obsahově skryté vazby a místa se nezobrazují a
empty state jejich existenci nerozlišuje. Karta podporuje full-page i HTMX
režim ve společném responzivním shellu. Materials a samostatný GraveSite
detail nejsou implementované.

## 15. Stránka Zdraví

Karta Zdraví je dostupná u každé osoby, kterou actor smí vidět. Její obsah vždy
pochází z actor-aware health hranice; bez oprávnění k jednotlivým záznamům karta
zobrazí bezpečný prázdný stav a neprozradí jejich existenci ani počet.

Obsahuje chráněnou chronologickou časovou osu zdravotních záznamů, například:

- vyšetření,
- diagnózy,
- úrazy,
- operace,
- očkování,
- alergie,
- léky,
- dlouhodobé zdravotní stavy,
- tělesné zvláštnosti,
- jiné historicky doložené zdravotní informace.

Příklad historického záznamu:

`1865 — Chybějící prst`  
`Ve vojenském záznamu je uvedeno, že osobě chyběl prst na pravé ruce.`

U dlouhodobého stavu lze uvést období nebo počáteční datum.

## 16. Stránka Přílohy

Karta Materiály představuje souhrnný pohled na všechny přílohy propojené s osobou.

Přílohy se člení podle kategorií, například:

- Fotografie,
- Dokumenty,
- Události,
- Bydliště,
- Zdraví,
- Ostatní.

Seznam obsahuje:

- kategorii,
- název materiálu,
- krátký popis,
- případně datum.

Po kliknutí se zobrazí:

- samotný materiál nebo jeho náhled,
- podrobný textový popis,
- související záznamy,
- zdroj a další metadata, pokud existují.

Jedna příloha se neukládá duplicitně. V Materiálech se pouze zobrazí ve všech odpovídajících souvislostech.

Implementovaný person-centric řez zobrazuje actorovi dostupné přílohy v
jednoduchých kartách se základními metadaty a akcemi **Otevřít** a **Stáhnout**,
které vedou výhradně na kontextové M3.4 URL. Oprávněný aktivní uživatel s
`people.change_person` u běžně viditelné aktivní osoby navíc vidí akci
**Přidat přílohu**. Samostatný full-page/HTMX formulář přijímá soubor, volitelný
název a popis, povinnou kategorii a roli vazby a jednu dostupnou access úroveň.
Po úspěchu se vrátí aktualizovaný seznam s novou položkou. Neoprávněnému
uživateli se akce nezobrazuje a přímý požadavek odmítá server. M3.5b nepřidává
výběr cizího Vaultu, privacy/grant management, připojení již existující přílohy,
editaci, lifecycle akce, náhledy ani galerii.

Formulář je použitelný pouze tehdy, když existuje alespoň jedna aktivní
kategorie přílohy a jedna aktivní role vazby. Pokud některý z těchto katalogů
nemá aktivní hodnotu, karta akci nezobrazí a místo nefunkčního formuláře
vysvětlí, že je nejprve nutné doplnit katalogy ve správě systému.

## 17. Boční panel pro zápis

Přidání, úpravy i potvrzení archivace a smazání na kartě osoby se otevírají
v panelu vpravo (bod 270 v `06`). Panel je široký 520 px a na telefonu zabírá
celou obrazovku. Karta pod ním zůstává načtená, ale je `inert`. Seznam osob je
dál použitelný.

- Nahoře je jméno osoby, které se zápis týká, a křížek. Pole krátkých údajů
  jsou ve dvou sloupcích, na telefonu v jednom.
- Poznámky, přístup a ověření jsou sbalené v **Další údaje**. Chyba nebo
  vyplněný text tuto část rozbalí. Povinný text, například význam jiné vazby,
  se nesbaluje.
- Panel drží fokus. Zavírá se křížkem, **Zrušit**, klávesou Escape a tlačítkem
  Zpět. Fokus se vrátí na prvek, který panel otevřel.
- Po uložení se panel zavře a karta i seznam osob se obnoví bez načtení celé
  stránky. Fokus je na nadpisu dotčené části. Chyba nechá panel otevřený
  s vyplněnými hodnotami a fokus je na souhrnu chyb.
- Otevřený panel je v historii prohlížeče jedna položka. Po uložení proto
  tlačítko Zpět neotevře už odeslaný formulář.
- Přímé otevření adresy a prohlížeč bez JavaScriptu ukážou celou stránku
  s kartou a otevřeným panelem.

O umístění rozhoduje server: odpověď s panelem má hlavičku
`HX-Retarget: #person-panel`, odkazy a formuláře samy míří na `#person-detail`.
Seznam šablon panelu je v `people/person_panel.py`.

### 17.1 Výběr Co přidat

**+ Přidat** v záhlaví karty vede na `/osoby/<id>/pridat/`. Panel nabídne jen
akce, na které má uživatel právo a které jsou u osoby možné, ve skupinách
Rodina, Život a Ostatní. Druhé narození ani úmrtí nenabízí. Kdo nesmí
přidat nic, tlačítko nevidí.

### 17.2 Osoba

**+ Osoba** nad seznamem vidí jen aktuální aktivní uživatel
s `people.add_person` (Editor a Správce). Povinné je jméno nebo příjmení.
V Další údaje jsou tituly, kategorie, poznámka a přístup. Po uložení se nová
osoba objeví v seznamu a otevře se její karta. **Upravit** v záhlaví karty mění
základní údaje osoby.

### 17.3 Rychlé přidání rodiny

Políčka v části Rodina (matka, otec, dítě, manžel nebo manželka, sourozenec)
otevřou panel s volbou **Nová osoba** a **Vybrat existující** (bod 271 v `06`).
Existující osobu řeší dosavadní formulář vztahu nebo sňatku. Kdo nesmí založit
osobu, dostane rovnou výběr existující.

- Nová osoba má Jméno, Příjmení, Rodné příjmení, Pohlaví, Narození, Místo
  narození a Úmrtí, v Další údaje kategorii, poznámku a přístup. Pole, na které
  uživatel nemá oprávnění, chybí.
- Matka má předvyplněné pohlaví žena, otec muž. Příjmení se předvyplní otci
  mužské osoby a synovi muže, jemu až po zvolení pohlaví a jen v prohlížeči
  s JavaScriptem. Ženské tvary aplikace netvoří.
- Dítě má **Druhý rodič** z viditelných partnerů nebo **Neuvádět**. Jediný
  partner je předvybraný. Sourozenec má **Společní rodiče** z viditelných
  biologických rodičů. Manžel nebo manželka má nepovinné **Datum sňatku**.
- **Možná shoda** ukáže viditelné osoby stejného jména a příjmení s roky života
  a nabídne je vybrat, nebo **Přesto vytvořit**. Skrytou ani archivovanou osobu
  nenaznačí. Jmenovce, jehož kartu uživatel prohlíží, nehlásí.
- Tlačítka: **Uložit**, u dítěte a sourozence **Uložit a přidat další**,
  u ostatních **Uložit a otevřít kartu**. Další formulář má stejné rodiče
  a zprávu, kdo byl uložen; karta pod panelem se obnoví.

## 18. Úpravy a odstranění záznamů

Méně časté akce záznamu (Upravit, Archivovat, Smazat) jsou v nabídce **⋯**
u jeho řádku. Nabídka i potvrzení jsou dostupné jen oprávněnému uživateli.
Archivace a smazání mají vždy potvrzení v panelu a stav mění jen POST.

Lifecycle se řídí doménovým kontraktem záznamu, archivaci a odstranění nelze
zaměňovat. U `HealthRecord` platí ACP-010 a ACP-011:

- archivace má volitelný důvod, přesun do koše důvod povinný,
- **Archivované záznamy** a **Koš** jsou samostatné stránky, ukazují jen
  bezpečné základní údaje a akci **Obnovit**, prázdný stav je rozlišuje,
- obnova má vlastní potvrzení a po úspěchu otevře aktivní detail,
- odstraněný záznam nelze upravit ani archivovat a trvalé smazání není
  dostupné.

Osoba se běžně nemaže, pouze archivuje. Archivace je méně výrazná, vyžaduje
potvrzení a lze ji vrátit.

## 19. Okamžitá aktualizace rozhraní

Po uložení změny se upravené údaje bez ručního obnovení stránky ihned promítnou všude, kde jsou v aktuálním rozhraní zobrazeny.

Příklady:

- změna jména se projeví v záhlaví, seznamu i kartě Vztahy,
- změna data narození se projeví ve věku, seznamu i přehledu,
- změna kategorie se projeví v záhlaví, seznamu a filtrech.

Pro dílčí aktualizace se použije HTMX.

## 20. Oprávnění v UI

Rozhraní zobrazuje jen akce, které může uživatel skutečně provést.

- Nepřihlášený uživatel a čtenář nevidí editační akce.
- Editor vidí přidávání a úpravy v rozsahu svých oprávnění.
- Správce vidí stejné zápisové akce jako Editor (osoby, narození a úmrtí,
  vztahy) a správní akce podle konkrétně přidělených permissions; Health Koš
  ani odstranění nezískává systémová skupina Správce automaticky.
- Akce bez oprávnění se většinou vůbec nezobrazují.
- Zamčený obsah může zůstat označen jako existující, ale jeho data se nezobrazí.

## 21. Prázdné stavy

Pokud není vybrána osoba:

> Není vybrána žádná osoba.

Pokud karta neobsahuje data:

> Nejsou tu žádné záznamy, které můžete zobrazit.

Editor může v prázdném stavu vidět odpovídající tlačítko pro přidání prvního záznamu.

## 22. Načítání a ukládání

### Načítání

Indikátor načítání je součástí motivu. Ve výchozích motivech jde o kruhovou animaci tvořenou menšími body pohybujícími se po obvodu kruhu.

Indikátor se zobrazuje přímo v oblasti, která se načítá.

### Ukládání

- Během ukládání je potvrzovací tlačítko dočasně neaktivní.
- Zobrazí text **Ukládám…**.
- Po úspěchu se data ihned aktualizují.

## 23. Upozornění a chyby

Důležitá upozornění se nezobrazují pouze jako malá zpráva v rohu. Vždy se zobrazí přímo v místě, kde uživatel pracuje.

Příklady:

- chyba formuláře nad formulářem a současně u konkrétního pole,
- potvrzení uložení v upravené oblasti,
- zamčený obsah místo obsahu příslušné karty,
- chyba načítání v prostoru, kde měl být obsah,
- potvrzení odstranění nebo archivace v dialogu uprostřed obrazovky.

**Povinná pole formulářů.** Všechny formuláře osoby, vztahů, životních
událostí, zdravotních záznamů a příloh označují povinná pole hvězdičkou u
popisku, skrytým textem „(povinné)“ pro čtečky obrazovky a atributem
`aria-required="true"` na poli; nad formulářem je legenda „* povinné pole“.
Značka vychází ze skutečného stavu pole (`field.field.required`), takže u
typově závislých polí (např. název u opakovatelných životních událostí)
odpovídá formuláři. Barva není jediným nositelem informace. Značení řeší
sdílené šablony `common/form_field.html` a `common/form_legend.html`; formuláře
zůstávají `novalidate` a validace ani texty chyb se nemění.

**Stránka 404.** Neexistující i skrytý obsah má identický text „Obsah
neexistuje nebo k němu nemáte přístup.“ Nepřihlášenému uživateli se navíc
zobrazí věta s odkazem na přihlášení („Pokud máte účet, přihlaste se; po
přihlášení můžete obsah vidět.“); přihlášenému ne. Věta nezávisí na existenci
obsahu. Odkaz na přihlášení vrací na `/`, nikoli na původní adresu, protože
adresa s identifikátorem by v odpovědi odlišila skrytý a neexistující obsah.
Odkaz „Zpět na seznam osob“ zůstává; HTMX partial se chová stejně.

Po úspěšném uložení se zobrazí:

> Změny byly uloženy.

Při chybě ukládání zůstane formulář vyplněný. Chyba může nastat například kvůli:

- neplatným nebo chybějícím údajům,
- nedostatečnému oprávnění,
- konfliktu dat,
- technickému problému nebo výpadku spojení.

## 24. Ochrana neuložených změn

Pokud uživatel opouští rozpracovanou editaci, aplikace zobrazí upozornění:

> Máte neuložené změny. Chcete je zahodit?

Akce:

- **Pokračovat v úpravě**
- **Zahodit změny**

Platí pro zavření panelu, výběr jiné osoby, tlačítko Zpět i opuštění stránky.
Našeptávání osob a míst ani potvrzení data změnou není.

## 25. Vizuální reference

Platí tmavý a světlý motiv, ostré rohy, svislá navigace a karta osoby na jedné
stránce podle kapitol 4 až 9 a 17. Předloha z ledna 2027 určila směr, závazný
je tento dokument. Starší obrázek
`docs/references/stemma-light-dark-ui-concept.png` je jen historický.

## 26. Otevřené otázky pro další fázi

- Přesná typografická rodina a licenční podmínky webového rozhraní; pro PDF je
  použito Roboto s licencí Apache 2.0.
- Přesné breakpointy pro počítač, tablet a telefon.
- Detailní podoba mini formulářů.
- Detailní návrh dialogů a náhledu materiálů.
- Rozsah a technické řešení AI návrhu životopisného textu.
- Samostatný návrh skutečného rodokmenu a obsahových modulů globálních sekcí.
