# Configurations A à F v1 : fiches écrites avant, positions virtuelles, verdicts hors échantillon

**Statut : PROVISOIRE, NON VALIDÉ STATISTIQUEMENT.** Une configuration est une fiche de recherche
écrite et datée avant les séances qui la jugent. FLUXES y lit ses occurrences barre par barre, point
par point ; il mesure ce qu'une position virtuelle de 1 MES aurait donné à chaque horizon, après coûts
et avec le stop de risque de votre politique ; il ne la juge que sur les séances qui suivent son
écriture, contre le reste de la séance, contre son contexte retiré et contre son groupe de contrôle.
Aucun verdict ne dit « rentable ». FLUXES ne passe, ne modifie ni n'annule aucun ordre.

- Code : `src/fluxes/configurations/` (identifiant `configurations_v1` ; fonctions pures, aucune
  lecture de l'horloge) : `spec.py` (fiches), `engine.py` (occurrences et scénarios),
  `evaluation.py` (positions et verdicts), `render.py` (rapport et tableurs).
- Paramètres : `config/configurations.yaml` (statut `PROVISIONAL`, seule valeur acceptée) ; coûts
  `config/costs.yaml` ; horizons, délai de réaction et type d'ordre `config/horizons.yaml` ; risque
  maximal par position `config/risk/apex_50k.yaml` ; alignement des événements
  `config/contradictions.yaml`.
- Fiches : `research/specs/<ID>/v<N>.yaml`, versionnées dans Git (des règles, aucune donnée).
- Commandes : `uv run fluxes configurations lister` (les fiches telles qu'écrites, vérifiées) ;
  `uv run fluxes configurations evaluer [--tables FICHIER ...] [--sans-fichier]`, sur les tables de
  fusion du rejeu commun (`docs/formulas/fusion_v1.md`) : par défaut toutes celles de
  `reports/resultats`, chaque barre comptée une fois.
- Sorties (usage personnel, ne pas publier : elles dérivent de vos données FederGEX et Rithmic) :
  `reports/configurations/configurations_<date>.md` (le rapport affiché),
  `positions_<date>.csv` (une ligne par fiche, échantillon et horizon) et
  `occurrences_<date>.csv` (le journal : une ligne par occurrence).

## 1. Correspondance avec le cahier des charges

| Exigence | Où |
|---|---|
| Configurations A à F (6) | section 8 : sept fiches v1 (A, B, C, D1, D2, E, F) |
| Conditions, déclencheur, direction, invalidation, objectif, horizon, critères de qualité (votre demande) | section 2 |
| Identifiant, version, hypothèse, entrées, paramètres, données requises, horizon, règles d'entrée, d'invalidation et de sortie, jeux de test et de validation, résultats, limites (12) | section 2 |
| Chaque version identifiable et reproductible ; résultats jamais écrasés ; aucune adaptation automatique (12) | section 3 |
| Ne jamais modifier rétroactivement un déclencheur après observation du résultat | section 3 (sceau ; contrôle résolu à la date d'écriture) |
| D : modèle indépendant sans FederGEX, groupe de contrôle (6) | D1 et D2 ; comparaison « contrôle » (section 6) |
| Ne jamais supposer que le modèle complet est automatiquement supérieur (6) | F doit battre B, B doit battre E, E doit battre D2, A doit battre D1 (sections 6 et 8) |
| Chaque famille évaluée sur les différents horizons (6) | tous les horizons décrits ; un ou deux jugés par fiche, fixés à l'écriture (section 5) |
| Scénarios du chapitre 7 : statut, direction, raisons, preuves | section 4 |
| Détection des contradictions (6) | chaque occurrence évaluée par le moteur de contradictions (section 4) |
| Aucune confluence pertinente sans comparaison statistique indépendante (votre demande) | section 7 |
| Ne jamais interpréter le GEX seul comme un signal directionnel (4.1) | contexte options identique pour les deux sens (section 8) |
| Ne jamais copier un strike SPX comme niveau ES (4.7) | seules les zones projetées par le moteur inter-marchés sont lues |
| Ne jamais produire un signal dépendant de données périmées (4) | stade `CONTEXTE_INCONNU`, aucune position (section 4) |

## 2. Une fiche

Un fichier YAML par version, `research/specs/<ID>/v<N>.yaml` (le dossier porte l'identifiant, le
fichier le numéro de version). Champs (noms français) :

| Champ | Contenu |
|---|---|
| `formule` | `configurations_v1` |
| `id`, `version`, `famille` | une lettre de A à F, éventuellement suivie d'un chiffre (D1, D2) ; version 1 ou plus ; la famille est la lettre |
| `titre`, `hypothese` | ce qu'elle teste et pourquoi elle devrait fonctionner, écrit avant |
| `ecrite_le` | date de New York de l'écriture : seules les séances **après** elle la jugent |
| `entrees`, `donnees_requises` | les moteurs lus ; les données nécessaires |
| `signal`, `instrument` | contrat des lignes lues (ES : son order flow est le plus profond) ; contrat de la position (MES) |
| `barre_secondes`, `empreinte_moteurs` | paramètres des moteurs pour lesquels elle a été écrite : seules les lignes de la table de fusion à cette empreinte sont lues |
| `horizons_juges` | 1 à `max_judged_horizons` horizons de `config/horizons.yaml` |
| `controle` | identifiant de la fiche qu'elle doit aussi battre (facultatif) |
| `jours_evaluation` | nombre de séances jugées après l'écriture (`min_evaluation_days` à `max_evaluation_days`) |
| `achat`, `vente` | un bloc par sens (au moins un), décrit ci-dessous |
| `sortie` | `entree`, `stop`, `objectif` : la méthode d'exécution manuelle, en clair |
| `qualite`, `jeu_de_test`, `jeu_de_validation`, `resultats`, `limites` | chapitre 12 |

Un bloc de sens :

| Champ | Lu sur | Règle |
|---|---|---|
| `contexte` | la barre du déclencheur | toutes ces conditions (`dimension`, `valeur` de la table de fusion) |
| `contexte_recent` | chaque barre de la fenêtre | une de ces conditions sur une barre au moins |
| `declencheurs` | la barre | un événement du flux ES de qualité OK, `source/GENRE/SENS` (sens obligatoire) ; un seul suffit |
| `confirmations` | la fenêtre | `requises` événements parmi `evenements` (sens obligatoire), de 0 à leur nombre |
| `fenetre_barres` | | la barre du déclencheur et les précédentes, de 1 à `max_window_bars` |
| `invalidations` | la barre | une condition ou un événement observé rend l'hypothèse fausse |

## 3. Contrôles, sceau, versions

Une fiche est refusée, avec chaque raison, si : un champ manque ou est inconnu ; l'identifiant, la
famille, la version, le dossier ou le nom du fichier ne concordent pas ; un instrument, une dimension,
une valeur, un genre d'événement, un sens ou un horizon est inconnu ou impossible pour son genre ; un
déclencheur ou une confirmation n'a pas de sens ; un même événement est écrit deux fois ; deux
conditions de contexte portent sur la même dimension ; ou si l'alignement de
`config/contradictions.yaml` déclare un déclencheur ou une confirmation du côté de l'autre sens, ou
une invalidation du côté de son propre sens.

- **Sceau** : empreinte canonique de son contenu (espaces normalisés). Une fiche publiée ne se modifie
  jamais ; les sceaux des fiches livrées sont figés par les tests.
- **Versions** : une évolution est un nouveau fichier `v<N+1>.yaml`, jugé sur les séances qui suivent
  sa propre écriture ; les résultats de la version précédente restent.
- **Contrôle** : la dernière version de la fiche nommée **écrite au plus tard le jour de la fiche**.
  Une version écrite ensuite ne change jamais le jugement d'une fiche antérieure. Le contrôle doit être
  accepté et avoir le même instrument de position ; sinon la fiche est refusée (en cascade : une fiche
  dont le contrôle est refusé l'est aussi).
- **Empreinte des moteurs** : `lister` dit si elle est celle de votre configuration actuelle. Si vous
  changez les paramètres des moteurs, les fiches existantes ne lisent plus les nouvelles tables :
  aucune adaptation automatique, il faut écrire une nouvelle version.

## 4. Occurrences, stades, scénarios

À chaque barre de la séance régulière où un déclencheur d'un sens est vu, pour chaque sens déclenché,
tout est lu à la clôture de cette barre et des précédentes, jamais après. Chaque lecture est vraie,
fausse ou **inconnue** (options périmées ou absentes, correspondance SPX vers ES rejetée ou non
mesurée, moteur arrêté, données incomplètes pour le genre, événement sur données dégradées, barre de
la fenêtre absente de la table) ; une inconnue n'est jamais lue comme une absence.

| Stade (par priorité) | Quand | Sortie du chapitre 7 |
|---|---|---|
| `DEUX_SENS` | des déclencheurs des deux sens sur la barre : aucun n'est suivi | `NO_TRADE` |
| `HORS_CONTEXTE` | une condition de contexte connue et fausse, ou le contexte récent absent de la fenêtre | `NO_TRADE` |
| `CONTEXTE_INCONNU` | le contexte ne peut être lu | `INSUFFICIENT_DATA` |
| `INVALIDEE` | une invalidation observée sur la barre | `CONTRADICTORY` |
| `INVALIDATION_INCONNUE` | une invalidation ne peut être lue | `INSUFFICIENT_DATA` |
| `NON_CONFIRMEE` | moins de confirmations que requis, toutes les absences connues | `WAIT` |
| `CONFIRMATION_INCONNUE` | moins de confirmations que requis, une absence inconnue pourrait suffire | `INSUFFICIENT_DATA` |
| `DECLENCHEE` | la configuration telle qu'écrite | `RESEARCH_ONLY`, ou le verdict bloquant du moteur de contradictions |

Le moteur de contradictions (`docs/formulas/contradictions_v1.md`) évalue l'hypothèse de chaque sens
(son contexte, ses confirmations sans minimum sur la barre, ses invalidations, ses déclencheurs) et
les contrôles de marché de la barre. Ses blocages sont montrés et mesurés à part (colonnes
« non bloquées / bloquées ») : ils ne changent pas la configuration, qui est jugée telle qu'écrite.
Chaque occurrence donne un scénario du chapitre 7 : statut, sens, raisons, preuves (celles du moteur
de contradictions et celles lues sur la fenêtre), famille d'horizon du premier horizon jugé, régime,
identifiant de la fiche, confiance `DRAFT`. Jamais un `LONG_CANDIDATE` ni un `SHORT_CANDIDATE` : ils
exigent une configuration `VALIDATED`.

## 5. Positions virtuelles

- **Entrée** : comme les résultats futurs de la table de fusion (`resultats_futurs_v1.md`) : première
  transaction au moins le délai de réaction après le moment où la barre est connue, ordre au marché,
  1 contrat de l'instrument de la fiche (MES).
- **Résultat** à chaque horizon, après coûts : le mouvement en ticks de la ligne du signal (ES et MES :
  même indice, même pas de 0,25 point), avec les coûts du MES (commission aller-retour, glissement
  par côté du modèle de référence).
- **Stop de risque** : la plus grande distance en ticks dont la perte, coûts compris, reste dans le
  risque maximal par position de votre politique (250 $ aujourd'hui : 197 ticks MES, soit
  -249,77 $). Si l'excursion défavorable de la fenêtre l'atteint, la position sort au stop, quoi qu'il
  arrive avant ou après : l'ordre des plus hauts et des plus bas n'est pas connu, le stop est supposé
  touché en premier (lecture pessimiste).
- **Une position à la fois par fiche** : une occurrence `DECLENCHEE` pendant qu'une position est
  ouverte (jusqu'à l'entrée plus l'horizon) n'est pas prise ; à l'horizon « fin de séance », une
  position par séance. Une occurrence dont l'horizon dépasserait la fin de la séance n'est jamais
  prise ; une position dont la fenêtre a des données manquantes occupe sa place, sans résultat.
- **Barres éligibles** : qualité OK seulement (`ok_bars_only`), un contrat par séance (celui qui a le
  plus de lignes, le même pour toutes les fiches), l'empreinte de la fiche.
- Tous les horizons sont **décrits** (nombre, résultat net moyen, part gagnante, facteur de profit,
  plus forte baisse, pire série perdante, sorties au stop, MFE et MAE moyennes, écart à la
  référence) ; seuls les horizons jugés de la fiche sont **testés**.

## 6. Échantillons et comparaisons

- **Développement** : les séances jusqu'au jour d'écriture inclus. Décrites, jamais jugées.
- **Hors échantillon** : les `jours_evaluation` premières séances après l'écriture, avec des barres
  éligibles. Les suivantes sont comptées, jamais utilisées pour ce verdict.

Chaque comparaison porte sur l'écart du résultat net moyen par position, sur les séances jugées :

- `référence` : chaque position contre la moyenne de toutes les barres éligibles de sa séance, dans
  son sens (une position prise à n'importe quelle clôture de la même séance) : seul le choix du moment
  dans la séance est crédité ;
- `sans contexte`, si la fiche a un contexte : les positions des occurrences où le contexte est connu
  et faux, tout le reste de la configuration réuni (ce que le contexte apporte) ;
- `contrôle <ID>`, si la fiche en nomme un : les positions de sa fiche de contrôle sur les mêmes
  séances, au même horizon.

## 7. Test et verdicts

- Bootstrap des séances (`replicates` tirages, graine fixée et sceau de la fiche : reproductible).
  Valeur p unilatérale de « pas meilleure », pour chaque comparaison :
  `p = (1 + #(stat* − obs ≥ obs)) / (R + 1)` ; un tirage sans position compte contre la fiche.
- Toutes les comparaisons doivent conclure : la valeur p d'un horizon est la plus grande
  (intersection-union). Correction de Holm sur **tous** les horizons jugés de **toutes** les fiches.
- Intervalle de confiance (`confidence`) du résultat net moyen par position, par percentiles.

| Verdict | Quand |
|---|---|
| `EN ATTENTE` | moins de séances jugeables après l'écriture que `jours_evaluation` : rien n'est jugé avant |
| `ÉCHANTILLON INSUFFISANT` | séances passées, mais moins de `min_trades` positions, de `min_trade_days` séances avec position, ou de `min_compared` positions dans un groupe de comparaison : rien n'est conclu |
| `NON SUPÉRIEURE` | p corrigée au-dessus de `alpha` |
| `SUPÉRIEURE HORS ÉCHANTILLON` | p corrigée au plus `alpha` : ce n'est pas une rentabilité ; étape suivante, le mode shadow |

## 8. Les fiches v1 (écrites le 2026-12-09, barres de 60 s, signal ES, position MES)

Le bloc `vente` est le miroir exact du bloc `achat` ; le contexte options ou de régime est le même pour
les deux sens. Les grecques (DEX, vanna, charm) ne sont dans aucune condition : leur convention de
signe n'est pas publiée par le fournisseur ; leurs valeurs figurent dans le journal des occurrences,
pour description seulement.

| Fiche | Contexte | Déclencheur (achat) | Confirmations | Invalidations (achat) | Horizons jugés | Séances | Contrôle |
|---|---|---|---|---|---|---|---|
| A — retournement en zone gamma | ES dans la zone projetée du zéro gamma ou d'un niveau majeur, sur une des 5 barres | cassure rejetée (order flow) ou fausse cassure (structure), baissière | 1 sur 5 barres : absorption ou échec de continuation côté BID, divergence delta/prix baissière, sweep potentiel vendeur | accélération ou traversée agressive vendeuse, cassure tenue baissière | 5 min, 15 min | 30 | D1 |
| B — cassure en contexte gamma négatif | spot SPX sous son zéro gamma | cassure tenue haussière | 1 sur 5 barres : déséquilibres empilés, accélération ou traversée agressive acheteurs | cassure rejetée haussière, absorption côté ASK, divergence delta/prix haussière | 15 min, 1 h | 30 | E |
| C — expansion en GEX négatif | GEX (intérêt ouvert) négatif | expansion directionnelle haussière | 1 sur 5 barres : BOS ou cassure tenue haussiers, déséquilibres empilés ou accélération acheteurs | MSS baissier, cassure rejetée haussière | 2 h, fin de séance | 60 | — |
| D1 — order flow seul, retournement | — | cassure rejetée baissière | comme A | accélération ou traversée agressive vendeuse | 5 min, 15 min | 20 | — |
| D2 — order flow seul, initiative | — | déséquilibres empilés acheteurs | 1 sur 3 barres : accélération ou traversée agressive acheteurs, pression du carnet ou changement de déséquilibre côté BID | comme B | 2 min, 5 min | 20 | — |
| E — structure et order flow | — | comme B | comme B | comme B | 15 min, 1 h | 30 | D2 |
| F — FLUXES complet | comme B, et marché directionnel | comme B | comme B | comme B, et ES dans la zone projetée du plus grand niveau gamma positif | 15 min, 1 h | 30 | B |

Les chaînes de contrôle répondent au cahier : D est le groupe de contrôle ; E mesure ce que la
structure ajoute à l'order flow seul ; B ce que le contexte options ajoute à E ; F ce que la
directionnalité et les zones inter-marchés ajoutent à B ; A ce que les zones gamma ajoutent au
retournement de l'order flow seul. Les séances jugées de C sont plus nombreuses : à l'horizon « fin de
séance », une seule position par séance.

## 9. Sorties

- Rapport : règles, coûts et stop de risque par instrument, fiches refusées avec leurs raisons ; puis
  pour chaque fiche, ce qu'elle déclare, les barres lues, ses occurrences par stade (développement et
  après l'écriture), ses positions par horizon (développement et hors échantillon), et pour chaque
  horizon jugé : verdict, séances jugées, positions, intervalle, chaque comparaison avec sa valeur p,
  p corrigée et raisons.
- `positions_<date>.csv` : une ligne par fiche, échantillon et horizon (« ; », virgule décimale).
- `occurrences_<date>.csv` : une ligne par occurrence : sens, jour, heure connue, contrat, qualité,
  stade, statut, blocage par les contradictions, déclencheurs, lectures du contexte, des
  confirmations et des invalidations, raisons, valeur de chaque dimension de la table à la barre, et
  par horizon le résultat d'une position prise là seule (description de l'occurrence : l'évaluation,
  elle, prend une position à la fois). Ce résultat est la colonne `net_seule_<horizon>`, en dollars US
  par contrat MES, coûts MES déduits. L'entrée se fait à la première transaction au moins le délai de
  réaction après que la barre est connue ; la sortie à l'horizon, ou au stop de risque, supposé touché
  en premier. Deux occurrences proches y comptent deux fois le même mouvement : le laboratoire
  (`laboratoire_v1.md` §11) donne aussi le compte sans chevauchement.

## 10. Limites de la v1

- Sortie au temps à chaque horizon ; le stop de la méthode et l'objectif (rapport gain/risque de la
  politique) ne sont pas simulés : la table de fusion n'a pas le chemin des prix. Le mode shadow les
  mesurera.
- Le stop de risque simulé est pessimiste (supposé touché en premier).
- Résultat MES calculé sur le mouvement ES en ticks, avec les coûts MES.
- Une occurrence est lue sur une barre et sa fenêtre : aucun suivi au-delà de l'horizon.
- Les fiches sont des hypothèses de recherche, écrites sans avoir vu de résultat de configuration ;
  aucune n'est validée. Les seuils d'échantillon (`config/configurations.yaml`) sont fixés avant toute
  évaluation, jamais ajustés sur les résultats.
- Les tables de fusion produites avec d'autres paramètres des moteurs (avant ces fiches) ont une
  autre empreinte et ne sont pas lues : relancez `uv run fluxes orderflow rejouer --resultats` sur vos
  enregistrements avant l'évaluation.
