# Quel candidat pour un challenge futures 50K ?

26 décembre 2026. Question posée : quelle stratégie brancher, avec quelles chances, et quoi améliorer.

## Réponse

**La zone de bruit du Bot 3 en 1, 1 MNQ, filtre Q1 coché, sur un challenge à plancher de fin de journée (EOD), sans limite de temps.**

C'est le meilleur taux du projet, mais il faut 4 à 5 mois. **Si c'est trop long : zone + Q1 et C inverse ensemble, 1 MNQ chacune, toujours en EOD** (section suivante).

Rien de tout cela n'est une stratégie validée. Toutes les séances utilisées ici avaient déjà été regardées.

**Et si le challenge avait été lancé le 28 septembre 2026 ?** Chaque configuration testée, avec sa date de réussite ou de perte et son solde au 23 décembre : `DEPART_28_SEPTEMBRE.md`. Un seul départ mesure surtout la chance. Zone + Q1 à 2 MNQ réussit le 20 novembre, après être passée à 48 $ du plancher. Zone + Q1 et C inverse ensemble perd le 14 octobre.

## Aller plus vite : mélanger la zone et C inverse

Demande du 26 décembre : la vitesse du Supertrend ou de C inverse, avec le risque plus faible de la zone.

**Le meilleur mélange fait tourner les deux en même temps.** Il va plus vite que C inverse seule et demande un peu moins de challenges. Son gain de réussite n'est pas prouvé. Un robot Quantower qui le joue a été écrit le 26 décembre et remis à part, hors de ce dépôt.

Plancher EOD, +3 000 $ avant −2 500 $. Chaque case donne 2011-2022 / 2023-2026 / depuis juin 2024. Un mois = 21 séances.

| | Réussi, en % | Réussi en 1 mois, en % | Réussi en 2 mois, en % | Challenges payés pour 1 réussi | Séances pour 1 réussi, échecs compris |
|---|---|---|---|---|---|
| **Zone + Q1 et C inverse ensemble** | **59 / 48 / 46** | **35 / 28 / 30** | **54 / 43 / 42** | **1,7 / 2,1 / 2,2** | **36 / 46 / 44** |
| Zone + Q1 et Supertrend ensemble | 52 / 46 / 47 | 36 / 32 / 35 | 50 / 44 / 45 | 1,9 / 2,2 / 2,1 | 34 / 39 / 35 |
| C inverse seule | 55 / 42 / 43 | 22 / 16 / 19 | 43 / 32 / 35 | 1,8 / 2,4 / 2,3 | 53 / 70 / 64 |
| Supertrend A seul | 47 / 42 / 44 | 24 / 21 / 24 | 41 / 36 / 39 | 2,1 / 2,4 / 2,3 | 49 / 58 / 52 |
| Zone + Q1 à 2 MNQ | 62 / 59 / 54 | 21 / 21 / 23 | 42 / 41 / 41 | 1,6 / 1,7 / 1,9 | 61 / 61 / 58 |
| Un seul contrat : zone, sinon C inverse | 53 / 42 / 44 | 22 / 17 / 21 | 43 / 33 / 37 | 1,9 / 2,4 / 2,3 | 52 / 67 / 59 |
| Zone + Q1, plus le Supertrend après 2 séances sans trade | 65 / 65 / 59 | 10 / 9 / 11 | 29 / 28 / 29 | 1,5 / 1,5 / 1,7 | 83 / 86 / 88 |
| Relais : C inverse, puis zone + Q1 sous 1 750 $ de marge | 62 / 54 / 49 | 18 / 14 / 16 | 33 / 25 / 28 | 1,6 / 1,9 / 2,0 | 97 / 127 / 110 |
| Relais : Supertrend, puis zone + Q1 sous 1 750 $ | 53 / 52 / 46 | 19 / 16 / 18 | 30 / 26 / 29 | 1,9 / 1,9 / 2,2 | 110 / 125 / 110 |
| Zone + Q1 seule, 1 MNQ | 79 / 74 / 62 | 2 / 2 / 3 | 11 / 10 / 11 | 1,3 / 1,3 / 1,6 | 142 / 153 / 159 |

**Verdict : aucun des six mélanges ne remplit le critère fixé avant le calcul.** Il demandait au moins 5 points de plus que C inverse seule sur les deux périodes, au plus 42 séances pour réussir et un p corrigé sous 5 %.

