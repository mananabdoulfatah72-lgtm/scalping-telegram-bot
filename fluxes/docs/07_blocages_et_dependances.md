# 07 - Blocages et dépendances (identifiants, données réelles, autorisations)

Mis à jour le 2026-12-04. Règle : aucune intégration n'est considérée comme fonctionnelle avant
d'avoir été testée avec les vraies données. Aucun secret n'est écrit dans ce dépôt.

## Tableau de bord

| Dépendance | État | Ce qui manque |
|---|---|---|
| API FederGEX Elite | **CONNECTÉE** (54 requêtes réelles, les 6 canaux répondent) | Correspondance versionnée ; unités et sens de certains champs à confirmer par FederGEX ; Greeks de NDX, QQQ, GLD et USO à revérifier en séance |
| Rithmic via Quantower (voie prioritaire) | **CODE ÉCRIT, NON TESTÉ EN DIRECT** | Compilation et recette live sur votre PC (`fluxes quantower recette`) |
| Rithmic direct (R\|Protocol, voie de repli) | **BLOQUÉE** | Kit R\|Protocol + identifiants Rithmic Test + procédure de conformité (Rithmic) ; accord d'Apex pour une application externe via Rithmic (l'accord déclaré le 2026-12-04 porte sur le stockage) |
| Règles du compte Apex 50k | **INCOMPLÈTE** | Valeurs officielles de votre compte (drawdown, limite journalière, contrats max, horaires) |
| Commissions ES/MES | **INCOMPLÈTE** | Vos commissions réelles par contrat (relevé Apex/Rithmic) |
| Calendrier des jours fériés CME | **NON VÉRIFIÉ** | Source officielle CME à intégrer (Phase 2) |
| Historique pour la recherche | **À DÉCIDER** | Option : Databento GLBX.MDP3 (déjà utilisé par votre robot zone), abonnement séparé |

## FederGEX Elite

**Source de la configuration** : documentation FederGEX de votre zone personnelle (transmise le
2026-12-03) : `GET https://app.federgex.com/api/v1/snapshot?channel=<TICKER>`, clé dans l'en-tête
`x-api-key`, 30 requêtes/min par clé, 60/min par IP, au plus 3 requêtes en 5 s, données pendant
la séance régulière US. Usage personnel uniquement ; aucune redistribution des données.

**Premier test réel (2026-12-03, 15:51 New York, séance ouverte)** : 6 requêtes (3 SPX, 3 SPY),
6 réponses HTTP 200, JSON valide, statut `live`, 6 corps différents (une nouvelle information à
chaque requête espacée de 5 s), âge annoncé (`age_ms`) entre 0,7 et 3,3 s.

**Collecte à la clôture (2026-12-03, 15:53 à 16:03 New York)** : 40 requêtes SPX et SPY toutes les
30 s, 40 réponses HTTP 200. Contenu nouveau à chaque requête jusqu'à 16 h 00, puis figé ; `status`
est resté `live` environ 2 min 30 s après le gel avant de passer à `stale` (détails : docs/02).

**Canaux de contexte (2026-12-03, 16:03 New York, après la clôture)** : NDX, QQQ, GLD et USO,
8 réponses HTTP 200, même structure que SPX et SPY sauf le groupe `state` (Greeks), absent.

Bilan : 54 requêtes, 54 réponses HTTP 200, aucune réponse 429.

**Où est la clé** :
* sur votre PC : fichier `C:\FLUXES\fluxes\.env`, ligne `FLUXES_FEDERGEX_API_KEY=` (ignoré par Git) ;
* dans la session cloud : secret réseau de l'environnement pour l'hôte `app.federgex.com`,
  injecté par le proxy (le programme envoie la valeur factice `proxy-injected`) ;
* jamais dans la conversation, un fichier YAML, un journal ou un commit. La clé collée dans la
  conversation le 2026-12-03 doit être considérée comme exposée : régénérez-la si la zone
  personnelle le permet.

**Budget de requêtes partagé** : la clé FederGEX a un quota de 30 requêtes/min. FLUXES s'arrête à
24/min (SPX + SPY toutes les 5 s). FederGEX fournit aussi des indicateurs pour NinjaTrader 8 : si un
jour vous les utilisiez avec la même clé, ils consommeraient ce quota (réduisez alors
`local_max_requests_per_minute`). FLUXES n'utilise pas NinjaTrader : son flux de marché passe par
Quantower.

### Questions à poser au support FederGEX (message type, en anglais)

