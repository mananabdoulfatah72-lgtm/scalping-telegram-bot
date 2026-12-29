# Lectures possibles en double, et choix faits

1. `numero` : essais 81 à 469, dans l'ordre du tableau.
2. Prix (version 2) : minutes T à T+5, bornes comprises.
3. « Première minute cotée à partir de 3 h 15 » : pas de limite de 5 minutes, mais avant E0 (en été, 21 h 15 UTC tombe dans la pause du CME).
4. « La passe de référence a (12 jours) n'a pas été mise en ligne avant b » : publication D+12 de a, strictement avant la publication utilisée de b (D+9 pour les partiels).
5. Passe absente pour un signal partiel : b jugée sur D+9 (limite 9 h), a sur D+12.
6. Heure inconnue après le 01/09/2018 : passe absente (aucun cas). Avant : heure prudente même si une heure existait (aucun cas).
7. E0 : premier multiple de 5 >= publication + 5 min.
8. z : « 60 séances précédentes » = séances des fichiers météo (demi-séances comprises) ; « présente » = révision calculable et ordre respecté. Rien avant le 04/01/2017 (premier jour des fichiers, le protocole dit 3 janvier).
9. Mouvement habituel (version 2) : fenêtre seulement si la révision du signal existe (passes présentes, ordre, 8 ou 6 jours) ; z non requis (les 36 premières révisions comptent).
10. Séance sans mouvement habituel (moins de 20 variations) : non jouée.
11. Sortie voulue <= entrée voulue, ou minute de sortie <= minute d'entrée : pas de trade, ni variation.
12. « Passes d'accord » : signe de la révision brute de chaque passe composante (pas de son z), composante calculable avec la même règle d'ordre.
13. « Sur correction » : sens = signe de z (suite), noté « direct ». Exécution cherchée dans [E0, E0+120). Sortie comptée depuis la minute d'exécution ; unité = fenêtre E0 -> sortie, délai 0.
14. « Sur correction », prix CFD : entrée = L + position x demi-écart à l'ouverture de la minute d'exécution.
15. Gain au CFD : écart acheteur-vendeur seul, sans les 25 $, divisé par le mouvement habituel. « acheteur » = colonnes 0-3 (bid), « vendeur » = 4-7 (ask).
16. `brut`, `net`... : moyennes par trade, en mouvements habituels. `taux_reussite` et `facteur_profit` : sur le net NG.
17. `positions.csv.gz` : `seance` = date D ; `prix` = milieu à l'entrée (L pour la correction).
18. Demi-séances : 3 juillet présent dans les jours, 24 décembre, lendemain de Thanksgiving. Aucun jour ouvert en Bourse et férié au CME retenu.
19. `restes` : pente avec constante, toutes séances pleines avec z et mouvement habituel, les 8 signaux.
