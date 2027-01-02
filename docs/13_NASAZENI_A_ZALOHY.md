# Nasazení a zálohy

**Dokument:** 13  
**Verze:** 0.3
**Stav:** návod připravený k prvnímu použití; v Dockeru zatím nevyzkoušený  
**Datum revize:** 2. 1. 2027

Návod pro majitele. Stemma běží na Funboxu (Kubuntu, Docker Compose) jen
v domácí síti. Do internetu ji nevystavujte.

Příkazy se spouštějí na Funboxu ve složce s kódem, pokud není uvedeno jinak.
Údaje VELKÝMI PÍSMENY nahraďte svými. Skutečné adresy, jména a hesla nepište do
repozitáře, je veřejný.

| Co | Kde |
| --- | --- |
| Kód | `/srv/stemma/kod` |
| Databáze a přílohy | `/srv/stemma/data`, v kontejneru `/data` |
| NAS | `/mnt/stemma-nas/zalohy`, v kontejneru `/nas/zalohy` |
| Nastavení | `/srv/stemma/kod/.env` |
| Šifrovací klíč záloh | `/srv/stemma/data/zaloha.klic` a váš opis jinde |

## 1. První nasazení

### 1.1 Předpoklady a složky

Potřebujete `git`, Docker a Docker Compose, a uživatele s přístupem k Dockeru:

```bash
docker compose version
docker info
id
```

Z příkazu `id` si opište `uid` a `gid`. Založte složky:

```bash
sudo install -d -o "$USER" -g "$(id -gn)" /srv/stemma /srv/stemma/kod
sudo install -d -m 700 -o "$USER" -g "$(id -gn)" /srv/stemma/data
sudo mkdir -p /mnt/stemma-nas/zalohy
```

Datová složka musí být na místním disku. Databáze nesmí běžet z NASu.

### 1.2 Připojení NASu přes SMB

Na NASu založte sdílenou složku pro zálohy. Záloha je vždy šifrovaná, takže její
obsah nikdo bez klíče nepřečte. Přístup ke složce přesto dejte jen majiteli: kdo
do ní může zapisovat, může zálohy smazat, a kdo ji vidí, pozná počet a velikost
příloh.

```bash
sudo apt install cifs-utils
sudo nano /etc/samba/stemma-nas.cred
```

Obsah souboru s přihlášením:

```text
username=UŽIVATEL_NAS
password=HESLO_NAS
```

```bash
sudo chmod 600 /etc/samba/stemma-nas.cred
sudo nano /etc/fstab
```

Do `/etc/fstab` přidejte jeden řádek s adresou NASu, názvem sdílené složky a
svým `uid` a `gid`:

```text
//ADRESA_NAS/SLOŽKA /mnt/stemma-nas/zalohy cifs credentials=/etc/samba/stemma-nas.cred,uid=1000,gid=1000,file_mode=0600,dir_mode=0700,soft,nofail,_netdev 0 0
```

`nofail` dovolí Funboxu nastartovat i bez NASu, `soft` zabrání nekonečnému
čekání na nedostupný NAS.

```bash
sudo systemctl daemon-reload
sudo mount /mnt/stemma-nas/zalohy
findmnt /mnt/stemma-nas/zalohy
```

`findmnt` musí ukázat řádek typu `cifs`. Starší NAS může potřebovat volbu
`vers=2.0`; `vers=1.0` je zastaralá a nezabezpečená, použijte ji jen, když jiná
nefunguje.

### 1.3 Kód a nastavení

```bash
git clone -b agent/rc-0.2-dev https://github.com/manicap/Stemma.git /srv/stemma/kod
cd /srv/stemma/kod
cp .env.example .env
chmod 600 .env
python3 -c "from secrets import token_urlsafe; print(token_urlsafe(50))"
nano .env
```

Vyplňte tajný klíč z posledního příkazu, `STEMMA_ALLOWED_HOSTS` (adresa
Funboxu, případně i jeho jméno, bez portu), `STEMMA_UID` a `STEMMA_GID`.

**HTTP a HTTPS.** Při `STEMMA_HTTPS=0` jdou hesla i obsah po domácí síti
nešifrovaně. Máte-li reverzní proxy s certifikátem, nastavte `STEMMA_HTTPS=1`.
Proxy musí předávat původní `Host` a sama nastavovat `X-Forwarded-Proto`.
Přihlášení pak funguje jen přes HTTPS a port Stemmy nesmí být dostupný mimo
proxy; běží-li proxy přímo na Funboxu, nastavte `STEMMA_BIND=127.0.0.1`.
Pozor, Docker otevírá port i přes pravidla `ufw`.

### 1.4 Spuštění

