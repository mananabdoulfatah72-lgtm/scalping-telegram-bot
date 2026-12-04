# FLUXES - installation sur Windows 11 (a lancer depuis le dossier du projet, ex. C:\FLUXES\fluxes).
# Compatible Windows PowerShell 5.1 et PowerShell 7.
# Usage : powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap.ps1 [-InstallUv] [-SkipTests]
#         (scripts\installer.ps1 l'appelle avec -FromInstaller : il affiche alors lui-meme la suite)
#
# Ce script : verifie/installe uv, installe Python 3.14 via uv, cree l'environnement .venv a partir
# de uv.lock, copie .env.example en .env (sans valeur), lance l'audit, les tests et "fluxes status".
# Il ne demande, n'affiche et n'envoie aucun secret. FLUXES ne transmet jamais d'ordre.
param(
    [switch]$InstallUv,
    [switch]$SkipTests,
    [switch]$FromInstaller
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

function Step([string]$text) { Write-Host ''; Write-Host ("==> {0}" -f $text) -ForegroundColor Cyan }
function Fail([string]$text) { Write-Host ("ERREUR : {0}" -f $text) -ForegroundColor Red; exit 1 }
function Invoke-Checked([string]$what, [scriptblock]$block) {
    & $block
    if ($LASTEXITCODE -ne 0) { Fail ("{0} a echoue (code {1})" -f $what, $LASTEXITCODE) }
}

if (-not (Test-Path (Join-Path $ProjectRoot 'pyproject.toml'))) {
    Fail ("pyproject.toml introuvable dans {0} : lancez le script depuis le dossier fluxes" -f $ProjectRoot)
}

Step 'Verification de uv (gestionnaire Python)'
$uvBin = Join-Path $env:USERPROFILE '.local\bin'
if ((Test-Path $uvBin) -and ($env:Path -notlike "*$uvBin*")) { $env:Path = "$uvBin;$env:Path" }
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    if (-not $InstallUv) {
        Write-Host 'uv n''est pas installe. Relancez avec -InstallUv pour utiliser l''installeur officiel'
        Write-Host '(https://astral.sh/uv/install.ps1), ou installez-le vous-meme :  winget install --id astral-sh.uv -e'
        exit 1
    }
    Write-Host 'Installation de uv avec l''installeur officiel astral.sh ...'
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    if (Test-Path $uvBin) { $env:Path = "$uvBin;$env:Path" }
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { Fail 'uv reste introuvable : ouvrez un nouveau terminal puis relancez' }
}
Invoke-Checked 'uv --version' { uv --version }

Step 'Installation de Python 3.14 (geree par uv, sans toucher au Python du systeme)'
Invoke-Checked 'uv python install' { uv python install 3.14 }

Step 'Creation de .venv a partir de uv.lock (versions figees)'
Invoke-Checked 'uv sync' { uv sync --all-extras --python 3.14 --locked }

Step 'Dossiers de travail'
foreach ($dir in @('data', 'logs', 'reports')) { New-Item -ItemType Directory -Force -Path (Join-Path $ProjectRoot $dir) | Out-Null }
$envFile = Join-Path $ProjectRoot '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $ProjectRoot '.env.example') $envFile
    Write-Host '.env cree a partir de .env.example (valeurs vides).'
} else {
    Write-Host '.env existe deja : non modifie.'
}

Step 'Audit de l''environnement'
& (Join-Path $PSScriptRoot 'audit_windows.ps1') -ProjectRoot $ProjectRoot

if (-not $SkipTests) {
    Step 'Tests automatiques (donnees synthetiques uniquement, aucune connexion)'
    Invoke-Checked 'pytest' { uv run --locked pytest -q -p no:cacheprovider }
}

Step 'Etat de FLUXES'
Invoke-Checked 'fluxes status' { uv run --locked fluxes status }

if ($FromInstaller) { exit 0 }
Write-Host ''
Write-Host 'Installation terminee.' -ForegroundColor Green
Write-Host 'Etape suivante : ouvrez .env avec le Bloc-notes (notepad .env), collez votre cle FederGEX'
Write-Host 'apres FLUXES_FEDERGEX_API_KEY=, enregistrez, puis lancez :  uv run fluxes federgex probe --samples 3'
