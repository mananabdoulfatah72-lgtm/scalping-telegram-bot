# FLUXES

Moteur quantitatif d'intelligence de marché et d'aide à la décision pour ES/MES, combinant les
expositions options **FederGEX Elite** (SPX, SPY, NDX, QQQ, GLD, USO) et les données futures
**Rithmic** (compte Apex).

**FLUXES ne transmet jamais d'ordre.** Il affiche des analyses, des scénarios et des plans ; toute
exécution reste manuelle. Ce point est vérifié par des tests statiques sur tout le code.

## État (2026-12-05)

Détail par phase et prochaine étape : `docs/08`.

* Sources **opérationnelles en direct** : FederGEX (SPX, SPY) et futures ES/MES par la passerelle
  de données Quantower (Rithmic), avec une archive brute vérifiable.
* Order flow v0 en direct ; analyse v1 testée, **non validée statistiquement**.
* Collecte d'une séance en une commande : écrite et testée sur données synthétiques, essai réel à
  faire.
* Règles Apex Legacy 50K et vos limites internes : complètes dans `config/risk/apex_50k.yaml`.
* Aucune configuration n'est validée : il faut d'abord plusieurs semaines de données réelles.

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

## Collecter une séance

Avant l'ouverture : Quantower ouvert et connecté à Rithmic, passerelle de données démarrée,
horloge du PC resynchronisée. Puis :

```powershell
uv run fluxes seance
```

La commande vérifie d'abord la clé, le port, le disque et l'horloge, puis lance les deux suivis
côte à côte. Elle s'arrête seule à 16:00 New York (`--jusqua HH:MM` ou `--duree SECONDES` pour
changer). À la fin, elle écrit l'inventaire du jour et un bilan dans `reports/seance/`. Pour
revoir l'inventaire d'un autre jour :

```powershell
uv run fluxes inventaire --jour 2026-12-04
```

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
