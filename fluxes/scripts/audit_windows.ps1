# FLUXES - audit de l'environnement Windows (lecture seule).
# Compatible Windows PowerShell 5.1 et PowerShell 7. Ne modifie rien, n'affiche aucun secret.
# Usage : powershell -ExecutionPolicy Bypass -File .\scripts\audit_windows.ps1
param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = 'Continue'
$lines = New-Object System.Collections.Generic.List[string]

function Add-Line([string]$text) {
    $lines.Add($text)
    Write-Host $text
}

function Get-CommandVersion([string]$name, [string[]]$arguments) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($null -eq $cmd) { return 'ABSENT' }
    try {
        $out = & $cmd.Source @arguments 2>&1 | Select-Object -First 1
        return ("{0}  ({1})" -f $out, $cmd.Source)
    } catch {
        return ("present mais erreur : {0}" -f $_.Exception.Message)
    }
}

Add-Line '=== FLUXES - audit Windows ==='
Add-Line ("Date (UTC)      : {0}" -f (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss'))
Add-Line ("Projet          : {0}" -f $ProjectRoot)

$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
Add-Line ("Systeme         : {0} (version {1}, build {2})" -f $os.Caption, $os.Version, $os.BuildNumber)
Add-Line ("Architecture    : {0}" -f $env:PROCESSOR_ARCHITECTURE)
Add-Line ("Processeur      : {0} - {1} coeurs / {2} threads" -f $cpu.Name.Trim(), $cpu.NumberOfCores, $cpu.NumberOfLogicalProcessors)
Add-Line ("Memoire         : {0:N1} Go" -f ($cs.TotalPhysicalMemory / 1GB))

$driveName = (Split-Path -Qualifier $ProjectRoot).TrimEnd(':')
$drive = Get-PSDrive -Name $driveName -ErrorAction SilentlyContinue
if ($drive) { Add-Line ("Disque {0}:       : {1:N1} Go libres" -f $driveName, ($drive.Free / 1GB)) }

Add-Line ("PowerShell      : {0}" -f $PSVersionTable.PSVersion)
$policy = Get-ExecutionPolicy -Scope CurrentUser
Add-Line ("ExecutionPolicy : CurrentUser={0}, effective={1}" -f $policy, (Get-ExecutionPolicy))

$longPaths = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -Name LongPathsEnabled -ErrorAction SilentlyContinue).LongPathsEnabled
Add-Line ("Chemins longs   : {0}" -f $(if ($longPaths -eq 1) { 'actives' } else { 'NON actives (recommande pour Python)' }))

$tz = Get-TimeZone
Add-Line ("Fuseau horaire  : {0} ({1})" -f $tz.Id, $tz.DisplayName)
$w32 = & w32tm /query /status 2>&1
if ($LASTEXITCODE -eq 0) {
    $source = ($w32 | Select-String -Pattern '^(Source|Source :)').Line
    $last = ($w32 | Select-String -Pattern '(Last Successful Sync Time|Derni.re synchronisation)').Line
    Add-Line ("Synchro horloge : {0} | {1}" -f $source, $last)
} else {
    Add-Line 'Synchro horloge : statut non lisible sans droits administrateur (w32tm /query /status)'
}

Add-Line ("git             : {0}" -f (Get-CommandVersion 'git' @('--version')))
Add-Line ("uv              : {0}" -f (Get-CommandVersion 'uv' @('--version')))
Add-Line ("py (lanceur)    : {0}" -f (Get-CommandVersion 'py' @('--version')))
Add-Line ("python          : {0}" -f (Get-CommandVersion 'python' @('--version')))
$uv = Get-Command uv -ErrorAction SilentlyContinue
if ($uv) {
    $pythons = & $uv.Source python list --only-installed 2>&1 | Select-String -Pattern 'cpython-3\.1[3-9]'
    Add-Line ("Pythons via uv  : {0}" -f $(if ($pythons) { ($pythons | ForEach-Object { $_.Line.Trim() }) -join ' ; ' } else { 'aucun 3.13+' }))
}

foreach ($target in @('app.federgex.com', 'github.com', 'pypi.org')) {
    $ok = Test-NetConnection -ComputerName $target -Port 443 -InformationLevel Quiet -WarningAction SilentlyContinue
    Add-Line ("HTTPS {0,-17}: {1}" -f $target, $(if ($ok) { 'joignable' } else { 'INJOIGNABLE' }))
}

$envFile = Join-Path $ProjectRoot '.env'
Add-Line ("Fichier .env    : {0}" -f $(if (Test-Path $envFile) { 'present (contenu non affiche)' } else { 'absent' }))

$reportDir = Join-Path $ProjectRoot 'reports'
New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
$reportPath = Join-Path $reportDir ("audit_windows_{0}.txt" -f (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ'))
$lines | Set-Content -Path $reportPath -Encoding UTF8
Write-Host ''
Write-Host ("Rapport ecrit : {0}" -f $reportPath)
