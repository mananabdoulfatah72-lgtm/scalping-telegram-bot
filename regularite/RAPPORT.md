# Résultat : aucune nouvelle stratégie ne remplit les critères

27 décembre 2026. Données : NQ à la minute, du 3 janvier 2011 au 23 décembre 2026 ; ES jusqu'au 28 septembre 2026. Règles et critères scellés avant tout test : `PROTOCOLE.md`, puis `AVENANT_1.md`.

**Décision : ne lancer aucun challenge avec K1 à K5.** Quatre candidates sont rejetées. K5 est « à surveiller » : son avantage passé est réel, mais il faiblit depuis 2019 et elle ne gagne que 44 % des semaines. La stratégie existante Zone + Q1, Supertrend en secours, à 1 MNQ, reste devant : 41 % de challenges réussis en trois mois et 30 % de comptes perdus. Pour aller aussi vite (42 %), K5 doit risquer 400 $ par séance et perd 48 % des comptes. Sur les vrais départs, l'écart est plus petit : 38 % de comptes perdus contre 45 %. L'avance de l'existante n'est pas prouvée : 0,37 de Sharpe, marge à 95 % de -0,24 à 0,95. Ses chiffres sont flattés : elle a été assemblée après avoir vu ces séances.

Aucun résultat passé, simulé ici, ne garantit un gain futur.

## 1. Les sept critères

250 $ de risque par séance, contrats entiers, frais compris, 2014-2026.

| Critère | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| 1. Réelle : t ≥ 3, corrigé < 5 %, faux marchés | non (2,28) | non (2,94) | non (2,56) | non (2,54) | oui (3,95) |
| 2. Stable : 3 périodes, 10 années sur 13, t ≥ 1,65 en validation | non (9/13) | oui (10/13) | non (11/13) | non (10/13) | oui (11/13) |
| 3. Régulière : 55 % des semaines, 70 % des mois | non (47 %, 58 %) | non (44 %, 56 %) | non (43 %, 54 %) | non (40 %, 48 %) | non (44 %, 55 %) |
| 4. Peu dépendante : 10 meilleures séances ≤ 20 % du gain | non (47 %) | non (46 %) | non (44 %) | non (52 %) | non (30 %) |
| 5. Résistante : t ≥ 2 à 6 $, positive avec 1 minute de retard | non (1,01) | oui (2,29) | non (1,21) | non (1,85) | oui (3,46) |
| 6. Utile : 40 % de réussites en 3 mois, 35 % de pertes au plus | non (18 %, 51 %) | non (21 %, 46 %) | non (20 %, 45 %) | non (18 %, 51 %) | non (21 %, 38 %) |
| 7. Meilleure que l'existant : Sharpe > 1,43 | non (0,62) | non (0,74) | non (0,68) | non (0,65) | non (1,06) |
| **Verdict** | **0/7, rejetée** | **2/7, rejetée** | **0/7, rejetée** | **0/7, rejetée** | **3/7, à surveiller** |

## 2. Les candidates

- **K1** : toutes les idées, poids appris.
- **K2** : toutes les idées, de jour seulement.
- **K3** : suivi du mouvement, modèle et nuit à parts égales.
- **K4** : suivi du mouvement seul.
- **K5** : modèle qui décide quand suivre le mouvement.

Les règles exactes sont dans `PROTOCOLE.md` (points 5 à 7) et `AVENANT_1.md` (K5). Poids appris pour 2026 : K1 F12 29 %, M 29 %, F1 26 %, F4 12 %, F11 4 % ; K2 M 40 %, F1 37 %, F4 17 %, F11 6 %.

| 2014-2026, 250 $ | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| Trades | 3 467 | 2 501 | 3 567 | 2 772 | 2 155 |
| Séances avec un trade, sur 3 231 | 67 % | 55 % | 63 % | 61 % | 49 % |
| Gain net | +29 613 $ | +38 298 $ | +32 258 $ | +31 776 $ | +52 367 $ |
| Profit factor par trade | 1,12 | 1,17 | 1,13 | 1,14 | 1,27 |
| Profit factor par séance | 1,15 | 1,20 | 1,17 | 1,16 | 1,31 |
| Espérance nette par trade | +9 $ | +15 $ | +9 $ | +11 $ | +24 $ |
| Trades gagnants | 47 % | 38 % | 47 % | 37 % | 50 % |
| Gain moyen / perte moyenne par trade | +175 $ / -139 $ | +276 $ / -146 $ | +171 $ / -133 $ | +260 $ / -134 $ | +228 $ / -182 $ |
| Semaines gagnantes, sur 678 | 47 % | 44 % | 43 % | 40 % | 44 % |
| Semaines sans gain ni perte | 13 % | 14 % | 20 % | 18 % | 22 % |
| Mois gagnants, sur 156 | 58 % | 56 % | 54 % | 48 % | 55 % |
| Plus forte baisse | 8 071 $ | 5 242 $ | 5 981 $ | 6 497 $ | 6 479 $ |
| Trades perdants de suite | 16 | 14 | 11 | 16 | 9 |
| Séances perdantes de suite | 9 | 9 | 10 | 12 | 11 |
| Semaines de suite sans gain | 15 | 13 | 18 | 14 | 27 |
| Part des 2 / 5 / 10 meilleures séances | 11 % / 25 % / 47 % | 11 % / 25 % / 46 % | 10 % / 23 % / 44 % | 12 % / 28 % / 52 % | 7 % / 16 % / 30 % |

