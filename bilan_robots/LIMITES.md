# Supertrend : quelle limite de perte évite de perdre le compte ?

## Règle fixée avant le calcul (24 décembre 2026)

Cette partie a été enregistrée avant de lancer le moindre calcul sur les limites.

**Le compte.** 50 000 $, 1 MNQ. Le compte est perdu quand il tombe 2 500 $ sous son plus haut, mesuré à la minute, gains en
cours compris. Ce plancher s'arrête de monter à 50 100 $.

**Les prix.** Minutes du NQ de janvier 2011 au 22 décembre 2026. Les trades viennent du moteur du robot, sans changement.
Chaque séance est ramenée au prix du 22 décembre 2026, sinon les pertes de 2011 paraîtraient minuscules. Frais : 3 $ par
aller-retour. Quand une limite ferme une position : 1 point de glissement en plus.

**Les limites essayées**, toutes sur 1 MNQ :

- par jour : 200, 300, 400, 500, 600, 800 et 1 000 $ ;
- par trade : 150, 200, 250, 300, 400 et 500 $ (après un stop, pas de nouveau trade avant le prochain retournement) ;
- par semaine : 500, 750, 1 000 et 1 500 $ ;
- par mois : 1 000, 1 500 et 2 000 $ ;
- pause de 5, 10 ou 20 séances après 1 000 $ de baisse depuis le plus haut ;
- ensemble : 250 $ par trade et 500 $ par jour ; 300 $ par jour et 750 $ par semaine ; 400 $ par jour et 1 000 $ par semaine ;
  300 $ par jour et 1 500 $ par mois.

**Le choix.** Sur 2011 à 2022 seulement : la limite qui perd le moins de comptes en 6 mois (126 séances, un départ à chaque
séance), parmi celles qui gardent au moins la moitié du gain annuel du robot sans limite.

**La vérification.** Sur 2023 à 2026, jamais regardées pour choisir. La limite choisie doit perdre moins de comptes que le robot
sans limite, et garder un gain au-dessus de zéro. Sinon elle est refusée.

**Mesurés à part, sans entrer dans le choix :**

