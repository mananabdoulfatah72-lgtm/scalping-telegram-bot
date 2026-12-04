# FLUXES - installation complete en une seule commande (Windows 11).
# Compatible Windows PowerShell 5.1 et PowerShell 7. Peut etre relance sans risque (mise a jour).
# Usage : powershell -ExecutionPolicy Bypass -File C:\FLUXES\fluxes\scripts\installer.ps1 [-QuantowerRoot <dossier>]
#
# Dans l'ordre :
#   1. Python 3.14 et l'environnement FLUXES (scripts\bootstrap.ps1) ;
#   2. SDK .NET 8 (winget), s'il manque ;
#   3. compilation et installation de la passerelle de DONNEES Quantower (scripts\build_quantower_bridge.ps1) ;
#   4. tests automatiques et etat de FLUXES.
# Aucun identifiant n'est demande, lu ou affiche. FLUXES ne transmet jamais d'ordre.
param(
    [string]$QuantowerRoot = ''
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

function Step([string]$text) { Write-Host ''; Write-Host ("=== {0}" -f $text) -ForegroundColor Cyan }
function Fail([string]$text) {
    Write-Host ''
    Write-Host ("ERREUR : {0}" -f $text) -ForegroundColor Red
    Write-Host 'Copiez ce message (et les lignes au-dessus) dans la conversation avec Claude.' -ForegroundColor Yellow
    exit 1
}
function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$machine;$user"
    $uvBin = Join-Path $env:USERPROFILE '.local\bin'
    if ((Test-Path $uvBin) -and ($env:Path -notlike "*$uvBin*")) { $env:Path = "$uvBin;$env:Path" }
}
function Get-DotnetSdkMajor {
    if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) { return 0 }
    $majors = @(& dotnet --list-sdks | ForEach-Object { if ($_ -match '^(\d+)\.') { [int]$Matches[1] } })
    if ($majors.Count -eq 0) { return 0 }
    return ($majors | Measure-Object -Maximum).Maximum
}

if (-not (Test-Path (Join-Path $ProjectRoot 'pyproject.toml'))) {
    Fail ("pyproject.toml introuvable dans {0}" -f $ProjectRoot)
}

Step 'Etape 1/4 : Python 3.14 et environnement FLUXES'
& (Join-Path $PSScriptRoot 'bootstrap.ps1') -InstallUv -SkipTests -FromInstaller
if ($LASTEXITCODE -ne 0) { Fail 'l''installation de Python / FLUXES a echoue' }

Step 'Etape 2/4 : SDK .NET 8 (pour compiler la passerelle Quantower)'
if ((Get-DotnetSdkMajor) -ge 8) {
    Write-Host 'SDK .NET deja installe :' (& dotnet --list-sdks | Select-Object -Last 1)
} else {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Fail 'winget est absent : installez le SDK .NET 8 depuis https://dotnet.microsoft.com/download/dotnet/8.0 puis relancez'
    }
    Write-Host 'Installation du SDK .NET 8 avec winget (Windows peut demander une autorisation)...'
    & winget install --id Microsoft.DotNet.SDK.8 -e --source winget --accept-source-agreements --accept-package-agreements
    Update-SessionPath
    if ((Get-DotnetSdkMajor) -lt 8) {
        Fail 'le SDK .NET 8 reste introuvable : fermez PowerShell, rouvrez-le, puis recollez la commande d''installation'
    }
    Write-Host 'SDK .NET installe :' (& dotnet --list-sdks | Select-Object -Last 1)
}

Step 'Etape 3/4 : passerelle de donnees Quantower (compilation et installation)'
$build = Join-Path $PSScriptRoot 'build_quantower_bridge.ps1'
if ($QuantowerRoot) { & $build -QuantowerRoot $QuantowerRoot } else { & $build }
if ($LASTEXITCODE -ne 0) { Fail 'la passerelle Quantower n''a pas ete installee (voir le message ci-dessus)' }

Step 'Etape 4/4 : tests automatiques (donnees synthetiques, aucune connexion) et etat de FLUXES'
$warnings = @()
& uv run --locked pytest -q -p no:cacheprovider
if ($LASTEXITCODE -ne 0) { $warnings += 'des tests ont echoue : copiez leur resultat dans la conversation avec Claude' }
& uv run --locked fluxes status
if ($LASTEXITCODE -ne 0) { $warnings += 'fluxes status a echoue : copiez le message dans la conversation avec Claude' }

Write-Host ''
if ($warnings.Count -gt 0) {
    Write-Host 'INSTALLATION TERMINEE AVEC DES AVERTISSEMENTS :' -ForegroundColor Yellow
    foreach ($w in $warnings) { Write-Host ("  - {0}" -f $w) -ForegroundColor Yellow }
    Write-Host 'La passerelle est installee : vous pouvez quand meme faire le test du flux reel.'
} else {
    Write-Host 'INSTALLATION TERMINEE.' -ForegroundColor Green
}
Write-Host ''
Write-Host 'Pour tester le flux reel (pendant que le marche ES est ouvert) :'
Write-Host '  1. Quantower : ouvrez "Strategies manager", cliquez +, choisissez "FLUXES - passerelle de donnees".'
Write-Host '     (Si elle n''apparait pas : fermez Quantower et rouvrez-le.)'
Write-Host '  2. Symbol = le contrat ES actif ; Port local FLUXES = 47011 ; cliquez Run.'
Write-Host '  3. Dans PowerShell, collez :'
Write-Host '     cd C:\FLUXES\fluxes; .\.venv\Scripts\fluxes.exe quantower recette --duree 600' -ForegroundColor Yellow
Write-Host '  4. Pendant les 10 minutes : une fois Stop puis Run sur la strategie dans Quantower.'
Write-Host '  5. A la fin, copiez tout le texte du rapport affiche dans la conversation avec Claude.'
