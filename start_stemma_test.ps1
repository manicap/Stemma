param(
    [switch]$FullTest,
    [switch]$Demo,
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$Host.UI.RawUI.WindowTitle = "Stemma - local RC test server"

function Write-Step($Text) {
    Write-Host ""
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Fail($Text) {
    Write-Host ""
    Write-Host "CHYBA: $Text" -ForegroundColor Red
    Read-Host "Stiskni Enter pro ukonceni"
    exit 1
}

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

if (-not (Test-Path "manage.py")) {
    Fail "Soubor manage.py nebyl nalezen. Zkopiruj oba spousteci soubory do korene repozitare Stemma."
}

Write-Step "Kontrola Git vetve"
$Git = Get-Command git -ErrorAction SilentlyContinue
if ($Git) {
    $Branch = (& git branch --show-current).Trim()
    if ($LASTEXITCODE -ne 0) { Fail "Nepodarilo se zjistit aktualni Git vetev." }

    Write-Host "Aktualni vetev: $Branch"

    if ($Branch -ne "agent/rc-0.2-dev") {
        Write-Host ""
        Write-Host "POZOR: Ocekavana vyvojova vetev je agent/rc-0.2-dev." -ForegroundColor Yellow
        Write-Host "Skript vetev sam NEPREPINA, aby nezasahl do rozpracovanych zmen."
        $Answer = Read-Host "Presto pokracovat na vetvi '$Branch'? (ano/ne)"
        if ($Answer.ToLowerInvariant() -notin @("ano","a","yes","y")) { exit 0 }
    }

    $Status = & git status --short
    if ($Status) {
        Write-Host ""
        Write-Host "V pracovnim stromu jsou lokalni zmeny:" -ForegroundColor Yellow
        Write-Host $Status
        Write-Host "To muze byt v poradku, pokud jde o vysledek Codexu, ktery jeste nebyl commitnut."
    }
}
else {
    Write-Host "Git neni v PATH; kontrolu vetve preskakuji." -ForegroundColor Yellow
}

Write-Step "Vyber Pythonu"
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host ".venv neexistuje, vytvarim lokalni virtualni prostredi..."

    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.14 -m venv .venv
        if ($LASTEXITCODE -ne 0) { & py -m venv .venv }
    }
    elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv .venv
    }
    else {
        Fail "Python nebyl nalezen. Nainstaluj Python 3.14 a zkus skript znovu."
    }

    if (-not (Test-Path $VenvPython)) { Fail "Virtualni prostredi .venv se nepodarilo vytvorit." }
}

& $VenvPython --version

Write-Step "Kontrola zavislosti"
if (-not (Test-Path "requirements.txt")) { Fail "Chybi requirements.txt." }
# Instaluje jen pri zmene requirements.txt (hash ulozeny v .venv).
$HashFile = Join-Path $RepoRoot ".venv\requirements.sha256"
$CurrentHash = (Get-FileHash -Path "requirements.txt" -Algorithm SHA256).Hash
$StoredHash = ""
if (Test-Path $HashFile) { $StoredHash = (Get-Content -Path $HashFile -Raw).Trim() }

if ($CurrentHash -ne $StoredHash) {
    Write-Host "requirements.txt se zmenil nebo zavislosti chybi, instaluji..."
    & $VenvPython -m pip install --upgrade pip
    & $VenvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { Fail "Instalace zavislosti selhala." }
    Set-Content -Path $HashFile -Value $CurrentHash -NoNewline
}
else {
    Write-Host "Zavislosti odpovidaji requirements.txt."
}

Write-Step "Lokalni nastaveni"
$LocalSettings = Join-Path $RepoRoot "config\settings_local.py"
$ExampleSettings = Join-Path $RepoRoot "config\settings_local.example.py"

if (-not (Test-Path $LocalSettings)) {
    if (-not (Test-Path $ExampleSettings)) { Fail "Chybi config/settings_local.example.py." }

    $Secret = & $VenvPython -c "import secrets; print(secrets.token_urlsafe(48))"
    $Content = @"
SECRET_KEY = "$Secret"
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
"@
    Set-Content -Path $LocalSettings -Value $Content -Encoding UTF8
    Write-Host "Vytvoren config/settings_local.py pro lokalni test."
}
else {
    Write-Host "config/settings_local.py uz existuje; nechavam jej beze zmeny."
}

Write-Step "Django kontrola"
& $VenvPython manage.py check
if ($LASTEXITCODE -ne 0) { Fail "python manage.py check selhal." }

Write-Step "Kontrola chybejicich migraci"
& $VenvPython manage.py makemigrations --check --dry-run
if ($LASTEXITCODE -ne 0) { Fail "Modely a migrace nejsou konzistentni." }

Write-Step "Aplikace migraci do lokalni databaze"
$FirstRun = -not (Test-Path (Join-Path $RepoRoot "db.sqlite3"))
& $VenvPython manage.py migrate
if ($LASTEXITCODE -ne 0) { Fail "Migrace selhaly." }

if ($FirstRun -or $Demo) {
    Write-Step "Demo ucty a demo data"
    # Poradi je dulezite: seed_demo_data od commitu be7d239 vyzaduje existujici ucet stemma-demo-editor.
    Write-Host "Ucty stemma-demo-reader / -editor / -administrator."
    if (-not $env:STEMMA_DEMO_PASSWORD) {
        Write-Host "Zadej heslo (nebo nastav STEMMA_DEMO_PASSWORD):"
    }
    & $VenvPython manage.py bootstrap_demo_accounts
    if ($LASTEXITCODE -ne 0) { Fail "Vytvoreni demo uctu selhalo." }
    & $VenvPython manage.py seed_demo_data
    if ($LASTEXITCODE -ne 0) { Fail "Nahrani demo dat selhalo." }
}

if ($FullTest) {
    Write-Step "Kompletni test suite"
    & $VenvPython manage.py test
    if ($LASTEXITCODE -ne 0) { Fail "Test suite selhala. Server nespoustim." }
}

Write-Step "Start lokalniho serveru"
$Url = "http://127.0.0.1:$Port/"
Write-Host "Oteviram: $Url" -ForegroundColor Green
Write-Host "Server zastavis klavesami Ctrl+C." -ForegroundColor Yellow
# Prohlizec az po chvili, aby server stihl nabehnout.
Start-Job -ScriptBlock { param($u) Start-Sleep -Seconds 3; Start-Process $u } -ArgumentList $Url | Out-Null
& $VenvPython manage.py runserver "127.0.0.1:$Port"
