# 02 - Contrats de données

## Conventions communes

* **Temps** : entiers en nanosecondes UTC (`*_ns`). Les dates sans fuseau sont refusées ; une
  époque numérique n'est convertie qu'avec une unité explicite (s, ms, us, ns).
* **Instants** d'un événement : `ts_source_ns` (horodatage du fournisseur, s'il existe),
  `ts_recv_ns` (réception par FLUXES = instant où l'information est connue), `ts_recv_mono_ns`
  (horloge monotone, pour les latences uniquement).
* **Prix futures** : entiers en ticks (ES/MES : 0,25 point). Un prix hors grille est refusé.
* **Métriques** (`MetricValue`) : nom, valeur, unité, provenance, source, horodatages, qualité,
  `formula_id` pour tout calcul interne. Une valeur `UNAVAILABLE`/`INVALID` n'a pas de valeur mais
  une raison. NaN interdit.

## Données de marché (Rithmic, Phase 3)

`TradePrint`, `BboUpdate`, `DepthLevelUpdate`, `BookSnapshot`, `FeedStatusEvent`. Le côté
agresseur n'est renseigné que s'il est fourni par la source (sinon `UNKNOWN` + `UNAVAILABLE`).
`BookSnapshot.max_depth_available` déclare la profondeur réellement fournie. **Aucun champ Rithmic
n'est supposé** : le décodage sera écrit d'après les définitions officielles et des messages réels.

## Snapshot d'exposition options (FederGEX)

`OptionsExposureSnapshot` : métriques canoniques (chacune peut être `UNAVAILABLE`), strikes,
états Flow/Build, `mapping_version` obligatoire et **limites analytiques jointes à chaque
snapshot** (GEX agrégé sur les échéances du modèle, Add/Remove ne sont pas des transactions,
volume et open interest non interchangeables, exposition modélisée...), suivies des précisions
écrites du support FederGEX (2026-12-04) : échelle propre au fournisseur sans unité monétaire,
formules et conventions de signe non divulguées, IV fournie seulement quand elle est disponible.

### Structure réellement observée (2026-12-03)

Statut : vu dans de vraies réponses ; sens, unités et horodatages **confirmés par écrit par le
support FederGEX le 2026-12-04** (`CONFIRMED`), sauf la volatilité implicite (unité, échéance et
méthode non précisées : `OBSERVED`) et les champs annexes signalés dans le tableau.
Base : 54 réponses réelles, 46 pour SPX et SPY (pendant la séance et à la clôture), 8 pour NDX,
QQQ, GLD et USO (après la clôture). Aucune valeur de marché n'est recopiée ici.

| Chemin | Type observé | Remarque |
|---|---|---|
| `ticker`, `status`, `session_id` | texte | `status` = `live` en séance ; `session_id` = date AAAA-MM-JJ |
| `timestamp`, `fetchedAt` | entier, époque **ms** | changent à chaque réponse (5 s) |
| `age_ms` | entier, ms | âge annoncé par FederGEX |
| `spot`, `zeroGamma`, `majorPosVol`, `majorNegVol` | nombre | niveaux de prix (points SPX, dollars SPY) |
| `netGexVol`, `netGexOi` | nombre | GEX net (volume, open interest) dans l'échelle propre au fournisseur, sans unité monétaire |
| `strikes[]` : `spx`, `gammaVol`, `gammaOi` | entier, nombres | le strike s'appelle `spx` sur les 6 canaux ; nombre variable d'un snapshot à l'autre (103-104 pour SPX, 147-148 pour SPY) |
| `flow[]`, `build[]` : `price`, `net`, `maxPos`, `maxNeg`, `addCount`, `removeCount`, `lastPulseAmt`, `lastPulseTime`, `lastPulseIsAdd` | nombres, entier ms, booléen | `price` = strike ; `net` cumulé ; `maxPos` / `maxNeg` = extrêmes de la séance ; `addCount` / `removeCount` = événements classés par le fournisseur (pas des transactions) ; `lastPulseAmt` en valeur absolue. Entrées au prix 0 et `lastPulseTime` = 0 : inexpliquées |
| `state.delta`, `state.vanna`, `state.charm` | objets | DEX, Vanna et Charm (confirmé par le support) |
| `state.<g>` : `greek`, `label`, `category`, `ticker`, `sessionId`, `spot`, `minDte`, `nextMinDte`, `schemaVersion`, `units`, `sourceTimestamp`, `receivedAt` | divers | `units` = `provider_native_unverified` : échelle native du fournisseur (support) ; `minDte` = 0, `nextMinDte` = 1 : sens non précisé |
| `state.<g>.providerLevels` : `majorLongGamma`, `majorShortGamma`, `majorPositive`, `majorNegative` | nombres | niveaux du fournisseur |
| `state.<g>.summary` : `net`, `positive`, `negative`, `maxPositive{strike,value}`, `maxNegative{strike,value}` | nombres | agrégats et extrêmes (support) |
| `state.<g>.strikes[]` : `strike`, `value`, `callIv`, `putIv`, `priors[3]` | nombres | IV des calls et des puts par strike, quand elle est disponible (support ; unité, échéance et méthode non précisées) ; `priors` : sens inconnu ; 89-90 strikes |

#### Différences entre canaux

* SPX et SPY : 149 chemins JSON, dont le groupe `state` (Greeks).
* NDX, QQQ, GLD et USO : 41 chemins JSON, mêmes noms que SPX et SPY pour les champs principaux,
  gamma, strikes, Flow, Build et fraîcheur ; **le groupe `state` est absent** (pas de DEX, Vanna,
  Charm ni IV par strike). Cohérent avec le support, qui annonce ces Greeks pour SPX et SPY. Observé
  seulement après la clôture : à revérifier pendant une séance.

#### Cadence et fraîcheur observées

* Pendant la séance, le contenu change à chaque requête : 3 sur 3 à 5 s d'intervalle, 19 sur 19 à
  30 s. `age_ms` reste de l'ordre de 1 à 4 s. Les `sourceTimestamp` des Greeks tombent sur des
  secondes entières, `charm` parfois une seconde derrière les autres.
* À 16 h 00 (New York), le contenu se fige : les `sourceTimestamp` restent à 16:00:00. Pourtant
  `status` reste `live` et `timestamp` continue d'avancer pendant environ 2 min 30 s, puis `status`
  passe à `stale`. Sur NDX, QQQ, GLD et USO, après la clôture, `status` vaut encore `live` alors que
  seuls `age_ms`, `fetchedAt` et `timestamp` changent.
* Avant l'ouverture (2026-12-04, 08:33 New York, SPX et SPY) : `state` est un objet vide (aucun
  Greek), `zeroGamma`, `majorPosVol`, `majorNegVol` et `netGexVol` valent `null`, `build` est vide
  et `flow` ne contient que l'entrée au prix 0 ; `spot`, `netGexOi` et les strikes sont remplis,
  `session_id` porte déjà la date du jour et `status` vaut `live`.