> Hello, I am an Elite subscriber using the snapshot API for a personal analysis tool. Could you
> confirm the following about `GET /api/v1/snapshot`?
> 1. Is `state.delta` the delta exposure (DEX)? What are the units of `state.<greek>.strikes[].value`
>    and of `state.<greek>.summary.*` (`units` currently says `provider_native_unverified`)?
> 2. Units of `netGexVol`, `netGexOi`, `strikes[].gammaVol` and `strikes[].gammaOi`?
> 3. Exact meaning of `timestamp`, `fetchedAt`, `age_ms`, and of `state.<greek>.sourceTimestamp`
>    and `receivedAt`. Which one is the time of the market data used for the computation?
> 4. Which expirations are included in the top-level GEX, and in the `state` greeks
>    (`minDte` = 0, `nextMinDte` = 1)?
> 5. `callIv` / `putIv`: unit (decimal fraction?) and expiration used?
> 6. Meaning of `strikes[].priors` (3 values) in the `state` blocks.
> 7. Definitions of `providerLevels` (`majorLongGamma`, `majorShortGamma`, `majorPositive`,
>    `majorNegative`) versus the top-level `majorPosVol` / `majorNegVol`.
> 8. Flow/Build: meaning of entries with `price` = 0 and of `lastPulseTime` = 0; units of `net`,
>    `maxPos`, `maxNeg`, `lastPulseAmt`.
> 9. All possible values of `status`, and the behaviour of the endpoint outside regular hours.
>    (We observed `status` = `live` for about 2.5 minutes after 16:00 ET while the content no longer
>    changed, and `live` on NDX, QQQ, GLD and USO after the close.)
> 10. How often is a snapshot recomputed?
> 11. Is the `state` block (delta, vanna, charm, IV per strike) available for NDX, QQQ, GLD and USO,
>     or only for SPX and SPY?
> 12. Is there a way to retrieve several channels in one request, or is one request per channel the
>     only option within the 30 requests per minute?
> Thank you.

Tant que ces réponses manquent, les champs concernés restent `OBSERVED` (vus, sens/unité non
confirmés) et toute analyse qui en dépend l'affiche.

## Rithmic via Apex

**Correction (2026-12-04)** : une version précédente de ce document affirmait qu'Apex avait confirmé
l'accès alors que vous n'aviez pas encore de réponse. Plus tard le même jour, **vous avez déclaré
avoir reçu l'accord officiel d'Apex pour le stockage**. Il est inscrit comme votre déclaration,
avec sa date, dans `config/sources/quantower.yaml` (`rights_reference`).

| Catégorie | État établi | Reste à établir |
|---|---|---|
| Règles générales d'Apex | Évaluation Legacy 50K relevée le 2026-12-04 sur le centre d'aide Apex (sources dans `config/risk/apex_50k.yaml`) : seuil suiveur 2 500 $, objectif 3 000 $, 10 ES ou 100 MES, tout fermé à 16:59 ET, aucune automatisation | Confirmation des chiffres dans votre tableau de bord Apex (`verified: true`) |
| Capacités techniques de la plateforme | L'API Quantower Algo (documentation officielle) donne accès aux transactions, au carnet et à l'état de connexion | Profondeur et champs réellement transmis : mesurés par la recette live |
| Droits d'accès aux données | Abonnement CME Level 2 souscrit dans Quantower (selon vous) | — |
| Autorisation spécifique d'Apex | Accord pour le **stockage**, déclaré par vous le 2026-12-04 | Conserver l'écrit d'Apex sur votre PC (jamais dans Git) |

Décision du 2026-12-04 sur le **canal des signaux** : écran local et Telegram. Le jeton du bot
Telegram ira dans `C:\FLUXES\fluxes\.env`, jamais dans Git ; les secrets GitHub ne sont pas lisibles
par FLUXES.

**Ce qui manque** (côté Rithmic, pour un programme maison) :
1. le kit de développement (R|Protocol API : définitions des messages, documentation) ;
2. des identifiants **Rithmic Test** pour développer sans toucher au compte réel ;
3. la procédure de **test de conformité** exigée avant toute connexion à un système de production,
   et le nom/version d'application à utiliser ;
4. les conditions de données de marché CME via API sur votre identifiant (non professionnel).

**Où tournera la connexion** : sur votre PC uniquement. FLUXES ne stocke aucun identifiant de
trading (directive du 2026-12-04) : ni dans ses fichiers, ni dans ses journaux, ni dans Git. Si
cette voie de repli devient nécessaire, la manière de fournir les identifiants sans les stocker
sera décidée avec vous à ce moment-là. FLUXES n'utilisera que les flux de données
(TICKER_PLANT, HISTORY_PLANT) ; ORDER_PLANT et PNL_PLANT sont refusés par la configuration et par
le garde-fou de sortie.

### Message type à envoyer à Rithmic (en anglais)

> Subject: R|Protocol API access for a personal, read-only market-data application
>
> Hello, I trade an Apex Trader Funding account on Rithmic (user ID: <your Rithmic user ID>).
> I have asked Apex in writing about using an external application with this account and I am
> waiting for their answer.
> I am building a personal, read-only analysis application. It only needs live market data
> (last trade, best bid/offer, depth by price) for ES and MES, and historical data. It will never
> send, modify or cancel orders and does not need the order or PnL infrastructure.
> Could you please:
> 1. tell me which API you recommend for this use and send me the developer kit and documentation;
> 2. provide Rithmic Test credentials for development;
> 3. describe the conformance test required before connecting to the production system used by
>    Apex, and the application name/version format to use;
> 4. tell me whether any market-data agreement or fee applies to API data on my user ID
>    (CME, non-professional)?
> Thank you.

## Ce qui peut avancer sans identifiants

Tout le socle (contrats, stockage, qualité, risque, validation, rejeu) est testable avec des
données **synthétiques étiquetées** `SYNTHETIC_TEST`, que le stockage refuse de mélanger aux
données `LIVE`. Les modules qui interprètent un champ de source (mapping FederGEX, décodage
Rithmic) ne sont écrits qu'à partir de réponses réelles archivées.