```bash
./nasadit.sh
docker compose exec stemma python manage.py createsuperuser
```

Skript zkontroluje předpoklady, sestaví obraz, spustí kontrolu nasazení,
migrace a aplikaci. Potom otevřete `http://ADRESA_FUNBOXU:8095/`.

Kontrola nasazení vypíše při HTTP varování `security.W004`, `W008`, `W012` a
`W016`, s HTTPS jen první dvě. To je v pořádku. Chyba (`ERROR`) nasazení
zastaví.

Demo účty ani ukázková data do této databáze nepatří.

### 1.5 Příprava NASu pro zálohy

Jednou, při připojeném NASu:

```bash
docker compose exec stemma python manage.py prepare_backup_target
```

Příkaz vytvoří na NASu značku `.stemma-zalohy`. Bez ní Stemma nezálohuje. Hlásí-li,
že složka leží na stejném disku jako data, NAS není připojený: vraťte se
k `findmnt`. Přepínač `--local-disk` tu nepoužívejte.

### 1.6 Šifrovací klíč záloh

Bez klíče Stemma nezálohuje a `nasadit.sh` neaktualizuje. Vytvořte ho jednou:

```bash
docker compose exec stemma python manage.py create_backup_key
```

Klíč má 13 skupin po 4 znacích. Vypíše se **jen teď**. Opište ho na papír nebo do
správce hesel, **mimo Funbox i NAS**, nejlépe na dvě místa. Nikdy ho neukládejte
vedle záloh. Písmena I, L, O a U v něm nejsou, `0` a `1` jsou tedy vždy číslice.

Opis hned zkontrolujte. Psaný text se neukazuje; na velikosti písmen,
mezerách a pomlčkách nezáleží:

```bash
docker compose exec stemma python manage.py check_backup_key
```

**Ztratíte-li Funbox i opis klíče, žádnou zálohu už nikdo neotevře.** Dokud
Funbox běží, ztracený opis nahradíte: klíč je v souboru
`/srv/stemma/data/zaloha.klic`. Existující klíč příkaz nikdy nepřepíše.

## 2. Účty a první nastavení

Přihlaste se jako superuser a otevřete `/admin/`.

1. **Uživatelé → Přidat uživatele:** jméno a heslo.
2. V dalším kroku doplňte jméno a příjmení a vyberte **skupinu**: Čtenář, Editor
   nebo Správce. „Administrátorský přístup“ a „Superuživatel“ nechte vypnuté.
3. **Kategorie příloh** a **Role příloh** už obsahují Fotografie, Dokument
   a Příloha. Další přidejte podle potřeby; aspoň jedna aktivní kategorie a role
   musí zůstat, jinak nejde nahrát příloha.

Každý si pak heslo změní v aplikaci: **Změna hesla** v navigaci.
Superusera mějte jen jednoho: vidí a stáhne úplně všechno. Zapomenuté heslo
superusera nastaví:

```bash
docker compose exec stemma python manage.py changepassword JMÉNO
```

## 3. Aktualizace a návrat

```bash
cd /srv/stemma/kod
./nasadit.sh
```

Skript nejdřív zkontroluje, že existuje šifrovací klíč (kapitola 1.6), a potom
vytvoří a ověří zálohu na NAS. Když se nepovede, skončí a nic
nezmění. Není-li NAS k dispozici, `./nasadit.sh --mistni-zaloha` uloží zálohu do
`/srv/stemma/data/mistni-zalohy`. Taková záloha nechrání před poruchou disku.
Během aktualizace do Stemmy nic nezapisujte.

**Návrat.** Při chybě skript vypíše přesné příkazy. Zapište si je dřív, než ho
spustíte znovu. Ruční postup:

```bash
docker compose down
git log --oneline -5
git switch --detach PŘEDCHOZÍ_COMMIT
STEMMA_COMMIT=PŘEDCHOZÍ_COMMIT docker compose build
docker compose run --rm --no-deps stemma python manage.py restore_backup /nas/zalohy/NÁZEV.zip --replace-existing
docker compose up -d
```

Obnova ze zálohy pořízené před aktualizací je nutná, když už proběhly migrace:
starší kód s novější databází nemusí fungovat. Zpět k aktuální verzi:

```bash
git switch agent/rc-0.2-dev
./nasadit.sh
```

## 4. Zálohování

Zálohuje se jen ručně. Na Přehledu superuser vidí stáří poslední zálohy; po
14 dnech se připomínka zvýrazní.

**Na NAS:** Zálohy → **Zálohovat na NAS**. Záloha je hotová, až když je v seznamu
jako **ověřená**. U velkého archivu může prohlížeč ohlásit vypršení času; záloha
běží dál, stránku za chvíli obnovte. Totéž z příkazové řádky:

