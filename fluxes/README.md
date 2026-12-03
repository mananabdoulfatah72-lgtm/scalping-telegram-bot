# FLUXES

Moteur quantitatif d'intelligence de marché et d'aide à la décision pour ES/MES, combinant les
expositions options **FederGEX Elite** (SPX, SPY, NDX, QQQ, GLD, USO) et les données futures
**Rithmic** (compte Apex).

**FLUXES ne transmet jamais d'ordre.** Il affiche des analyses, des scénarios et des plans ; toute
exécution reste manuelle. Ce point est vérifié par des tests statiques sur tout le code.

## État (2026-12-03)

Phases numérotées comme dans le cahier des charges (détail : `docs/08`) :

* Phase 0 (audit) : scripts prêts, à exécuter sur votre PC.
* Phase 1 (architecture et contrats) : terminée ; socle testé (444 tests), stockage brut
  vérifiable, qualité fail-closed, secrets protégés.
* Phase 2 (FederGEX) : en cours ; **connecté aux vraies données**, les 6 canaux répondent,
  structure réelle inventoriée.
* Phase 3 (Rithmic) : bloquée en attente du kit et de la conformité Rithmic (voir `docs/07`).
* Règles Apex et commissions : à renseigner avec les valeurs de votre compte.

**Conformité au cahier des charges** : chacune des 927 lignes du cahier a un état (fait, partiel,
à faire, bloqué) et ses preuves dans `docs/09_matrice_de_conformite.md`, vérifiés automatiquement :

```powershell
uv run fluxes conformite
```

## Démarrage rapide (Windows 11, PowerShell)

Voir `docs/06_environnement_windows.md` pour l'installation complète dans `C:\FLUXES`. Ensuite :

```powershell
uv run fluxes status
```

```powershell
uv run fluxes federgex probe --samples 3
```

La clé FederGEX se met uniquement dans `.env` (ignoré par Git), jamais ailleurs.

## Documentation

| Fichier | Sujet |
|---|---|
| `docs/01_architecture.md` | principes, flux de données, paquets, multi-horizon |
| `docs/02_contrats_de_donnees.md` | conventions, contrats, structure FederGEX observée |
| `docs/03_stockage_journalisation.md` | archive brute, audit chaîné, journaux, secrets |
| `docs/04_strategie_de_tests.md` | règles et catégories de tests |
| `docs/05_risque_et_validation.md` | contrôleur de risque, règles Apex, méthode de validation |
| `docs/06_environnement_windows.md` | compatibilité Python 3.14, scripts, installation |
| `docs/07_blocages_et_dependances.md` | identifiants, autorisations, messages types |
| `docs/08_feuille_de_route.md` | phases et prochaine étape |
| `docs/09_matrice_de_conformite.md` | chaque exigence du cahier : état, preuves, reste à faire (généré) |
| `docs/conformite/` | registre source de la matrice et copie de référence du cahier des charges |
| `CHANGELOG.md` | trace des versions |

## Données et confidentialité

Les données FederGEX sont à usage personnel : elles restent dans `data/` et `reports/` (ignorés par
Git) et ne sont jamais publiées. Ce dépôt étant public, il est recommandé de déplacer FLUXES dans
un dépôt **privé** : il contient aussi le texte de votre cahier des charges (`docs/conformite/`).