### Par période

| Période | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| 2014-2018 : gain | +9 084 $ | +13 069 $ | +14 621 $ | +14 346 $ | +32 041 $ |
| 2014-2018 : t / Sharpe | 1,00 / 0,48 | 1,51 / 0,62 | 1,72 / 0,76 | 1,60 / 0,67 | 3,42 / 1,59 |
| 2014-2018 : sans les 10 meilleures | -2 253 $ | -2 680 $ | +2 744 $ | -1 117 $ | +17 967 $ |
| 2019-2022 : gain | +10 011 $ | +14 385 $ | +6 291 $ | +7 933 $ | +10 442 $ |
| 2019-2022 : t / Sharpe | 1,83 / 0,80 | 2,14 / 0,98 | 1,20 / 0,52 | 1,50 / 0,68 | 1,75 / 0,77 |
| 2019-2022 : sans les 10 meilleures | +802 $ | +1 688 $ | -2 542 $ | -1 302 $ | -490 $ |
| 2023-2026 : gain | +10 518 $ | +10 844 $ | +11 345 $ | +9 497 $ | +9 884 $ |
| 2023-2026 : t / Sharpe | 1,37 / 0,65 | 1,51 / 0,67 | 1,48 / 0,72 | 1,32 / 0,61 | 1,38 / 0,64 |
| 2023-2026 : sans les 10 meilleures | -581 $ | -1 289 $ | +15 $ | -1 781 $ | -1 776 $ |
| 2019-2026 : t / Sharpe | 2,19 / 0,71 | 2,58 / 0,82 | 1,90 / 0,62 | 1,97 / 0,63 | 2,18 / 0,70 |

2014-2018 a servi au développement. 2019-2022 (validation) et 2023-2026 (contrôle) ont été ouvertes une fois chacune, sur le code gelé.

### Par année et par régime

| Année | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| 2014 | +2 133 $ | -186 $ | +3 043 $ | +3 702 $ | +8 812 $ |
| 2015 | +630 $ | +3 299 $ | +1 286 $ | +3 440 $ | +2 298 $ |
| 2016 | +681 $ | -2 846 $ | +97 $ | -1 505 $ | +4 268 $ |
| 2017 | +8 601 $ | +7 040 $ | +11 160 $ | +2 024 $ | +8 040 $ |
| 2018 | -2 960 $ | +5 762 $ | -964 $ | +6 686 $ | +8 623 $ |
| 2019 | +4 414 $ | +494 $ | +2 717 $ | +1 589 $ | +2 344 $ |
| 2020 | +6 349 $ | +6 942 $ | +2 489 $ | +1 358 $ | +4 555 $ |
| 2021 | -630 $ | +2 158 $ | +209 $ | +2 869 $ | -224 $ |
| 2022 | -122 $ | +4 790 $ | +876 $ | +2 118 $ | +3 767 $ |
| 2023 | +6 628 $ | +8 152 $ | +3 693 $ | +6 275 $ | +3 621 $ |
| 2024 | +658 $ | +1 716 $ | +3 682 $ | +5 783 $ | +2 002 $ |
| 2025 | -1 713 $ | -900 $ | -96 $ | -1 582 $ | +4 518 $ |
| 2026 | +4 945 $ | +1 875 $ | +4 066 $ | -979 $ | -256 $ |

