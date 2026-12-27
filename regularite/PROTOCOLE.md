# Protocole : une stratégie plus régulière et plus rapide pour un challenge 50K

Écrit et scellé le 27 décembre 2026, avant toute ligne de code et avant tout test de stratégie. Les règles ci-dessous ne changent plus. Une correction de bogue est notée au journal avec sa raison ; elle ne change jamais un seuil.

## 1. Ce qui est cherché

Une stratégie sur le NQ plus régulière et plus rapide que « Zone + C2 + Q1 à 1 MNQ », sans plus de risque de perdre le compte. Si aucune ne remplit les critères du point 8, la réponse sera « aucune ».

Rien d'existant n'est modifié. La recherche vit dans un dossier neuf (`regularite/`) et une branche neuve. Les prix ne sont jamais publiés (licence CME) : seulement le code, les totaux et les empreintes.

## 2. Repères à battre (remesurés, 1 MNQ, au prix d'aujourd'hui, 2014 à 2026, 3 231 séances)

| Repère | Semaines positives | Mois positifs | Sharpe annuel | Part des 10 meilleures séances |
|---|---|---|---|---|
| Zone + C2 + Q1 | 45,0 % | 62,2 % | 1,26 | 30 % |
| Zone + Q1, Supertrend en secours | 53,4 % | 68,6 % | 1,43 | 24 % |
| Zone + Q1, C inverse en secours | 53,2 % | 67,3 % | 1,32 | 27 % |
| Supertrend 10-3 | 54,0 % | 54,5 % | 0,77 | 28 % |
| C inverse | 54,0 % | 54,5 % | 1,01 | 27 % |

Un repère de plus sera calculé : « Zone + C2 + Q1 » mise à parts égales avec le modèle appris et la nuit (voir K3). Zone + C2 + Q1 ayant été choisie après coup, ce repère est flatté.

## 3. Données et périodes

- NQ à la minute, 9 h 30 - 16 h (New York), du 3 janvier 2011 au 23 décembre 2026, séances complètes. ES à la minute jusqu'au 25 septembre 2026. NQ et ES à l'heure, nuit comprise, jusqu'au 28 septembre 2026. Les règles qui ont besoin de la nuit ou de l'ES ne jouent plus après ces dates.
- **Développement : 2011 à 2018.** Seule période où le code et les réglages généraux peuvent encore bouger ; chaque essai est noté.
- **Validation : 2019 à 2022.** Ouverte une seule fois, sur des règles gelées.
- **Dernier contrôle : 2023 au 23 décembre 2026.** Ouvert une seule fois, après la validation.
- **Aucune de ces périodes n'est vierge** : elles ont servi aux recherches précédentes. Le seul vrai test indépendant est la suite des séances à partir du 28 décembre 2026.
- Un signal est calculé à la clôture d'une minute et exécuté à l'ouverture de la suivante. Tout est à plat à 16 h.

## 4. Frais

1 $ par ordre et par MNQ, plus 1 tick de glissement par ordre (0,50 $) : 3 $ l'aller-retour. La nuit, 2 ticks par ordre : 4 $ l'aller-retour. Les frais sont comptés sur la position nette. Contrôles à 6 $ et 9 $, puis avec une minute de retard. Les mouvements passés sont ramenés au prix d'aujourd'hui (NQ à 28 143,50, soit 56 287 $ par MNQ).

## 5. Les familles testées

**On teste des familles, pas des réglages.** Chaque famille a une petite grille fixée ici. Son résultat est celui de la **position moyenne de toutes ses variantes**. On ne garde donc jamais « le meilleur réglage ».

Notations : P = clôture de la minute ; O = ouverture de 9 h 30 ; PC = clôture de la veille, même contrat ; VW = VWAP depuis 9 h 30 ; u = mouvement habituel depuis l'ouverture à cette minute (moyenne des 14 dernières séances complètes) ; pas = intervalle entre deux décisions, en minutes, de 10 h à 15 h 30. « borné » = ramené entre −1 et +1.

