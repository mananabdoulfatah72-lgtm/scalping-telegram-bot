# Les deux audits et leurs suites

Deux relectures indépendantes le 28 décembre 2026 : l'une sur les chiffres (`rendus/A1`), l'autre sur les affirmations (`rendus/A2`). Leurs numéros de ligne renvoient à la version d'avant correction. Chaque remarque a été vérifiée dans les sources avant d'être appliquée. Aucune règle de test n'a changé, seulement ce que le rapport affirme.

## Chiffres

| N° | Remarque | Suite |
|---:|---|---|
| 1 | 38 offres annoncées, 37 distinctes | Corrigé partout. La 38e ligne est Bulenox avec ses frais de données |
| 2 | 226 règles introuvables | 187 : chaque règle est comptée une fois, sur les 37 offres |
| 3 | « 98 modèles sur le prix passé » | Une centaine de mesures : prix, autres marchés, options, positions, sentiment |
| 4 | « 101 idées, 271 expériences » | 101 idées rejetées ; 271 expériences invalidées en tout, y compris dans d'autres idées |
| 5 | « Plus de 99 % » pour 98,96 % | Affiché 99 % |
| 6 | 318 trades attribués à l'emploi seul | Emploi et ISM |
| 7 | « Prix passé du Nasdaq, en séance » | Prix passé des indices américains |
| 8 | Le tableau de la carte totalise 173 idées | Note ajoutée : 4 idées n'ont pas d'information propre |
| 9 | Bitcoin attribué aux machines 10 à 12 | Fiche LAB-09 corrigée : argent, pétrole, or et gaz |
| 10 | 15 et 59 ans sans dire le seuil | Seuil écrit : t d'au moins 3 |
| 11 | Élan de clôture « toujours plus petit que les frais » | Sur l'argent, il les dépassait les jours de grand mouvement, puis il a disparu sur les années jamais vues |

## Affirmations

| N° | Remarque | Suite |
|---:|---|---|
| 1 | L'accord avant tout test n'était écrit nulle part | Écrit en tête et dans le plan. La règle scellée est montrée avant chaque test de la première vague |
| 2 | LAB-05 : la chance oubliait la seconde condition | Recalculée avec les deux : 82 %, ou 8 % si l'effet a fondu de moitié |
| 3 | LAB-05 : le Sharpe de 1,5 avant frais n'est pas publié | Présenté comme mon hypothèse |
| 4 | LAB-01 : chiffres de l'étude présentés comme acquis | Lus dans un extrait seulement, période inconnue : c'est écrit |
| 5 | « La famille est close » après un seul essai | Un échec arrête une piste, il ne ferme pas une famille |
| 6 | Taux de réussite par tentative absent | Tableau ajouté : par tentative, puis après une année |
| 7 | « Informations jamais lues » | Peu ou pas lues, avec la liste exacte |
| 8 | « Sous 5 % pour tout le programme » | Pour les essais de ce laboratoire seulement |
| 9 | LAB-01 « peut vraiment trancher » | Un effet aussi fort que prévu serait probablement vu |
| 10 | « Aucune offre ne réunit… » | Je n'en ai confirmé aucune |
| 11 | Deux listes différentes de familles épuisées | Alignées |
| 12 | Classeur jamais nommé, graphiques absents du texte | Noms ajoutés |
| 13 | Recherches mal documentées comptées, pas nommées | 42 idées nommées, dans le rapport et le classeur |
| 14 | XGBoost « aucun ne reste solide » | Précisé : il passe la correction de ses 10 essais, pas celle de tous les nôtres |
| 15 | Microprix sans nombre d'observations | 23 séances ; signal réel avant frais |
| 16 | LAB-02 sans nombre de cas | Signalé comme non trouvé |
| 17 | Auditeur « en cours » | Mis à jour |
| 18 | « Pur hasard » et « Sharpe 0 » jamais distingués | Expliqués |
| 19 | Mots techniques manquants | Lexique complété |
| 20 | Un niveau de prix dans le lexique | Retiré |

## Après la remise du rapport

Le rapport n'est pas réécrit : ce qui était faux est corrigé ici.

| Date | Ce que dit le rapport | Ce qui est vrai |
|---|---|---|
| 28 décembre 2026 | LAB-01 : l'étude mesure un retour de 0,284 % par jour « sur les matières premières » | Lue en entier, l'étude porte sur onze contrats de l'agriculture et de la forêt. Aucun de nos sept contrats n'y figure. La version lue donne 0,17 % par jour avant frais |
| 28 décembre 2026 | LAB-01 : 596 séances | 451 séances jouables, une fois écartées celles qui touchent un changement d'échéance |
| 28 décembre 2026 | LAB-01 : une seule idée voisine | Cinq idées voisines, dont une très proche (COO-10-D6), qui n'avait rien trouvé après frais |
