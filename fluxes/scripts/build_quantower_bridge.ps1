# FLUXES - compilation et installation de la passerelle de DONNEES Quantower (aucun ordre).
# Compatible Windows PowerShell 5.1 et PowerShell 7. A lancer depuis le dossier du projet (ex. C:\FLUXES\fluxes).
# Usage : powershell -ExecutionPolicy Bypass -File .\scripts\build_quantower_bridge.ps1
#           [-QuantowerRoot C:\Quantower] [-QuantowerBin <dossier bin>] [-TargetFramework net8.0] [-NoInstall]
#
# Ce script :
#   1. trouve votre installation Quantower (TradingPlatform\v<version>\bin\TradingPlatform.BusinessLayer.dll) ;
#   2. lit le framework .NET utilise par cette version (fichier *.runtimeconfig.json du dossier bin) ;
#   3. compile bridges\quantower\FluxesDataBridge avec le SDK .NET (dotnet build) ;
#   4. copie FluxesDataBridge.dll dans <Quantower>\Settings\Scripts\Strategies\FluxesDataBridge\.
# Il ne lit, n'affiche et n'ecrit aucun identifiant et ne modifie rien d'autre dans Quantower.
param(
    [string]$QuantowerRoot = '',
    [string]$QuantowerBin = '',
    [string]$TargetFramework = '',
    [switch]$NoInstall
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot

function Step([string]$text) { Write-Host ''; Write-Host ("==> {0}" -f $text) -ForegroundColor Cyan }
function Fail([string]$text) { Write-Host ("ERREUR : {0}" -f $text) -ForegroundColor Red; exit 1 }

function Find-QuantowerRoot {
    $candidates = @()
    foreach ($proc in (Get-Process -ErrorAction SilentlyContinue)) {
        try { $path = $proc.Path } catch { $path = $null }
        if ($path -and $path -match '\\TradingPlatform\\v[\d\.]+\\') {
            $candidates += ($path -replace '\\TradingPlatform\\v[\d\.]+\\.*$', '')
        }
    }
    $candidates += @('C:\Quantower', 'D:\Quantower')
    if ($env:LOCALAPPDATA) { $candidates += (Join-Path $env:LOCALAPPDATA 'Quantower') }
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Quantower') }
    foreach ($c in $candidates) {
        if ($c -and (Test-Path (Join-Path $c 'TradingPlatform'))) { return $c }
    }
    return $null
}

$project = Join-Path $ProjectRoot 'bridges\quantower\FluxesDataBridge\FluxesDataBridge.csproj'
if (-not (Test-Path $project)) { Fail ("{0} introuvable : lancez le script depuis le dossier fluxes" -f $project) }

Step 'Recherche de Quantower'
if ($QuantowerBin) {
    if (-not $QuantowerRoot) { $QuantowerRoot = (Get-Item $QuantowerBin).Parent.Parent.Parent.FullName }
} else {
    if (-not $QuantowerRoot) { $QuantowerRoot = Find-QuantowerRoot }
    if (-not $QuantowerRoot) {
        Fail 'installation Quantower introuvable : ouvrez Quantower puis relancez (le script le trouve quand il est ouvert), ou indiquez -QuantowerRoot "<dossier d''installation de Quantower>"'
    }
    $platform = Join-Path $QuantowerRoot 'TradingPlatform'
    $versions = @(Get-ChildItem $platform -Directory | Where-Object { $_.Name -match '^v\d+(\.\d+)+$' } |
        Sort-Object { [version]($_.Name.Substring(1)) } -Descending)
    if ($versions.Count -eq 0) { Fail ("aucun dossier de version v* dans {0}" -f $platform) }
    $QuantowerBin = Join-Path $versions[0].FullName 'bin'
    Write-Host ("Versions presentes : {0} ; version utilisee : {1}" -f (($versions | ForEach-Object { $_.Name }) -join ', '), $versions[0].Name)
}
$dll = Join-Path $QuantowerBin 'TradingPlatform.BusinessLayer.dll'
if (-not (Test-Path $dll)) { Fail ("{0} introuvable : indiquez -QuantowerBin" -f $dll) }
Write-Host ("Quantower : {0}" -f $QuantowerRoot)
Write-Host ("API       : {0} (version {1})" -f $dll, (Get-Item $dll).VersionInfo.FileVersion)

Step 'Framework .NET utilise par Quantower'
if (-not $TargetFramework) {
    $runtimeConfig = Get-ChildItem $QuantowerBin -Filter '*.runtimeconfig.json' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($runtimeConfig) {
        $tfm = (Get-Content $runtimeConfig.FullName -Raw | ConvertFrom-Json).runtimeOptions.tfm
        if (-not $tfm) { Fail ("{0} ne contient pas runtimeOptions.tfm : indiquez -TargetFramework" -f $runtimeConfig.FullName) }
        $TargetFramework = $tfm
        Write-Host ("{0} indique {1}" -f $runtimeConfig.Name, $tfm)
    } else {
        $TargetFramework = 'net48'
        Write-Host 'Aucun fichier *.runtimeconfig.json : Quantower semble utiliser .NET Framework 4.8 (cible net48).'
    }
}

Step 'SDK .NET'
if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
    Fail 'commande dotnet introuvable : installez le SDK .NET 8 (winget install Microsoft.DotNet.SDK.8) puis rouvrez le terminal'
}
$sdks = @(& dotnet --list-sdks)
if ($sdks.Count -eq 0) { Fail 'aucun SDK .NET installe : winget install Microsoft.DotNet.SDK.8' }
Write-Host ("SDK installes : {0}" -f ($sdks -join ' | '))
if ($TargetFramework -match '^net(\d+)\.\d+') {
    $need = [int]$Matches[1]
    $have = ($sdks | ForEach-Object { if ($_ -match '^(\d+)\.') { [int]$Matches[1] } } | Measure-Object -Maximum).Maximum
    if ($have -lt $need) {
        Fail ("Quantower utilise {0} : installez le SDK .NET {1} (winget install Microsoft.DotNet.SDK.{1})" -f $TargetFramework, $need)
    }
}

