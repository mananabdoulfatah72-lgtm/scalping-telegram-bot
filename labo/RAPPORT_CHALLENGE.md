# Quel candidat pour un challenge futures 50K ?

26 décembre 2026. Question posée : quelle stratégie brancher, avec quelles chances, et quoi améliorer.

## Réponse

**La zone de bruit du Bot 3 en 1, 1 MNQ, filtre Q1 coché, sur un challenge à plancher de fin de journée (EOD), sans limite de temps.**

C'est le meilleur candidat du projet, pas une stratégie validée. Toutes les séances utilisées ici avaient déjà été regardées.

## Chances de réussir : +3 000 $ avant −2 500 $, 1 MNQ

| | EOD, 2011-2022 | EOD, 2023-2026 | EOD, depuis juin 2024 | Trailing, 2023-2026 | Durée médiane d'une réussite |
|---|---|---|---|---|---|
| **Zone + Q1** | **79 %** | **74 %** | **62 %** | **67 %** | 95 à 98 séances |
| Zone + Q1 + C2 | 83 % | 81 % | 73 % | 75 % | 113 à 116 |
| Zone d'origine | 65 % | 63 % | 49 % | 55 % | 73 à 74 |
| C inverse | 55 % | 42 % | 43 % | 37 % | 26 à 27 |
| Supertrend A | 47 % | 42 % | 44 % | 36 % | 21 à 22 |
| Zone, sens tiré à pile ou face | 29 % | 31 % | | 28 % | |

- La colonne « depuis juin 2024 » est la plus prudente : elle commence après la publication de l'article dont la zone est tirée. Elle ne compte que 636 séances.
- **Les chiffres avec Q1 et C2 sont flattés** : ces deux filtres ont été choisis en regardant ces années. La fourchette à retenir est plutôt 49 à 62 %, les taux depuis juin 2024 sans et avec Q1.
- 10 000 comptes par case, blocs de 5 séances, 504 séances au plus. Les prix sont ramenés à ceux du 23 décembre 2026, avec 3 $ par aller-retour et un ordre passé à l'ouverture de la minute suivante.
- **EOD plutôt que trailing :** 7 à 8 points de mieux pour la zone.
- **Perte maximale de 2 000 $ au lieu de 2 500 $ :** environ 10 points de moins (zone + Q1, EOD : 69 % et 63 %).

## Pourquoi elle

- **Elle bouge environ deux fois moins.** Écart type d'une séance : 260 à 272 $, contre 476 à 560 $ pour C inverse et le Supertrend. Elle gagne moins par an, mais elle touche moins souvent le plancher.
- **C'est la seule des sept idées de l'usine à stratégies qui avait passé ses cinq contrôles** le 16 novembre. Le Supertrend y avait échoué.
- **Face au Supertrend A :** 18 et 20 points de mieux, p corrigé 4,7 %. Critère rempli, de justesse.
- **Face à C inverse :** 10 et 20 points de mieux, p corrigé 10,3 %. Elle est devant, mais **ce n'est pas prouvé**.

## Ce qu'il faut améliorer

Neuf ajouts testés, un seul retenu.

| Ajout | Effet moyen, 2011-2022 et 2023-2026 | Verdict |
|---|---|---|
| **Q1 : achat seulement si la séance ouvre au niveau de la clôture de la veille ou au-dessus, vente dans le cas inverse** | **+14 et +11 points** | **critère rempli** (p corrigé 3,0 %) |
| C2 : pas de nouvelle entrée dans le même sens après une perte | +4 et +7 | non prouvé ; déjà coché dans le bot, rien n'indique qu'il nuise |
| Pas de zone quand le VIX dépasse le VIX à 3 mois | 0 et +5 | non prouvé, et plus lent |
| Pas de zone les jours de la Fed | +1 et +2 | non prouvé |
| **Frein : passer sur MES près du plancher** | **−5 et −5** | à laisser à 0 pendant le challenge |
| Supertrend A en secours après 2 séances sans trade | −3 et −3 | non |
| C inverse en secours, même règle | 0 et −3 | non, sauf si la firme punit l'inactivité |
| Réglages complets du README (C2, Q1, VIX, Fed), frein 0 | +23 et +26 | manque le seuil de peu (p corrigé 5,3 %) ; 140 séances de médiane |
| Les mêmes, avec le frein | +16 et +17 | non (p corrigé 21 %) |

