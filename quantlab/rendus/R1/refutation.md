# R1. Réfutation des 12 hypothèses
Calculs théoriques seulement. Aucun prix ni rendement lu (seuls les en-têtes et les heures des fichiers).

## Bilan
- Première vague : LAB-01, LAB-02, LAB-06.
- Réserve : LAB-04, LAB-05, LAB-10.
- Abandon : LAB-03, 07, 08, 09, 11, 12.
- « Première vague » veut dire : peu cher et instructif. Pas « chance de conclure élevée ».

## Le fait central
Un test t ≥ 3 donne en moyenne t = Sharpe annuel × racine(années). Le nombre de trades n'y change rien.
| Sharpe net | 6,3 ans | 10,75 ans | 23,8 ans | années pour 80 % |
|---|---|---|---|---|
| 0,5 | 4 % | 9 % | 29 % | 59 |
| 1,0 | 31 % | 61 % | 97 % | 14,7 |
| 1,5 | 78 % | 97 % | 100 % | 6,6 |
La cible « Sharpe ≥ 0,5 » ne peut être tranchée par aucune des 12 fiches. Un échec ne prouvera pas l'absence d'effet.

## Trois recalculs (et plus)
Formule : t = (effet − frais) / bruit × racine(n). Puissance = Φ(t − 3).
1. LAB-01, 6 marchés : (28,4 − 4,25)/127,3 × √595 = 4,63 ; puissance 95 %. Demi-effet : 1,91 ; 14 %. **Conforme.**
2. LAB-05 : 0,98/√252 × 77,4 = 4,78 pb ; t = 3,21 ; 58 %. **Conforme**, mais suppose 10,75 ans hors échantillon. Avec 9 ans : 2,94 ; 48 % (demi : 6 %).
3. LAB-06 ZB 2016-2026 : le fichier donne 2,69 ; 38 %. Arithmétique juste, entrées fausses (voir ci-dessous). Avec bruit de séance 53,2 pb et durée 11,5 : t = 2,19 ; 21 %. Avec frais de couts.json (6,38 pb) : 1,56 ; 7 %.
4. LAB-01, règle écrite (NG inclus, HO sans frais connus, 7 marchés) : frais 7,8 pb. Publié : t 3,95 ; 83 %. Demi : t 1,23 ; **4 %** (et non 14 %).

## Erreurs trouvées dans les fichiers
1. **LAB-01, puissance.json** : la règle porte sur 8 marchés (avec NG et HO). Les lignes calculent 6 marchés sans NG, ou 10 avec ZC, ZS, ZW. Aucune ne correspond. HO n'est pas dans couts.json.
2. **LAB-01 et LAB-04, données** : les fonds 5 minutes vont de 9 h 30 à 15 h 55 (vérifié sur UNG et SPY). Signal à 8 h et entrée à 9 h sont impossibles dessus. Le contrôle « 4 fonds avant 2024 » teste donc une autre règle.
3. **LAB-01** : les 2 715 séances de fonds recouvrent les 595 des futures. Seules environ 2 100 sont neuves. « Bruit identique » avec 4 fonds n'est pas justifié.
4. **LAB-01, compte** : « sur micros » est faux pour RB, PL (et HO). Un RB bouge d'environ 2 000 $ par séance, un PL d'environ 1 000 $ (montants arrondis).
5. **LAB-06** : bruit pris sur la journée (63,3 et 33,9 pb) alors que la règle tient la séance (53,2 et 25,3 pb).
6. **LAB-06** : durée 15,5 pour ZB. C'est l'ordre de TLT. Le contrat ZB est plutôt vers 11 à 12 (connaissance générale, à vérifier).
7. **LAB-06** : frais à 1 tick (3,43 et 1,96 pb) contre la règle « 2 ticks » de couts.json (6,38 et 3,44 pb).
8. **LAB-06, 2003-2026** : ZB à l'heure ne commence qu'en 2024. On ne peut tester que clôture à clôture. Et 2003-2024 est la période de l'étude : seules environ 24 fins de mois sont neuves.
9. **LAB-05** : « Aucune idée n'utilise les actions » est faux. Voir « Largeur des dix plus grosses valeurs » et « Actions technologiques au meilleur élan ».
10. **LAB-08** : « les 14 essais réagissaient après » est contredit par « Nuit avant l'emploi et l'ISM » et « Veille de la Fed ».
11. **LAB-02** : la puissance suppose une position par séance. La règle n'en prend que quelques centaines. Le seuil en Sharpe reste 1,53, mais un Sharpe élevé est moins plausible avec peu de trades.
12. **LAB-07 à 12** : aucune ligne de puissance pour 07, 08, 09, 10, 11, 12. LAB-10 : 540 rapports, Sharpe récent 0,5, puissance 9 %.