- 1 MES à la place de 1 MNQ (mêmes signaux ; prix du S&P connus jusqu'au 25 septembre 2026) ;
- l'arrêt définitif du robot après 1 000, 1 500 ou 2 000 $ de baisse : il sauve le compte, mais il ne trade plus ;
- les mêmes limites sur les 15 derniers mois, déjà vus.

## Résultats (24 décembre 2026)

**Aucune limite n'empêche de perdre le compte.** Sur 2011 à 2022, la meilleure est « 300 $ par jour et 750 $ par semaine » : elle
fait passer les comptes perdus de 76 % à 63 %. Sur 2023 à 2026, elle ne change rien : 78 % contre 77 %. **Elle est refusée**, comme
le prévoyait la règle.

| 1 MNQ | Comptes perdus en 6 mois, 2011-2022 | 2023-2026 | Gain par an, 2011-2022 | 2023-2026 |
|---|---|---|---|---|
| Sans limite | 76 % | 77 % | +6 582 $ | +6 024 $ |
| 200 $ par jour | 68 % | 80 % | +2 579 $ | +1 240 $ |
| 300 $ par jour | 67 % | 76 % | +3 744 $ | +3 429 $ |
| 400 $ par jour (réglage du robot) | 70 % | 74 % | +5 006 $ | +2 233 $ |
| 500 $ par jour | 70 % | 71 % | +5 668 $ | +3 842 $ |
| 250 $ par trade | 70 % | 81 % | +4 390 $ | +3 134 $ |
| 250 $ par trade et 500 $ par jour | 75 % | 84 % | +3 963 $ | +2 459 $ |
| 1 000 $ par semaine | 77 % | 78 % | +5 091 $ | −521 $ |
| 1 500 $ par mois | 75 % | 79 % | +5 321 $ | +2 571 $ |
| 300 $ par jour et 750 $ par semaine | 63 % | 78 % | +4 031 $ | +2 270 $ |
| Pause de 10 séances après −1 000 $ | 60 % | 71 % | +1 352 $ | +953 $ |

Le script donne les 27 limites. Les écarts de quelques points entre deux lignes ne veulent rien dire : 2023 à 2026 ne contient que
huit périodes de six mois séparées. Par année de départ, 300 $ par jour fait mieux que le robot sans limite 8 années sur 16.

**Pourquoi.** Une limite par jour coupe la grosse journée, pas la suite de petites pertes. Elle coupe aussi des journées qui
seraient remontées. Avec 1 seul MNQ, au prix d'aujourd'hui, la pire baisse depuis 2011 est de 17 878 $. Le compte n'en supporte
que 2 500 $.

**1 MES à la place de 1 MNQ** (jusqu'au 25 septembre 2026) : 60 % puis 51 % de comptes perdus, contre 76 % et 82 % au même prix du
marché. Mais il ne gagne presque plus rien depuis 2023 : +190 $ par an.

**L'arrêt définitif** est la seule limite qui sauve toujours le compte dans ce test. Mais le robot finit presque toujours arrêté.

### Ajouté après les premiers résultats

- **L'arrêt qui suit le plancher.** Le robot s'arrête pour de bon quand il ne reste que 500 $ avant le plancher. Avec 300 $ par
  jour en plus : aucun compte perdu, +3 000 $ atteints dans 28 % des cas sur les deux périodes, robot arrêté en six mois dans 79 %
  puis 83 % des cas. Le même robot, avec le sens de chaque trade tiré à pile ou face, atteint +3 000 $ dans 20 % puis 23 % des cas.
- **Le plancher qui ne suit que le solde du soir.** Sans limite : 70 % puis 74 % de comptes perdus. Avec 300 $ par jour : 65 % puis
  73 %. La conclusion ne change pas.
- **Un défaut corrigé.** Le script comptait la minute de 15 h 55, alors que la position est déjà fermée, et un stop de trade
  arrêtait parfois toute la journée. Aucune conclusion ni aucun chiffre du bilan n'a changé.

**Contrôle.** Un second programme, écrit autrement, donne les mêmes gains et les mêmes comptes perdus sur huit limites
(2023 à 2026).

**Ce qui n'est pas compté :** un glissement plus fort que 1 point pendant une annonce, une coupure du robot, les retraits d'argent.

## Dans un challenge de 30 jours, avec un arrêt décidé le soir (ajouté après les premiers résultats)

Certaines firmes ferment le challenge au bout de 30 jours. Et le robot n'a pas de réglage pour s'arrêter près du plancher.
`soir.py` mesure donc une règle qu'on peut appliquer à la main : **le soir, si la marge avant le plancher est plus petite que la
limite du jour plus 200 $, on ne relance plus le robot.** Une journée entière de perte tient ainsi toujours dans la marge.
Un compte réussi s'arrête à 53 050 $, comme avec le réglage « Objectif » du robot.

Un départ à chaque séance de 2011 à 2026 (3 851 départs), plancher recalculé le soir :

| 1 MNQ | 30 jours : réussi | Perdu | Arrêté | Pas fini | Six mois : réussi | Perdu | Arrêté |
|---|---|---|---|---|---|---|---|
| Sans limite | 20 % | 25 % | 0 % | 55 % | 45 % | 55 % | 0 % |
| 300 $ par jour | 12 % | 13 % | 0 % | 74 % | 42 % | 53 % | 0 % |
| 500 $ par jour | 18 % | 18 % | 0 % | 64 % | 47 % | 51 % | 0 % |
| 300 $ par jour, arrêt du soir sous 500 $ | 12 % | 0 % | 21 % | 66 % | 39 % | 0 % | 59 % |
| 500 $ par jour, arrêt du soir sous 700 $ | 18 % | 0 % | 33 % | 49 % | 37 % | 0 % | 63 % |

- **La règle du soir sauve le compte, elle ne rend pas le robot gagnant.** En 30 jours, moins d'un départ sur cinq réussit.
- **Plancher suivi à la minute** : avec 500 $ par jour et l'arrêt sous 700 $, 17 % de réussite en 30 jours et 0,1 % de comptes
  perdus ; 32 % de réussite en six mois.
- **2023 à 2026 seulement**, même réglage, plancher le soir : 15 % de réussite en 30 jours, 29 % en six mois.
- **Départ du 28 septembre 2026**, en vrais dollars, même réglage, plancher le soir : 50 146 $ après 30 jours, donc pas fini.
  Sans délai, les 3 000 $ sont atteints le 5 novembre.
- Ces réglages ont été comparés après avoir vu les deux périodes : ce sont des mesures, pas une preuve pour la suite.
- Le robot ne pose pas de stop chez le courtier : si l'ordinateur, la plateforme ou la connexion s'arrête, aucune limite ne marche.

**Contrôle.** Un second programme, écrit autrement, donne les mêmes parts sur les 862 départs de 2023 à 2026. Le même calcul refait
avec un jour de prix de plus déplace les parts du tableau de 3 points au plus : un écart de cette taille ne veut rien dire.

## Refaire

```bash
bash bilan_robots/refaire.sh <dossier de travail>
bash bilan_robots/limites.sh <le même dossier>
```
