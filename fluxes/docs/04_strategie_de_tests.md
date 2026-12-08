# 04 - Stratégie de tests

## Règles

* Les tests automatiques n'utilisent **que** des données synthétiques étiquetées `SYNTHETIC_TEST`
  (`tests/fluxes_testkit.py`). Elles testent la logique de FLUXES ; elles ne représentent ni ne
  remplacent des données FederGEX ou Rithmic.
* Les échanges HTTP passent par `httpx.MockTransport` avec des corps volontairement artificiels,
  sur des hôtes réservés (`.invalid`) : ils ne prétendent pas reproduire le format FederGEX.
* Une intégration n'est déclarée fonctionnelle qu'après un test sur les **vraies** données
  (sonde `fluxes federgex probe`, marqueur `live`, jamais exécuté par défaut).
* Tout avertissement Python fait échouer les tests (`filterwarnings = error`).

## Catégories (marqueurs pytest)

| Marqueur | Contenu | Nombre (2026-12-03) |
|---|---|---|
| `unit` | temps, ticks, métriques, contrats, configuration, journaux, stockage, qualité, client FederGEX, découverte | 232 |
| `safety` | aucune capacité d'ordre (analyse statique de tout le code), aucune lecture d'horloge dans les couches d'analyse, garde-fou Rithmic, propreté du dépôt public | 175 |
| `integration` | rejeu d'archives réelles locales (Phase 2) | 0 |
| `live` | appels réels, uniquement avec `--run-live` | 0 |

Total : **407 tests, tous réussis** sous Python 3.14.6 ; vérification aussi sous Python 3.13.
Outils : `ruff` (style + règles de sécurité), `mypy --strict` (typage), `hypothesis` (propriétés).

## Commandes

Dans le dossier `fluxes` :

```powershell
uv run pytest -q
uv run pytest -q -m safety
uv run ruff check src tests
uv run mypy
```

## Validation sur données réelles (hors tests automatiques)

1. `fluxes federgex probe --samples 3` : quelques snapshots réels, archivés octet pour octet.
2. Rapport de découverte (`reports/federgex/`, ignoré par Git) : chemins JSON réels, types,
   présence, plages, champs attendus trouvés ou non, champs inattendus.
3. Le mapping et ses tests de non-régression sont écrits à partir de ces réponses archivées,
   rejouées localement (jamais committées : données FederGEX non redistribuables).
4. Chaque moteur construit est suivi de sa vérification sur les données réelles disponibles, pas
   seulement sur des données synthétiques (votre demande du 2026-12-08). Moteurs options v1 :
   `fluxes valider options [--jour AAAA-MM-JJ] [--canaux SPX SPY]` relit les réponses archivées et
   vérifie la cohérence des horodatages, la fraîcheur, les changements de régime et que deux passes
   donnent le même résultat (`docs/formulas/validation_options_v1.md`). Un contrôle `A_EXAMINER`
   se lit avec ses exemples. Ces contrôles disent si les moteurs lisent correctement vos données,
   jamais si une mesure a une valeur prédictive. Inter-marchés v1 : `fluxes valider intermarche
   [--jour AAAA-MM-JJ]` relit l'enregistrement ES et les réponses FederGEX des mêmes jours dans
   l'ordre où ils étaient connus, et mesure les paires, l'âge des prix ES, le décalage d'horloge, le
   basis, la part des minutes `OK`, `REJETE` et `NON_MESURE` et la couverture des zones un pas en
   avant (`docs/formulas/cross_market_v1.md` §9).
5. Le protocole des confluences (`tests/unit/test_confluences.py`) est testé sur des effets
   synthétiques plantés exprès : un effet réel est trouvé hors échantillon ; une condition qui
   n'apporte rien fait échouer l'ablation ; du bruit pur n'est jamais déclaré supérieur après Holm ;
   les séances du gel et d'avant, puis celles après la fenêtre fixée, ne changent jamais le verdict ;
   un registre modifié est refusé. Ces tests vérifient le protocole, jamais une confluence : seules
   les séances qui suivent un gel sur vos données le pourront.