* Le support annonce des cycles de calcul d'environ 2 s pendant la séance, et des heures distinctes
  selon les expositions. FLUXES interroge chaque canal toutes les 5 s (quota de la clé partagé entre
  SPX et SPY) et date chaque Greek par son propre `sourceTimestamp`.
* Conséquence : **ni `status` ni un horodatage récent ne prouvent une donnée nouvelle**. D'où le
  détecteur de contenu figé décrit plus bas (empreinte du contenu hors horodatages), en plus du
  contrôle de fraîcheur.

Correspondance avec la liste du cahier des charges : tous les champs « principaux », « gamma »,
« Flow » et « Build » sont présents sous les noms attendus. DEX, Vanna et Charm sont
`state.delta`, `state.vanna` et `state.charm` (confirmé par le support le 2026-12-04). « IV Calls /
IV Puts » correspondent à `callIv` / `putIv`, seules clés de volatilité implicite de la réponse : le
support confirme que l'IV des calls et des puts est fournie quand elle est disponible, sans en
préciser l'unité, l'échéance ni la méthode. Ce que le support a confirmé, et ce qui reste ouvert, est
résumé dans `07_blocages_et_dependances.md`.

### Correspondance v1 et contrôle de fraîcheur (2026-12-04)

La correspondance brut -> canonique est écrite dans `config/mappings/federgex_snapshot_v1.yaml`, à
partir des seuls champs vus dans les vraies réponses. Le normaliseur
(`src/fluxes/normalization/federgex.py`) en tire un `OptionsExposureSnapshot` typé :

