# Batterie 4 — les actions de l'indice avant l'indice : protocole

Version 2, 29 décembre 2026. Laboratoire FLUXES. Écrit avant tout calcul de gain ou de corrélation sur les vrais prix. Corrigé après une contre-lecture indépendante (partie 11).

## 1. La question

Une nouvelle touche d'abord quelques actions. Elle arrive ensuite dans l'indice. **Un modèle qui lit séparément les dix plus grosses actions du Nasdaq prévoit-il la demi-heure suivante de l'indice, assez bien pour payer les frais ?**

C'est l'hypothèse LAB-05 du laboratoire, inscrite dans la première vague et jamais testée. Une hypothèse, deux sens, deux essais : numéros 79 et 80.

- **M01 direct** : on suit la prévision du modèle.
- **M01 inverse** : on joue contre elle (la relation apprise se retourne dès qu'elle est connue).

Chance de succès estimée d'avance par notre statisticien : 6 %.

Études : Huddleston, Liu et Stentoft (2023) trouvent un Sharpe de 0,98 après frais avec les actions de l'indice lues toutes les 5 minutes, et une prévision qui faiblit avec les années. Aleti, Bollerslev et Siggaard (2025) trouvent un résultat proche, concentré dans les périodes agitées.

## 2. Ce qui a été écarté, et pourquoi

- **Lire d'autres marchés (ES, Dow, petites valeurs, or, pétrole, euro, obligations) pour prévoir le Nasdaq ou l'or à 30 minutes** : déjà fait dans la phase 6 du projet, avec la même méthode et la même durée. Nasdaq t 0,58, or t −0,41, obligations vers Nasdaq t 1,83 (rien après correction). Le refaire serait répéter un essai sous un autre nom.
- **Compter les actions en hausse et en baisse le matin** : déjà fait (idée 25), rejeté.
- **Lire 50 actions toutes les 5 minutes** : données absentes du laboratoire. Seulement si cette étape réussit.

## 3. Données

| Série | Source | Période |
|---|---|---|
| Ouverture de 9 h 30, puis clôture des minutes 9 h 59, 10 h 29, …, 15 h 59 de dix actions : AAPL, MSFT, NVDA, AMZN, META, GOOGL, AVGO, TSLA, COST, NFLX | déjà dans le projet (`vague4/grandes_valeurs.py` : bougies d'une minute Alpaca, toutes Bourses, prix bruts) | 4 janv. 2016 → 30 sept. 2026 |
| Fonds Nasdaq QQQ, bougies de 5 minutes de 9 h 30 à 16 h, à la place du contrat MNQ | déjà en main | 4 janv. 2016 → 20 oct. 2026 |

- 2 701 séances, aucune valeur absente, aucun doublon. Alignement vérifié : à la même demi-heure, la moyenne des dix actions et QQQ bougent ensemble (corrélation de 0,90 à 0,98 selon le créneau). 35 fins de demi-heure manquent dans QQQ : la dernière clôture connue de la même séance est gardée.
- Les prix ne sont pas corrigés des divisions d'actions : on n'utilise que des variations **à l'intérieur d'une séance**, et une division se fait toujours la nuit.
- Une demi-heure où aucune des dix actions n'a bougé est un trou du fichier : ce créneau n'est **ni appris ni joué**. Cela arrive 25 fois, toutes dans l'apprentissage (22 février 2016, 2 et 3 mai 2018).
- Seules les séances pleines du CME sont gardées (même calendrier que la batterie 1).

## 4. Les mesures et le modèle

Douze créneaux par séance : décision à 10 h, 10 h 30, …, 15 h 30.

**Douze mesures à l'heure de décision :**
1. pour chacune des dix actions, variation (en logarithme) de la demi-heure qui vient de finir ; la première part de l'ouverture de 9 h 30 ;
2. pour QQQ, la même chose ;
3. pour QQQ, variation (en logarithme) des 5 dernières minutes, de clôture à clôture.

Chaque mesure est divisée par son **mouvement habituel** au même créneau : racine de la moyenne des carrés des 30 dernières valeurs présentes, séance du jour exclue, 20 au moins. Elle est bornée à ±3 ; absente, elle vaut 0.

**Ce qu'il faut prévoir :** la variation simple de QQQ (prix de sortie ÷ prix d'entrée − 1) de l'entrée à la sortie du créneau, divisée par son mouvement habituel au même créneau, bornée à ±3 pour l'apprentissage et pour la corrélation ; le gain, lui, n'est pas borné. La moyenne du passé, une seule pour les douze créneaux, est retirée et aucune constante n'est ajoutée à la prévision : la hausse moyenne du marché n'est pas un signal.

**Modèle :** une seule régression à pénalité (ridge) pour les douze créneaux, réapprise au début de chaque mois sur toutes les séances finies depuis janvier 2016. La pénalité s'ajoute telle quelle à la somme des carrés ; les mesures ne sont pas recentrées. Elle est choisie parmi 100, 300, 1 000, 3 000, 10 000, 30 000, 100 000 et 300 000 : les séances de l'apprentissage sont coupées en cinq blocs qui se suivent, chaque bloc est prévu avec les quatre autres, et la plus petite somme des erreurs au carré l'emporte ; à égalité, la pénalité la plus forte. Même méthode que l'hypothèse C24 de la batterie 1.

## 5. La règle

- **Entrée** : 5 minutes après la décision (ouverture de la bougie de 10 h 05, 10 h 35, …). Ces 5 minutes évitent de prendre une cotation en retard pour une prévision.
- **Sortie** : à l'entrée du créneau suivant ; le dernier sort à l'ouverture de la bougie de 15 h 55. Rien n'est gardé la nuit.
- **Position** : signe de la prévision si sa taille dépasse les frais d'un aller-retour, exprimés dans la même unité ; sinon rien. Le sens inverse prend la position contraire.
- **Frais** : 0,5 point de base l'aller-retour (MNQ : 2 commissions et 2 ticks). Une position gardée d'un créneau au suivant ne paie rien ; un retournement paie un aller-retour entier. **Frais sévères** : le double.
- **Une observation par séance** : la somme des gains de ses créneaux, chacun divisé par le mouvement habituel de son créneau. Une séance sans aucune position ne compte pas dans le t.
- Un créneau dont le prix d'entrée ou de sortie manque n'est pas joué. La position fermée pour cette raison paie sa sortie au tarif du dernier créneau connu.

## 6. Périodes

| | Séances |
|---|---|
| Premier apprentissage | 4 janvier 2016 → 31 décembre 2018 |
| Découverte | 2 janvier 2019 → 30 décembre 2022 |
| Validation, ouverte une seule fois, seulement si un sens passe | 3 janvier 2023 → 30 septembre 2026 |

Pendant la découverte, aucun prix postérieur à 2022 n'est chargé.

**Limite importante :** le projet a déjà beaucoup regardé le Nasdaq de 2023 à 2026. Le meilleur verdict possible est donc **indice**, jamais « retenue ». Il faudrait ensuite un suivi sur des séances futures, sans argent réel.

## 7. Statistiques et décision

Mêmes formules que la batterie 3 : t net le plus proche de zéro entre le t simple et le t corrigé des 5 séances voisines.

**L'information ajoutée par les actions.** Corrélation entre prévision et suite, sur tous les créneaux de la période, jouée ou non. On la compare à deux témoins, réappris de la même façon :
- le même modèle qui ne voit que QQQ ;
- le même modèle avec les actions de la séance précédente (absentes à la première séance de 2016).

Pour chaque témoin, on calcule la part de chaque séance dans les deux corrélations, la différence, et son t. Le témoin « veille » lit les actions de la séance pleine précédente au même créneau ; les deux mesures de QQQ restent celles du jour.

**Référence au hasard** : 100 modèles réappris avec des actions décalées en rond de 20 séances ou plus, mêmes règles, mêmes frais. Le nombre de modèles décalés qui jouent moins de 31 séances est rendu ; ils comptent comme battus.

**Décision :**

1. **rejetée à la découverte** si le t net y est inférieur à **2**, ou si le t de l'information ajoutée est inférieur à **2,5** contre l'un des deux témoins (dans le sens joué) ;
2. en validation : **non conclue** s'il y a moins de 31 séances jouées, quel que soit le signe ; sinon **rejetée** si le gain net est négatif ou nul ;
3. **non conclue** aussi si le t net de la validation est inférieur à **2**, si les actions n'ajoutent rien en validation contre l'un des deux témoins (différence de corrélation négative ou nulle dans le sens joué), ou si le modèle ne bat pas au moins 95 des 100 modèles décalés sur l'ensemble des deux périodes ;
4. **indice** dans les autres cas.

**Aussi rendus, sans décider** : les quatre autres conditions de solidité (deux tiers des années positives, encore positive en validation sans les 5 meilleures séances, règles voisines, frais sévères), l'intervalle à 95 %, le facteur de profit, le Sharpe, le Sortino, la baisse maximale et le résultat par année.

**Règles voisines** : entrée 10 minutes après la décision ; apprentissage sur les 756 dernières séances seulement ; seuil de position à 0 et à 2 fois les frais.

**Risque d'erreur** : part de ces deux essais dans les 5 % du laboratoire : 5 % × (1/79 − 1/81) = 0,0016 %.

**Chances de détection.** Sur des prix inventés, une corrélation cachée de 0,03 dans une seule action donne un t net moyen de 0,9 : elle serait presque toujours manquée. À 0,06, le t net moyen est 3,2. Une vraie corrélation à la demi-heure est sans doute plus petite que 0,03. **Un rejet voudra donc dire « pas assez fort pour payer les frais », et non « aucune information ».**

## 8. Comptes simulés

Seulement si l'hypothèse passe la validation, avec les offres qui ferment chaque soir (Topstep, Lucid, Tradeify, Phidias, Bulenox), comme dans la batterie 1.

## 9. Contrôles faits avant le scellement

- 481 mondes inventés sans avantage : le modèle s'abstient presque toujours. Quand il joue assez, le t net atteint 2 dans 0,6 % des cas (3 sur 530). Le t de l'information y vaut en moyenne −0,4 et non 0. C'est un effet connu des modèles réappris au fil du temps : il gêne un peu le sens direct et aide un peu le sens inverse, pour qui le seuil de 2,5 vaut plutôt 2,1. Les frais et la référence au hasard, réapprise elle aussi, protègent de cet effet.
- Avantage caché dans une action : retrouvé. Avantage caché dans le passé du fonds seulement (t net 6) : refusé, car les actions n'y apportent rien.
- Futur remplacé par n'importe quoi : 24 décisions vérifiées, aucune ne change.
- Second programme, écrit par un autre à partir de ce texte : mêmes 12 012 prévisions, mêmes 4 058 positions, mêmes pénalités chaque mois.

## 10. Limites connues d'avance

- Les dix actions sont les plus grosses **d'aujourd'hui**. En 2016, NVDA, AVGO et TSLA pesaient bien moins. Ce choix fait après coup favorise des actions qui ont monté. Le témoin « actions de la veille » a le même défaut : il en corrige une partie.
- Des robots très rapides font déjà ce travail. Nous arrivons 5 minutes après.
- Le fonds QQQ remplace le contrat MNQ ; leurs mouvements en séance sont presque identiques.
- Les années 2023 à 2026 du Nasdaq ont déjà servi à d'autres recherches du projet.

## 11. Ce que la contre-lecture a changé

Trois remarques importantes, six mineures, aucune bloquante.

- « Indice » demande maintenant de battre 95 % des modèles décalés, et que les actions ajoutent encore quelque chose en validation. Avant, ces deux mesures étaient seulement rendues.
- Une règle voisine qui jouerait trop peu aurait arrêté le programme : corrigé.
- Les heures exactes des prix, le minimum de 31 séances et l'avantage du sens inverse sont maintenant écrits.

Aucun prix n'a servi à ces choix.
