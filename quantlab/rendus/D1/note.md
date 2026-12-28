# D1 : modèle 2 (écrit d'après SPEC.md seul, aucun prix réel)
Contrôles (200 000 essais chacun, sans frais ni autre règle) :
- q = 0,50 : exact 40,000 %, obtenu 40,111 % (+1,02 erreur-type).
- 55 % : exact 98,197 %, obtenu 98,213 % (+0,52 erreur-type).
Sortie : resultats.csv, 15 lignes, 40 000 années par ligne. Durée : 35 s (4 cœurs).
Ils testent la marche, le plancher statique et l'objectif. Ils ne testent pas le compte financé, les retraits ni les coûts.

## Ambiguïtés de la spécification et choix faits
1. Réussite à la séance 252 : comptée comme réussite ; pas d'activation ni de compte financé (rien « avant la fin »).
2. `seances` : numéro de la séance dans l'année (1 à 252), pas depuis l'ouverture du compte financé.
3. `cout` : prix + mensuel + activation. Les frais de trade restent dans le solde. `verse` : part × montant.
4. `comptes_payes`, `retraits`, `verse` : totaux par année, puis moyenne. `p_un_retrait` : part de 0 à 1.
5. Règle « meilleur jour » INF : aucune règle (évite INF × 0). Valeur 1 (O4, O5) : appliquée à la lettre.
6. Meilleur jour initial 0, remis à 0 ; il ne devient donc jamais négatif.
7. « pic = max(pic, solde) » après retrait : sans effet. Ni le pic ni le pic du soir ne sont abaissés.
8. Pause de journée : le solde devient matin − limite, même si la valeur a dépassé la limite. Le plancher est testé avant.
9. Objectif atteint en séance : on finit le trade, puis plus de trade. Un solde ≥ objectif sans les autres conditions reprend le lendemain (un trade au moins, puis arrêt).
10. f_type INTRA (O3) : le pic suit la valeur à chaque position ; le plancher n'est pas retouché le soir.
11. Frais retirés même si le compte saute à x = 0 (frais compris dans la base).
12. Évaluation, compte financé et évaluation suivante : chacun commence à la séance d'après.
13. Comparaisons en dollars avec une tolérance de 1e-7 $ (arrondis).
14. q : résolu par bissection ; q = 1/2 exactement si chance = 1/(1+k). `chance` ignore les frais et les limites.