| Mélange | Écart avec C inverse seule, 2011-2022 et 2023-2026 (moyenne EOD et trailing) | p corrigé |
|---|---|---|
| Zone + Q1 et C inverse ensemble | +3 et +4 points | 40 % |
| Zone + Q1 et Supertrend ensemble | −4 et +3 | 100 % |
| Un seul contrat | −1 et 0 | 100 % |
| Relais C inverse, puis zone | +8 et +14, mais 46 séances en 2023-2026 | 10 % |
| Zone + Q1 à 2 MNQ | +6 et +14 | 48 % |
| Relais Supertrend, puis zone | −2 et +11 | 100 % |

**Ce que disent les contrôles sur « zone + Q1 et C inverse ensemble »**
- **Ce qui tient partout, c'est la vitesse, pas la réussite.** Avec la zone d'origine à la place de zone + Q1, il réussit 56 / 46 / 42 %, comme C inverse seule, mais en 34 / 41 / 43 séances au lieu de 53 / 70 / 64.
- **Ce n'est pas un simple doublement.** C inverse à 2 MNQ ne réussit que 49 / 41 / 41 %. Les gains du jour des deux stratégies ne se suivent qu'en partie (corrélation 0,34 puis 0,26).
- Limite de perte du jour de 1 000 $ sur l'ensemble du compte : 58 / 47 / 44 %.
- Trailing au lieu d'EOD : 51 / 40 / 39 %.
- Perte maximale de 2 000 $ : 49 et 38 %. Frais et glissement sévères : 53 et 38 %.
- Départs dans l'ordre réel des séances : 55 % en 2011-2022, 46 % en 2023-2026, contre 52 et 42 % pour C inverse seule.

**Les relais protègent, mais ils traînent.** Près du plancher, la zone évite la perte sans faire remonter le compte vite : 97 à 127 séances en moyenne pour un challenge réussi.

**Le nombre de contrats.** Le mélange monte à 2 MNQ, au-dessus de la référence d'1 MNQ, et bouge de 592 à 604 $ par séance. Zone + Q1 à 2 MNQ bouge de 428 à 436 $, moins qu'1 MNQ de C inverse (476 à 509 $).

**Après la réussite.** En gardant le mélange, 49 / 38 / 36 % des comptes atteignent un premier retrait de 1 000 $, en 23 à 26 séances. En repassant à zone + Q1 seule, 1 MNQ : 74 / 70 / 55 %, mais en 118 à 131 séances.

### Ce qu'il faut pour le brancher

- **Un robot à part.** Écrit le 26 décembre, testé avec une imitation de Quantower, jamais lancé dans le vrai Quantower. Deux robots sur le même compte se ferment mutuellement leurs positions (`usine/RISQUE.md`). Il en faut donc un seul, qui calcule les deux signaux et envoie la position nette.
- **Son code devra rester privé.** D'après les notes du projet du 13 octobre, Bulenox interdit les robots distribués publiquement, et ce dépôt est public.
- **Sans nouveau robot :** Bot 3 en 1, zone + Q1, réglage « MNQ par source » à 2. C'est la ligne « Zone + Q1 à 2 MNQ » du tableau. Attention à la règle d'inactivité : 6 séances sur 10 restent sans trade.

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

Le mélange zone + Q1 et C inverse, 1 MNQ chacune, réussit 35 / 28 / 30 % en 21 séances.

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
- Deux exécutions complètes, fichiers identiques. Tests automatiques du laboratoire : 45 sur 45.
- Mélanges : 3 300 comptes refaits avec un second simulateur, 0 différence. Deux exécutions complètes, fichiers identiques.

## Limites

- **Rien ici n'est une validation indépendante.** Il y a eu quatre vagues de tests, chacune écrite après avoir vu la précédente.
- L'avantage de la zone a baissé : t = 1,0 depuis juin 2024. Sa pire baisse du soir depuis 2023 est de 6 861 $, bien plus que les 2 500 $ autorisés.
- Le simulateur rejoue le passé par blocs. Il ne connaît ni les pannes, ni les vrais prix d'exécution, ni les règles propres à une firme.
- Le bilan du 24 décembre conseillait d'attendre un contrôle vers le 19 mars 2027 avant d'acheter un challenge. Rien ici ne l'invalide.

Calculs : `challenge.py`, `challenge_suite.py`, `challenge_melange.py`. Résultats : `resultats/challenge_*.csv`. Hypothèses et critères : registre, `CH-*`.
