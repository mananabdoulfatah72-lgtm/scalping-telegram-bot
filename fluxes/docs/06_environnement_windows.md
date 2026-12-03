# 06 - Environnement Windows 11 et installation

## Cible

Windows 11, dossier `C:\FLUXES`, Python 3.14 (installé et géré par `uv`, sans toucher au Python du
système). Le projet FLUXES se trouve dans `C:\FLUXES\fluxes`.

## Compatibilité vérifiée (depuis Linux, 2026-12-03)

Résolution des dépendances pour `x86_64-pc-windows-msvc` en **roues binaires uniquement** :

* Python 3.14 : 37 paquets, tous disponibles en roues Windows (dont numpy 2.5.5, pyarrow 26.0.1,
  duckdb 2.0.1, polars 2.2.0, scipy 1.18.1, pydantic 2.14.4, httpx 0.29.0, websockets 17.4,
  protobuf 7.36.2, tzdata 2026.6) ;
* Python 3.13 : même résultat (solution de repli).
* `tzdata` est obligatoire sous Windows (fuseaux `America/New_York`, `America/Chicago`).
* La compression zstd utilise `compression.zstd` (Python 3.14) ; sous 3.13, utiliser `gzip`.

Les scripts PowerShell n'ont **pas encore été exécutés sous Windows** : le premier lancement de
`bootstrap.ps1` sur votre PC sert de validation (il exécute l'audit puis les tests).

## Scripts (`scripts/`)

* `audit_windows.ps1` (lecture seule) : système, processeur, mémoire, disque, PowerShell,
  politique d'exécution, chemins longs, fuseau, synchronisation de l'horloge, git/uv/Python,
  accès HTTPS à app.federgex.com, github.com et pypi.org, présence de `.env` (sans son contenu).
  Rapport écrit dans `reports\`.
* `bootstrap.ps1` : uv (option `-InstallUv` : installeur officiel astral.sh), Python 3.14,
  `.venv` depuis `uv.lock` (versions figées), dossiers, `.env` vide, audit, tests, `fluxes status`.

## Installation (PowerShell)

Si Git n'est pas installé :

```powershell
winget install --id Git.Git -e --source winget
```

Récupérer uniquement le dossier FLUXES de la branche de travail :

```powershell
git clone --branch claude/quirky-newton-grn2rr --filter=blob:none --no-checkout https://github.com/mananabdoulfatah72-lgtm/scalping-telegram-bot.git C:\FLUXES
```

```powershell
cd C:\FLUXES
```

```powershell
git sparse-checkout set --no-cone /fluxes/
```

```powershell
git checkout claude/quirky-newton-grn2rr
```

```powershell
cd C:\FLUXES\fluxes
```

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap.ps1 -InstallUv
```

Puis renseigner la clé FederGEX dans `.env` avec le Bloc-notes (coller après
`FLUXES_FEDERGEX_API_KEY=`, enregistrer) :

```powershell
notepad .env
```

```powershell
uv run fluxes federgex probe --samples 3
```

## Mise à jour ultérieure

```powershell
cd C:\FLUXES
```

```powershell
git pull
```

```powershell
cd C:\FLUXES\fluxes
```

```powershell
uv sync --all-extras --locked
```
