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

## Étape 2 : les sorties, une par une (écrit et enregistré le 25 décembre 2026, avant son calcul)

La base est le réglage 10-3 en 5 minutes. Chaque variante lui ajoute **une seule** sortie. Le retournement du Supertrend et la fermeture à
15 h 55 restent toujours actifs : la base est donc la « sortie sur signal inverse ». Après une sortie ajoutée, pas de nouveau trade avant le
prochain retournement (comme `Abandonner` dans le moteur).

| Famille | Règle | Valeurs |
|---|---|---|
| Stop fixe | perte en dollars pour 1 MNQ, au prix d'aujourd'hui | 100, 150, 200, 300, 400, 600 |
| Stop ATR | multiple de l'ATR de la dernière bougie finie avant l'entrée | 1 ; 1,5 ; 2 ; 2,5 ; 3 ; 4 |
| Stop structurel | plus bas (achat) ou plus haut (vente) des n dernières bougies finies de la séance | 3, 6, 12, 24, toute la séance |
| Objectif fixe | gain en dollars pour 1 MNQ, au prix d'aujourd'hui | 200, 300, 400, 600, 800, 1 200 |
| Objectif en R | R = distance entre l'entrée et la ligne du Supertrend à l'entrée | 1 ; 1,5 ; 2 ; 3 ; 4 |
| Trailing | recul depuis le meilleur prix du trade, en ATR de l'entrée | 1,5 ; 2 ; 3 ; 4 ; 5 ; 6 |
| Break-even | stop ramené au prix d'entrée après un gain en ATR de l'entrée | 1 ; 1,5 ; 2 ; 3 ; 4 ; 5 |

Soit 40 variantes. Sorties partielles exclues : impossibles avec 1 MNQ.

**Remplissage des ordres dans la minute**

- Un stop est actif dès la minute d'entrée. Il est rempli à son prix, ou à l'ouverture de la minute si elle est déjà au-delà, avec
  1 point de glissement en plus des 3 $.
- Un objectif n'est rempli que si le prix le dépasse d'un tick (0,25 point), et jamais mieux que son prix.
- Le trailing et le break-even n'utilisent que les minutes finies : un nouveau plus haut ne déplace le stop qu'à la minute suivante.
- Baisse du compte : le mieux de la minute de sortie est compté avant la sortie.

**Conditions**, les mêmes qu'à l'étape 1, sur les mêmes périodes :

1. baisse réduite d'au moins 20 % et au moins 80 % du gain de la base, en développement et en validation ;
2. au moins deux tiers des valeurs voisines de la même famille remplissent aussi la condition 1 ;
3. gain positif dans les deux périodes avec 7 $ par aller-retour et 3 points de glissement par stop ;
4. rapport gain / variation meilleur que la base, 2011-2022, maximum des 40 écarts recentrés, blocs de 20 séances, 2 000 tirages, p < 5 %.

Un finaliste au plus par famille (plus grande part de voisines valides, puis plus petite baisse en validation). Il ouvre le contrôle final
2023 au 25 septembre 2026 et y est retenu avec un gain positif, au moins 80 % du gain de la base et une baisse plus petite.
Marche en avant de 2015 à 2022 comme à l'étape 1, pour information.

## Étape 3 : les filtres d'entrée, un par un (écrit et enregistré le 26 décembre 2026, avant son calcul)

La base est le réglage 10-3 en 5 minutes avec ses sorties d'origine (étapes 1 et 2 : rien d'autre retenu). Un filtre accepte ou refuse chaque
trade au moment d'entrer. Un trade refusé n'est pas repris plus tard : on attend le prochain retournement. Un trade accepté garde les mêmes
prix et la même sortie que dans la base.