| Régime, gain par séance (t) | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| Volatilité basse | +9 $ (0,9) | +5 $ (0,4) | +14 $ (1,3) | -1 $ (-0,1) | +21 $ (2,4) |
| Volatilité moyenne | +4 $ (0,4) | +10 $ (1,2) | +19 $ (2,2) | +17 $ (2,1) | +10 $ (1,2) |
| Volatilité haute | +12 $ (2,6) | +15 $ (3,1) | +4 $ (1,0) | +10 $ (2,3) | +17 $ (3,2) |
| Après une hausse de 20 séances | +3 $ (0,6) | +7 $ (1,5) | +8 $ (1,6) | +5 $ (1,1) | +17 $ (3,9) |
| Après une baisse de 20 séances | +21 $ (3,0) | +20 $ (2,9) | +14 $ (2,2) | +19 $ (2,7) | +15 $ (1,8) |

## 3. Challenge de 50 000 $

Objectif +3 000 $, plancher 2 500 $ sous le plus haut du soir, bloqué à +100 $. 10 000 trajectoires faites de blocs de 20 séances de 2014-2026. En trois mois / au total / perdu ; puis le délai médian des réussites.

| Profil | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| Prudent | 3 % / 49 % / 39 % ; 214 séances | 4 % / 59 % / 30 % ; 214 séances | 4 % / 53 % / 33 % ; 218 séances | 3 % / 58 % / 31 % ; 217 séances | 2 % / 52 % / 31 % ; 242 séances |
| Équilibré | 7 % / 45 % / 47 % ; 162 séances | 9 % / 57 % / 36 % ; 166 séances | 8 % / 54 % / 36 % ; 163 séances | 6 % / 46 % / 43 % ; 176 séances | 7 % / 51 % / 37 % ; 174 séances |
| Agressif | 18 % / 48 % / 51 % ; 86 séances | 21 % / 54 % / 46 % ; 85 séances | 20 % / 54 % / 45 % ; 92 séances | 18 % / 48 % / 51 % ; 91 séances | 21 % / 60 % / 38 % ; 92 séances |
| Prudent : compte financé perdu en un an | 27 % | 19 % | 18 % | 20 % | 17 % |
| Équilibré : compte financé perdu en un an | 53 % | 34 % | 41 % | 41 % | 34 % |
| Agressif : compte financé perdu en un an | 64 % | 62 % | 61 % | 69 % | 64 % |

Contrôles à risque fixe, arrêt du jour à 1 000 $ :

| Risque par séance | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| 100 $ | 0 % / 24 % / 29 % ; 303 séances | 1 % / 47 % / 6 % ; 306 séances | 0 % / 29 % / 16 % ; 316 séances | 0 % / 22 % / 25 % ; 319 séances | 0 % / 17 % / 24 % ; 330 séances |
| 150 $ | 3 % / 49 % / 39 % ; 217 séances | 4 % / 59 % / 32 % ; 211 séances | 4 % / 52 % / 34 % ; 217 séances | 3 % / 60 % / 29 % ; 218 séances | 3 % / 57 % / 28 % ; 240 séances |
| 200 $ | 7 % / 45 % / 54 % ; 140 séances | 12 % / 66 % / 34 % ; 132 séances | 11 % / 58 % / 41 % ; 130 séances | 8 % / 53 % / 45 % ; 150 séances | 10 % / 68 % / 31 % ; 144 séances |
| 250 $ | 15 % / 52 % / 48 % ; 93 séances | 18 % / 57 % / 43 % ; 87 séances | 16 % / 55 % / 45 % ; 96 séances | 16 % / 57 % / 43 % ; 96 séances | 22 % / 63 % / 37 % ; 83 séances |
| 300 $ | 27 % / 55 % / 45 % ; 65 séances | 26 % / 52 % / 48 % ; 63 séances | 27 % / 55 % / 45 % ; 65 séances | 26 % / 48 % / 52 % ; 59 séances | 33 % / 57 % / 43 % ; 56 séances |
| 400 $ | 39 % / 47 % / 53 % ; 33 séances | 38 % / 48 % / 52 % ; 36 séances | 43 % / 53 % / 47 % ; 36 séances | 40 % / 49 % / 51 % ; 36 séances | 42 % / 52 % / 48 % ; 37 séances |
| 500 $ | 42 % / 44 % / 56 % ; 23 séances | 46 % / 50 % / 50 % ; 24 séances | 45 % / 47 % / 53 % ; 24 séances | 44 % / 46 % / 54 % ; 23 séances | 47 % / 49 % / 51 % ; 25 séances |

Aucune taille ne donne à la fois 40 % de réussites en trois mois et 35 % de pertes au plus.

Un challenge commencé à chaque séance de l'histoire, dans l'ordre réel, à 400 $ de risque fixe (`lectures/departs_reels.py`) :

