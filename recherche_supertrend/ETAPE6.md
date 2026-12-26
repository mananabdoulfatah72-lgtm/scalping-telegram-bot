# Étape 6 : pourquoi les 173 variantes ont échoué

Calculée le 26 décembre 2026, questions enregistrées avant dans `PROTOCOLE.md` (phase 2). Séances 2011 à 2022, 7 317 trades, 1 MNQ simulé sur des prix NQ,
3 $ par aller-retour. Aucune variante nouvelle, aucun choix. 2023-2026 n'a pas été regardé. La stratégie d'origine n'est pas modifiée.

## En bref

Le Supertrend 10-3 gagne les journées qui vont dans un seul sens et perd les journées qui font des allers-retours. Les variantes ont surtout changé la taille des
pertes ou le nombre de trades. **Aucune ne savait reconnaître une journée d'allers-retours avant d'entrer.**

## 1. Le gain vient de quelques longs trades

| Durée du trade | Trades | Résultat |
|---|---|---|
| Jusqu'à 2 heures | 3 726 (51 %) | −512 143 $ |
| De 2 à 4 heures | 1 816 (25 %) | +41 352 $ |
| Plus de 4 heures | 1 775 (24 %) | +550 017 $ |

- Gain total : +79 226 $. Les 5 % meilleurs trades rapportent 358 912 $. **Sans les 45 meilleurs trades sur 7 317, le gain disparaît.**
- Les trades fermés à 15 h 55 rapportent 609 996 $ ; ceux fermés par un retournement perdent 530 770 $.

La durée n'est connue qu'à la fin. Ce tableau explique la perte, il ne donne pas une règle.

## 2. La perte vient des journées à plusieurs retournements

| Trades dans la séance | Séances | Résultat |
|---|---|---|
| 1 | 607 | +290 266 $ |
| 2 | 1 052 | +186 374 $ |
| 3 ou plus | 1 330 (44 %) | −397 414 $ |

Même remarque : le nombre de trades du jour n'est connu que le soir. Une partie du lien est mécanique, car chaque retournement ferme souvent une perte.

## 3. Pourquoi les 40 sorties ont échoué

Une sortie ne change pas l'entrée. Trade par trade contre la base :

| Sortie | Économisé sur les perdants | Perdu sur les gagnants | Bilan |
|---|---|---|---|
| Stop fixe 150 $ | +306 300 $ | −360 383 $ | −54 082 $ |
| Stop ATR 2 | +149 999 $ | −189 475 $ | −39 476 $ |
| Stop sur 12 bougies | +252 099 $ | −293 958 $ | −41 859 $ |
| Trailing 3 ATR | +206 587 $ | −244 730 $ | −38 143 $ |
| Break-even 2 ATR | +113 127 $ | −111 531 $ | +1 596 $ |
| Objectif fixe 800 $ | +31 666 $ | −13 827 $ | +17 840 $ |

- **34 sorties sur 40 perdent plus sur les gagnants qu'elles n'économisent sur les perdants.** Les futurs gros gagnants reculent eux aussi avant de partir.
- Les 6 autres sont l'objectif de 800 et 1 200 $, le trailing 6 ATR et le break-even à 2, 4 et 5 ATR. Hors objectif de 800 et 1 200 $, leur gain est inférieur à 2 500 $ en 12 ans.

## 4. Pourquoi les 34 filtres ont échoué

- **Ils refusent presque autant de gagnants que de perdants.** Écart médian : 1,4 point. Meilleur cas, l'ATR relatif : 36 % des perdants refusés, 31 % des gagnants.
- Pouvoir de séparer gagnants et perdants (0,5 = pile ou face) : de 0,49 à 0,55 pour tous les indicateurs, dans les deux périodes. ADX : 0,50. Volume : 0,50 à 0,52.
- **La volatilité annonce la taille, pas le sens.** Elle repère les gros gains (0,65 à 0,67) mais aussi les grosses pertes (0,78 à 0,87). L'exclure enlève les deux.

## 5. Les baisses viennent de deux causes différentes

| Baisse du soir | Dates | Séances | Type |
|---|---|---|---|
| −16 336 $ | 26 février → 17 mars 2020 | 15 | choc de volatilité |
| −11 240 $ | octobre 2012 → décembre 2013 | 291 | usure lente |
| −10 213 $ | avril → juin 2022 | 42 | forte volatilité |
| −8 982 $ | octobre 2016 → décembre 2017 | 302 | usure lente |
| −6 579 $ | avril → septembre 2014 | 110 | usure lente |

Une règle qui aide contre un choc n'aide pas contre l'usure. Cela explique des filtres bons sur une période et inutiles sur l'autre. En validation, le creux de 121 des
174 stratégies tombe en mars ou avril 2020 : notre condition de baisse dépendait en grande partie d'un seul épisode.

## 6. Nos tests avaient aussi une faiblesse

- **Les 173 variantes comptent pour environ 3 essais vraiment différents.** Les sorties sont corrélées à 0,89 avec la base, les filtres à 0,79, les réglages à 0,59.
- Le rapport gain / variation de la base est de 0,76 par an, avec une erreur type de 0,28. Contre la base et après correction du nombre d'essais, il fallait un progrès de
  **0,63 à 0,85** pour être reconnu, soit presque doubler ce rapport. Le meilleur obtenu : 0,24 (objectif de 800 $).