* unités : niveaux de prix dans l'échelle du sous-jacent, en points d'indice (SPX, NDX) ou en
  dollars (SPY, QQQ, GLD, USO) ; GEX, DEX, Vanna et Charm dans l'échelle propre au fournisseur
  (`PROVIDER_DEFINED`, confirmé par le support : jamais convertis en dollars, jamais comparés entre
  eux sans normalisation) ; IV en `PROVIDER_DEFINED` tant que son unité n'est pas précisée ; heures
  en nanosecondes UTC ;
* champ absent ou `null` : `UNAVAILABLE`, avec la raison ; type inattendu ou NaN : `INVALID` ;
* zéros sentinelles supposés (`lastPulseTime` = 0, `callIv` / `putIv` = 0) : `UNAVAILABLE`, jamais
  1970 ni une volatilité de 0 % ; le niveau Flow au prix 0 est conservé, marqué « sans prix » ;
* tout champ reçu mais inconnu de la correspondance, ou attendu mais absent, est signalé sur la
  ligne de la réponse et compté dans l'audit des champs : un changement de schéma se voit ;
* chaque valeur Greek porte l'heure source de son bloc (`sourceTimestamp`).

Verdict de fraîcheur de chaque réponse (`src/fluxes/normalization/federgex_monitor.py`), dans cet
ordre :

| Verdict | Règle | Qualité des valeurs |
|---|---|---|
| `HORS_SEANCE` | hors séance régulière US (09:30-16:00 New York, jours fériés non connus) | STALE |
| `PERIME` | `status` différent de `live`, `age_ms` absent ou > 30 s, ou heure source des Greeks vieille de plus de 30 s | STALE |
| `FIGE` | contenu identique (empreinte) depuis plus de 30 s | STALE |
| `A_CONFIRMER` | première réponse sans heure source des Greeks (NDX, QQQ, GLD, USO) | DEGRADED |
| `FRAIS` | contenu changé depuis la réponse précédente | OK |
| `INCHANGE` | même contenu, depuis moins de 30 s | OK |
| `INVALIDE` | pas un snapshot (pas du JSON, pas un objet, autre ticker) | INVALID |

Les seuils sont dans `config/sources/federgex.yaml` (`freshness`). L'heure source des Greeks est
comparée à l'heure du PC : une horloge Windows décalée fausse ce contrôle, d'où la synchronisation
demandée dans `07_blocages_et_dependances.md`.

Deux réponses successives d'un canal sont comparées : variations des métriques générales, strikes
apparus ou disparus, plus fortes variations de gamma par strike, niveaux Flow et Build dont la
dernière impulsion a avancé, avance de l'heure source de chaque Greek.

Commandes :

* `fluxes federgex suivre` : interroge l'API, archive chaque réponse telle quelle, puis affiche une
  ligne par réponse (verdict, valeurs du fournisseur, variations) et l'audit des champs ;
* `fluxes federgex rejouer` : le même moteur sur l'archive locale, hors connexion.

Essais sur données réelles :

