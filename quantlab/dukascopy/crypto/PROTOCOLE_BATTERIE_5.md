# Batterie 5 — le gaz naturel la nuit, après les prévisions météo : protocole

Version 2, 29 décembre 2026 (corrigée après contre-lecture, partie 12). Laboratoire FLUXES. Écrit avant tout calcul de gain sur les vrais cours de nuit.

## 1. La question

La batterie 3 a montré que la nuit, le gaz bouge dans le sens de la nouvelle prévision américaine (t 6,9), mais qu'il ne reste rien à prendre après 9 h 35 à New York. Ce t de 6,9 mesure une **réaction** : la fenêtre va de la clôture de la veille à 9 h 35 et contient l'heure de publication. Pour en profiter, il aurait fallu connaître la prévision avant tout le monde.

**Question de cette batterie : après la mise en ligne réelle d'une prévision, reste-t-il un mouvement assez grand pour payer les frais ?** Dans le sens de la prévision (suite) ou en sens contraire (retour) ?

Mécanisme qui pourrait laisser quelque chose : la nuit, peu de monde ; les bureaux américains arrivent entre 7 h et 9 h ; la prévision européenne, plus suivie, sort après l'américaine et change souvent dans le même sens. Mécanisme contraire : des programmes lisent les prévisions en quelques secondes et le prix s'ajuste pendant la publication. Chance de succès estimée d'avance : 5 à 8 %.

## 2. Données

**Météo.** Prévision d'ensemble américaine GEFS, archive publique de la NOAA. Température à 2 mètres, moyenne des membres, 50 plus grandes agglomérations (mêmes villes et mêmes poids que la batterie 3). Quatre passes entourent la nuit de la séance D :

| Passe | Début (UTC) | Devient lisible en entier (médiane, New York) |
|---|---|---|
| 12 h de la veille | 12 h UTC du jour **calendaire** précédent | vers 12 h 25 – 13 h 45, la veille |
| 18 h de la veille | 18 h UTC du jour calendaire précédent | vers 18 h 25 – 19 h 45 |
| 0 h | 0 h UTC de D | vers 0 h 25 – 1 h 50 |
| 6 h | 6 h UTC de D | vers 6 h 20 – 7 h 45 |

Ce sont les prévisions diffusées en temps réel à l'époque, pas des prévisions refaites après coup.

**Heure réelle de publication.** Heure à laquelle **tous** les jours utilisés sont en ligne dans l'archive publique : le plus tardif des fichiers de D + 1 à D + 12 (de D + 1 à D + 9 pour la publication partielle, partie 5). Elle est connue pour les passes qui débutent le 1er septembre 2018 ou après. Avant, l'archive a été versée en bloc : l'heure est inconnue, et on prend une heure prudente, **6 heures après le début de la passe** (5 h 50 pour D + 9) : en 2018-2020, environ 99 % des passes étaient lisibles à ce moment-là. Une passe complète plus de **9 heures** après son début est **absente** : c'est surtout le cas de fichiers réparés des jours ou des mois plus tard. Les professionnels reçoivent les mêmes fichiers par d'autres canaux, parfois quelques minutes plus tôt.

**Cours.** Gaz naturel, jour et nuit, bougies d'une minute, prix acheteur et vendeur : contrat GAS.CMD/USD de la banque Dukascopy. **Ce n'est pas le contrat NG du CME** : c'est un CFD qui le suit, avec son propre écart acheteur-vendeur. Les différences sont mesurées avant le scellement (partie 10).

## 3. Signaux

1. **Demande prévue** d'un jour : moyenne des villes, pondérée par la population, de |température en Fahrenheit − 65|.
2. **Révision** entre deux passes a puis b : somme, sur les 12 jours prévus (0 h UTC de D + 1 à D + 12), de demande(b) − demande(a). Un jour absent d'une des deux passes ne compte pas ; il en faut au moins 8.
3. **z** : (révision − moyenne) ÷ écart type (n − 1) des révisions des 60 séances de Bourse précédentes, dont au moins 36 présentes. Le jour lui-même n'y entre pas.

| Signal | Révision | Connu à la publication de |
|---|---|---|
| 18h | 12 h → 18 h | 18 h |
| 0h | 18 h → 0 h | 0 h |
| 6h | 0 h → 6 h | 6 h |
| 18h+0h | 12 h → 0 h | 0 h |
| 18h+0h+6h | 12 h → 6 h | 6 h |

Trois signaux **partiels** (« 18h, 9 jours », « 0h, 9 jours », « 6h, 9 jours ») sont les trois premiers, calculés sur les 9 premiers jours prévus seulement (il en faut au moins 6), et connus dès que les 9 premiers jours sont lisibles : 9 à 32 minutes plus tôt en général. La passe de référence, elle, doit être complète.