## Règles d'arrêt trop dures ou trop molles
- « t brut < 2 : arrêt » tue un demi-effet réel de LAB-01 dans 24 % des cas (t brut attendu 2,72).
- LAB-08 : « 55 fois sur 100 » est atteint par pile ou face dans 12 % des cas (n = 160).
- « Même signe sur 4 fonds » ou « sur l'éther » : marchés liés, contrôle faible.

## (a) Le seuil t ≥ 3
- Pour 12 tests seuls, t ≥ 3 est plus strict que Bonferroni 5 % (2,64). Risque global : 1,6 %.
- Pour un programme sans fin, un seuil fixe ne borne rien : 453 essais × 0,135 % = 0,6 faux succès attendu.
- Règle proposée : **le k-ième test jamais lancé passe si p unilatéral ≤ 0,05 / (k × (k + 1)), avec t au moins égal à 2,5.** La somme reste sous 5 % pour toujours.
- Seuils : k = 1 et 2 : 2,5 ; k = 3 : 2,64 ; k = 5 : 2,93 ; k = 6 : 3,04 ; k = 12 : 3,41.
- k ne repart jamais à zéro. Toute variante, tout nouveau seuil, tout sous-échantillon compte.
- Ordre : d'abord (probabilité × puissance / coût) le plus haut. Proposé : LAB-01, LAB-06, LAB-02, puis LAB-10, 05, 04.
- Arrêt rapide séparé : t brut < 1. Il ne sert qu'à abandonner. Un passage demande ensuite un suivi prospectif.

## (b) Paris qui se ressemblent
- LAB-04 et LAB-11 : un seul pari (la météo fait la demande de gaz).
- LAB-06 et LAB-12 : un seul pari (flux datés sur les taux ; des adjudications tombent en fin de mois).
- LAB-09 et les machines d'élan de clôture : même pari, déjà joué.
- LAB-02 et LAB-03 : informations différentes, mais même marché et même bruit. Les compter comme liés.
- LAB-04, 10, 11 partagent le gaz : ne pas cumuler leurs résultats comme des preuves indépendantes.

## (c) Erreur de méthode la plus probable
Prendre un effet publié (autre fenêtre, autre époque, autre pondération, prix officiels), l'appliquer à une règle différente, puis calculer la puissance sur ce chiffre. « La moitié » reste optimiste. LAB-01 (entrée retardée), LAB-06 (jour contre séance) et LAB-10 (jour contre fenêtre) sont dans ce cas. Remède : écrire pour chaque fiche la fenêtre exacte de l'étude, et exiger que la règle soit la même.
Deuxième risque : les horodatages (ouverture, roulement, heure de publication, données révisées).

## Sources et limites
- Étude de LAB-01 : page www.cicfconf.org non joignable (hôte hors réseau autorisé). Une recherche n'a pas confirmé 0,284 %, 3,54 ni la pondération. Résumé tiers lu en extrait : https://www.cxoadvisory.com/?p=28354 (il dit l'effet bien plus faible sur futures que sur actions, sans chiffre matières premières). Si la pondération n'est pas 1 $ acheté et 1 $ vendu, les frais de puissance.py sont faux.
- Étude de LAB-06 (1,19 pb) : non trouvée par une recherche. La nature de ce chiffre (jour entier ou non) est à vérifier.
- Les probabilités sont un jugement, pas un calcul.