| Période | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| 2014-2026 | 35 % / 41 % / 58 % ; 32 séances | 35 % / 50 % / 50 % ; 41 séances | 42 % / 54 % / 44 % ; 40 séances | 39 % / 47 % / 52 % ; 37 séances | 42 % / 54 % / 45 % ; 39 séances |
| 2023-2026 | 31 % / 38 % / 57 % ; 31 séances | 37 % / 47 % / 50 % ; 37 séances | 48 % / 60 % / 34 % ; 41 séances | 31 % / 39 % / 59 % ; 44 séances | 34 % / 49 % / 49 % ; 47 séances |

Le même challenge au pur hasard : mêmes séances, même taille, mais le sens de chaque séance est tiré à pile ou face (`lectures/hasard_challenge.py`). Les deux colonnes utilisent le même arrêt du jour simplifié : un point d'écart avec les autres tableaux est normal. En trois mois / au total / perdu :

| Stratégie | Réel | Pur hasard |
|---|---|---|
| Zone + Q1, Supertrend en secours, 1 MNQ | 41 % / 70 % / 30 % | 20 % / 31 % / 69 % |
| Zone + Q1, Supertrend en secours, 2 MNQ | 57 % / 58 % / 42 % | 34 % / 35 % / 65 % |
| Zone + Q1, C inverse en secours, 1 MNQ | 37 % / 69 % / 31 % | 17 % / 31 % / 69 % |
| Zone + C2 + Q1, 1 MNQ | 17 % / 81 % / 19 % | 7 % / 30 % / 70 % |
| Zone + C2 + Q1, 2 MNQ | 47 % / 61 % / 39 % | 26 % / 34 % / 66 % |
| Supertrend 10-3, 1 MNQ | 43 % / 45 % / 55 % | 29 % / 31 % / 69 % |
| C inverse, 1 MNQ | 44 % / 50 % / 50 % | 28 % / 31 % / 69 % |
| K1, Agressif | 18 % / 48 % / 51 % | 11 % / 24 % / 75 % |
| K1, 400 $ fixe | 40 % / 47 % / 53 % | 24 % / 27 % / 73 % |
| K2, Agressif | 21 % / 54 % / 46 % | 14 % / 30 % / 70 % |
| K2, 400 $ fixe | 38 % / 48 % / 52 % | 26 % / 31 % / 69 % |
| K3, Agressif | 19 % / 54 % / 45 % | 10 % / 25 % / 74 % |
| K3, 400 $ fixe | 43 % / 53 % / 47 % | 24 % / 28 % / 72 % |
| K4, Agressif | 18 % / 48 % / 51 % | 12 % / 29 % / 70 % |
| K4, 400 $ fixe | 40 % / 49 % / 51 % | 26 % / 30 % / 70 % |
| K5, Agressif | 21 % / 61 % / 38 % | 11 % / 28 % / 71 % |
| K5, 400 $ fixe | 41 % / 51 % / 49 % | 25 % / 30 % / 70 % |

Marge d'incertitude à 95 % (l'histoire entière est retirée par blocs, 400 fois) :

| Stratégie | 3 mois | Total | Perdu |
|---|---|---|---|
| Zone + Q1, Supertrend en secours, 1 MNQ | 33 % à 52 % | 58 % à 77 % | 23 % à 42 % |
| Zone + C2 + Q1, 1 MNQ | 10 % à 27 % | 65 % à 90 % | 9 % à 34 % |
| Zone + Q1, C inverse en secours, 1 MNQ | 29 % à 47 % | 58 % à 78 % | 22 % à 42 % |
| Supertrend 10-3, 1 MNQ | 35 % à 50 % | 37 % à 52 % | 48 % à 63 % |
| C inverse, 1 MNQ | 37 % à 52 % | 41 % à 58 % | 42 % à 59 % |
| K1, Agressif | 12 % à 25 % | 34 % à 64 % | 36 % à 66 % |
| K2, Agressif | 16 % à 29 % | 39 % à 67 % | 32 % à 60 % |
| K3, Agressif | 13 % à 26 % | 38 % à 69 % | 30 % à 62 % |
| K4, Agressif | 14 % à 25 % | 35 % à 61 % | 38 % à 64 % |
| K5, Agressif | 15 % à 28 % | 44 % à 71 % | 28 % à 54 % |
| K1, 400 $ fixe | 32 % à 49 % | 38 % à 58 % | 42 % à 62 % |
| K2, 400 $ fixe | 29 % à 48 % | 38 % à 59 % | 41 % à 62 % |
| K3, 400 $ fixe | 34 % à 52 % | 42 % à 63 % | 37 % à 58 % |
| K4, 400 $ fixe | 31 % à 49 % | 38 % à 59 % | 41 % à 62 % |
| K5, 400 $ fixe | 33 % à 51 % | 42 % à 61 % | 39 % à 58 % |