Step ("Compilation de la passerelle ({0})" -f $TargetFramework)
$out = Join-Path $ProjectRoot 'bridges\quantower\FluxesDataBridge\bin\deploy'
# FluxesTargetFramework (et non TargetFramework) : seule une propriete du projet parvient a la
# restauration NuGet implicite de "dotnet build" (sinon net48 echoue avec MSB3644).
& dotnet build $project -c Release -nologo "-p:QuantowerBin=$QuantowerBin" "-p:FluxesTargetFramework=$TargetFramework" -o $out
if ($LASTEXITCODE -ne 0) { Fail ("la compilation a echoue (code {0}) : copiez les erreurs ci-dessus dans la conversation" -f $LASTEXITCODE) }
$built = Join-Path $out 'FluxesDataBridge.dll'
Write-Host ("Compilee : {0}" -f $built)

if ($NoInstall) {
    Write-Host 'Installation ignoree (-NoInstall).'
    exit 0
}

Step 'Installation dans Quantower'
$target = Join-Path $QuantowerRoot 'Settings\Scripts\Strategies\FluxesDataBridge'
New-Item -ItemType Directory -Force -Path $target | Out-Null
try {
    Copy-Item $built $target -Force
    $pdb = Join-Path $out 'FluxesDataBridge.pdb'
    if (Test-Path $pdb) { Copy-Item $pdb $target -Force }
} catch {
    Fail ("copie impossible dans {0} : la passerelle est probablement en cours d'utilisation. Fermez Quantower puis relancez. ({1})" -f $target, $_.Exception.Message)
}
Write-Host ("Installee : {0}" -f (Join-Path $target 'FluxesDataBridge.dll'))
Write-Host ''
Write-Host 'Suite :'
Write-Host '  1. Quantower : Strategies manager > + > "FLUXES - passerelle de donnees" (redemarrez Quantower si elle n''apparait pas).'
Write-Host '  2. Symbol = contrat ES actif ; Port local FLUXES = 47011 ; Run. Une 2e instance pour MES si vous le souhaitez.'
Write-Host '  3. Recette : .\.venv\Scripts\fluxes.exe quantower recette --duree 600'