Tout est connu à l'entrée : bougies de 5 minutes finies, minutes finies de la séance, séances précédentes. Si l'indicateur n'existe pas
encore (début de l'historique), le trade est accepté. ATR = ATR 10 du Supertrend.

| Famille | Le trade est accepté si | Valeurs |
|---|---|---|
| Volatilité basse exclue | amplitude moyenne des 20 séances d'avant, en % du prix, classée parmi les 500 dernières séances, au-dessus du seuil | 0,2 ; 0,3 ; 0,4 ; 0,5 ; 0,6 |
| Volatilité haute exclue | même classement, sous le seuil | 0,9 ; 0,8 ; 0,7 ; 0,6 |
| ATR relatif | ATR / sa moyenne à la même heure sur les 20 séances d'avant, au moins égal au seuil | 0,7 ; 0,85 ; 1 ; 1,15 ; 1,3 |
| ADX | ADX 14 (Wilder, bougies de 5 minutes en continu) au moins égal au seuil | 15, 20, 25, 30, 35 |
| VWAP | prix du bon côté du VWAP de la séance, à au moins k ATR | 0 ; 0,5 ; 1 ; 1,5 ; 2 |
| EMA | prix du bon côté de l'EMA de n bougies de 5 minutes en continu | 20, 50, 100, 200, 400 |
| Volume | volume de la dernière bougie / sa moyenne à la même heure sur les 20 séances d'avant, au moins égal au seuil | 0,8 ; 1 ; 1,2 ; 1,5 ; 2 |

Soit 34 variantes. À savoir : le diagnostic du 25 décembre avait déjà montré, sur toutes les années, que les séances peu volatiles rapportent
moins. La famille « volatilité basse exclue » part donc avec un avantage de choix.

**Conditions**, mêmes périodes :

1. baisse réduite d'au moins 20 % et au moins 80 % du gain de la base, en développement et en validation ;
2. au moins deux tiers des valeurs voisines de la même famille remplissent aussi la condition 1 ;
3. gain positif à 7 $ par aller-retour dans les deux périodes ;
4. mieux que des filtres au hasard qui gardent autant de trades, sur 2011-2022 : la suite des oui / non du filtre est décalée d'un nombre
   de trades tiré au sort (elle garde donc ses séries). 2 000 tirages, le même décalage pour les 34 filtres, écart réduit du rapport gain /
   variation, maximum des 34 : p < 5 %.

Pour information : le même test que l'étape 1 contre la base (blocs de 20 séances).
Un finaliste au plus par famille, choix et contrôle final comme à l'étape 2. Marche en avant de 2015 à 2022 pour information.

## Étape 5 : le challenge 50K, en probabilités (écrit et enregistré le 26 décembre 2026, avant son calcul)

L'étape 4 est annulée : rien n'a été validé aux étapes 1 à 3. La stratégie est l'originale, signaux et réglages inchangés, 1 MNQ.
« Résultats journaliers réels » veut dire ici : résultats du rejeu sur de vrais prix. Aucun ordre n'a été exécuté.

**Compte.** 50 000 $, objectif +3 000 $ (le robot ferme tout à +3 050 $, gains en cours compris : son réglage « Objectif »), perte permise
2 500 $. Quatre règles de plancher, simulées séparément :

| Règle | Le plancher | Quand le compte est perdu |
|---|---|---|
| Intraday fixe | reste à 47 500 $ | dès que la valeur du compte le touche, gains et pertes en cours compris |
| EOD | plus haut solde du soir − 2 500 $, bloqué à 50 100 $ | dès que la valeur du compte le touche en séance |
| EOD vérifié le soir | comme EOD | seulement si le solde du soir est sous le plancher |
| Trailing en temps réel | plus haute valeur du compte à la minute, gains en cours compris, − 2 500 $, bloqué à 50 100 $ | dès que la valeur du compte le touche |

Dans une minute, le mieux est compté avant le pire. Montants au prix actuel du Nasdaq, 3 $ de frais et glissement par aller-retour, 1 point de
plus quand une limite coupe un trade. Test sévère : 7 $ et 3 points. Fermeture à 15 h 55, aucune position la nuit.

**Scénarios** (signaux identiques, 1 MNQ)

| | Règle | Variantes de sensibilité, montrées sans choisir |
|---|---|---|
| A. Originale | aucune limite | |
| B. Risque restreint | perte du jour limitée à 25 % de la marge restante avant le plancher ; arrêt définitif si cette limite passe sous 150 $ | 15 %, 40 % |
| C. Limite et arrêt | perte du jour limitée à 400 $ ; arrêt jusqu'au lendemain après 2 trades perdants de suite dans la journée | 300 $, 500 $ ; 3 pertes |

**Histoire.** Un départ à chaque séance, dans l'ordre réel, jusqu'à la réussite, la perte, l'arrêt ou 504 séances. Départs qui ont 504 séances
devant eux. Aussi : fin à 30 jours et à 126 séances. Les départs se chevauchent : résultats donnés aussi par année.

**Monte Carlo.** Journées entières tirées avec remise, avec leur chemin à la minute, par blocs de 5 séances (contrôles : 1 et 20). 10 000 comptes par
cas. Réservoirs : 2011-2026, 2019-2026 (depuis mai 2019, le MNQ existe), 2023-2026. Les 61 dernières séances seules sont montrées pour
mesurer l'erreur qu'on ferait en s'y fiant. Incertitude sur l'histoire elle-même : 100 réservoirs refaits par blocs de 60 séances, 1 000
comptes chacun, intervalle de 90 %.

**Repère sans avantage.** Mêmes trades, sens de chacun tiré à pile ou face (20 réservoirs).

**Consistency 50 %.** Meilleure journée au plus égale à la moitié du gain total. Pour valider, il faut +3 000 $ et cette condition ; sinon on
continue. Pour retirer, compte financé neuf de 50 000 $ avec le même plancher : premier retrait un soir avec au moins 10 séances et
53 600 $ (1 000 $ de retrait, 2 500 $ de marge au-dessus du plancher bloqué), avec ou sans la condition. 504 séances au plus. Ces règles
de retrait sont génériques : chaque firme a les siennes.

**Risque de ruine.** Part des comptes qui touchent le plancher en 126 et 252 séances, sans objectif.

**Réponse à « peut-elle réussir avec 1 MNQ sans dépasser les limites ? »** Oui seulement si un scénario atteint, avec EOD et trailing, sur les
réservoirs 2011-2026 et 2023-2026 : au moins 60 % de réussite, au plus 30 % de comptes perdus, et 10 points de mieux que pile ou face.

# Phase 2 : les raisons structurelles (demandée le 26 décembre 2026)

Pas de suivi virtuel et pas de nouvelle grille de réglages. La stratégie d'origine reste intacte et sert de témoin.

## Étape 6 : autopsie des 173 variantes (écrite et enregistrée le 26 décembre 2026, avant son calcul)

Description seulement : aucune variante nouvelle, aucun choix. Séances 2011 à 2022 ; 2023-2026 n'est pas regardé. Questions :

1. **Les variantes sont-elles de vrais essais différents ?** Corrélation des gains par séance avec la base, nombre effectif d'essais indépendants.
2. **D'où vient le gain ?** Part des meilleurs trades, durée des trades, trades fermés par retournement ou à 15 h 55.
3. **Sorties : que gagne-t-on, que perd-on ?** Trade par trade contre la base : argent économisé sur ses perdants, argent perdu sur ses gagnants.
4. **Filtres : que refusent-ils ?** Résultat des trades refusés ; pouvoir de séparer gagnants et perdants (AUC, 0,5 = hasard).
5. **D'où viennent les baisses ?** Cinq plus grandes baisses de la base ; mois du creux de chaque variante ; quelle partie de la condition 1 échoue.
6. **Le test pouvait-il voir un progrès ?** Progrès minimal détectable, et part des perdants qu'un filtre parfait devrait enlever pour passer.
7. **Type de journée.** Gain selon l'efficacité de la séance (|clôture − ouverture| / somme des mouvements de 5 minutes) et son amplitude, connues seulement après ;
   puis persistance d'une séance à la suivante, pour savoir si ce type peut être connu avant.

## Étape 7 : axes 1 et 2, régimes et trades perdants (écrite et enregistrée le 26 décembre 2026, avant son calcul)

Branche séparée `claude/nifty-cerf-5cnum7-axes-1-2`. Stratégie d'origine intacte. Séances 2011 à 2022 ; 2023-2026 fermé, sauf pour une règle validée.

**Hypothèse.** Un état visible à l'entrée distingue les journées d'allers-retours, où la stratégie perd (étape 6). **Intérêt.** Les filtres simples ne séparaient pas gagnants et
perdants ; ni les retournements récents, ni la structure, ni l'efficacité en cours de séance n'ont été essayés. **Rejet.** Séparation proche du hasard, ou de sens contraire
entre 2011-2018 et 2019-2022.

Tout est calculé à la dernière bougie de 5 minutes finie avant l'entrée. Bougies de séance mises bout à bout, comme pour le Supertrend. Une seule définition par idée.

**Mesures de base.** E = déplacement net sur 78 bougies / somme des mouvements. Force = rang de |E| parmi les 250 séances d'avant à la même heure. Agitation = amplitude vraie moyenne
des 12 dernières bougies / sa moyenne à la même heure sur 20 séances. Retournements = changements de sens du Supertrend sur 78 bougies.

**Axe 1. Régimes exclusifs, dans cet ordre de priorité**

| Régime | Règle |
|---|---|
| Instable | au moins 4 retournements |
| Retournement | force d'au moins 2/3 il y a 12 bougies, puis mouvement contraire d'au moins un tiers du déplacement |
| Forte hausse, forte baisse | force d'au moins 2/3, selon le signe de E |
| Expansion | agitation d'au moins 1,25 |
| Compression | agitation d'au plus 0,8 |
| Latéral | force d'au plus 1/3 |
| Intermédiaire | le reste, historique trop court compris |

Chaque état est aussi montré seul, sans priorité. Un régime « porte un avantage » ou « détruit » seulement si son gain moyen en ATR s'écarte des autres trades dans le même sens dans
les deux périodes, avec p corrigé sous 5 % (décalages circulaires, maximum sur les régimes).

**Pendant la séance.** À 30, 60, 90, 120 et 180 minutes : lien entre efficacité ou nombre de retournements déjà vus et efficacité du reste de la séance, puis gain des trades pris ensuite.

**Axe 2. Treize caractéristiques** : distance au VWAP, structure (deux derniers sommets et creux confirmés, 3 bougies de chaque côté), E dans le sens du trade, agitation, volume relatif,
amplitude de la bougie du signal en ATR, corps de cette bougie dans le sens du trade, distance au Supertrend en ATR, heure, retournements, durée du mouvement Supertrend précédent, rang du
trade dans la séance, efficacité de la séance en cours dans le sens du trade.

- Une variable « distingue » si son AUC gagnant/perdant s'écarte de 0,5 d'au moins 0,03 du même côté dans les deux périodes, avec p corrigé sous 5 % sur les 13.
- Chaque perdant est aussi classé après coup par son meilleur gain en cours : moins de 1 ATR, 1 à 3 ATR, plus de 3 ATR. Journal complet trade par trade enregistré.

**Trois règles de blocage, pas une de plus**

1. **Apprise** : refuser les régimes à gain moyen négatif en 2011-2018 (au moins 100 trades).
2. **Théorique** : refuser latéral, compression et instable.
3. **Combinée** : régression linéaire pénalisée des 13 variables sur le gain en ATR, réapprise chaque année sur tout le passé ; à partir de 2015, refuser le tiers le moins bien noté (seuil appris sur le passé).

Un trade refusé n'est pas repris. Contrôle du hasard : décalages circulaires de toutes les variables, apprentissage refait à chaque tirage, maximum des trois règles. La règle 1 est aussi
rejouée en marche en avant (4 années d'avant, 2015 à 2022). **Validé** et **prometteur** : critères du plan de l'étape 6. Un trade refusé au hasard sert de repère ; la comparaison directe avec la
base est aussi donnée.

## Étape 8 : axe 3, architectures d'entrée (écrite et enregistrée le 26 décembre 2026, avant son calcul)

Branche séparée `claude/nifty-cerf-5cnum7-axe-3`. Séances 2011 à 2022 ; 2023-2026 fermé, sauf pour une règle validée. Le Supertrend 10-3 donne toujours le signal et la sortie. ATR = ATR 10
à la dernière bougie finie. Prix du signal = prix d'entrée de la base.

| | Règle | Hypothèse et intérêt |
|---|---|---|
| A | Supertrend seul | témoin |
| B | accepté si le Supertrend 10-3 en 30 minutes (dernière bougie finie) va dans le même sens | un signal contre la grande tendance serait plus souvent faux |
| C | accepté si la structure va dans le sens du trade | demandé ; pronostic défavorable depuis l'étape 7 |
| C inverse | refusé si la structure va déjà dans le sens du trade | **idée née de ces mêmes données à l'étape 7** : même réussie, elle ne peut être que « prometteuse » |
| D | bon côté du VWAP et agitation d'au moins 1 | deux informations différentes : côté et énergie |
| E | détection de régime | déjà testée à l'étape 7 (règles 1 et 2), échec, pas refaite |
| F | au moins 3 confirmations sur 4 : 30 minutes, VWAP, agitation d'au moins 1, corps de bougie d'au moins 0,5 dans le sens | aucune ne suffit seule, l'accord pourrait aider |
| G1 | ordre stop à 1 ATR au-delà du prix du signal | 46 % des perdants ne gagnent jamais 1 ATR : ils ne seraient pas pris |
| G2 | 15 minutes après, entrée si la dernière clôture dépasse le prix du signal dans le bon sens ; sinon trade abandonné | laisser le mouvement se confirmer sans exiger de distance |
| G3 | ordre limite à 1 ATR en retrait du prix du signal | 45 % des gagnants reculent d'abord de 1 ATR : meilleur prix, mais les départs directs sont manqués |

**Remplissage.** Ordre valable jusqu'au retournement ou 15 h 30. Stop : à son prix, ou à l'ouverture si elle est au-delà, plus 1 point de glissement. Limite : seulement si le prix la dépasse
d'un tick, jamais mieux que son prix. Sortie identique à la base. Un trade non pris n'est pas repris.

**Voisines montrées, jamais choisies** : B 15 et 60 minutes ; D agitation 0,9 et 1,1 ; F 2 et 4 confirmations ; G1 et G3 0,5 et 1,5 ATR ; G2 10 et 30 minutes.

**Critères**, les huit règles ensemble :

1. baisse réduite d'au moins 20 % et 80 % du gain gardé, en 2011-2018 et en 2019-2022 ;
2. gain positif dans les deux périodes à 7 $ par trade et 3 points de glissement par stop ;
3. p sous 5 % après correction de Holm sur 8 règles. Filtres : contre des refus au hasard qui gardent autant de trades (2 000 décalages circulaires). G1 à G3 : contre la base (blocs de 20 séances,
   2 000 tirages), sur le rapport gain / variation ;
4. gain 2015-2022 supérieur à la base.

**Validé** : les quatre. **Prometteur, non prouvé** : 1, 2 et 4, avec p sous 5 % sans correction. Pour information : compte trade par trade (économie sur les perdants, coût sur les gagnants et sur les 5 %
meilleurs trades), et marche en avant qui choisit chaque année la meilleure architecture des 4 années d'avant.

### Étape 8, complément sur « C inverse » (écrit après ses premiers résultats, avant ce calcul)

Pour chercher à le mettre en défaut, sans rien choisir ; 2023-2026 reste fermé. (a) Structure avec 2, 4 et 5 bougies de chaque côté au lieu de 3. (b) p corrigé de sa découverte : 26 filtres
possibles à l'étape 7 (refuser le tiers bas ou haut de chacune des 13 variables, seuils 2011-2018 ; pour la structure, refuser −1 ou +1), maximum sur les 26, 2 000 décalages. (c) Écart avec la base par année,
sans mars 2020, sans les 5 % meilleurs trades, à l'achat et à la vente.

## Étape 9 : contrôle final de C inverse (écrite et enregistrée le 26 décembre 2026, avant l'ouverture, autorisée par l'utilisateur)

Une seule règle, définition figée : refuser un signal si les deux derniers sommets et les deux derniers creux confirmés (3 bougies de 5 minutes de chaque côté) vont déjà dans son sens. Une seule ouverture, du
1er janvier 2023 au 25 septembre 2026. Mêmes frais, mêmes prix, mêmes séances que la base.

**Réussi** seulement si les quatre conditions sont remplies : gain positif ; au moins 80 % du gain de la base ; pire baisse à la minute plus petite ; rapport gain / variation par séance supérieur. Sinon la piste est
**rejetée** et n'est pas retouchée. Pour information, sans effet sur le verdict : résultats par année, achats et ventes, 7 $ par trade, refus au hasard (2 000 décalages), intervalle de l'écart avec la base (blocs de
20 séances), et séances à partir du 28 septembre 2026.

## Étape 10 : axe 4, les sorties (écrite et enregistrée le 26 décembre 2026, avant son calcul)

Branche séparée `claude/nifty-cerf-5cnum7-axe-4`. Deux références figées : **A**, Supertrend original ; **C inverse**, définition de l'étape 9. Entrées jamais modifiées. Le retournement et 15 h 55 restent
toujours actifs. Après une sortie ajoutée, pas de nouveau trade avant le prochain retournement.

**Périodes.** Choix : 2011-2018. Validation : 2019-2022, déjà vue par les 40 sorties de l'étape 2 et par la découverte de C inverse, donc pas neuve. 2023-2026 : consommée, montrée seulement pour un finaliste
et jamais appelée indépendante. **Seule période intacte : les séances à partir du 28 décembre 2026.** Elle n'existe pas encore, donc aucune sortie ne pourra être dite « prouvée » ici.

**Diagnostic**, par référence, sens et période : durée, MFE, MAE, gain abandonné (MFE moins résultat), pertes par retournement, gagnants après un recul d'au moins 1 et 2 ATR, et ce qu'aurait donné chaque trade fermé
par retournement s'il avait été gardé jusqu'à 15 h 55.

**Architectures.** ATR = ATR 10, bougies de 5 minutes finies.

| | Règle | Hypothèse | Valeurs |
|---|---|---|---|
| B. Stop ATR dynamique | stop à k ATR de l'entrée, ATR recalculé à chaque bougie | le stop s'écarte quand le marché s'agite | 2, 3, 4, 6 |
| C1. Trailing ATR | k ATR actuels sous le meilleur prix, ne recule jamais | suit la volatilité du moment | 3, 4, 6, 8 |
| C2. Trailing progressif | après 3 ATR de gain, rend au plus une part f du meilleur gain | serre seulement les trades bien partis | 0,3 ; 0,5 ; 0,7 |
| D. Break-even conditionnel | stop à l'entrée après k ATR de gain **et** un creux (achat) ou sommet (vente) confirmé au-delà de l'entrée | évite de couper les reculs normaux | 1, 2, 3, 4 |
| E. Objectif adaptatif | k fois l'amplitude moyenne des 20 séances d'avant | un objectif à l'échelle du marché ; prolonge la piste de 800 $ | 0,5 ; 0,75 ; 1 ; 1,25 |
| F. Sortie partielle | moitié à l'objectif E, moitié sortie d'origine, ramené à 1 contrat | garde les longs trades | mêmes valeurs |
| G1. Stagnation | sortie si aucun nouveau meilleur prix depuis n bougies | la tendance ne progresse plus | 12, 24, 36 |
| G2. Perte de force | sortie si l'efficacité sur 12 bougies devient contraire d'au moins x | le mouvement se retourne avant la ligne | 0,3 ; 0,5 ; 0,7 |
| H1. Régime de tendance | sortie quand une tendance contraire de force f apparaît (mesures de l'étape 7) | le régime ne soutient plus le trade | 0,5 ; 0,67 ; 0,8 |
| H2. Régime de structure | sortie quand la structure devient contraire (k bougies de chaque côté) | même idée, avec les sommets et creux | 2, 3, 4 |

F demande 2 MNQ : impossible à la taille de référence, montrée pour information, jamais retenue à 1 MNQ. Stops : actifs dès l'entrée, à leur prix ou à l'ouverture si elle est au-delà, 1 point de plus ;
le meilleur prix n'utilise que les minutes finies. Objectif : dépassé d'un tick. G et H : décision à la clôture de la bougie, exécution à l'ouverture suivante.

**Achats et ventes séparés.** Chaque valeur est jugée trois fois : sur les achats seuls, sur les ventes seules, sur l'ensemble ; chaque fois contre la même partie de sa référence. Pour chaque famille, sens et
référence, la valeur est choisie sur 2011-2018 seulement (meilleur rapport gain / variation).

**Critères pour la valeur choisie**

1. baisse réduite d'au moins 20 % et 80 % du gain gardé, en 2011-2018 et en 2019-2022 ;
2. gain positif dans les deux périodes à 7 $ par trade et 3 points par stop ;
3. au moins deux tiers des valeurs voisines remplissent aussi le critère 1 ;
4. rapport gain / variation meilleur que la référence, 2011-2022, p sous 5 % après correction sur **toutes** les valeurs, sens et références (blocs de 20 séances, 2 000 tirages, maximum des écarts normalisés) ;
5. marche en avant 2015-2022, valeur rechoisie chaque année sur les 4 années d'avant, supérieure à la référence.

**Retenue** : les cinq. **Prometteuse** : 1, 2, 3 et 5, avec p sous 5 % sans correction. **I. Combinaison** : seulement entre éléments au moins prometteurs pour la même référence, au plus deux.

## Étape 11 : axe 5, le risque et le challenge (écrite et enregistrée le 26 décembre 2026, avant son calcul)

Branche séparée `claude/nifty-cerf-5cnum7-axe-5`. Références figées : A et C inverse. Entrées et sorties d'origine, 1 MNQ. Avec 1 contrat, réduire le risque veut dire ne pas prendre le trade.

**Compte**, comme à l'étape 5 : +3 000 $ (fermeture à +3 050 $), perte permise 2 500 $, planchers intraday fixe, EOD, EOD vérifié le soir et trailing en temps réel, 3 $ par trade et 1 point de plus quand une limite coupe.
Monte Carlo : 10 000 comptes, journées entières tirées par blocs de 5, 504 séances au plus. Réservoirs : 2011-2018, 2019-2022, 2011-2022, et 2023-25 septembre 2026, **période consommée**, montrée pour les deux références seulement
(et un finaliste). C inverse a été trouvée sur 2011-2022 : ses chances y sont flattées.

**Partie 1.** Chances de réussite, d'échec, durées et premier retrait (règles de l'étape 5) pour A et C inverse, avec le repère pile ou face. Réponse « oui » seulement avec le seuil de l'étape 5 : au moins 60 % de réussite, au plus
30 % de perte et 10 points de mieux que pile ou face, avec EOD et trailing, sur 2011-2022 et 2023-2026.

**Partie 2. Sept protections, une valeur principale chacune**

| | Règle | Hypothèse | Voisines montrées, jamais choisies |
|---|---|---|---|
| L1 | perte du jour limitée à 400 $ | déjà testée sur A, nouvelle sur C inverse | 300, 500 |
| L2 | perte du jour limitée à 25 % de la marge, arrêt sous 150 $ | déjà testée sur A, nouvelle sur C inverse | 15 %, 40 % |
| P1 | après 4 trades perdants de suite, même sur plusieurs jours, plus d'entrée jusqu'à la fin de la séance suivante | les pertes viennent par séries | 3, 5, 6 |
| P2 | pas de trade tant que le gain cumulé de la référence, suivi en virtuel, est sous sa moyenne de 20 séances | s'arrêter pendant l'usure lente | 10, 40 |
| P3 | trade refusé si la distance au Supertrend dépasse 300 $ | risque adapté à la volatilité | 200, 400 |
| P4 | après 400 $ de gain du jour, gains en cours compris, arrêt du jour si la moitié est rendue | protéger la journée | 300, 600 |
| P5 | dès que le compte dépasse +1 500 $, perte du jour limitée à la moitié du gain acquis | protéger les bénéfices accumulés | 1 000, 2 000 |

P1, P2 et P3 sont calculées dans l'ordre réel de l'histoire, puis les journées sont tirées. P4 utilise le meilleur gain des minutes finies.

**Critères**, par rapport à la même référence

1. chances de réussite : au moins +5 points en moyenne sur quatre cases (EOD et trailing, 2011-2018 et 2019-2022), et aucune case en baisse ;
2. au moins 80 % du gain de la référence sans compte dans les deux périodes (sauf L2 et P5, qui n'existent que dans un compte) ;
3. au moins deux tiers des voisines améliorent aussi la moyenne ;
4. p sous 5 % après correction de Holm sur 14 essais (7 règles, 2 références) : 200 histoires 2011-2022 refaites par blocs de 60 séances, mêmes tirages pour la règle et sa référence, part des histoires sans progrès.

**Retenue** : les quatre. **Prometteuse** : 1 à 3 et p sous 5 % sans correction. Combinaison seulement entre deux règles au moins prometteuses.

**Partie 3, pour information.** Taille fictive de 0,5 et 0,25 MNQ, frais réduits d'autant : impossible à trader, sert seulement à savoir si des variations plus petites en dollars aideraient.
