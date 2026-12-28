# Audit du RAPPORT.md (lecture seule, aucun test)

Format : [gravité] ligne ; citation ; défaut ; remplacement.

## Graves
1. [grave] l.842 (+ l.5, 754) « sceller la règle, puis tester » ; la règle « aucune expérience sur prix réels avant accord » n'apparaît nulle part pour LAB-01/02/05/04 (grep « accord » : seuls achats, ordres, 50 actions, modèle, tests scellés). Remplacer : « Lire l'étude, sceller la règle, puis attendre votre accord écrit avant tout test sur des prix réels. » (même chose aux étapes 2 à 4 et en tête).
2. [grave] l.765 « S'il a fondu de moitié : 44 % » (LAB-05) ; puissance2.py l.24 : corrélation supposée 0,0273, moitié 0,0136, alors que la l.764 exige >= 0,022. Le 44 % et le 99 % ne comptent que le seuil t. Avec les deux conditions (erreur type 1/racine(29 400) = 0,0058) : environ 80 % et 8 %. Remplacer : « environ 8 sur 10 ; effet de moitié : moins de 1 sur 10 » (et corriger « le test le plus puissant », l.229).
3. [grave] l.765 « Si l'effet publié existe encore : 99 % » ; le 0,98 publié est après frais ; le calcul part d'un Sharpe de 1,5 avant frais « supposé » par l'auteur (puissance2.py l.24). Remplacer : « Sous mon hypothèse (non publiée) d'un Sharpe de 1,5 avant frais : … ».
4. [grave] l.247 « 0,284 % par jour avant frais, Sharpe 3,54 » ; donné comme acquis et base du 98 %. refutation.md l.66 : page injoignable, chiffres non confirmés ; rendus/F1 : lu en extrait, version McGill (autre lien que cité), « les chiffres varient selon la version », période non trouvée. Ajouter : « chiffres lus dans un extrait, période inconnue, non confirmés par le statisticien ».
5. [grave] l.279, 767, 864 « L'apprentissage automatique ne trouve rien… la famille est close » ; l'étape 0 est une seule régression sur 10 valeurs. Idem « famille close » (LAB-01) et « purges déjà dans le prix » alors que la puissance à demi-effet est faible et que R1 écrit « un échec ne prouvera pas l'absence d'effet ». Remplacer : « Cette régression-là, sur ces 10 valeurs, n'a rien montré ; cela ne ferme pas la famille. »
6. [grave] l.695-736 : le taux de réussite d'un challenge et le nombre de tentatives manquent (missions 5, 6 ; l.849 les promet). Feuille Simulation, lecture favorable, Lucid Flex 50K : au hasard 9,95 tentatives et 2,02 réussites par an (20 % par tentative) ; Sharpe 1 : 8,18 et 2,86 (35 %). La colonne « Aucun challenge réussi 6 % » (par année) se lit comme « 94 % de réussite ». Ajouter ces colonnes avec « sur 40 000 années simulées ».
7. [grave] l.115 « des informations jamais lues (positions, météo, actions une par une) » ; faux : idée 96 (positions des gros opérateurs, COT, 1 063 rapports), idées 25 et 42 (actions), et la ligne 50 du tableau compte 1 idée « Positions ». Remplacer : « peu ou pas lues : positions ouvertes du bitcoin, météo, taille du mouvement de chaque grande action ».

## Moyens
8. l.802 « sous 5 % pour tout le programme » et « la barre monte à chaque essai » ; l.859 : 60/40 et nouvelles ont « leur propre budget » ; les 453 essais passés ne sont pas comptés. Remplacer : « sous 5 % pour les nouveaux essais de ce laboratoire, hors 60/40, nouvelles et les 453 essais passés ».
9. l.228 « l'une des deux seules fiches que nos données peuvent vraiment trancher » ; R1 : aucune fiche ne tranche un Sharpe de 0,5, demi-effet 27 %. Remplacer : « l'une des deux où un effet aussi fort que publié serait probablement vu ».
10. l.594 « Aucune offre trouvée ne réunit… » ; l.650, 652, 653 : règle robot non trouvée ou accord écrit, nuits non renseignées. Remplacer : « Je n'ai confirmé les trois à la fois pour aucune offre. »
11. l.59 « ces six familles » épuisées ; l.143 en classe aussi comme épuisées ou closes microprix, classification, annonces, FOMC, NFP ; la cassure est « Référence » l.154. Aligner les deux listes.
12. l.676/598 « toutes tailles sont dans le classeur » : le classeur n'est jamais nommé ; « trois graphiques » (l.569) absents du rapport. Donner le nom laboratoire-fluxes.xlsx et la page des graphiques.
13. l.108-110 recherches mal documentées : seulement des comptes (44, 26, 21, 10), aucune n'est désignée ni renvoyée à une liste (mission 1) ; la feuille Cartographie n'a pas cette colonne.
14. l.685/751 « Aucun ne reste solide après correction » ; inventaire COO-S-37 : XGBoost « Benjamini-Hochberg sur 10 tests : passe ». Remplacer : « Aucun ne reste solide une fois compté l'ensemble de nos essais ; XGBoost ne passe que la correction de ses 10 tests, et 2020 fait la plus grande part du gain. »
15. l.164 « −2,2 ticks par trade après frais (t −18,9) … Close » : sans nombre d'observations ; inventaire : 23 séances, et le signal brut existe. Ajouter « sur 23 séances ; signal réel avant frais, plus petit qu'un tick ».
16. l.293 « 61 % des cas contre 43 % » : sans nombre d'épisodes (67 paires n'est pas un nombre d'observations). Ajouter « nombre d'épisodes non trouvé ».
17. l.560 « Auditeur | en cours » alors que l.552 dit avoir vérifié chaque rendu : mettre à jour après relecture.
18. l.742-743 « Pur hasard +436 $ » puis « Sharpe 0,0 +694 $ » : différence jamais expliquée. Ajouter : « Hasard : les frais font perdre ; Sharpe 0 : l'avantage paie juste les frais. »

## Légers
19. l.16 « six mots techniques » : micro, MNQ/NQ/ES, t net/brut, FLUXES, confluences, K5, gamma, profit factor, drawdown, centile, contrats perpétuels jamais expliqués.
20. l.22 « micro Nasdaq d'environ 60 000 $ » : révèle un niveau de prix daté. Remplacer par « 1 pb = 0,01 % de la valeur du contrat ».

## Vérifié et conforme
387/206 (carte.json) ; sommes du tableau des familles (177, 453, 101, 31, 30) ; l.13, 596, 716 contre la feuille Simulation ; fiches LAB-01/02/05.
