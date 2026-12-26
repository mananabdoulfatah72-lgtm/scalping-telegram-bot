# Phase 3 : moteur de données

26 décembre 2026. **Tous les critères fixés en phase 2 sont remplis.** Aucune donnée de marché n'a été ajoutée au dépôt.

| Critère | Résultat |
|---|---|
| Empreintes enregistrées | 9 marchés sur 9 |
| Barres en double | 0 |
| Prix incohérents, négatifs ou hors échelon de cotation | 0 (échelon vérifié sur les 7 futures) |
| NQ en minutes contre transactions, clôture à un tick près (≥ 99 %) | 99,80 %, 99,80 % et 99,91 % selon le lot |
| ES en minutes contre transactions | 100 % sur 9 570 minutes |
| Benchmark A | 9 705 trades sur 9 705, mêmes minutes et mêmes prix que le moteur C# |
| A et C inverse, gains publiés sur trois périodes | retrouvés à moins de 2 $ |
| Futur effacé | 0 changement |
| Seconde exécution | identique |

## Données prêtes

| Marché | Depuis | Séances complètes | Particularité |
|---|---|---|---|
| NQ, ES | 2011 | 3 917 | |
| YM | 2016 | 2 674 | |
| RTY | juillet 2017 | 2 287 | |
| GC | 2016 | 2 665 | 8 h 20 à 13 h 30 |
| CL | 2016 | 2 709 | 9 h 00 à 14 h 30 ; une minute à 20,7 %, réelle ou erronée : à traiter comme extrême |
| 6E | 2016 | 2 664 | 8 h 20 à 15 h 00 |
| IEF, TLT | 2016 | 2 694 et 2 697 | barres de 5 minutes ; approximation des taux |

## Points d'attention

- **Contrats :** 63 changements d'échéance sur NQ et ES, 129 sur CL. Le chargeur les signale, et aucun rendement ne doit les traverser.
- **Sauts :** 15 à 79 minutes par marché dépassent 50 fois le mouvement médian. Elles sont gardées : ce sont surtout elles qui font les queues épaisses.
- **Erreur trouvée et corrigée :** ma première réécriture du benchmark entrait une bougie trop tôt le premier jour (12 $ d'écart). Le test l'a vue.

## Registre

Trois journaux en ajout seul, chaînés par empreinte. Tout l'historique jusqu'au 26 décembre 2026 est inscrit comme **consommé** pour tous les marchés. Un résultat calculé dessus ne peut pas recevoir le niveau E4 : le code le refuse et un test le vérifie.

Code : `donnees.py`, `registre.py`, `benchmarks.py`, `phase3.py`. Tests : `tests/`.