| N° | Famille | Règle exacte | Variantes |
|---|---|---|---|
| F1 | Zone de bruit (Zarattini, Aziz, Barbon 2024) | Achat si P > max(O, PC) × (1 + a·u), vente à l'inverse. Sortie au plus serré de la limite et du VWAP. Sans Q1 ni C2. | a = 0,8 ; 1 ; 1,2 × pas 5, 15, 30 : 9 |
| F2 | Cassure de l'ouverture (Crabel 1990) | Fourchette des k premières minutes. Entrée dès une clôture au-delà. Sortie si une clôture repasse le bord opposé, ou le milieu. Un trade par sens et par séance. | k = 5, 15, 30, 60 × 2 sorties : 8 |
| F3 | Momentum temporel (Moskowitz et al. 2012 ; Gao et al. 2018) | Position = mouvement des L dernières minutes ÷ mouvement habituel sur L, borné. La fenêtre peut remonter à la veille. | L = 30, 60, 120, 240 × pas 15, 30 : 8 |
| F4 | Tendance autour du VWAP (Zarattini, Aziz 2023) | Achat si P/VW − 1 > b·u, vente à l'inverse. Sortie quand P repasse le VWAP. | b = 0 ; 0,25 ; 0,5 ; 1 × pas 5, 30 : 8 |
| F5 | Cassure des extrêmes récents | Achat au-dessus du plus haut des J dernières séances, vente sous le plus bas. Sortie au retour sous le niveau, ou au milieu de la fourchette. | J = 1, 2, 5 × 2 sorties × pas 5, 30 : 12 |
| F6 | Repli dans la tendance | Tendance quand P/O − 1 dépasse a·u. Après un retour au repère (VWAP, ou moyenne exponentielle de 20 barres de 5 minutes), entrée quand une clôture de 5 minutes dépasse le sommet de la barre précédente. Arrêt sous le creux du repli. Sortie le soir, ou à l'extrême du jour. | a = 0,5 ; 1 × 2 repères × 2 sorties : 8 |
| F7 | Retour à la moyenne | Vente si (P/VW − 1)/u > k, achat à l'inverse. Sortie au VWAP, ou à mi-chemin ; arrêt à k + 1. Et RSI(2) en 5 minutes : achat sous 10, vente au-dessus de 90, sortie à 50, avec ou sans condition de calme (P à moins de u de O). | k = 0,5 ; 0,75 ; 1 × 2 sorties, plus 2 RSI : 8 |
| F8 | Fausse cassure (Raschke, Connors 1995) | Le prix dépasse un niveau puis clôture de nouveau dedans en moins de N minutes : on prend l'autre sens. Arrêt au-delà de l'extrême. Sortie le soir, ou au milieu. Un trade par sens. | niveaux : veille, 5 séances, 30 premières minutes × N = 15, 60 × 2 sorties : 12 |
| F9 | Compression puis expansion (Crabel 1990) | F2 (k = 15, 30, bord opposé), seulement après une séance resserrée : plus petite amplitude de 4 ou 7 séances, séance intérieure, ou volatilité 5 séances < 0,8 × 60 séances. | 4 conditions × 2 : 8 |
| F10 | Fin de séance (Gao et al. 2018 ; Heston et al. 2010) | À 15 h ou 15 h 30, position = mouvement depuis PC, ou depuis O, ÷ mouvement habituel, borné, tenue jusqu'à 16 h. Et : même demi-heure, moyenne des 5 ou 20 dernières séances. | 4 + 2 : 6 |
| F11 | Calendrier | Achat de 9 h 30 à 16 h : dernière séance du mois et trois premières ; semaine d'expiration des options ; veille de jour férié. Jour de la Fed, de 9 h 30 à 14 h. | 4 |
| F12 | Nuit | Achat à 18 h, vente à 9 h 30 : toutes les nuits, ou après une séance en baisse ; sans arrêt, arrêt 0,5 % ou 1 % (clôtures d'une heure). Et : minuit → 9 h 30 ; 2 h → 4 h. | 6 + 2 : 8 |
| F13 | Séance européenne | À 4 h, 5 h ou 6 h, position = mouvement depuis 18 h, ou depuis 3 h, ÷ habituel, borné, tenue jusqu'à 9 h 30. | 3 × 2 : 6 |
| F14 | Niveaux de la nuit | Comme F5, avec le plus haut et le plus bas de 18 h à 9 h. | 2 sorties × pas 5, 30 : 4 |
| F15 | L'ES en avance sur le NQ | Position = (bêta × mouvement de l'ES − mouvement du NQ) sur L minutes ÷ habituel, borné. | L = 5, 10, 15, 30 × pas 5, 15 : 8 |
| F16 | Force relative NQ contre ES | Position = (mouvement du NQ − bêta × ES) ÷ habituel, borné, pas 30. | depuis O, 60, 120, 240 : 4 |
| M | Modèle appris | Voir point 6. | 1 |