- Repère : un filtre parfait qui enlèverait 10 % des perdants sans toucher un seul gagnant doublerait le gain (162 539 $) et passerait à peine.

Donc « non retenu » veut dire **non prouvé**, pas « prouvé inutile ». Un progrès modeste ne pouvait pas être reconnu. Ce calcul porte sur la comparaison avec la base
(étapes 1 et 2) ; l'étape 3 utilisait surtout des filtres au hasard. Cela ne sauve aucune variante. Cela oblige à tester **peu d'idées, très différentes, fixées d'avance**.

## 7. Peut-on connaître le type de journée à l'avance ?

| D'une séance à la suivante (0 = aucun lien) | 2011-2018 | 2019-2022 |
|---|---|---|
| Amplitude | 0,51 | 0,65 |
| Efficacité (va dans un seul sens) | −0,04 | −0,09 |
| Nombre de trades | 0,03 | −0,04 |
| Gain de la stratégie | −0,03 | −0,09 |

- Les 20 % de séances les plus efficaces rapportent +280 375 $ ; les 40 % les moins efficaces perdent 212 512 $.
- **L'amplitude se prévoit, la direction nette non**, au moins à partir de la seule veille. Un détecteur de régime fondé sur la veille a donc peu de chances de marcher.
- Reste ouvert : la reconnaître **pendant la séance**, avec les premières heures, la structure des prix et les retournements récents. Cela n'a jamais été testé ici.

## Ce qui n'a pas encore été exploré

| Déjà testé | Jamais testé dans ce projet de recherche | Impossible ou limité avec 1 MNQ |
|---|---|---|
| ATR, multiple, unité de temps | Régime combinant direction et volatilité | Sorties partielles : il faut au moins 2 MNQ |
| 17 stops, 6 trailings, 6 break-even, 11 objectifs, tous fixés à l'entrée | Structure : sommets et creux successifs | Réduire la taille après des pertes : seulement 1 ou 0 contrat |
| ADX, VWAP, EMA, volume, volatilité, seuls | Retournements récents, distance au Supertrend, bougies, heure comme règle | Adapter la taille à la volatilité : même limite |
| Limites de perte par jour, arrêt après 2 ou 3 pertes | Tendance d'une unité de temps supérieure par Supertrend | |
| | Entrée retardée après confirmation | |
| | Sorties qui évoluent : ATR recalculé, perte de force, changement de régime | |

## Plan proposé

Chaque expérience aura sa branche séparée et ses règles exactes enregistrées avant le calcul. La stratégie d'origine reste le témoin sur les mêmes séances.

| | Hypothèse | Pourquoi | Ce qui la ferait rejeter |
|---|---|---|---|
| Axes 1 et 2. Régimes et trades perdants | Un état visible à l'entrée (retournements récents, efficacité du début de séance, structure) distingue les journées d'allers-retours | Sections 2 et 7 | Séparation proche de 0,5, ou de sens contraire entre 2011-2018 et 2019-2022 |
| Axe 3. Entrées | Attendre une confirmation évite plus de pertes qu'elle ne coûte de points sur les longs trades | Section 1 : la moitié des trades finit vite et mal | Les 5 % meilleurs trades perdent plus que l'économie sur les perdants |
| Axe 4. Sorties | Une sortie qui réagit au marché, pas au montant perdu, épargne les longs trades | Section 3 : les seuils fixes coupent les deux | Même compte trade par trade, bilan négatif |
| Axe 5. Risque | Suspendre les trades pendant une période défavorable réduit la baisse sans supprimer les reprises | Section 5 ; mais le gain d'une séance n'annonce pas la suivante, donc attente faible | Pas mieux que des pauses au hasard de même durée |
| Axes 6 et 7. Bilan | Au plus deux éléments validés combinés | Éviter de recréer 173 essais | Aucun élément validé : rien à combiner |

**Critères.** Une seule définition par idée, fixée avant ; valeurs voisines montrées, jamais choisies. Deux niveaux :

- **Validé** : baisse réduite d'au moins 20 % et 80 % du gain gardé dans les deux périodes, positif à 7 $ par trade, p corrigé sous 5 %, marche en avant meilleure que la base.
- **Prometteur, non prouvé** : mêmes conditions, mais p sous 5 % seulement sans correction. Ne modifie pas la stratégie et n'est jamais présenté comme une réussite.

Toutes les mesures demandées à l'axe 6 seront données. 2023-2026 ne sera ouvert que pour un élément validé. Cette période n'est plus neuve : la base et les scénarios de risque
de l'étape 5 l'ont déjà vue.

## Contrôles

- 9 705 trades identiques au moteur C#. Les 40 sorties ont exactement les mêmes entrées que la base.
- Un second programme, parti des trades du moteur C# et des minutes brutes, redonne les sections 1, 2 et 7. Les bilans des 40 sorties et des 34 filtres correspondent aux
  résultats enregistrés aux étapes 2 et 3. La puissance du test (section 6) n'a pas eu de second programme.
- Seconde exécution complète : fichiers identiques.

Calcul : `etape6.py`. Résultats : `resultats/etape6_*`.
