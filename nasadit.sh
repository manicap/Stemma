#!/usr/bin/env bash
# První nasazení i aktualizace Stemmy. Návod: docs/13_NASAZENI_A_ZALOHY.md
set -Eeuo pipefail

LOCAL_TARGET=/data/mistni-zalohy
PHASE=kontrola
OLD_COMMIT=""
BACKUP=""

napoveda() {
    cat <<'TEXT'
Použití: ./nasadit.sh [--mistni-zaloha]

  --mistni-zaloha  Zálohu před aktualizací uloží na místní disk do
                   mistni-zalohy v datové složce, ne na NAS.
TEXT
}

rekni() { printf '\n==> %s\n' "$*"; }

skonci() {
    printf '\nCHYBA: %s\n' "$*" >&2
    exit 1
}

hodnota() {
    # .env se jen čte, nikdy nespouští.
    sed -n "s/^$1=//p" .env | tail -n 1 | tr -d '\r'
}

PRIKAZ_KLICE="docker compose exec stemma python manage.py create_backup_key"

prikaz() {
    docker compose run --rm --no-deps -T stemma python manage.py "$@"
}

navrat() {
    local code=$?
    trap - EXIT
    [ "$code" -eq 0 ] && exit 0
    {
        printf '\nNasazení neskončilo úspěšně (krok: %s).\n' "$PHASE"
        case "$PHASE" in
            kontrola | zaloha)
                echo "Nic se nezměnilo, případná běžící verze běží dál."
                ;;
            stazeni | sestaveni)
                echo "Data se nezměnila a běžící verze běží dál."
                echo "Kód a obraz vrátíte příkazy:"
                echo "  git switch --detach $OLD_COMMIT"
                echo "  STEMMA_COMMIT=$OLD_COMMIT docker compose build"
                ;;
            *)
                echo "Aplikace může být zastavená. Záznam chyb:"
                echo "  docker compose logs --tail 50 stemma"
                if [ -n "$BACKUP" ]; then
                    echo "Návrat k předchozí verzi včetně dat ze zálohy:"
                    echo "  docker compose down"
                    echo "  git switch --detach $OLD_COMMIT"
                    echo "  STEMMA_COMMIT=$OLD_COMMIT docker compose build"
                    echo "  docker compose run --rm --no-deps stemma python manage.py restore_backup $BACKUP --replace-existing"
                    echo "  docker compose up -d"
                    echo "Změny zapsané po této záloze zůstanou jen ve složce puvodni-… v datech."
                else
                    echo "Šlo o první nasazení. Po odstranění příčiny skript spusťte znovu."
                fi
                ;;
        esac
    } >&2
    exit "$code"
}

zkontroluj() {
    local name data nas uid
    rekni "Kontrola předpokladů"
    command -v git >/dev/null || skonci "Chybí git."
    command -v docker >/dev/null || skonci "Chybí Docker."
    docker compose version >/dev/null 2>&1 || skonci "Chybí Docker Compose."
    docker info >/dev/null 2>&1 ||
        skonci "Docker neběží, nebo k němu tento uživatel nemá přístup."
    [ -f .env ] || skonci "Chybí .env. Zkopírujte .env.example a doplňte ho."
    for name in STEMMA_SECRET_KEY STEMMA_ALLOWED_HOSTS STEMMA_UID \
        STEMMA_GID STEMMA_HOST_DATA_DIR STEMMA_HOST_NAS_PARENT; do
        [ -n "$(hodnota "$name")" ] || skonci "V .env chybí $name."
    done
    chmod 600 .env

    uid=$(hodnota STEMMA_UID)
    [ "$uid" != 0 ] || skonci "STEMMA_UID nesmí být 0 (root)."
    data=$(hodnota STEMMA_HOST_DATA_DIR)
    nas=$(hodnota STEMMA_HOST_NAS_PARENT)
    [ -d "$data" ] || skonci "Datová složka $data neexistuje."
    [ "$(stat -c %u "$data")" = "$uid" ] ||
        skonci "Datová složka $data nepatří uživateli $uid (STEMMA_UID)."
    # Bez práva číst by existující databáze vypadala jako první nasazení
    # a záloha by se přeskočila.
    { [ -r "$data" ] && [ -x "$data" ]; } ||
        skonci "Do složky $data nevidíte. Spusťte skript jako uživatel $uid."
    [ -d "$nas" ] || skonci "Složka $nas neexistuje. Založte ji i bez NASu."
    docker compose config --quiet || skonci "Nastavení v .env není platné."

    [ -z "$(git status --porcelain --untracked-files=no)" ] ||
        skonci "V kódu jsou místní změny. Zkontrolujte je: git status"
    git symbolic-ref -q HEAD >/dev/null ||
        skonci "Není vybraná větev. Vraťte se na ni: git switch NÁZEV_VĚTVE"
    OLD_COMMIT=$(git rev-parse HEAD)
    if [ -s "$data/db.sqlite3" ]; then
        FIRST=0
        zkontroluj_klic
    else
        FIRST=1
    fi
}

