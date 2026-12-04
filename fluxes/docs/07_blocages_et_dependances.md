# 07 - Blocages et dépendances (identifiants, données réelles, autorisations)

Mis à jour le 2026-12-04 (analyse order flow v1). Règle : aucune intégration n'est considérée comme fonctionnelle avant
d'avoir été testée avec les vraies données. Aucun secret n'est écrit dans ce dépôt.

## Tableau de bord

| Dépendance | État | Ce qui manque |
|---|---|---|
| API FederGEX Elite | **OPÉRATIONNELLE EN DIRECT** (2026-12-04, votre PC, 600 s en séance : 120 réponses SPX et 120 SPY, toutes nouvelles, normalisées sans champ absent ni inconnu) | Sens des champs et règle des unités confirmés par écrit par le support (2026-12-04) ; restent l'unité et l'échéance des IV et quelques champs annexes ; conventions de signe non divulguées ; cadence propre à chaque champ à mesurer |
| Rithmic via Quantower (voie prioritaire) | **OPÉRATIONNEL EN DIRECT** (recettes du 2026-12-04 : MESZ6 de nuit, 8 critères sur 8 ; ESZ6 en séance américaine, 7 sur 8, la déconnexion n'ayant pas été provoquée) | Horloge du PC à resynchroniser avant chaque séance (retard d'au moins 0,32 s à 10 h, 0,05 s à midi) ; coupure de la connexion Rithmic elle-même ; roulement vers ESH7 et MESH7 vers le 10 décembre ; abonnement DOM à racheter chaque mois s'il passe par Rithmic |
| Moteur order flow v0 (barres, delta, CVD, footprint, carnet reconstruit) | **OPÉRATIONNEL EN DIRECT** (2026-12-04, 15 min de séance américaine sur ESZ6 : 14 barres complètes, toutes OK ; carnet reconstruit identique à Quantower dans 3 350 comparaisons sur 3 351 ; aucune perte ; délai passerelle → FLUXES p99 5 ms. Puis une heure enregistrée, 13 h 32 à 14 h 32 : aucun écart du carnet à un prix connu en 12 748 comparaisons, aucune perte, rejeu identique au direct (61 barres sur 61) ; 22 barres complètes sur 59 dégradées par des transactions arrivées en retard à la passerelle, retard formé en amont) | Départager Rithmic, le réseau et le traitement dans Quantower pour les retards ; coupure de la connexion Rithmic |
| Analyse order flow v1 (déséquilibres diagonaux et empilés, enchères potentiellement inachevées, flux du carnet, absorption potentielle et son suivi, retraits et reconstitutions de liquidité) | **CODE ÉCRIT, TESTÉ ET REJOUÉ SUR VOS DONNÉES** (heure enregistrée : aucun arrêt de l'analyse, barres toujours identiques au direct ; un défaut de l'événement de reconstitution corrigé) ; **NON VALIDÉE STATISTIQUEMENT** (seuils de départ, `config/orderflow.yaml`) | Un suivi en direct complet (stabilisation) ; validation statistique sur plusieurs semaines d'historique (phase 6) |
| Rithmic direct (R\|Protocol, voie de repli) | **NON NÉCESSAIRE** (non engagée : la voie Quantower suffit) | Seulement si Quantower devenait insuffisant : kit R\|Protocol, identifiants Rithmic Test, conformité Rithmic, accord d'Apex pour une application externe |
| Règles du compte Apex 50k | **CONFIRMÉES, POLITIQUE COMPLÈTE ET VÉRIFIÉE** (texte officiel « Règles d'évaluation héritées » et fiche du plan 50K FULL, fournis par vous le 2026-12-04 ; vos limites internes du même jour : 250 $ par position, 500 $ par jour, 2 pertes consécutives par jour, alerte à 750 $ du seuil, aucune heure limite interne, objectif 1:2 et repère de 500 $ par jour, voir docs/05) | Pertes commissions et glissement compris (confirmé). Le contrôleur de risque (phase 5) lira le solde et le P&L de votre compte en lecture seule dans Quantower (décidé le 2026-12-04) : composant séparé de la passerelle de marché, à construire puis à essayer sur votre compte (`docs/01`) |
| Commissions ES/MES | **RELEVÉES** (Apex, Rithmic : ES 3,98 $, MES 1,02 $ aller-retour) | Confirmation sur un relevé de votre compte |
| Calendrier des jours fériés CME | **NON VÉRIFIÉ** | Source officielle CME à intégrer (Phase 2) |
| Historique pour la recherche | **À CONSTITUER** : aucune validation statistique possible avant plusieurs semaines de données réelles | FederGEX ne documente que l'instantané courant (aucun historique) : l'historique options n'existera que si FLUXES le collecte à chaque séance régulière. La passerelle ne transmet que le direct : l'historique MBP-10 de FLUXES est celui qu'il enregistre. Achat d'historique futures à décider (option : Databento GLBX.MDP3, abonnement séparé) : utile pour l'order flow et la structure seuls, jamais pour le contexte options |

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

**Avant l'ouverture (2026-12-04, 08:33 New York, session cloud)** : premier `fluxes federgex suivre`
en direct, 8 réponses SPX et SPY, verdict `HORS_SEANCE`. Groupe `state` vide, niveaux gamma à
`null`, Build vide, et pourtant `status` = `live` (détails : docs/02).

**Suivi en direct pendant la séance (2026-12-04, votre PC, 600 s)** : 120 réponses SPX et 120 SPY,
toutes jugées nouvelles (`FRAIS` : contenu changé à chaque requête espacée de 5 s), les trois blocs
Greeks dans chaque réponse, aucun champ de la correspondance absent, aucun champ inconnu ; 240
réponses archivées sur votre PC. **Le flux FederGEX est opérationnel en direct dans FLUXES.**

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

### Réponse écrite du support FederGEX (reçue le 2026-12-04)

Résumé structurel, dans les mots de FLUXES. Le courriel reste chez vous et n'est pas publié.

| Sujet | Réponse du support |
|---|---|
| `state.delta`, `state.vanna`, `state.charm` | exposition delta (DEX), vanna et charm ; chaque bloc contient le profil par strike, des agrégats, les extrêmes et ses heures |
| Canaux | DEX, Vanna et Charm : SPX et SPY seulement (extension aux autres canaux annoncée, sans date) ; GEX volume, GEX OI et Flow : les 6 canaux |
| Volatilité implicite | IV des calls et des puts fournie quand elle est disponible ; unité, échéance et méthode **non précisées** |
| Unités | niveaux, strikes et spot dans l'échelle de prix du sous-jacent ; expositions dans l'échelle propre au fournisseur (champ `units`) : ne pas leur attribuer d'unité monétaire, ne pas comparer deux expositions sans normalisation |
| Horodatages | millisecondes Unix ; `timestamp` : heure du snapshot analytique ; `fetchedAt` : récupération par le système d'API ; `age_ms` : ancienneté du snapshot source ; `sourceTimestamp` et `receivedAt` : heure source et heure de réception de chaque exposition avancée |
| Cadence | cycles de calcul d'environ 2 s pendant la séance ; heures distinctes possibles selon les expositions |
| Flow et Build | Flow : variations les plus significatives du GEX ; Build : cumul du GEX Volume par strike depuis la référence du début de séance régulière (GEX Volume seulement) ; Add, Remove et Pulse : classifications du fournisseur, pas des transactions |
| Échéances, calls et puts | aucun endpoint ne sépare le GEX par échéance, ni les contributions des calls et des puts |
| GEX OI | pas une reconstruction en temps réel des ouvertures et clôtures de positions, mais il peut varier pendant la séance |
| Méthodologie | formules, conventions de signe, coefficients et normalisation **non divulgués** ; les expositions ne sont ni une observation des positions des teneurs de marché ni une classification des intervenants |
| Usage | personnel uniquement ; accès à l'API surveillés ; partage ou redistribution, même retraités, soumis à une licence commerciale |

Conséquences dans FLUXES :

* DEX, Vanna, Charm, le GEX, Flow, Build et les horodatages sont **confirmés** (`CONFIRMED`) dans le
  registre des champs ; l'IV reste `OBSERVED` ;
* toutes les expositions restent en `PROVIDER_DEFINED` : jamais converties en dollars, jamais
  additionnées ni comparées entre elles ; une comparaison porte sur la même exposition du même
  canal, dans le temps ou d'un strike à l'autre ;
* aucun signe n'est lu comme une direction de marché sans validation statistique (phase 6) ;
* ces précisions voyagent avec chaque snapshot normalisé, après les 8 limites du cahier des charges.

Restent sans réponse ; rien de cela ne bloque la collecte :

* unité, échéance et méthode des IV ;
* sens de `priors`, de `providerLevels` (face à `majorPosVol` / `majorNegVol`), de `minDte` et
  `nextMinDte` ;
* entrées Flow au prix 0 et `lastPulseTime` = 0, traitées comme sentinelles supposées (non disponibles) ;
* liste complète des valeurs de `status` ;
* échéances incluses dans le GEX (« celles de la méthodologie ») ;
* plusieurs canaux en une requête.

## Flux futures : Rithmic via Apex, lu dans Quantower

**Recette live du 2026-12-04 (votre PC, 600 s, 03:42 à 03:52 UTC, séance de nuit)** : RÉUSSIE, 8 critères
sur 8, sur MESZ6 (connexion « Rithmic » de Quantower 1.147.14). Le chemin Apex/Rithmic → Quantower →
passerelle de données → FLUXES est donc un **flux live opérationnel**. Constaté :

* **Time & Sales** : chaque transaction arrive avec prix, quantité et heure source. `AggressorFlag`
  vaut Buy ou Sell sur 100 % des transactions. Quantower ne dit pas s'il relaie ce côté de Rithmic ou
  le calcule : FLUXES le marque « plateforme », jamais « bourse ». **Aucun `TradeId`** n'est transmis :
  une transaction est identifiée par son numéro de séquence.
* **Carnet** : **MBP-10 réel**, 10 niveaux bid et 10 niveaux ask sur 100 % des instantanés agrégés,
  comportement par prix (MBP, pas MBO), heure UTC par niveau. Quantower ne pousse aucun instantané
  complet : le carnet se tient par incréments, recalés par les instantanés agrégés de la passerelle.
* **Horodatages** : heure source UTC sur 100 % des événements. À la réception, l'horloge du PC indique
  220 ms de **moins** que l'heure source de l'événement (médiane, très stable). Un événement ne peut pas
  être reçu avant d'avoir eu lieu : **l'horloge du PC retarde d'au moins 0,22 s**. À corriger : Paramètres → Heure et langue
  → Date et heure → « Synchroniser maintenant », puis une courte recette pour remesurer. Quelques
  dizaines de retours en arrière de l'heure source (carnet, cotations) : l'ordre des événements fait
  foi par le numéro de séquence, pas par l'heure.
* **Liaison** : délai passerelle → FLUXES médian 0,9 ms (p99 8,7 ms), aucune perte pendant les
  liaisons, arrêt de la stratégie détecté puis nouvelle liaison 5 s plus tard.
* **Stockage** : segment scellé sur votre PC et relu à l'identique.

**Recette ES pendant la séance américaine (2026-12-04, 14:57 à 15:07 UTC, soit 9 h 57 à 10 h 07 New
York, ESZ6)** : 7 critères sur 8. Le 8e (détection d'une déconnexion) n'a pas été provoqué ; il est
prouvé sur MESZ6 la nuit précédente et ne dépend pas de l'instrument.

* Charge de la séance tenue : environ 1,2 million d'événements en 600 s, aucune perte pendant la
  liaison, aucune ligne rejetée, rejeu identique (2 segments scellés).
* Mêmes constats que sur MES : MBP-10 sur 100 % des instantanés, comportement par prix,
  `AggressorFlag` sur 100 % des transactions, aucun `TradeId`, aucun prix hors de la grille de 0,25.
* Délai passerelle → FLUXES : médiane 1,0 ms, p99 46 ms sous la charge de la séance.
* **Horloge du PC** : écart heure du PC - heure source médian de -283 ms, minimum -320 ms. Le PC
  retarde donc d'au moins 0,32 s, contre 0,22 s onze heures plus tôt : l'horloge **dérive** (Windows
  ne se resynchronise par défaut qu'environ une fois par semaine). Le moteur order flow mesure ce
  décalage en continu à partir du flux lui-même ; une resynchronisation avant chaque séance reste
  conseillée.
* **À-coup du flux** : à 10:00:03 New York, 2,95 s sans aucun événement reçu.
  **Correction (2026-12-04, après le rejeu)** : cette version le disait d'origine indéterminée
  (Rithmic, réseau ou Quantower). Le rejeu montre que **FLUXES lui-même** en était la cause : le
  délai passerelle → FLUXES, mesuré sur la même horloge, atteint 2 957 ms au même moment. À
  10:00:00 New York (15:00 UTC), l'archive changeait de segment horaire et scellait l'ancien
  (relecture de chaque ligne, compression) dans la boucle de réception, qui s'est arrêtée ; la
  passerelle a gardé les messages en file, sans perte. **Corrigé** : le scellement se fait en
  arrière-plan et sans relire les lignes (empreinte calculée à l'écriture, vérifiée pendant la
  compression). Mesuré sur un segment de 430 000 lignes : la réception attend 2 ms au lieu de
  9 s. Les retards en amont de FLUXES (Rithmic, réseau ou Quantower) existent aussi, mais
  ailleurs : jusqu'à 2,1 s à 10:03:17, et 152 transactions au-delà de 500 ms, signalées dans
  leur barre.

Restent à prouver en direct : une coupure de la connexion Rithmic elle-même (à faire sans position
ouverte : seul l'arrêt de la stratégie a été provoqué), le roulement vers ESH7 et MESH7. Les rapports
complets restent sur votre PC (`reports\quantower\`) : ils décrivent vos données de marché et ne sont
pas publiés.

Conclusion de l'étude demandée : Quantower fournit tout ce dont l'order flow a besoin, sauf
l'identifiant de transaction (non indispensable). **NinjaTrader n'est pas justifié.**

### Moteur order flow v0 (opérationnel en direct)

Il lit les lignes brutes de la passerelle, enregistrées (`fluxes orderflow rejouer`) ou en direct
(`fluxes orderflow suivre`) ; le rejeu et le direct donnent les mêmes barres. Par barre d'une
minute, découpée sur l'heure source : OHLC, volume, achats et ventes agressifs, delta, CVD de la
journée CME, footprint (volume bid/ask et delta par prix), POC, transactions par seconde, carnet
en fin de barre (10 niveaux, liquidité affichée, déséquilibre, écart), liquidité ajoutée et
retirée, et l'état de qualité avec ses raisons. Formules : docstring de
`src/fluxes/orderflow/bars.py`.

* Le côté agresseur est celui de Quantower, jamais estimé : sans lui, le volume est compté hors
  delta et la barre est dégradée.
* Le carnet est reconstruit par prix à partir des incréments, comparé à chaque instantané MBP-10
  de Quantower puis réaligné ; il est déclaré inutilisable, avec sa raison, après une perte, une
  déconnexion ou un comportement ordre par ordre (MBO).
* Messages perdus, doublons, silences, déconnexions, transactions tardives ou écartées, retards et
  écart d'horloge sont comptés et dégradent la barre concernée.
* Rien n'est un signal : l'analyse v1 (section suivante) ajoute des événements marqués « non validé
  statistiquement », sur ces mêmes barres.

Rejeu de l'enregistrement ES du 2026-12-04 (10 minutes de séance américaine, 1,48 million de
lignes) : carnet reconstruit identique aux instantanés de Quantower dans 2 320 comparaisons sur
2 320 ; côté agresseur sur 100 % du volume, cohérent avec le meilleur prix sur 100 % des
transactions ; aucun message perdu, hors séquence ou rejeté ; horloge du PC en retard d'au moins
319 ms, signalée.

Essai en direct (`fluxes orderflow suivre`, 2026-12-04, 12 h 00 à 12 h 15 New York, ESZ6) :
16 barres, dont les 14 complètes toutes de qualité OK ; côté agresseur sur 100 % du volume, cohérent
avec le meilleur prix sur 100 % des transactions ; aucun message perdu, hors séquence ou rejeté ;
plus long silence 0,44 s ; retard au-delà du délai le plus court : médiane 5 ms, p99 117 ms, maximum
436 ms, aucune transaction au-delà de 500 ms ; délai passerelle → FLUXES médian 0 ms, p99 5 ms,
maximum 49 ms ; horloge du PC en retard d'au moins 50 ms, sous le seuil de 250 ms. Carnet
reconstruit identique aux instantanés de Quantower dans 3 350 comparaisons sur 3 351 (le bilan
affichait « 100,0 % » : l'arrondi est corrigé, il affiche désormais 99,97 %). Le seul écart est au
10e niveau ask, le bord de la fenêtre de 10 niveaux : un prix affiché par Quantower manquait au
carnet reconstruit ; l'instantané l'a réaligné aussitôt. Cause à établir : niveau entré dans la
fenêtre sans incrément reçu, ou incrément et instantané croisés. Pour l'examiner au prochain cas :

* le suivi enregistre désormais le flux brut (actif par défaut, `--sans-enregistrement` pour ne rien
  stocker) et indique à la fin la commande qui le rejoue, `fluxes orderflow rejouer --enregistrement
  <identifiant>` ;
* le bilan compte les écarts par niveau et donne la profondeur du carnet reconstruit avant chaque
  comparaison (au-delà de 10 niveaux, des incréments arrivent hors de la fenêtre des instantanés).

En mode LIVE, le suivi n'utilise que les liaisons d'une connexion Rithmic : une autre connexion
(simulation, autre courtier) est signalée et écartée, ni barres ni enregistrement.

Premier suivi enregistré (2026-12-04, 13 h 32 à 14 h 32 New York, ESZ6, 2,41 millions de lignes,
4 segments scellés, 42,3 Mo sur le disque) : 61 barres, dont 59 complètes ; aucun message perdu,
aucune ligne rejetée ; horloge du PC en retard d'au moins 87 ms, sous le seuil. Carnet reconstruit
identique aux instantanés de Quantower dans 12 747 comparaisons sur 12 748 ; le seul écart, cette
fois au 10e niveau bid, où le carnet reconstruit n'avait aucun prix. **22 des 59 barres complètes
sont dégradées** : des transactions sont arrivées à la passerelle plus de 500 ms après la livraison
la plus rapide (retard médian 6 ms, p99 2 468 ms, maximum 6 212 ms à 14:08:01, suivi d'un silence de
3,70 s jusqu'à 14:08:07). Le retard s'est formé avant la passerelle : entre la passerelle et FLUXES,
p99 26 ms et maximum 188 ms. À midi, sans enregistrement, ce délai était de p99 5 ms et maximum
49 ms, et aucune transaction ne dépassait 500 ms : l'enregistrement ajoute probablement un peu de
délai à la réception (acceptable).

**Rejeu de cette heure (même jour)** : 61 barres sur 61 identiques à celles écrites en direct. Le
seul écart du carnet, 0,6 s après la synchronisation initiale, était à un prix que le carnet
reconstruit n'avait jamais reçu : une limite du démarrage, pas une perte ; aucun écart à un prix
connu en 12 748 comparaisons. Les retards : 35 épisodes, et pendant chacun les battements de la
passerelle sont restés réguliers (3 600 reçus, plus long intervalle 1,09 s) ; les 5 plus forts
sont hors des scellements de l'archive ; la file de la passerelle n'a pas dépassé 24 messages.
**Le retard s'est donc formé avant la passerelle** : chez Rithmic, sur le réseau ou dans le
traitement des données par Quantower. Ni FLUXES, ni un gel de Quantower ou du PC. Quantower ne
fournit pas le ping de la connexion Rithmic (champ vide) : il ne peut pas aider à trancher.

Le rejeu d'un suivi enregistré donne désormais de quoi conclure, sans nouvelle séance :

* les épisodes de retard (transactions en retard à moins de 5 s d'intervalle), chacun avec les
  battements de la passerelle autour : réguliers, Quantower tournait et le retard vient d'amont
  (Rithmic, réseau ou traitement dans Quantower) ; interrompus, Quantower ou le PC ne faisait plus
  tourner la passerelle. Avec la file de la passerelle, le ping de la connexion quand Quantower le
  fournit (pas sur la connexion Rithmic), et si l'épisode a eu lieu pendant un scellement de
  l'archive FLUXES ;
* l'heure de chaque écart du carnet et sa nature : un prix que le carnet reconstruit n'avait jamais
  reçu (niveau immobile hors de tous les instantanés : limite de la reconstruction, pas une perte)
  ou un prix connu (incrément absent ou arrivé après l'instantané) ;
* la comparaison de ses barres avec celles écrites en direct (identiques, ou la première différence).

Les barres sont écrites dans `reports\orderflow\` (non publié : elles décrivent vos données de
marché).

### Analyse order flow v1 (code écrit et testé, non validée statistiquement)

Elle lit les barres v0 sans rien changer à leur contenu : le rejeu reste comparable au direct.
Méthode et liste des faits : `docs/formulas/orderflow_v1.md`.

* Déséquilibres diagonaux et empilés ; enchères potentiellement inachevées, enregistrées par barre
  sans événement.
* Flux du carnet près du meilleur prix, par côté : ajouts, retraits et exécutions. Les annulations
  sont **estimées** (retraits moins exécutions au même prix), la reconstitution est **observée**
  (volume exécuté au-delà de la quantité affichée). Sur ES, une reconstitution s'observe presque à
  chaque barre : elle ne devient un événement que si elle est inhabituelle par rapport aux barres
  précédentes.
* Absorption potentielle aux extrêmes de la barre. C'est un **indice**, jamais une preuve de
  retournement. Elle est suivie sur les barres suivantes : continuation, échec de continuation, ou
  indéterminé.
* Chaque événement porte :
  - sa nature : fait observé, estimation ou indice ;
  - ses faits justificatifs calculés et ses valeurs par prix ;
  - ses paramètres et sa qualité ;
  - la référence de l'enregistrement brut qui permet de le rejouer.
* Une barre au contenu incomplet n'est pas analysée, et la raison est donnée. Une transaction tardive
  signale la révision de l'analyse de sa barre.
* L'analyse est isolée : une erreur interne l'arrête et le dit une fois ; les barres et
  l'enregistrement continuent.
* Ses seuils sont des valeurs de départ (`config/orderflow.yaml`, statut `PROVISIONAL`), ni calibrées ni
  validées. Coût mesuré sur données synthétiques : environ 9 % du débit du moteur, très au-dessus
  de la charge réelle mesurée.
* Fichiers : `reports\orderflow\analyse_rejeu_<id>.jsonl` et `analyse_direct_<id>.jsonl` (non
  publiés).

**Stabilisation** (ensuite le v1 est gelé ; seules des corrections y entrent) :

* le rejeu de l'heure enregistrée, sans arrêt de l'analyse et avec des barres toujours identiques au
  direct : **fait le 2026-12-04**. Il a révélé un défaut : telle que définie, une reconstitution
  était observée des deux côtés de toutes les barres complètes, soit un événement à chaque barre,
  qui n'apporte aucune information. Corrigé : l'événement exige désormais une reconstitution
  inhabituelle (au moins 3 fois la médiane des barres précédentes, valeur de départ) ; le bilan
  donne le taux de base à côté ;
* un suivi en direct complet, l'analyse active : à faire.

Seule la validation statistique (phase 6) dira si un événement apporte quelque chose.

**Correction (2026-12-04)** : une version précédente de ce document affirmait qu'Apex avait confirmé
l'accès alors que vous n'aviez pas encore de réponse. Plus tard le même jour, **vous avez déclaré
avoir reçu l'accord officiel d'Apex pour le stockage**. Il est inscrit comme votre déclaration,
avec sa date, dans `config/sources/quantower.yaml` (`rights_reference`).

| Catégorie | État établi | Reste à établir |
|---|---|---|
| Règles générales d'Apex | **Confirmées le 2026-12-04** par le texte officiel « Règles d'évaluation héritées » et la fiche du plan 50K FULL, fournis par vous (`config/risk/apex_50k.yaml`) : seuil suiveur de 2 500 $ sur le plus haut solde latent, qui cesse de monter quand il atteint 53 000 $ (Rithmic) ; objectif de 3 000 $ net des commissions ; 7 jours de trading au minimum ; 10 contrats (100 micros) tous instruments confondus ; pas de perte maximale journalière ; tout fermé avant 16:59 ET ; aucune automatisation | Le seuil affiché dans R\|Trader Pro au départ (47 500 $) |
| Capacités techniques de la plateforme | API Quantower Algo (documentation officielle). Mesuré en direct le 2026-12-04 sur MESZ6 (nuit) et ESZ6 (séance américaine) : MBP-10 complet, côté agresseur sur toutes les transactions, heure source partout, pas de `TradeId` | Coupure de la connexion Rithmic |
| Droits d'accès aux données | Abonnement CME Level 2 souscrit (selon vous) ; profondeur reçue en direct le 2026-12-04 | Selon Apex, un DOM acheté via Rithmic expire le dernier jour du mois sans renouvellement automatique : s'il a été acheté ainsi, le racheter début janvier, sinon la profondeur disparaît (FLUXES le signale) |
| Autorisation spécifique d'Apex | Accord pour le **stockage**, déclaré par vous le 2026-12-04 | Conserver l'écrit d'Apex sur votre PC (jamais dans Git) |

Décision du 2026-12-04 sur le **canal des signaux** : écran local et Telegram. Le jeton du bot
Telegram ira dans `C:\FLUXES\fluxes\.env`, jamais dans Git ; les secrets GitHub ne sont pas lisibles
par FLUXES.

**Voie de repli R|Protocol, non engagée** : elle ne servirait que si Quantower devenait insuffisant.
Il faudrait alors (côté Rithmic, pour un programme maison) :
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