Règles des firmes notées dans le projet, **à confirmer auprès de chacune**, profil Agressif :

| Règle | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| Bulenox option 2 | 5 % / 5 % / 5 % ; 13 séances | 7 % / 7 % / 2 % ; 10 séances | 5 % / 5 % / 2 % ; 13 séances | 6 % / 6 % / 2 % ; 10 séances | 6 % / 6 % / 2 % ; 11 séances |
| Bulenox option 1 | 2 % / 2 % / 5 % | 4 % / 4 % / 4 % | 3 % / 3 % / 2 % | 3 % / 3 % / 2 % | 3 % / 3 % / 3 % |
| Apex Legacy | 13 % / 45 % / 54 % ; 105 séances | 16 % / 50 % / 49 % ; 100 séances | 14 % / 51 % / 48 % ; 110 séances | 12 % / 44 % / 55 % ; 114 séances | 14 % / 56 % / 42 % ; 113 séances |
| Compte à 2 000 $, régularité 50 % | 11 % / 39 % / 60 % ; 104 séances | 10 % / 43 % / 55 % ; 122 séances | 12 % / 45 % / 53 % ; 116 séances | 7 % / 36 % / 62 % ; 135 séances | 10 % / 51 % / 46 % ; 136 séances |
| Compte à 2 000 $, régularité 40 % | 9 % / 37 % / 61 % ; 122 séances | 6 % / 40 % / 56 % ; 147 séances | 9 % / 42 % / 54 % ; 134 séances | 5 % / 33 % / 62 % ; 161 séances | 8 % / 49 % / 47 % ; 154 séances |

Les mêmes règles à la taille rapide : 400 $ de risque fixe pour les candidates, 1 ou 2 MNQ pour les stratégies existantes (`lectures/firmes.py`). Bulenox : 30 jours civils, soit 21 séances.

| Stratégie | Référence | Bulenox option 2 | Bulenox option 1 | Apex Legacy | Compte à 2 000 $, régularité 50 % | Compte à 2 000 $, régularité 40 % |
|---|---|---|---|---|---|---|
| Zone + Q1, Supertrend en secours, 1 MNQ | 41 % / 70 % / 30 % | 9 % / 9 % / 3 % | 9 % / 9 % / 7 % | 39 % / 59 % / 41 % | 34 % / 57 % / 43 % | 27 % / 54 % / 46 % |
| Zone + C2 + Q1, 1 MNQ | 17 % / 81 % / 19 % | 3 % / 3 % / 0 % | 3 % / 3 % / 1 % | 17 % / 74 % / 26 % | 15 % / 70 % / 30 % | 11 % / 69 % / 31 % |
| Zone + Q1, Supertrend en secours, 2 MNQ | 57 % / 58 % / 42 % | 36 % / 36 % / 23 % | 32 % / 32 % / 38 % | 44 % / 45 % / 55 % | 37 % / 40 % / 60 % | 28 % / 37 % / 63 % |
| Zone + C2 + Q1, 2 MNQ | 47 % / 61 % / 39 % | 17 % / 17 % / 7 % | 16 % / 16 % / 14 % | 43 % / 52 % / 48 % | 34 % / 48 % / 52 % | 25 % / 46 % / 54 % |
| Zone + Q1, C inverse en secours, 1 MNQ | 37 % / 69 % / 31 % | 8 % / 8 % / 3 % | 8 % / 8 % / 5 % | 35 % / 59 % / 41 % | 30 % / 56 % / 44 % | 24 % / 54 % / 45 % |
| Supertrend 10-3, 1 MNQ | 43 % / 45 % / 55 % | 21 % / 21 % / 27 % | 21 % / 21 % / 35 % | 39 % / 40 % / 60 % | 35 % / 36 % / 64 % | 32 % / 34 % / 66 % |
| C inverse, 1 MNQ | 44 % / 50 % / 50 % | 18 % / 18 % / 19 % | 18 % / 18 % / 25 % | 40 % / 44 % / 56 % | 37 % / 40 % / 60 % | 34 % / 38 % / 62 % |
| K1, 400 $ fixe | 39 % / 47 % / 53 % | 14 % / 14 % / 17 % | 14 % / 14 % / 22 % | 36 % / 41 % / 59 % | 34 % / 39 % / 61 % | 31 % / 37 % / 63 % |
| K2, 400 $ fixe | 38 % / 48 % / 52 % | 12 % / 12 % / 12 % | 12 % / 12 % / 22 % | 33 % / 39 % / 61 % | 27 % / 35 % / 65 % | 20 % / 31 % / 69 % |
| K3, 400 $ fixe | 43 % / 53 % / 47 % | 14 % / 14 % / 14 % | 13 % / 13 % / 18 % | 40 % / 47 % / 53 % | 36 % / 43 % / 57 % | 32 % / 41 % / 59 % |
| K4, 400 $ fixe | 40 % / 49 % / 51 % | 14 % / 14 % / 10 % | 14 % / 14 % / 17 % | 37 % / 41 % / 59 % | 31 % / 38 % / 62 % | 25 % / 35 % / 65 % |
| K5, 400 $ fixe | 42 % / 52 % / 48 % | 12 % / 12 % / 13 % | 12 % / 12 % / 20 % | 39 % / 45 % / 55 % | 34 % / 40 % / 60 % | 31 % / 39 % / 61 % |