```bash
docker compose exec stemma python manage.py create_backup
```

**Do počítače:** Zálohy → zadejte heslo → **Stáhnout zálohu do počítače**.
Server nepozná, jestli soubor dorazil celý. Po stažení stránku obnovte a
porovnejte SHA-256 s výsledkem v PowerShellu:

```powershell
Get-FileHash "$HOME\Downloads\stemma-RRRR-MM-DD_HHMMSS.zip" -Algorithm SHA256
```

Velikost písmen nerozhoduje. Nesouhlasí-li, soubor smažte a stáhněte znovu.

**Ověření starší zálohy:**

```bash
docker compose exec stemma python manage.py verify_backup /nas/zalohy/NÁZEV.zip
```

S přepínačem `--ask-key` se příkaz místo uloženého klíče zeptá na opsaný.

**Otevření v 7-Zipu.** Zálohu otevře i 7-Zip bez Stemmy. Heslem je celý klíč
velkými písmeny **včetně pomlček**, přesně jak byl vypsaný. Průzkumník Windows
toto šifrování neumí. V `databaze.sqlite3` je databáze, v `prilohy/` soubory
s náhodnými názvy bez přípony. Rozbalené soubory už šifrované nejsou, po použití
je smažte.

**Mazání.** Stemma žádnou zálohu nesmaže. Staré mažte ručně na NASu a vždy si
nechte aspoň dvě ověřené. V záloze není `.env`, tajný klíč ani šifrovací klíč.

## 5. Zkouška obnovy

Udělejte ji po prvním nasazení a potom aspoň jednou ročně. Ostrých dat se
nedotkne: používá vlastní složku, port i název projektu. Zároveň ověří váš opis
klíče, protože zkušební složka soubor s klíčem nemá.

```bash
cd /srv/stemma/kod
install -d -m 700 /srv/stemma/zkouska
cp .env .env.zkouska
nano .env.zkouska
```

V `.env.zkouska` změňte:

```text
STEMMA_HOST_DATA_DIR=/srv/stemma/zkouska
STEMMA_PORT=8195
STEMMA_HTTPS=0
```

Zkontrolujte, že první příkaz vypíše složku `zkouska` a port `8195`. Teprve pak
pokračujte:

```bash
docker compose -p stemma-zkouska --env-file .env.zkouska config | grep -E "zkouska|8195"
docker compose -p stemma-zkouska --env-file .env.zkouska run --rm --no-deps stemma python manage.py restore_backup /nas/zalohy/NÁZEV.zip --ask-key
docker compose -p stemma-zkouska --env-file .env.zkouska run --rm --no-deps stemma python manage.py migrate
docker compose -p stemma-zkouska --env-file .env.zkouska up -d --no-build
```

Otevřete `http://ADRESA_FUNBOXU:8195/` **v anonymním okně**, jinak vás prohlížeč
odhlásí z ostré Stemmy. Zkontrolujte počet osob, poslední záznamy a otevřete
několik příloh. Ze zkušební kopie nezálohujte a nic v ní neupravujte.

Úklid. Před posledním příkazem ověřte, že cesta končí `zkouska`:

```bash
docker compose -p stemma-zkouska --env-file .env.zkouska down
rm .env.zkouska
rm -r /srv/stemma/zkouska
```

## 6. Obnova po havárii na čistém stroji

Potřebujete soubor zálohy a **opsaný šifrovací klíč**.

1. Projděte kroky 1.1 až 1.3. Tajný klíč vytvořte nový. `nasadit.sh` ani
   `prepare_backup_target` zatím nespouštějte.
2. Máte-li zálohu jen v počítači, zkopírujte ji do `/srv/stemma/data/obnova/`.
   V kontejneru bude v `/data/obnova/`.
3. Uložte opsaný klíč. Po prvním příkazu ho napište, stiskněte Enter
   a Ctrl+D. `create_backup_key` nepoužívejte, vytvořil by jiný klíč:

   ```bash
   ( umask 077; cat > /srv/stemma/data/zaloha.klic )
   clear
   ```

4. Sestavte obraz, zálohu ověřte a obnovte do prázdné složky:

   ```bash
   docker compose build
   docker compose run --rm --no-deps stemma python manage.py verify_backup /nas/zalohy/NÁZEV.zip
   docker compose run --rm --no-deps stemma python manage.py restore_backup /nas/zalohy/NÁZEV.zip
   ./nasadit.sh
   ```

   Hlásí-li ověření, že klíč k záloze nepatří, je v opisu chyba: zopakujte krok 3.
   Nechcete-li klíč na stroji nechat, krok 3 vynechte a k `verify_backup`
   i `restore_backup` přidejte `--ask-key`; `nasadit.sh` ale bez uloženého klíče
   dál nepokračuje.

   `nasadit.sh` před migrací vytvoří novou zálohu. Není-li NAS připojený,
   přidejte `--mistni-zaloha`.
