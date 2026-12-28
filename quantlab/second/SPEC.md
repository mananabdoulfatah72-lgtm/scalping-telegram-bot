# Spécification du modèle économique d'un compte d'évaluation (aucun prix réel)

But : simuler des années de tentatives chez une firme, avec un avantage de trading **choisi** (inventé), et compter les réussites, les retraits et les coûts.
Montants en dollars. Le solde est compté à partir de 0 (gain depuis l'ouverture du compte). Un mois = 21 séances. Une année = 252 séances.

## 1. Le trade
- Risque R dollars. Marche au hasard x, départ x = 0, pas de ±1, un pas vaut R/8 dollars. Le trade s'arrête à x = −8 (perte R) ou x = +8k (gain k·R).
- Probabilité q d'un pas vers le haut : résoudre exactement P(atteindre +8k avant −8) = `chance` (ruine du joueur). Si chance = 1/(1+k), alors q = 1/2.
- Frais = frais_r × R, retirés du solde à l'entrée du trade.

## 2. La séance (au plus `trades` trades l'un après l'autre)
Entrées : solde, plancher, pic, solde du matin. Pour chaque trade : base = solde − frais. À chaque position x de la marche, **y compris x = 0**, valeur = base + x·R/8, puis dans cet ordre :
1. si perte de type INTRA et valeur > pic : pic = valeur, plancher = max(plancher, min(pic − D, arret)) ;
2. si valeur ≤ plancher : compte perdu ;
3. si valeur − solde du matin ≤ −limite_jour : la journée s'arrête, solde = solde du matin − limite_jour (pause, pas d'échec) ;
4. si x est à une borne : fin du trade, solde = valeur.
En évaluation seulement : si solde ≥ objectif après un trade, plus de trade ce jour-là.

## 3. L'évaluation
- Départ : solde 0, pic 0, pic du soir 0, plancher −D, meilleur jour 0.
- Après chaque séance : meilleur jour = max(meilleur jour, solde − solde du matin) ; pic du soir = max(pic du soir, solde) ; si type SOIR : plancher = max(plancher, min(pic du soir − D, arret)). Type STATIQUE : le plancher ne bouge jamais.
- Réussie si solde ≥ objectif ET numéro de séance ≥ jours_min ET meilleur jour ≤ meilleur_jour × solde. Sinon échouée si numéro de séance ≥ delai. Compte perdu = échouée.

## 4. Le compte financé (repart de solde 0, plancher −F, avec les règles f_…)
- Mêmes séances, sans objectif. Depuis le dernier retrait on suit : `base` = solde juste après ce retrait (0 au début), meilleur jour, nombre de jours gagnants (gain du jour ≥ f_gain_jour et > 0).
- Après chaque séance : mettre à jour meilleur jour, jours gagnants, pic du soir, puis le plancher si f_type = SOIR.
- Retrait possible si jours gagnants ≥ f_jours ET solde ≥ f_seuil ET meilleur jour ≤ f_meilleur_jour × (solde − base).
- Montant = min(plafond du n-ième retrait, f_part_retirable × solde, solde − f_tampon, solde − nouveau_plancher − garde × F), avec nouveau_plancher = max(plancher, f_plancher_apres).
- Si montant ≥ f_retrait_min et > 0 : solde −= montant ; plancher = nouveau_plancher ; la personne reçoit part × montant ; remise à zéro du cycle (base = solde, jours gagnants = 0, meilleur jour = 0) ; pic = max(pic, solde).
- Le compte s'arrête s'il est perdu, si le nombre de retraits atteint f_nombre_max, ou à la fin de l'année.

## 5. L'année (252 séances, un seul compte à la fois)
- Répéter : payer `prix` (première tentative) ou `prix_suivant` (les autres) ; jouer l'évaluation ; coût mensuel = mensuel × partie entière((séances de la tentative, coupées à la fin de l'année, − 1)/21). Si la fin de l'année est atteinte pendant l'évaluation : la tentative est comptée et payée, mais pas réussie.
- Si réussie avant la fin : payer `activation`, jouer le compte financé jusqu'à sa fin ou la fin de l'année, puis recommencer une évaluation.

## 6. Offres d'essai (fictives, seulement pour comparer deux programmes)
INF = pas de règle. R = risque × D en évaluation, f_risque × F en compte financé.

| champ | O1 | O2 | O3 | O4 | O5 |
|---|---|---|---|---|---|
| prix / prix_suivant / mensuel | 49/49/49 | 127/80/0 | 209/209/0 | 175/78/0 | 280/280/0 |
| objectif / D / type | 3000/2000/SOIR | 3000/2000/SOIR | 3000/2000/SOIR | 3000/2500/SOIR | 2000/1000/STATIQUE |
| arret | 0 | 100 | INF | 100 | INF |
| limite_jour | INF | INF | INF | 1100 | INF |
| jours_min / meilleur_jour / delai | 2/0.55/INF | 0/0.40/INF | 2/0.50/INF | 0/1/21 | 0/1/INF |
| activation | 149 | 0 | 0 | 148 | 0 |
| F / f_type / f_arret | 2000/SOIR/0 | 2000/SOIR/100 | 2000/INTRA/100 | 2500/SOIR/100 | 1000/STATIQUE/INF |
| f_limite_jour | INF | INF | INF | INF | INF |
| f_tampon / f_seuil | 0/0 | 0/0 | 2100/2600 | 2600/3600 | 0/250 |
| f_jours / f_gain_jour / f_meilleur_jour | 5/150/INF | 5/150/INF | 0/0/INF | 10/0/0.40 | 0/0/INF |
| f_part_retirable / f_retrait_min | 0.5/125 | 0.5/0 | 1/500 | 1/1000 | 1/250 |
| plafonds 1, 2, 3, suite | 2000 partout | 2000 partout | INF | 1500,1500,1500,INF | INF |
| f_plancher_apres / f_nombre_max | 0/INF | −INF/INF | −INF/INF | −INF/INF | −INF/INF |
| part | 0.90 | 0.90 | 0.90 | 0.90 | 0.80 |

Méthodes d'essai (garde = 0.5 partout) :
| | k | chance | frais_r | trades | risque | f_risque |
|---|---|---|---|---|---|---|
| M1 | 1 | 0.50 | 0.02 | 1 | 0.10 | 0.10 |
| M2 | 1 | 0.55 | 0.02 | 1 | 0.15 | 0.10 |
| M3 | 2 | 0.38 | 0.02 | 2 | 0.20 | 0.15 |

## 7. Sortie demandée
Fichier CSV, une ligne par couple offre × méthode (15 lignes), colonnes exactes :
`offre,methode,n,tentatives,reussites,comptes_payes,retraits,verse,cout,p_un_retrait,seances`
(moyennes par année simulée ; `comptes_payes` = comptes financés ayant versé au moins une fois ; `p_un_retrait` = part des années avec au moins un retrait ; `seances` = numéro moyen de la séance du premier retrait parmi les années qui en ont un). n = au moins 20 000 années par ligne.