Le compte financé à la même taille (`lectures/finance_rapide.py`), contrat Bulenox Master sans la fermeture pour inactivité :

| Stratégie | Perdu en 3 mois | Perdu en 1 an | Au moins un retrait | Trois retraits |
|---|---|---|---|---|
| K1, 400 $ fixe | 52 % | 77 % | 39 % | 20 % |
| K2, 400 $ fixe | 47 % | 74 % | 34 % | 11 % |
| K3, 400 $ fixe | 46 % | 68 % | 44 % | 26 % |
| K4, 400 $ fixe | 47 % | 73 % | 38 % | 16 % |
| K5, 400 $ fixe | 46 % | 71 % | 44 % | 23 % |
| Zone + Q1, Supertrend en secours, 1 MNQ | 19 % | 44 % | 62 % | 42 % |
| Zone + C2 + Q1, 1 MNQ | 3 % | 20 % | 76 % | 33 % |
| Zone + Q1, Supertrend en secours, 2 MNQ | 57 % | 68 % | 38 % | 23 % |
| Zone + C2 + Q1, 2 MNQ | 32 % | 56 % | 50 % | 25 % |
| Zone + Q1, C inverse en secours, 1 MNQ | 17 % | 42 % | 62 % | 37 % |
| Supertrend 10-3, 1 MNQ | 66 % | 82 % | 35 % | 16 % |
| C inverse, 1 MNQ | 56 % | 76 % | 39 % | 21 % |

La règle de référence est générique : aucun des deux comptes documentés dans le projet ne la suit exactement. Bulenox s'arrête à 30 jours ; Apex Legacy suit le plancher en direct et interdit les robots.

Stratégies existantes, mêmes tirages. Elles ont été choisies après avoir vu ces séances : leurs chiffres sont flattés.

| Stratégie | 3 mois / total / perdu | Vrais départs | Semaines | Mois | Sharpe |
|---|---|---|---|---|---|
| Zone + C2 + Q1, 1 MNQ | 17 % / 81 % / 19 % ; 119 séances | 14 % / 74 % / 25 % ; 124 séances | 45 % | 62 % | 1,26 |
| Zone + C2 + Q1, 2 MNQ | 47 % / 61 % / 39 % ; 38 séances | 40 % / 54 % / 45 % ; 38 séances |  |  |  |
| Zone + Q1, Supertrend en secours, 1 MNQ | 41 % / 70 % / 30 % ; 55 séances | 36 % / 61 % / 38 % ; 53 séances | 53 % | 69 % | 1,43 |
| Zone + Q1, Supertrend en secours, 2 MNQ | 57 % / 58 % / 42 % ; 16 séances | 55 % / 57 % / 43 % ; 16 séances |  |  |  |
| Zone + Q1, C inverse en secours, 1 MNQ | 37 % / 69 % / 31 % ; 60 séances | 31 % / 65 % / 34 % ; 68 séances | 53 % | 67 % | 1,32 |
| Supertrend 10-3, 1 MNQ | 43 % / 45 % / 55 % ; 22 séances | 41 % / 44 % / 56 % ; 23 séances | 54 % | 54 % | 0,77 |
| C inverse, 1 MNQ | 44 % / 50 % / 50 % ; 28 séances | 39 % / 47 % / 53 % ; 30 séances | 54 % | 54 % | 1,01 |

## 4. Frais, retard, taille