Un signal joue si |z| ≥ 1. Surprise haussière : z ≥ 1 (plus de demande). Surprise baissière : z ≤ −1.
Il n'y a pas de signal si l'une des deux passes est absente, ou si la passe de référence a (12 jours) n'a pas été mise en ligne **avant** la passe b.

## 4. Moments

- **E0** : première minute multiple de 5 située au moins **5 minutes** après la publication (temps de télécharger et de calculer).
- **Entrée** : E0 + délai, délai de 0, 30 ou 60 minutes.
- **Sortie** : 15, 30, 60 ou 120 minutes après l'entrée, ou **prochaine séance** (9 h 35 à New York le jour D, l'heure où commence la batterie 3).
- **Prix** : ouverture de la première minute cotée entre l'instant voulu et 5 minutes plus tard, **bornes comprises** (6 minutes possibles). Rien de coté : pas de trade.
- **Séances** : jours pleins du CME (même calendrier que les batteries précédentes).

## 5. Les 389 variantes (essais 81 à 469)

| Famille | Règle | Nombre |
|---|---|---|
| Deux sens | position = signe de z (**direct** : suite) ou le contraire (**inverse** : retour) | 5 signaux × 3 délais × 5 sorties × 2 = 150 |
| Achat seul | achat si z ≥ 1 | 5 × 3 × 5 = 75 |
| Vente seule | vente si z ≤ −1 | 5 × 3 × 5 = 75 |
| Après confirmation | signaux 18h, 0h, 6h ; seulement si la première réaction va déjà dans le sens de z et vaut au moins la moitié de sa taille habituelle ; direct ou inverse | 3 × 5 × 2 = 30 |
| Sur correction | signaux 18h, 0h, 6h ; même condition, puis ordre à mi-chemin de la première réaction, valable 120 minutes ; sortie 60 ou 120 minutes après l'exécution, ou prochaine séance | 3 × 3 = 9 |
| Passes d'accord | signaux 18h+0h et 18h+0h+6h ; seulement si chaque révision qui les compose existe (passes complètes dans l'ordre) et a le signe de z ; direct ou inverse | 2 × 5 × 2 = 20 |
| Publication partielle | les trois signaux partiels ; entrée 5 minutes au moins après la mise en ligne du 9e jour, sans attendre la suite ; direct ou inverse | 3 × 5 × 2 = 30 |