zkontroluj_klic() {
    local state
    # Cesta ke klíči platí uvnitř kontejneru, proto se ptá kontejner.
    # shellcheck disable=SC2016
    state=$(docker compose run --rm --no-deps -T stemma sh -c \
        'if [ -s "$STEMMA_BACKUP_KEY_FILE" ]; then echo klic-je; else echo klic-neni; fi') ||
        skonci "Nepodařilo se ověřit, jestli existuje šifrovací klíč záloh."
    case "$state" in
        *klic-je*) ;;
        *)
            skonci "Chybí šifrovací klíč záloh. Bez něj nejde před aktualizací zálohovat.
Vytvořte ho při běžící aplikaci a opište mimo Funbox i NAS:
  $PRIKAZ_KLICE
Po havárii místo toho uložte svůj opsaný klíč: docs/13_NASAZENI_A_ZALOHY.md, kapitola 6."
            ;;
    esac
}

zalohuj() {
    local output
    local -a target=()
    PHASE=zaloha
    if [ "$FIRST" = 1 ]; then
        rekni "Databáze ještě není, záloha se přeskakuje"
        return
    fi
    rekni "Záloha před aktualizací"
    if [ "$LOCAL" = 1 ]; then
        docker compose run --rm --no-deps -T stemma mkdir -p "$LOCAL_TARGET"
        prikaz prepare_backup_target "$LOCAL_TARGET" --local-disk
        target=(--target "$LOCAL_TARGET")
    fi
    output=$(prikaz create_backup "${target[@]}") ||
        skonci "Záloha selhala, aktualizace se neprovede. Není-li NAS k dispozici, použijte --mistni-zaloha."
    printf '%s\n' "$output"
    BACKUP=$(printf '%s\n' "$output" | tr -d '\r' |
        sed -n 's/^Záloha je hotová a ověřená: //p')
    [ -n "$BACKUP" ] || skonci "Záloha nevrátila název souboru."
}

nasad() {
    local attempt port
    port=$(hodnota STEMMA_PORT)
    PHASE=stazeni
    rekni "Stažení nové verze"
    git pull --ff-only

    PHASE=sestaveni
    rekni "Sestavení obrazu"
    STEMMA_COMMIT=$(git rev-parse HEAD)
    export STEMMA_COMMIT
    docker compose build --pull

    rekni "Kontrola nasazení"
    prikaz check --deploy

    PHASE=migrace
    rekni "Migrace databáze"
    docker compose stop
    prikaz migrate --noinput

    PHASE=spusteni
    rekni "Spuštění"
    docker compose up -d

    PHASE=kontrola-behu
    rekni "Kontrola běhu"
    for attempt in $(seq 30); do
        if docker compose exec -T stemma python -c \
            "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/stav/', timeout=5)" \
            >/dev/null 2>&1; then
            rekni "Hotovo. Stemma běží na portu ${port:-8095}."
            if [ "$FIRST" = 1 ]; then
                echo "Založte superusera:"
                echo "  docker compose exec stemma python manage.py createsuperuser"
                echo "Vytvořte šifrovací klíč záloh a opište ho mimo Funbox i NAS."
                echo "Bez klíče se nezálohuje ani neaktualizuje:"
                echo "  $PRIKAZ_KLICE"
            fi
            return
        fi
        sleep 2
    done
    skonci "Aplikace neodpovídá (pokusů: $attempt)."
}

main() {
    LOCAL=0
    FIRST=1
    while [ $# -gt 0 ]; do
        case "$1" in
            --mistni-zaloha) LOCAL=1 ;;
            -h | --help)
                napoveda
                exit 0
                ;;
            *)
                napoveda >&2
                exit 2
                ;;
        esac
        shift
    done
    cd "$(dirname "${BASH_SOURCE[0]}")"
    trap navrat EXIT
    zkontroluj
    zalohuj
    nasad
}

# Bash čte skript průběžně a git pull ho může přepsat; proto se nejdřív celý
# načte jako funkce a za voláním už nic nečte.
main "$@"
exit