| t sur 2014-2026 | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| 3 $ l'aller-retour | 2,28 | 2,94 | 2,56 | 2,54 | 3,95 |
| 6 $ | 1,01 | 2,29 | 1,21 | 1,85 | 3,46 |
| 9 $ | -0,26 | 1,66 | -0,14 | 1,17 | 2,96 |
| 1 minute de retard | 2,13 | 2,81 | 2,47 | 2,47 | 3,68 |
| 5 minutes de retard | 2,04 | 2,72 | 2,45 | 1,77 | 3,63 |
| 6 $ et 1 minute | 0,86 | 2,18 | 1,13 | 1,78 | 3,18 |

| Sharpe selon le risque par séance, sans arrêt du jour | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| 100 $ | 0,22 | 0,79 | 0,42 | 0,22 | 0,22 |
| 150 $ | 0,46 | 0,64 | 0,50 | 0,64 | 0,68 |
| 200 $ | 0,32 | 0,80 | 0,67 | 0,47 | 0,95 |
| 250 $ | 0,62 | 0,74 | 0,68 | 0,65 | 1,06 |
| 300 $ | 0,75 | 0,73 | 0,88 | 0,54 | 0,93 |
| 400 $ | 0,87 | 0,67 | 1,05 | 0,69 | 0,91 |
| 500 $ | 0,79 | 0,83 | 0,96 | 0,63 | 1,11 |

Avec l'arrêt du jour à 1 000 $ des simulations de challenge : Sharpe ; semaines gagnantes ; mois gagnants.

| Risque par séance | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| 100 $ | 0,22 ; 22 % ; 29 % | 0,79 ; 20 % ; 31 % | 0,42 ; 19 % ; 25 % | 0,22 ; 16 % ; 24 % | 0,22 ; 14 % ; 24 % |
| 150 $ | 0,46 ; 32 % ; 40 % | 0,59 ; 29 % ; 41 % | 0,50 ; 29 % ; 39 % | 0,64 ; 28 % ; 40 % | 0,65 ; 26 % ; 42 % |
| 200 $ | 0,32 ; 38 % ; 49 % | 0,78 ; 39 % ; 53 % | 0,68 ; 36 % ; 45 % | 0,48 ; 35 % ; 47 % | 0,87 ; 36 % ; 50 % |
| 250 $ | 0,60 ; 47 % ; 59 % | 0,72 ; 44 % ; 56 % | 0,67 ; 43 % ; 54 % | 0,60 ; 40 % ; 48 % | 0,97 ; 43 % ; 54 % |
| 300 $ | 0,74 ; 49 % ; 62 % | 0,73 ; 46 % ; 56 % | 0,86 ; 48 % ; 58 % | 0,52 ; 45 % ; 57 % | 0,91 ; 50 % ; 57 % |
| 400 $ | 0,81 ; 54 % ; 61 % | 0,58 ; 51 % ; 58 % | 1,03 ; 53 % ; 63 % | 0,68 ; 49 % ; 58 % | 0,93 ; 53 % ; 58 % |
| 500 $ | 0,73 ; 54 % ; 61 % | 0,70 ; 53 % ; 58 % | 0,93 ; 55 % ; 65 % | 0,63 ; 50 % ; 57 % | 0,81 ; 54 % ; 59 % |

En fractions de contrat, K1 aurait un Sharpe de 0,88 et K3 de 0,95. Le contrat entier coûte cher aux candidates qui mélangent plusieurs idées.

## 5. Confiance statistique

|  | K1 | K2 | K3 | K4 | K5 |
|---|---|---|---|---|---|
| t | 2,28 | 2,94 | 2,56 | 2,54 | 3,95 |
| p corrigé, cinq candidates | 0,0084 | 0,0028 | 0,0068 | 0,0068 | 0,0002 |
| Faux marchés aussi bons, sur 200 | 1 | 1 | 0 | 1 | 0 |
| Meilleur t des faux marchés | 3,75 | 3,37 | 1,57 | 2,58 | 2,11 |
| Mêmes positions sur d'autres séances : p | 0,0085 | 0,0003 | 0,0027 | 0,0043 | 0,0001 |
| Sharpe dégonflé, 5 essais | 84,7 % | 93,3 % | 89,6 % | 87,8 % | 99,7 % |
| Sharpe dégonflé, 373 lectures | 22,3 % | 36,5 % | 29,6 % | 25,1 % | 80,9 % |
| Sharpe dégonflé, 29,5 millions d'essais du projet | 0,0 % | 0,1 % | 0,1 % | 0,0 % | 4,0 % |
| Sharpe depuis 2019, intervalle à 95 % | 0,11 à 1,32 | 0,20 à 1,41 | 0,05 à 1,25 | 0,07 à 1,16 | 0,10 à 1,31 |
| Séances neuves pour confirmer, à cette force | 3 100 | 2 300 | 4 000 | 3 900 | 3 200 |