5. Přihlaste se původním jménem a heslem, zkontrolujte data a přílohy.

**Obnova do existující instalace:** nejdřív `docker compose down`, potom
`restore_backup` s přepínačem `--replace-existing` a `./nasadit.sh`. Původní data
zůstanou v `/srv/stemma/data/puvodni-…`; smažte je ručně, až si budete jistí.

## 7. Nejčastější chyby

| Hlášení | Co udělat |
| --- | --- |
| V `.env` chybí… / Chybí povinné proměnné | Doplňte uvedenou hodnotu. |
| Datová složka nepatří uživateli | Srovnejte `STEMMA_UID` s výsledkem `id`, případně vlastníka složky. |
| Neplatný požadavek (400) | Adresa z prohlížeče chybí v `STEMMA_ALLOWED_HOSTS`. Po úpravě `docker compose up -d`. |
| Formulář už neplatí / přihlášení se nedrží | `STEMMA_HTTPS=1`, ale stránka je otevřená přes HTTP, nebo proxy nepředává `Host` a `X-Forwarded-Proto`. |
| Cílová složka není dostupná / chybí značka | `findmnt /mnt/stemma-nas/zalohy`; není-li nic vidět, `sudo mount /mnt/stemma-nas/zalohy`. Kontejner restart nepotřebuje. |
| Čtení nebo zápis souborů selhal | NAS vypadl, nebo `uid` a `gid` v `/etc/fstab` nesouhlasí s `.env`. |
| Na disku není dost volného místa | Uvolněte místo na NASu nebo Funboxu. Příprava potřebuje místo i na Funboxu, stažení asi jako celá záloha. |
| Jiná záloha nebo obnova právě běží | Počkejte. Zámek po spadlé záloze zmizí sám. |
| Soubor přílohy č. … chybí nebo je poškozený | Viz kapitola 7.1. Záloha se do té doby nedokončí. |
| Chybí šifrovací klíč záloh | Vytvořte ho podle kapitoly 1.6. Po havárii místo toho uložte svůj opis podle kapitoly 6. |
| Soubor se šifrovacím klíčem je poškozený | Zapište do něj opsaný klíč, kapitola 6, krok 3. |
| Šifrovací klíč k této záloze nepatří | V opisu je chyba, nebo zálohu vytvořil jiný klíč. Zkuste `--ask-key` s jiným opisem. |
| Záloha není šifrovaná | Soubor nevytvořila tato verze Stemmy. Nepoužívejte ho. |
| Záloha je poškozená | Kopírujte nebo stáhněte soubor znovu, případně použijte jinou zálohu. |
| Aplikace ještě běží | Před obnovou `docker compose down`. |
| Záloha pochází z novější verze | Nejdřív aktualizujte kód, pak obnovujte. |
| V produkční databázi existuje demo účet | Databáze pochází z vývoje. Začněte s prázdnou. |
| První nasazení selhalo při migraci a další hlásí nečitelnou databázi nebo chybějící šifrovací klíč | Jen pokud v databázi ještě žádná data nejsou: přesuňte `/srv/stemma/data/db.sqlite3*` stranou a skript spusťte znovu. |
| Kód zůstal na starém commitu | `git switch agent/rc-0.2-dev` |

### 7.1 Chybějící nebo poškozená příloha

Zjistěte umístění souboru, `ČÍSLO` je z chybového hlášení:

```bash
docker compose exec stemma python manage.py shell -c "from materials.models import Attachment as A; a = A.objects.get(pk=ČÍSLO); print(f'vaults/{a.vault_id}/{a.storage_key[:2]}/{a.storage_key}')"
```

Ve starší záloze je týž soubor pod `prilohy/` a vypsanou cestou. Rozbalte ho
v 7-Zipu (kapitola 4) a zkopírujte do `/srv/stemma/data/attachments/` na stejnou cestu. Není-li v žádné
záloze, označte přílohu jako nedostupnou; záznam o ní zůstane a zálohy budou zase
fungovat:

```bash
docker compose exec stemma python manage.py shell -c "from materials.models import Attachment as A; print(A.objects.filter(pk=ČÍSLO).update(file_status='missing'))"
```

### 7.2 Záznamy

Záznam aplikace: `docker compose logs --tail 100 stemma`. Stav:
`docker compose ps`.
