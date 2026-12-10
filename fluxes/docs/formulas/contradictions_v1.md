# Moteur de contradictions v1 : ce qui contredit, ce qui manque, ce qui bloque

**Statut : PROVISOIRE, NON VALIDÉ STATISTIQUEMENT.** Le moteur confronte, barre par barre, les
lectures des moteurs (options, order flow, structure, volatilité, inter-marchés) entre elles et au
marché, avec des règles écrites à l'avance. Il dit pourquoi une hypothèse est bloquée ; il ne dit
jamais qu'une hypothèse non bloquée est bonne. Le mode shadow mesurera, hors échantillon, si bloquer
sur ces contradictions aide ou non.

- Code : `src/fluxes/contradictions/engine.py` (identifiant `contradictions_v1` ; fonctions pures,
  aucune lecture de l'horloge) ; sorties : `src/fluxes/contradictions/render.py`.
- Paramètres : `config/contradictions.yaml` (statut `PROVISIONAL`, seule valeur acceptée).
- Commande : `uv run fluxes contradictions analyser [--tables FICHIER ...] [--sans-fichier]`, sur les
  tables de fusion du rejeu commun (`docs/formulas/fusion_v1.md`) : par défaut toutes celles de
  `reports/resultats`, chaque barre comptée une fois (une barre présente dans deux tables : refus).
- Sorties (usage personnel, ne pas publier : elles dérivent de vos données FederGEX et Rithmic) :
  `reports/contradictions/contradictions_<date>.md` (le bilan affiché) et
  `reports/contradictions/contradictions_<date>.csv` (une ligne par barre : état de chaque règle,
  contradictions trouvées, raisons des « non évaluable »).
- Rien ne déclenche quoi que ce soit : FLUXES ne passe, ne modifie ni n'annule aucun ordre.

## 1. Correspondance avec le cahier des charges

| Exigence | Où |
|---|---|
| Développer un moteur spécifique de contradictions (6) | ce moteur |
| Les six exemples du cahier (6) | section 3 (règles 1 à 6) et section 6 (exemple 4) |
| Classer chaque élément : SUPPORTING, CONTRADICTING, NEUTRAL, INSUFFICIENT, INVALID (6) | section 5 |
| Expliquer systématiquement la raison (6) ; chaque rejet possède une raison (7) | chaque contrôle, chaque élément et chaque verdict porte sa raison |
| Ne jamais masquer des éléments contradictoires (2) | une contradiction mineure est montrée, classée NEUTRAL avec sa raison (section 6) |
| Détecter désaccords, données manquantes, données périmées, confirmations insuffisantes (votre demande) | sections 3, 5 et 7 |
| Une contradiction majeure doit pouvoir bloquer la validation (votre demande) | verdict CONTRADICTOIRE (section 7) |
| Ne jamais produire un signal dépendant de données périmées (4) | verdict INVALIDE |
| Ne jamais interpréter le GEX seul comme un signal directionnel ; aucune relation universelle entre le signe du GEX et la direction (4.1) | aucun sens déduit d'une condition options ou inter-marchés : refusé au chargement (section 4) |
| Ne jamais créer un score de confiance à partir de pondérations arbitraires (2) | aucun poids, aucun score : des règles et un ordre de priorité des verdicts |

## 2. Entrées

Uniquement les lignes de la table de fusion, c'est-à-dire ce que FLUXES savait à la clôture de chaque
barre (avec son délai de grâce) :

- les conditions des moteurs (colonnes `c:`), dont `options_fraicheur` et
  `intermarche_correspondance` ;
- les événements du flux ES de qualité OK (`source/GENRE/SENS`), et à part ceux trouvés sur des
  données dégradées ;
- la complétude de la barre par besoin (`prix`, `agresseur`, `carnet`) et les moteurs arrêtés par
  une erreur interne.

Le moteur ne lit jamais un prix, un niveau, un résultat futur ni une donnée brute : il ne peut donc
rien savoir de plus que la table. Les événements des moteurs options ne sont pas utilisables comme
preuve en v1 (leur couverture barre par barre n'est pas connue) : une hypothèse qui en déclare un
est refusée.

## 3. Contrôles de marché (sans hypothèse)

Six règles, appliquées à chaque barre, chacune à l'état `PRESENTE`, `ABSENTE` ou `NON_EVALUABLE`,
toujours avec sa raison. « Non évaluable » n'est jamais compté comme absent.

| Règle | Présente quand | Lecture contredite | Non évaluable quand |
|---|---|---|---|
| 1. `GAMMA_POSITIF_EXPANSION` (exemple 1) | toutes les conditions de `gamma_positif` (contexte options à jour) **et** toutes celles de `expansion_directionnelle` | options (sans sens) : la lecture habituelle d'un contexte gamma positif, un amortissement des mouvements, jamais une preuve que les teneurs de marché sont longs gamma | une des deux parties inconnue alors que l'autre n'est pas déjà fausse : options périmées ou absentes, valeur `INDETERMINE`, moteur arrêté |
| 2. `DELTA_SANS_PROGRESSION` (exemple 2) | événement order flow `DELTA_SANS_PROGRESSION` (`orderflow_v1` §29) | order flow : haussière pour `ACHAT`, baissière pour `VENTE` | côté agresseur incomplet, événement sur données dégradées, moteur arrêté |
| 3. `ABSORPTION_PUIS_POURSUITE` (exemple 3) | événement de suivi `CONTINUATION` (`orderflow_v1` §10) : après un indice d'absorption, une transaction au-delà de la zone | order flow : haussière pour une absorption côté `BID`, baissière côté `ASK` | prix incomplets, données dégradées, moteur arrêté |
| 5. `PRESSION_SANS_REACTION` (exemple 5) | événement `PRESSION_SANS_REACTION` (`orderflow_v1` §30, règle corrigée le 2026-12-10 : déséquilibre de profondeur du carnet sans réaction du prix) | order flow (carnet) : haussière pour `BID`, baissière pour `ASK` | carnet incomplet, données dégradées, moteur arrêté |
| 6. `OPTIONS_PERIMEES` (exemple 6) | `options_fraicheur = PERIME` ; la raison dit si le flux ES de la barre était complet | options (sans sens) : aucune lecture options utilisable | moteur options arrêté, fraîcheur absente de la table |
| `CORRESPONDANCE_REJETEE` | `intermarche_correspondance = REJETE` | inter-marchés (sans sens) : les niveaux SPX convertis en ES ne sont pas utilisables | moteur inter-marchés arrêté, correspondance absente de la table |

`options_fraicheur = ABSENTE` (aucune donnée options) n'est pas une contradiction : c'est une donnée
manquante, traitée comme telle pour une hypothèse qui s'appuie sur les options (section 5).
L'exemple 4 dépend du sens d'une hypothèse : il est traité avec elle (section 6).

## 4. Hypothèse et alignement

Une hypothèse est déclarée avant tout résultat (par une configuration, chapitres 6 et 7) :

- un sens, `LONG` ou `SHORT` ;
- des conditions requises (`dimension = VALEUR` de la table de fusion) ;
- des confirmations (événements du flux ES) et le nombre requis, entre 0 et leur total ;
- des invalidations (conditions ou événements) qui, observées, la contredisent.

Elle est refusée à la déclaration si une dimension ou un genre d'événement est inconnu, si un
événement n'est pas du flux ES, si elle n'a ni condition ni confirmation, ou si son sens est `NONE`.
Les moteurs sur lesquels elle s'appuie sont ceux de ses conditions et de ses confirmations.

L'alignement (`alignement` de la configuration) donne le sens de prix que chaque observation est
supposée accompagner : une hypothèse de recherche par genre, jamais une relation universelle. Un
genre absent de la table n'est ni favorable ni contraire. Refusés au chargement : un genre ou un
sens inconnu ; toute condition options ou inter-marchés (le cahier interdit d'en déduire un sens) ;
les genres déjà lus par une règle de marché (`CONTINUATION`, `DELTA_SANS_PROGRESSION`,
`PRESSION_SANS_REACTION`), qui ne comptent qu'une fois.

## 5. Classement de chaque élément

| Élément | SUPPORTING | CONTRADICTING | NEUTRAL | INSUFFICIENT | INVALID |
|---|---|---|---|---|---|
| la barre | | | | prix incomplets | |
| condition requise | remplie | autre valeur connue (contradiction majeure `CONDITION_NON_REMPLIE`) | | moteur arrêté, aucune donnée options, valeur inconnue, correspondance non mesurée | options périmées, correspondance rejetée |
| confirmation | observée (qualité OK) | | absente, absence connue (données complètes) | données incomplètes ou dégradées, moteur arrêté | |
| invalidation | | observée (contradiction majeure `INVALIDATION`) | non observée | absence inconnue | options périmées, correspondance rejetée |
| autre observation alignée | dans le sens de l'hypothèse | contre lui (`DESACCORD` ou `OPTIONS_CONTRE_FLUX`) | | | |
| contrôle de marché | | contradiction majeure (section 6) | contradiction mineure, avec la raison pour laquelle elle ne bloque pas | non évaluable alors qu'il touche un moteur de l'hypothèse | |

Chaque élément SUPPORTING ou CONTRADICTING porte la valeur qui le fonde (calculée par FLUXES, avec la
formule du moteur qui l'a produite et la référence de sa barre). Les indices (absorption potentielle,
sweep potentiel, retrait de liquidité) restent marqués comme interprétations, jamais comme faits
observés.

## 6. Gravité

- **Majeure** (bloque) : une condition requise non remplie ; une invalidation observée ; une
  observation contraire venant d'un moteur sur lequel l'hypothèse s'appuie ; un contrôle de marché
  présent qui contredit un moteur de l'hypothèse, sans sens ou dans le sens de l'hypothèse.
- **Mineure** (montrée, ne bloque pas) : tout le reste. Par exemple, un delta acheteur sans
  progression contredit une lecture haussière : il est mineur pour une hypothèse `SHORT`.

Exemple 4 du cahier (`OPTIONS_CONTRE_FLUX`) : une observation order flow contraire à l'hypothèse
alors qu'un élément options la soutient. Elle est majeure si l'hypothèse s'appuie aussi sur l'order
flow, mineure sinon.

## 7. Verdict

Par ordre de priorité ; chaque verdict donne toutes ses raisons, pas seulement la première.

| Verdict | Quand | Bloque | Sortie du chapitre 7 |
|---|---|---|---|
| `INVALIDE` | un élément INVALID : données périmées ou rejetées | oui | `INSUFFICIENT_DATA` |
| `CONTRADICTOIRE` | au moins une contradiction majeure | oui | `CONTRADICTORY` si un élément la soutient, sinon `NO_TRADE` |
| `DONNEES_INSUFFISANTES` | un élément INSUFFICIENT, ou trop peu de confirmations alors qu'une confirmation inconnue pourrait manquer | oui | `INSUFFICIENT_DATA` |
| `CONFIRMATION_INSUFFISANTE` | données complètes, moins de confirmations que requis | oui | `WAIT` |
| `SANS_CONTRADICTION_MAJEURE` | rien de ce qui précède | non | `RESEARCH_ONLY` |

`SANS_CONTRADICTION_MAJEURE` n'est jamais une validation : la raison finale le dit (« NON VALIDÉ
STATISTIQUEMENT »). Un candidat `LONG_CANDIDATE` ou `SHORT_CANDIDATE` exige une configuration
`VALIDATED`, et aucune ne l'est.

## 8. Limites de la v1

- Les règles et l'alignement sont des hypothèses de recherche écrites à l'avance, pas des résultats.
  Aucune n'a été comparée statistiquement ; le mode shadow comparera les signaux avec et sans
  contradiction, hors échantillon.
- Une barre à la fois : aucune contradiction entre horizons ou entre barres successives, en dehors
  des suivis déjà produits par l'order flow (`CONTINUATION`).
- Les événements options ne servent pas de preuve (section 2) ; le contexte options n'entre que par
  les conditions de la table, à la minute.
- Les deux nouveaux événements order flow (§29, §30) n'existent que dans les tables de fusion
  produites après leur ajout : relancez `uv run fluxes orderflow rejouer --resultats` sur vos
  enregistrements avant l'analyse.
- Le bilan compte les contradictions ; il ne dit rien de leur effet sur les résultats.