Total : 121 variantes, 17 résultats. F1 à F11 sont refaites sur l'ES, comme preuve de plus ou de moins, jamais comme sélection.

**Flux d'ordres et carnet : pas de nouveau test de direction.** Il n'existe que 131 séances de flux, et aucun carnet profond. Avec 131 séances, on ne peut détecter qu'un Sharpe supérieur à 3,5. Plus de 150 000 réglages ont déjà été essayés dessus, sans résultat qui tienne.

## 6. Le modèle appris (M)

- Toutes les 15 minutes de 10 h à 15 h 15. 21 mesures tirées du seul marché traité, divisées par leur valeur habituelle : mouvements depuis l'ouverture, depuis la veille, sur 5, 15, 30, 60 et 120 minutes ; écart d'ouverture ; distance au VWAP ; place dans la fourchette du jour et de la veille ; amplitude et volume du jour ; volume des 15 dernières minutes ; mouvement de la veille, de 5 et de 20 séances ; volatilité 5/60 ; rectitude du chemin ; heure ; jour.
- Cibles : mouvement jusqu'à 60 minutes plus tard, et jusqu'à 16 h.
- Moyenne de deux modèles : régression ridge, et XGBoost (profondeur 3, 200 arbres, pas 0,05, moitié des lignes et des colonnes, 500 observations par feuille). Aucun réglage n'est cherché.
- Apprentissage sur NQ et ES ensemble, uniquement sur les années passées, avec 5 séances de coupure. Réappris chaque 1er janvier. Premières prédictions : 2014.
- Position = prévision ÷ (1,5 × son écart-type à l'apprentissage), bornée. Elle ne change que si l'écart dépasse 0,2.

## 7. Les quatre candidates

La taille s'adapte à la volatilité : position × 1 % ÷ volatilité des 20 dernières séances, coefficient limité entre 0,4 et 2,5. Les contrats sont entiers. La position ne change que si la cible s'en écarte de plus de 0,6 contrat. La nuit, si la part voulue est inférieure à 0,6 MNQ, elle est jouée en MES entiers (1 $ et 2 ticks par ordre, soit 7 $ l'aller-retour).

- **K1, tout le portefeuille** : F1 à F16 et M.
- **K2, de jour, NQ seul** : F1 à F11 et M. Elle se suit avec les seuls prix qui arrivent déjà chaque jour.
- **K3, trois sources à parts de risque égales** : la continuation (moyenne de F1 à F5), le modèle M, la nuit F12. Le risque de chaque source est mesuré sur le passé (pour M en 2014, sur l'année d'apprentissage). Aucun choix fondé sur les gains.
- **K4, continuation seule** : moyenne de F1 à F5.

Poids de K1 et K2, recalculés chaque 1er janvier avec le seul passé, à partir de 2014 : le Sharpe observé de chaque source est rapproché de zéro (a priori de moyenne nulle et d'écart-type 0,5 par an) ; corrélations rapprochées de zéro pour moitié ; poids positifs seulement ; 40 % du risque au plus par source. Une source qui perd reçoit zéro ; elle n'est jamais inversée.

Biais assumé : les familles viennent de la littérature, mais je connais déjà les recherches précédentes, qui montrent que le NQ prolonge ses mouvements en séance. K3 et K4 en profitent. Aucun calcul ne corrige cela ; seul le futur le peut.

## 8. Critères, fixés avant de voir un résultat

Mesures de 2014 au 23 décembre 2026, avec poids et modèles calculés sur le seul passé, contrats entiers, frais compris, risque visé 250 $ par séance.

1. **Réelle** : t ≥ 3 ; encore sous 5 % après correction pour les quatre candidates ; au plus 1 jumeau de bruit sur 100 fait aussi bien.
2. **Stable** : gain positif sur chacune des trois périodes (2014-2018, 2019-2022, 2023-2026) et au moins 10 années sur 13. En validation (2019-2022), t ≥ 1,65.
3. **Régulière** : au moins 55 % des semaines et 70 % des mois positifs ; au moins 50 % et 62 % dans chaque période.
4. **Peu dépendante** : positive dans chaque période sans ses 10 meilleures séances ; ces 10 séances font au plus 20 % du gain total.
5. **Résistante** : positive dans chaque période à 6 $ l'aller-retour, et avec une minute de retard ; t ≥ 2 à 6 $.
6. **Utile** : au moins un profil réussit 40 % des challenges en trois mois et perd au plus 35 % des comptes au total ; et au moins 30 % en trois mois sur 2023-2026.
7. **Meilleure que l'existant** : Sharpe supérieur à celui du meilleur repère du point 2, sur les mêmes séances ; l'écart est donné avec son intervalle à 95 %.

Sept critères remplis : **candidate au test futur**. Critères 1, 2 et 5 remplis seulement : **à surveiller**. Sinon : **rejetée**. Aucune ne sera appelée « validée ».

## 9. Garde-fous

- **Jumeaux de bruit** : 200 faux marchés. Chaque minute garde sa taille, son heure et sa volatilité, mais son sens est tiré à pile ou face (le même pour NQ et ES). Toute la chaîne y repasse : familles, modèle, poids, candidates. C'est la mesure de ce que la méthode fabrique sur du hasard.
- **Références au hasard** : mêmes positions, appliquées aux mouvements d'une autre séance de volatilité proche (10 000 tirages).
- **Tests multiples** : max-T sur les 17 familles et sur les 4 candidates ; Sharpe corrigé du nombre d'essais, y compris les millions d'essais déjà faits dans le projet (2,5 millions de configurations, et 27 millions de règles du radar).
- **Ce qui apporte quoi** : K4, puis + M, puis + nuit ; taille constante contre taille ajustée ; contrats entiers contre fractions ; retrait d'une source à la fois.
- **Régimes** : volatilité basse, moyenne, haute (seuils de 2011-2018) ; tendance sur 20 séances en hausse ou en baisse.
- **Monte Carlo** : blocs de 20 séances consécutives, 10 000 trajectoires, et tous les vrais départs historiques.

## 10. Les trois profils

Même signal, trois niveaux de risque. Le risque est l'écart-type du gain par séance, réglé sur le passé. La taille variable vient d'un calcul de pure mathématique, qui ne voit aucun prix : la taille qui donne le plus de chances d'atteindre l'objectif dans le délai, selon le solde et la marge restante, en supposant un Sharpe de 1 seulement.

| Profil | Risque par séance | Arrêt du jour |
|---|---|---|
| Prudent | 150 $, fixe | 500 $ |
| Équilibré | variable, 100 à 300 $ (délai visé : 6 mois) | 750 $ |
| Agressif | variable, 150 à 500 $ (délai visé : 3 mois) | 1 000 $ |

Contrôles à risque fixe : 100, 150, 200, 250, 300, 400 et 500 $.

## 11. Le challenge

- Règle de référence : 50 000 $, réussi à +3 000 $ le soir ou +3 050 $ en séance, plancher 2 500 $ sous le plus haut du soir, bloqué à +100 $, contrôlé minute par minute.
- Puis les règles relevées dans le projet, **à confirmer auprès de chaque firme** : Bulenox option 1 (plancher suivi en direct) et option 2 (limite du jour 1 100 $, 30 jours), Apex Legacy, et les comptes à 2 000 $ de perte (Topstep, Tradeify, Lucid, avec leur règle de régularité).
- Mesures : réussite, échec, délai, et perte du compte financé à 3, 6 et 12 mois (contrat Bulenox Master, seul contrat connu).

## 12. Le test futur

Toute candidate retenue est gelée, avec son empreinte. Elle est suivie sans ordre réel à partir du 28 décembre 2026. Lectures prévues à 60, 125, 250 et 500 séances, avec un partage de l'erreur (O'Brien-Fleming). Il faut environ 690 séances pour confirmer un Sharpe de 1,5 ; 60 séances ne peuvent que détecter un échec grave.