**Q1 contient-il une vraie information ?** On garde la règle, mais on mélange les sens autorisés entre les jours d'une même année, 20 000 fois.
- Sur 2011-2026, 0,02 % des mélanges font aussi bien. Multiplié par les 170 variantes déjà essayées sur la zone, cela donne 3,4 %. Le critère est rempli, de justesse : avec 300 variantes comptées, il ne le serait plus.
- Sur 2023-2026 seule, le résultat n'est pas significatif (5,5 %).
- Les trades refusés par Q1 gagnaient 0,49 $ en moyenne, contre 29,69 $ pour les trades gardés. Depuis 2023, l'écart est plus petit : 20 $ contre 27 $.
- Q1 a été choisi le 1er novembre 2026 en regardant cet historique. Les 36 séances suivantes n'apprennent rien : +3 258 $ avec Q1, +3 416 $ sans.

**Le filtre delta ne peut pas être mesuré** : ses données n'existent que depuis avril 2026. Décoché, le bot fait exactement ce qui est mesuré ici.

## Les conditions à exiger de la firme

- **Pas de limite de temps.** En 21 séances, 1 MNQ ne réussit que dans 2 % des cas avec Q1 et 3 à 4 % sans. Les notes du projet du 12 octobre disent que Bulenox limite son challenge à 30 jours ; je n'ai pas pu ouvrir leur site pour le confirmer.
- **Pas de règle d'inactivité courte.** 59 % des séances sont sans trade avec Q1. Avec une règle de 5 séances, 89 % des comptes seraient perdus pour inactivité. La plus longue série sans trade depuis 2011 est de 17 séances complètes : une règle de 30 jours aurait été tenue.
- **Robot personnel accepté par écrit.**

Si la firme exige un trade tous les 5 jours, zone + Q1 avec C inverse en secours donne 67 % et 65 % (EOD). Ce bot combiné n'existe pas encore.

### Et avec une limite de 30 jours ?

Il faudrait plus de contrats, ce qui sort de la règle d'1 MNQ. Zone + Q1, EOD, limite de perte du jour de 1 000 $ :

| MNQ | Réussi | Perdu | Ni l'un ni l'autre |
|---|---|---|---|
| 1 | 2 % | 0 à 1 % | 97 à 98 % |
| 2 | 20 à 21 % | 9 à 11 % | 68 à 71 % |
| 4 | 44 à 45 % | 33 à 38 % | 18 à 22 % |
| 6 | 49 à 51 % | 42 à 46 % | 5 à 7 % |

Plus de contrats ne crée aucun avantage : le compte finit seulement plus vite, dans un sens ou dans l'autre.

## Réussir n'est pas être payé

Réussir le challenge **puis** atteindre un premier retrait de 1 000 $ (EOD, 2011-2022 et 2023-2026) : 59 % et 52 % pour zone + Q1, 38 % et 36 % pour la zone d'origine, 25 % et 14 % pour C inverse. Règles de retrait génériques : les règles de régularité des firmes ne sont pas comptées.

## Réglages du bot

Version de novembre du Bot 3 en 1. Celle de `main` date du 3 octobre et n'a ni Q1, ni objectif, ni limite du jour.

| Réglage | Valeur |
|---|---|
| Mode à plat chaque jour | coché (il active aussi la règle de la Fed, non comptée dans les taux de zone + Q1) |
| MNQ par source | 1 |
| Filtre Q1, sens de l'ouverture | **coché** |
| Pas de nouvelle entrée après une perte (C2) | coché |
| Frein | **0** |
| Limite de perte du jour | 1 000 |
| Objectif | 53 000 |
| RSI(2) de nuit, filtre delta, filtre VIX, Q2 | décochés |
| MNQ en fin de challenge | 0 |

## Contrôles

- Zone réécrite à part : mêmes trades que le moteur du robot dans ses quatre versions (3 619, 2 565, 2 515 et 1 761 trades), aucun écart de prix.
- Second simulateur de compte, écrit autrement : 2 880 comptes comparés, 0 différence.
- Taux de l'étape 11 retrouvés à environ un point près.
- L'écart avec le bilan du 24 décembre est expliqué : sa convention redonne ses 50 % et 80 % ; ramener les prix à aujourd'hui et arrêter dès que l'objectif est touché donne 58 % et 77 %.
- Deux exécutions complètes, fichiers identiques. Tests automatiques du laboratoire : 41 sur 41.

## Limites

- **Rien ici n'est une validation indépendante.** La seconde vague de tests a été écrite après avoir vu la première.
- L'avantage de la zone a baissé : t = 1,0 depuis juin 2024. Sa pire baisse du soir depuis 2023 est de 6 861 $, bien plus que les 2 500 $ autorisés.
- Le simulateur rejoue le passé par blocs. Il ne connaît ni les pannes, ni les vrais prix d'exécution, ni les règles propres à une firme.
- Le bilan du 24 décembre conseillait d'attendre un contrôle vers le 19 mars 2027 avant d'acheter un challenge. Rien ici ne l'invalide.

Calculs : `challenge.py`, `challenge_suite.py`. Résultats : `resultats/challenge_*.csv`. Hypothèses et critères : registre, `CH-*`.
