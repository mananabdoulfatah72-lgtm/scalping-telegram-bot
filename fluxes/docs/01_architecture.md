# 01 - Architecture de FLUXES

FLUXES est un moteur d'aide à la décision. **Il ne transmet jamais d'ordre** : toute exécution
reste manuelle. Il collecte, vérifie, synchronise et analyse les expositions options (FederGEX) et
les données futures ES/MES (Rithmic), pour établir si certaines configurations ont un avantage
mesurable après coûts.

## Principes non négociables

1. Aucune donnée inventée ; une donnée absente est `UNAVAILABLE`, jamais remplacée en silence.
2. Chaque valeur porte sa provenance (`SOURCE_PROVIDED`, `INTERNALLY_CALCULATED`,
   `MODEL_ESTIMATED`, `UNAVAILABLE`, `INVALID`), son unité, sa source et ses horodatages.
3. Modes de données séparés : `LIVE`, `REPLAY`, `SIMULATED`, `SYNTHETIC_TEST`. Le stockage refuse
   de les mélanger.
4. Qualité « fail-closed » : sans évaluation de qualité récente et utilisable, une analyse ne
   s'exécute pas.
5. Le contrôleur de risque est indépendant de la détection et a toujours le dernier mot
   (`REJECTED` => `NO_TRADE`). Les règles Apex sont lues dans une configuration versionnée.
6. Un scénario `CANDIDATE` exige une configuration `VALIDATED` (hors échantillon, après coûts) ;
   sinon il reste `RESEARCH_ONLY`. Un déclencheur n'est jamais modifié après observation.
7. Aucun secret dans le code, la configuration, les journaux ou Git.

## Flux de données

```
FederGEX (HTTP, 3-5 s)          Rithmic (WebSocket, Phase 3)
        |                               |
   ingestion/federgex              ingestion/rithmic      <- octets reçus, horodatés (ns UTC)
        |                               |
        +---------> storage/raw (archive brute append-only, scellée, vérifiable)
                            |
                     normalization (mapping versionné écrit d'après les vraies réponses)
                            |
                     data_quality (fraîcheur, séquences, carnet, horloge) -> gate
                            |
     options / gamma / greeks / orderflow / market_structure / volatility / cross_market
                            |
          intelligence -> contradictions -> multi_horizon (scalping / intraday / day)
                            |
                     risk (indépendant, verdict prioritaire)
                            |
          shadow_mode / dashboard (lecture seule)      storage/audit (journal chaîné)
```

Le temps est une **entrée** des couches d'analyse : elles ne lisent jamais l'horloge (vérifié par
un test statique). Seules l'ingestion et l'orchestration (`runtime`) lisent l'horloge. Un rejeu
livre les événements dans l'ordre de l'instant où l'information était connue (`ts_recv_ns`).

## Carte des paquets (`src/fluxes`)

| Paquet | Rôle | Phase | État |
|---|---|---|---|
| `core` | temps ns, unités, instruments (ticks), métriques, erreurs, identifiants, invariants de sûreté | 1 | fait, testé |
| `contracts` | contrats de données (marché, options, qualité, preuves, scénarios, risque) | 1 | fait, testé |
| `config` | YAML strict (clés dupliquées refusées), modèles validés, secrets | 1 | fait, testé |
| `observability` | journaux JSON avec masquage des secrets | 1 | fait, testé |
| `storage` | archive brute, scellement, manifestes, reprise après crash, journal d'audit chaîné | 1 | fait, testé |
| `data_quality` | fraîcheur, séquences, carnet, dérive d'horloge, gate fail-closed | 1 | fait, testé |
| `ingestion/federgex` | client HTTP, limites, 429, capture brute, découverte de schéma, sonde | 1-2 | **connecté aux vraies données** |
| `ingestion/rithmic` | contrat lecture seule + garde-fou de sortie (liste blanche vide) | 3 | bloqué (autorisation) |
| `normalization` | mapping brut -> canonique | 2 | à faire |
| `options`, `gamma`, `greeks` | contexte d'exposition options | 2-4 | à faire |
| `orderflow`, `market_structure`, `volatility`, `cross_market` | caractéristiques futures | 3-4 | à faire |
| `intelligence`, `contradictions`, `multi_horizon` | scénarios, preuves, comparaison des horizons | 5-6 | à faire |
| `risk`, `validation`, `replay`, `shadow_mode`, `dashboard` | risque, validation statistique, rejeu, mode ombre, affichage | 5-7 | à faire |
| `cli` | `fluxes status`, `config check`, `federgex status/probe/discover` | 1 | fait |

## Multi-horizon

Le moteur étudie le scalping, l'intraday et le day trading. Chaque horizon est évalué **après
commissions et slippage**, par régime de marché, avec des déclencheurs figés avant l'observation
des résultats. Aucun horizon n'est privilégié sans preuve statistique hors échantillon.