* rejeu des 46 réponses SPX et SPY du 2026-12-03 : aucun champ absent ni inconnu ; pendant la
  séance, chaque réponse est jugée nouvelle ; après 16 h 00, le contenu figé est reconnu ;
* `fluxes federgex suivre` en direct le 2026-12-04 à 08:33 New York, avant l'ouverture (20 s,
  8 réponses) : chaîne complète vérifiée (requête, archive, normalisation, verdict) ; verdict
  `HORS_SEANCE` ; les `null` sont restés non disponibles et le groupe `state` vide a été signalé ;
* `fluxes federgex suivre` en direct sur votre PC pendant la séance du 2026-12-04 (600 s) : 120
  réponses SPX et 120 SPY, toutes `FRAIS` (contenu changé à chaque requête espacée de 5 s), les
  trois blocs Greeks dans chaque réponse, aucun champ absent ni inconnu.

### Couverture de l'abonnement FederGEX Elite

Ce que l'abonnement fournit, d'après la documentation de votre zone personnelle, et ce qu'en
reçoit FLUXES :

| Contenu de l'abonnement | Dans FLUXES |
|---|---|
| API snapshot pour SPX, SPY, NDX, QQQ, GLD et USO | **les 6 canaux répondent** (test réel du 2026-12-03). SPX et SPY sont prioritaires ; NDX, QQQ, GLD et USO sont interrogés à la demande, car le quota de 30 requêtes/min ne permet pas 6 canaux toutes les 5 s (il en faudrait 72) |
| « Market & gamma » : spot, Zero Gamma, Major Positive / Negative, Net GEX (volume, OI) | présents sur les 6 canaux, sous les noms attendus |
| « Strike structure » : gamma volume et OI par strike | présent sur les 6 canaux (`strikes[]`) |
| « Flow » et « Build » : niveaux, net, maxima, add / remove, pulse | présents sur les 6 canaux (`flow[]`, `build[]`) ; sens des champs confirmé par le support ; entrées au prix 0 et `lastPulseTime` = 0 inexpliquées |
| « Freshness » : statut, horodatages, heure de récupération, âge | présents ; insuffisants seuls pour prouver qu'une donnée est nouvelle (voir ci-dessus) |
| DEX, Vanna, Charm, IV calls / puts (SPX et SPY seulement, confirmé par le support) | présents pour SPX et SPY dans `state` ; sens confirmé, échelle propre au fournisseur ; unité, échéance et méthode des IV non précisées |
| Champs absents de la documentation (`summary`, `providerLevels`, `priors`, `minDte`...) | archivés et inventoriés ; `summary` = agrégats et extrêmes (support) ; `providerLevels`, `priors`, `minDte`, `nextMinDte` : sens non précisé, aucune analyse ne les utilise |
| Indicateurs FederGEX pour NinjaTrader 8, canal Telegram Elite, zone personnelle | hors API : FLUXES ne les lit pas ; s'ils étaient utilisés avec la même clé, ils consommeraient le même quota (FLUXES n'utilise pas NinjaTrader) |
| Futures ES, NQ, GC, CL | non distribués par cette API (documentation FederGEX) : ES et MES viendront de Rithmic |
| Données hors séance régulière US | non fournies : contenu figé après 16 h 00 (New York) |

Chaque réponse reçue est archivée octet pour octet (`data/raw`, sur votre machine, jamais
publiée) : un champ qui n'est pas encore normalisé n'est pas perdu.

## Qualité, preuves, scénarios, risque

* `QualityAssessment` (par flux) et `GateDecision` (ouverture ou non d'une analyse, raisons).
* `Evidence` : un élément favorable ou contraire doit reposer sur des métriques utilisables.
* `Scenario` : un `CANDIDATE` exige horizon, plan, coûts, configuration validée, preuves et
  qualité utilisable ; un scénario `CONTRADICTORY` montre les deux camps.
* `RiskAssessment` : tous les contrôles obligatoires, verdict combiné, priorité sur la détection.