Ce que les trois stratégies existantes n'expliquent pas dans le gain de K5 : 10,7 $ par séance (t 2,76) sur 2014-2026, mais 2,8 $ (t 0,42) depuis 2023.

## 6. Les idées

t de la position moyenne de toutes les variantes, frais compris. M2 est le signal de K5.

| Idée | 2014-2018 | 2019-2022 | 2023-2026 | 2014-2026 | p corrigé |
|---|---|---|---|---|---|
| Modèle enrichi (M2) | 3,76 | 2,14 | 1,27 | 4,28 | 0,001 |
| Zone de bruit (F1) | 1,92 | 2,17 | 1,79 | 3,37 | 0,007 |
| Modèle appris (M) | 2,10 | 1,62 | 1,59 | 3,07 | 0,014 |
| Tendance autour du VWAP (F4) | 1,07 | 3,05 | -0,18 | 2,20 | 0,162 |
| Nuit (F12) | 0,81 | 0,71 | 1,83 | 1,93 | 0,284 |
| Cassure de l'ouverture (F2) | -0,21 | 1,72 | 0,66 | 1,17 | 0,751 |
| Niveaux de la nuit (F14) | -0,22 | 2,09 | 0,26 | 1,09 | 0,792 |
| Repli dans la tendance (F6) | -0,32 | 1,28 | 0,74 | 0,93 | 0,864 |
| Compression puis expansion (F9) | -1,05 | 1,38 | 1,37 | 0,82 | 0,889 |
| Momentum temporel (F3) | 0,61 | 1,00 | -1,05 | 0,34 | 0,984 |
| Cassure des extrêmes récents (F5) | 0,69 | -1,14 | 0,78 | 0,30 | 0,984 |
| Force relative NQ contre ES (F16) | 0,56 | 0,44 | -0,66 | 0,27 | 0,984 |
| Calendrier (F11) | 0,09 | 0,09 | 0,21 | 0,22 | 0,984 |
| Fausse cassure (F8) | 0,82 | -0,33 | -3,83 | -1,37 | 1,000 |
| Fin de séance (F10) | -1,82 | -1,06 | -1,31 | -2,41 | 1,000 |
| Séance européenne (F13) | -3,21 | -1,88 | 0,70 | -2,60 | 1,000 |
| Retour à la moyenne (F7) | -3,96 | -4,91 | -1,23 | -5,97 | 1,000 |
| L'ES en avance sur le NQ (F15) | -7,08 | -4,73 | -2,14 | -8,17 | 1,000 |

## 7. Limites

- Tout le passé avait déjà servi dans ce projet. Les gains de la zone de 2019 à 2026 étaient connus, et K5 utilise la zone : sa validation n'est pas aveugle.
- K5 vient d'un second tour de recherche, fait sur 2011-2018 seulement après la faiblesse des quatre premières. Elle est comptée dans les corrections.
- Le premier calcul du contrôle 2023-2026 a été interrompu avant tout résultat, puis relancé sur le même code gelé (`registre/periodes.jsonl`).
- Le flux d'ordres n'a pas été testé : 131 séances seulement, et aucun carnet profond.
- Le glissement est une hypothèse : 1 tick par ordre. Aucun ordre réel n'a été passé.
- Les règles des firmes viennent des notes du projet. Elles changent souvent.
- Erreur corrigée le 27 décembre : le simulateur jouait le profil Prudent et les contrôles à risque fixe à 100 $ au lieu du risque prévu. Les fichiers `challenge_K*.json` publiés avant cette correction sont faux sur ces deux points. Les profils Équilibré et Agressif n'ont pas changé. Le contrôle est dans `tests/test_challenge.py`.
- Trois points corrigés le 27 décembre au soir, après une relecture du code. (1) Le pur hasard récupérait ses frais sur les séances retournées : ses réussites étaient trop hautes, en moyenne 34 % au lieu de 30 % au total. (2) Dans une minute très violente, la limite du jour de Bulenox était lue après le plancher et la cible : l'effet mesuré est d'au plus 0,2 point sur un taux. (3) Le gel ne couvrait ni les deux repères ni le calcul du t : `gel_suivi.json` les ajoute, avant la première séance du test futur.
- La sortie de la zone au VWAP n'a pas d'effet quand le prix est entre la limite et le VWAP : les résultats mesurent la règle jouée, pas la règle écrite. Le code reste gelé ; voir `ERRATUM_1.md`.

## 8. La suite

Les séances à partir du 28 décembre 2026 sont le seul vrai test indépendant. Le plan et ses seuils sont dans `TEST_FUTUR.md`.
