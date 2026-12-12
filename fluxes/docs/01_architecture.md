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
FederGEX (HTTP, toutes les 5 s)   Rithmic via Quantower (passerelle de données locale)
        |                               |
   ingestion/federgex              ingestion/quantower    <- octets reçus, horodatés (ns UTC)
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
| `ingestion/federgex` | client HTTP, limites, 429, capture brute, découverte de schéma, sonde, suivi | 1-2 | **opérationnel en direct** |
| `ingestion/quantower` | récepteur de la passerelle de données (MBP-10, Time & Sales), recette, enregistrement | 3 | **opérationnel en direct** |
| `ingestion/rithmic` | voie directe R\|Protocol (repli) : contrat lecture seule et garde-fou de sortie | 3 | non nécessaire |
| `normalization` | correspondance FederGEX versionnée, verdict de fraîcheur | 2 | fait, en direct |
| `orderflow` | barres, delta, CVD, footprint, carnet reconstruit (v0) ; analyse v1 | 3-4 | v0 en direct ; v1 non validée statistiquement |
| `options`, `gamma`, `greeks` | expositions FederGEX par canal (SPX, SPY) : une valeur par minute de séance, jamais d'une réponse périmée ; croisements du spot, niveaux déplacés, signes (jamais une direction), concentration, variation par strike, impulsions Flow et Build, Add/Remove, écart GEX volume / OI, DEX, Vanna, Charm, IV ; variations et niveaux classés par rang parmi les mêmes heures des séances précédentes ; profils de journée ; contexte des observations ES du rejeu commun (`docs/formulas/options_v1.md`) | 4 | v1 écrite, testée sur données synthétiques ; pas encore rejouée sur vos réponses réelles ; non validée statistiquement |
| `market_structure` | niveaux du jour et de la veille, opening ranges, VWAP et bandes, sommets et creux, BOS/MSS, cassures et leur suivi, consolidations, expansions, régimes | 4 | v1 écrite, testée sur données synthétiques ; non validée statistiquement |
| `volatility` | volatilité réalisée, rapport court/long, efficacité, volume, classés par rang parmi les mêmes heures des séances précédentes ; régimes, changements de régime, expansions directionnelles, volumes inhabituels, périodes de la journée, profils de journée | 4 | v1 écrite, testée sur données synthétiques ; non validée statistiquement |
| `cross_market` | paires mesurées entre le spot FederGEX (SPX, SPY) à l'heure du snapshot et la dernière transaction ES ou MES à cette heure ; rapport et basis sur une fenêtre glissante ; spot, zéro gamma et niveaux majeurs portés sur la grille ES avec leur incertitude (jamais recopiés), refusés si elle dépasse la moitié de l'écart des strikes ; basis minute par minute, SPY / SPX, diagnostic du décalage d'horloge ; conditions des observations du rejeu commun (`docs/formulas/cross_market_v1.md`) | 4 | v1 écrite, testée sur données synthétiques ; en rejeu seulement ; pas encore lancée sur vos enregistrements réels ; non validée statistiquement |
| `intelligence`, `contradictions` | table de fusion v1 : une ligne par barre de la séance, conditions de tous les moteurs et événements du flux ES connus à sa clôture, résultats par horizon à part, empreinte des paramètres (`docs/formulas/fusion_v1.md`) ; contradictions v1 : six contrôles de marché par barre, chaque élément d'une hypothèse classé avec sa raison, verdict bloquant, sans poids ni score (`docs/formulas/contradictions_v1.md`) | 5-6 | table de fusion et contradictions v1 écrites, testées sur données synthétiques ; non validées statistiquement |
| `configurations` | fiches de recherche A à F versionnées et scellées (`research/specs/`) ; lecture point-in-time de chaque occurrence, stades et sorties du chapitre 7 ; positions virtuelles MES (une à la fois, stop de risque de la politique) ; jugement sur les seules séances après l'écriture, contre le reste de la séance, le contexte retiré et un contrôle (`docs/formulas/configurations_v1.md`) | 5-6 | v1 écrite, testée sur données synthétiques ; sept fiches écrites le 2026-12-09, verdicts en attente des séances suivantes ; aucune validée |
| `discovery` | découverte v1 : littéraux point-in-time, découpage chronologique, recherche exhaustive d'une ou deux conditions, validation sur des séances jamais vues, bibliothèque chaînée, fichier à geler (`docs/formulas/decouverte_v1.md`) ; laboratoire v1 : couverture, event studies, régimes, information, placebo, walk-forward, modèles ES / ES + SPX / ES + SPX + SPY, configurations A à F lues comme des événements, toujours EXPLORATOIRE - NON VALIDÉ (`docs/formulas/laboratoire_v1.md`) ; résultats en position MES | 5-6 | écrits, testés sur données synthétiques ; pas encore exécutés sur vos séances (le laboratoire tourne sur votre PC) |
| `multi_horizon` | résultats futurs de chaque observation par horizon, après coûts (v1), aussi répartis par période de la journée et par régime ; comparaison et sélection des horizons | 5-6 | résultats futurs v1 écrits, testés sur données synthétiques ; sélection à faire |
| `validation` | statistiques d'un échantillon (v1) ; contrôles des moteurs options sur les réponses FederGEX archivées : cohérence des horodatages, fraîcheur, changements de régime, déterminisme (`docs/formulas/validation_options_v1.md`) ; mesures de l'inter-marchés sur vos enregistrements ES et FederGEX (`docs/formulas/cross_market_v1.md` §9) ; confluences gelées : registre scellé et chaîné, jugement sur les seules séances après le gel, ablation, bootstrap par journées, correction de Holm (`docs/formulas/confluences_v1.md`) ; walk-forward, robustesse, sensibilité des paramètres | 4-6 | statistiques, contrôles et confluences écrits, testés sur données synthétiques ; contrôles pas encore lancés sur vos réponses réelles ; aucune confluence encore gelée ; walk-forward à faire |
| `risk` | contrôleur de risque Apex 50K : contrôle d'un plan avant l'entrée, verdict RISK ACCEPTABLE, WARNING ou REJECTED, sans aucune action sur le compte | 5 | écrit et testé (`fluxes risque evaluer`) ; lecture du compte en lecture seule à faire |
| `replay`, `shadow_mode`, `dashboard` | rejeu commun avec FederGEX, mode ombre, affichage | 5-7 | à faire (le rejeu commun des barres ES et des réponses FederGEX archivées existe déjà : `fluxes orderflow rejouer --resultats`) |
| `runtime` | collecte de séance (deux suivis côte à côte, chacun dans son processus), contrôles avant départ, mesure de l'horloge (SNTP), scellement des segments interrompus, inventaire du jour ; contrôles des moteurs options sur les réponses archivées (`fluxes valider options`) et mesures de l'inter-marchés sur les enregistrements (`fluxes valider intermarche`), lancés aussi en fin de séance | 2-4 | essais réels : séance du 2026-12-08 (collecte, scellement après coupure, contrôles) |
| `tools` | registre de conformité du cahier des charges | 1 | fait |
| `cli` | `status`, `config check`, `federgex`, `quantower recette`, `orderflow`, `seance`, `sceller`, `inventaire`, `valider`, `confluences`, `decouverte`, `laboratoire`, `contradictions`, `configurations`, `risque`, `conformite` | 1-5 | fait |