- Délai 0 pour les quatre dernières familles.
- Ordre des numéros : celui du tableau ; dans chaque famille, signal, puis délai, puis sortie, puis sens (direct, inverse) ou côté (achat, vente).
- **Première réaction** : variation du milieu entre la première minute cotée à partir de 3 h 15 après le début de la passe (rien n'est encore publié) et E0 ; sa taille habituelle est calculée comme celle des autres fenêtres (partie 6).
- **Sur correction** : limite L = prix de départ × (1 + réaction ÷ 2). Exécution à la première minute, à partir de E0 et avant E0 + 120 minutes, où le milieu dépasse L d'au moins 0,001 $ (le milieu des plus bas pour un achat, des plus hauts pour une vente). Prix payé : L. Si la sortie n'est pas après l'exécution : pas de trade.

## 6. Gains et frais

- **Milieu** = moyenne des prix acheteur et vendeur. **Gain brut** = position × (milieu à la sortie ÷ prix d'entrée − 1).
- **Unité** : mouvement habituel de la fenêtre = racine de la moyenne des carrés de ses 30 dernières variations présentes (au moins 20), séances pleines précédentes seulement, avec les mêmes signal, délai et sortie (délai 0 pour « sur correction »). Une séance où le signal n'existe pas (passe absente ou dans le désordre) n'a pas de fenêtre et ne compte pas dans cette moyenne ; le seuil |z| ≥ 1 n'y joue aucun rôle.
- **Frais** d'un aller-retour, contrat NG (10 000 MMBtu) : **25 $** (2 commissions de 2,50 $, un pas de cotation de 10 $ à l'entrée et un à la sortie), soit 25 ÷ (10 000 × prix d'entrée). C'est le gain net de ce protocole. **Frais sévères** : 50 $.
- **Micro-contrat MNG** (1 000 MMBtu) : 4 $ par aller-retour, soit 1,6 fois plus cher en proportion. Son gain net et son t sont donnés à part pour chaque variante, ainsi que son gain avec 8 $ de frais, sans doute plus proche de la réalité la nuit. La batterie 3 comptait 4 $.
- **Gain aux prix du CFD** : achat au prix vendeur, vente au prix acheteur (« sur correction » : la limite, augmentée ou diminuée du demi-écart du moment), sans autre frais. Rendu pour information : c'est le seul prix de nuit réellement négociable de nos données, mais chez un courtier, pas au CME.

## 7. Chiffres rendus pour chaque variante

Nombre de trades, taux de réussite, espérance brute et nette, gain moyen, perte moyenne, facteur de profit, Sharpe, Sortino, baisse maximale, intervalle à 95 % par blocs de 10 séances, t (le plus proche de zéro du t simple et du t de Newey-West à 5 retards, comme les batteries 1 à 4), résultat avec frais sévères, au prix du CFD, sans les 5 meilleurs trades, avec une entrée 5 minutes plus tard ; par année, par saison (hiver novembre-mars, été juin-septembre, intersaison), par régime de volatilité (mouvement habituel de la nuit au-dessus ou au-dessous de sa médiane des 250 séances précédentes), après une pause (week-end, jour férié) ou non, position longue ou courte, heures de publication vérifiées ou prudentes.

**Vitesse de réaction** (analyse, pas une stratégie) : pour chaque signal, pente sur z de la variation du prix depuis le début de la passe, toutes les 5 minutes jusqu'à 9 h 35, avec un intervalle à 95 % par blocs. Avant la publication, elle doit être nulle.

**Ce qui reste après la publication** (analyse, pas une stratégie) : pour chaque signal, sans seuil et toutes séances confondues, pente sur z de la première réaction, puis de la variation entre E0 et chacune des cinq sorties, avec un intervalle à 95 % par blocs, en mouvements habituels et en points de base. C'est la réponse la plus précise à la question de la partie 1 : si le haut de l'intervalle, multiplié par le |z| moyen des séances jouées, reste sous les frais, **ce qui reste est trop petit pour être pris**, même s'il existe.

## 8. Périodes

| | Séances |
|---|---|
| Découverte | 3 janvier 2017 → 31 décembre 2021 |
| Confirmation, ouverte **une seule fois**, seulement pour les candidates | 3 janvier 2022 → 20 octobre 2026 |

Pendant la découverte, ni les cours ni la météo de 2022 à 2026 ne sont téléchargés.
La découverte n'est pas vierge : la batterie 3 l'a utilisée pour la réaction de la nuit entière et pour la journée. Aucun cours entre 16 h et 9 h 30 n'y a été regardé.

## 9. Choix des candidates et décision

**Correction pour essais multiples.** Méthode de Romano et Wolf : séances tirées par blocs de 10, les mêmes pour les 389 variantes ; pour chacune, probabilité que la meilleure de toutes les variantes fasse aussi bien par chance, sur les gains nets et sur les gains bruts. Elle est donnée **pour information** et n'entre dans aucune décision : le tri se fait par la règle des candidates, puis par la confirmation. Aussi rendues : probabilité de surapprentissage (Bailey et coll., 16 blocs) et Sharpe de la meilleure variante corrigé du nombre d'essais.

**Candidates**, règle écrite avant tout résultat. Une variante est candidate si elle remplit **toutes** ces conditions en découverte :

1. au moins 60 trades ;
2. t net ≥ **2** ;
3. au moins deux tiers des cases voisines de la grille (délai ou sortie d'à côté) ont un gain net positif ;
4. gain net positif sans ses 5 meilleurs trades ;
5. au moins 3 années positives sur 5 ;
6. gain net positif avec une entrée 5 minutes plus tard.

Au plus **3** candidates, par t décroissant, une seule par signal, famille et sens. **Aucune candidate : la confirmation reste fermée et la conclusion est « aucun edge ».**

**Décision en confirmation**, pour chaque candidate :

- **non conclue** s'il y a moins de 31 trades ; **rejetée** si le gain net est négatif ou nul ; **non conclue** s'il est positif avec un t inférieur à 2, ou si sa probabilité corrigée du nombre de candidates (Holm, un seul côté) dépasse 5 % ;
- **indice** si le t net atteint 2 en découverte et en confirmation ;
- **retenue** si, en plus, le t net atteint **4,7** sur l'ensemble et si les cinq conditions de solidité sont remplies : mieux que 95 % des mêmes règles jouées avec les signaux d'autres nuits ; deux tiers des années positives ; positive en confirmation sans ses 5 meilleurs trades ; positive avec toutes les règles voisines et au moins la moitié du gain en moyenne ; positive avec les frais sévères.

Règles voisines : seuil 0,75 et 1,25 ; mémoire de 40 et 120 séances ; 7 jours de prévision au lieu de 12 (6 au lieu de 9 pour les signaux partiels) ; entrée 5 et 15 minutes plus tard.

**Le vrai contrat.** Une variante n'est « retenue » que si ses trades tiennent aussi sur le contrat NG du CME (bougies d'une heure, du 31 mai 2024 au 20 octobre 2026). Règle : entrée et sortie repoussées à l'heure pleine suivante, à l'ouverture de la bougie qui commence à cette heure-là, sur le contrat comme sur le CFD ; les nuits où les deux variations diffèrent de plus de 3 % (changement d'échéance) sont écartées et comptées ; il faut au moins 31 trades, un gain brut moyen positif sur le contrat et une corrélation d'au moins 0,8 entre les deux séries de gains. Ce contrôle n'est possible que pour les sorties à 120 minutes et à la prochaine séance : une variante plus courte est au mieux un « indice ».

**Traduction dans la conclusion** : rien ne passe la découverte, ou tout est rejeté en confirmation → « aucun edge » ; indice → « piste prometteuse » ; retenue → « edge validé ». Le mot « piste » garde son sens : par chance seule, une candidate sans avantage devient un indice dans 5 % des cas au plus.

**Risque d'erreur** : la part de ces 389 essais dans les 5 % du laboratoire est 5 % × (1/81 − 1/470) = 0,051 %, soit 0,00013 % par essai : t de 4,7 sur l'ensemble.

**Chances de détection.** Chaque signal joue environ 380 fois en découverte (190 fois de chaque côté). Pour atteindre un t de 2, il faut un gain net moyen de 0,10 mouvement habituel dans les deux sens réunis, 0,15 d'un seul côté. La réaction entière de la nuit valait 0,45.

## 10. Contrôles avant le scellement

**Programme**, sur des cours inventés et la vraie météo. Aucun vrai cours de nuit.

| Contrôle | Résultat |
|---|---|
| Deux programmes écrits séparément (le second à partir du seul texte) | mêmes 102 923 positions, mêmes gains à 1e-15 près |
| 120 marchés inventés sans aucun avantage | t brut ≥ 2 dans 2,2 % des cas et ≤ −2 dans 2,4 % ; correction de Romano et Wolf franchie dans 3,3 % des marchés ; une fausse candidate au moins dans 13 marchés sur 120 |
| Avantage caché dans les cours | retrouvé, au bon endroit et avec la bonne taille |
| Tous les cours et toute la météo d'après l'entrée remplacés par n'importe quoi | aucune décision changée (2 739 décisions comparées) |
| Toute température mise en ligne après l'entrée remplacée, fichier par fichier, d'après les relevés d'heures bruts | aucune décision changée |
| Répétition du scellement et du lancement | un second lancement, une confirmation sans contre-calcul et un protocole modifié sont refusés |
| Contrôle sur le vrai contrat, avec un contrat lié puis un contrat sans rapport | accepté, puis refusé |

Une fausse candidate en découverte est donc possible (environ un marché sur dix) : c'est la confirmation qui décide.

**Cours de nuit.** (à remplir après téléchargement, sans aucun signal)

## 11. Limites connues d'avance

- Cours d'un courtier, pas du CME. Le vrai contrat NG n'est en main, la nuit, que depuis mai 2024, en bougies d'une heure.
- Les frais d'aujourd'hui sont appliqués au passé. Le micro-contrat MNG n'existait pas encore en 2017-2021.
- Seulement la prévision d'ensemble américaine (GEFS). Les professionnels lisent aussi la prévision américaine à haute résolution (GFS) et la prévision européenne. Cette dernière n'a une archive publique gratuite que depuis janvier 2023 : elle ne peut pas entrer dans une découverte 2017-2021.
- Avant septembre 2018, l'heure de publication est une heure prudente, pas une heure observée.
- Une température par jour, à 0 h UTC (19 h ou 20 h à New York la veille).
- Le choix de 9 jours pour les signaux partiels vient de l'audit de la réaction de la batterie 3 (elle vient surtout des jours 7 à 12), fait sur la même période de découverte. Cet audit n'a regardé aucun cours après publication.

## 12. Ce que la contre-lecture a changé

Version 1 → version 2, avant tout calcul sur de vrais cours de nuit :

1. **Heure de publication** (important) : la version 1 prenait l'heure du seul 12e jour. Certains fichiers des autres jours ont été remis en ligne plus tard : 2 à 10 signaux par passe auraient lu un fichier pas encore disponible. L'heure est maintenant celle du plus tardif des fichiers utilisés.
2. **Contrôle sur le vrai contrat** (important) : la version 1 ne disait pas comment rejouer des trades de quelques minutes sur des bougies d'une heure. La règle est écrite et programmée ; elle ne s'applique qu'aux sorties lointaines.
3. Correction de Romano et Wolf : dite « pour information ».
4. Frais du micro-contrat : 8 $ ajoutés à côté des 4 $.
5. Changements d'échéance du CFD : règle écrite après le contrôle des cours, sans aucun signal (partie 10).
6. Second programme (écrit à partir du texte seul) : mêmes trades que le premier ; trois phrases précisées (bornes de la tolérance, fenêtres comptées dans le mouvement habituel, ordre des numéros).
