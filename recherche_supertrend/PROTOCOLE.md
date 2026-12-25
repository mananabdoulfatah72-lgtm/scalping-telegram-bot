# Recherche Supertrend MNQ : protocole

Écrit et enregistré le 25 décembre 2026, avant le calcul de l'étape 1. Simulations sur des prix passés : aucun ordre n'est envoyé.
La stratégie d'origine (`bot3en1/Supertrend.Core`, branche `claude/hopeful-shannon-xkvqo1`) n'est jamais modifiée.

## Périodes

| Rôle | Dates |
|---|---|
| Développement | 2011 à 2018 |
| Validation | 2019 à 2022 |
| Contrôle final, ouvert une fois et seulement pour un finaliste | 1er janvier 2023 au 25 septembre 2026 |
| Affiché pour la référence, jamais utilisé pour choisir | à partir du 28 septembre 2026 |
| Vraie preuve | séances à partir du 28 décembre 2026 |

Limite connue : des recherches passées ont déjà regardé toutes ces années, dont une grille ATR x multiple en 5 minutes sur 2011-2014.
Le contrôle final n'est donc pas vierge.

## Mesure

- 1 MNQ, 2 $ le point, chaque trade ramené au dernier prix connu du NQ, 3 $ de frais et glissement par aller-retour.
- Pire baisse : suivie à la minute, gains en cours compris, le mieux de chaque minute compté avant le pire.
- Toutes les configurations sont gardées dans `resultats/`, échecs compris.

## Étape 1 : la référence et les réglages du Supertrend

- **Référence** : ATR 10, multiple 3, bougies de 5 minutes. Le calcul doit redonner exactement les trades du moteur C#.
- **Grille** : ATR 7, 10, 14, 20, 30 ; multiple 2 ; 2,5 ; 3 ; 3,5 ; 4 ; bougies de 3, 5, 10, 15 minutes. Soit 100 configurations, référence comprise.
- **Tout le reste est identique** : décision à la clôture de la bougie, exécution à l'ouverture de la minute suivante, pas d'entrée
  après 15 h 30, fermeture à 15 h 55, séances complètes seulement, aucune limite du jour.

Une configuration devient finaliste si elle remplit les quatre conditions :

1. en développement et en validation, pire baisse réduite d'au moins 20 % et gain d'au moins 80 % de celui de la référence ;
2. au moins deux tiers de ses voisines (un cran sur un seul réglage) remplissent aussi la condition 1 ;
3. gain positif à 7 $ par aller-retour dans les deux périodes ;
4. son rapport gain moyen / variation par séance dépasse celui de la référence plus que le hasard, sur 2011-2022 : tirage de blocs de
   20 séances, 2 000 tirages, maximum des 99 écarts recentrés (correction du nombre d'essais), p < 5 %.

S'il y a plusieurs finalistes : celui qui a la plus grande part de voisines valides, puis la plus petite baisse en validation. Lui seul ouvre
le contrôle final. Il y est retenu avec un gain positif, au moins 80 % du gain de la référence et une pire baisse plus petite.
Si aucune configuration ne passe, le réglage 10-3 en 5 minutes reste la base des étapes suivantes.

**Marche en avant** : pour chaque année de 2015 à 2022, réglage au meilleur rapport gain moyen / variation sur les 4 années d'avant, joué
sur l'année, comparé à la référence. Elle informe, elle ne choisit pas.

## Étapes suivantes (règles détaillées à enregistrer avant chacune)

2. Sorties, une par une. 3. Filtres, un par un. 4. Combinaison d'au plus deux éléments validés. 5. Challenge 50K. 6. Suivi virtuel.
