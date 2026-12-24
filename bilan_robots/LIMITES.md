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
