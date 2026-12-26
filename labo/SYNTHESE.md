# Moteur quantitatif multi-actifs : synthèse des phases 3 à 12

26 décembre 2026

## La réponse

**Nous n'avons pas trouvé de stratégie exploitable.** Aucune ne doit être tradée avec de l'argent réel sur la base de ce travail.

**Nous savons en revanche prévoir la volatilité** d'une séance, nettement mieux qu'avec une moyenne, sur 7 marchés. Cela règle la taille des positions ; cela ne dit pas s'il faut acheter ou vendre.

## Phase par phase

| Phase | Résultat | Critère |
|---|---|---|
| 3. Données | 9 marchés contrôlés, benchmarks retrouvés trade par trade | rempli |
| 4. Statistiques | taux d'erreur mesurés sur des mondes simulés ; un test retiré sous 500 séances | rempli |
| 5. Microstructure | aide pour la volatilité, rien sur la direction | volatilité seulement |
| 6. Entre marchés | idem ; l'avance-retard à 1 minute vaut 3 à 8 % des frais | volatilité seulement |
| 7. Heure et macro | écart d'ouverture et Fed annoncent l'agitation, pas le sens | volatilité seulement |
| 8. Découverte | 3 372 règles, aucune ne bat le hasard | **non rempli** |
| 9. Kelly et R | mise nulle pour toutes nos stratégies, C inverse comprise | rempli, sauf 3 intervalles trop larges |
| 10. Portefeuille | rien ne bat les parts égales | **non rempli**, parts égales gardées |
| 11. Validation | aucune séance neuve disponible | **impossible aujourd'hui** |
| 12. Décision | fiche manuelle, refus automatique | rempli |

## C inverse

Elle reste la meilleure candidate : positive même avec deux minutes de retard et des frais triplés, et presque indépendante des autres séries. Mais après correction pour les 224 règles essayées, la probabilité que son avantage soit réel est de 84 %. Le seuil est 95 %.

## Pour un challenge 50K

Question posée après la phase 12 : quel candidat brancher ? **La zone de bruit du Bot 3 en 1, avec le filtre Q1, sur un plancher EOD.** Avec 1 MNQ, elle réussit 74 % des challenges simulés sur 2023-2026 et 62 % depuis juin 2024, contre 42 % et 43 % pour C inverse. Son avance sur C inverse n'est pas prouvée, et Q1 a été choisi en regardant cet historique.

Il lui faut 4 à 5 mois. Pour aller plus vite, le meilleur mélange est zone + Q1 et C inverse ensemble, 1 MNQ chacune : 48 % sur 2023-2026 et 46 % depuis juin 2024, environ 2 mois par challenge réussi, échecs compris, contre 3 mois pour C inverse seule. Il ne remplit pas le critère fixé d'avance, et aucun robot ne le joue encore. Détails : `RAPPORT_CHALLENGE.md`.

## Limites

- Tout l'historique est consommé : rien ici n'est une validation indépendante.
- Le balayage voit bien un gros avantage (Sharpe 2 : 77 %), mal un petit (Sharpe 1 : 9 %).
- Le flux d'ordres ne couvre que six mois sur NQ et 23 séances sur ES.
- Les annonces d'emploi et d'inflation n'ont pas été testées, faute de dates et valeurs d'époque.

## Décision qui vous revient

Des données CME, sous licence, se trouvent dans d'anciennes branches de ce dépôt **public**. Je n'en ai ajouté aucune. Rendre le dépôt privé stoppe la diffusion, mais les robots qui tournent toutes les 5 minutes dépasseraient alors le quota gratuit de GitHub Actions : il faudrait d'abord les ralentir.

Détails : `RAPPORT_PHASE3.md` à `RAPPORT_PHASE12.md`. Chiffres : `resultats/`. Registre : `registre/`.