## Lecture du compte (décidée le 2026-12-04, à construire en phase 5)

Le contrôleur de risque a besoin du solde, du P&L réalisé et latent et des positions de votre compte
Apex. Vous exécutez à la main : FLUXES lira ces informations **en lecture seule** dans Quantower,
dont l'API officielle les expose (`Core.Instance.Accounts`, `Positions`, `ClosedPositions`). Le même
objet `Core` porte aussi des fonctions d'ordre (`PlaceOrder`, `ClosePosition`...) : la garantie tient
donc au code du lecteur, vérifié comme celui de la passerelle.

* **Composant séparé** de la passerelle de marché. Celle-ci reste interdite de comptes, de positions
  et d'ordres (`tests/safety/test_quantower_bridge_safety.py`).
* **Aucune action possible** : un test statique n'autorisera dans le code du lecteur qu'une liste
  fermée de lectures. Il refusera tout ce qui passe, modifie ou annule un ordre, ferme une position
  ou verrouille le compte.
* **Sens unique** : le lecteur envoie, FLUXES reçoit. FLUXES n'a aucun moyen de lui envoyer une
  commande.
* **Flux séparé** du flux de marché, enregistré à part sur votre PC, jamais publié.
* **Essai réel obligatoire** : rien n'est déclaré fonctionnel avant un essai sur votre compte. Ce
  que la connexion Rithmic d'Apex remplit vraiment (solde, P&L latent, peut-être le seuil de
  liquidation lui-même) reste à constater.

La règle Apex relevée interdit l'automatisation des ordres ; une lecture seule n'en passe aucun.

## Multi-horizon

Le moteur étudie le scalping, l'intraday et le day trading. Chaque horizon est évalué **après
commissions et slippage**, par régime de marché, avec des déclencheurs figés avant l'observation
des résultats. Aucun horizon n'est privilégié sans preuve statistique hors échantillon.
