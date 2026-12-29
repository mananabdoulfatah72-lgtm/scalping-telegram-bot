# Batterie 3 — prévisions météo et gaz naturel : protocole

Version 2, 29 décembre 2026. Laboratoire FLUXES. Écrit avant tout calcul de gain sur les vrais prix. Corrigé après une contre-lecture indépendante (partie 11).

## 1. La question

Le froid et la chaleur font la demande de gaz. Chaque nuit, une nouvelle prévision américaine sort. Si elle annonce plus de demande que celle de la veille, le gaz doit monter. Les spécialistes réagissent la nuit. **Reste-t-il quelque chose à prendre pendant la journée**, de 9 h 35 à 15 h 55 à New York ?

C'est la première fois que le projet utilise une information qui ne vient ni des prix, ni des volumes, ni des annonces.

Une hypothèse, testée dans **deux sens** sans en favoriser un : deux essais, numéros 77 et 78 du laboratoire.

- **W01 direct** : la journée continue dans le sens de la révision (les moins informés réagissent en retard).
- **W01 inverse** : la nuit a exagéré, la journée revient en arrière.

Chance de succès estimée d'avance par notre statisticien : 5 %. Hsu, Park et Zhu (2026) montrent que les prévisions et leurs révisions font bouger le gaz ; aucune étude trouvée ne montre un gain **après** l'ouverture.

## 2. Ce qui a été écarté sans regarder aucun prix

**Tenir le gaz plusieurs jours dans le sens des révisions.** Cela n'aurait un mécanisme que si les révisions se suivaient dans le même sens. Vérifié sur la météo seule : ce n'est pas le cas (partie 9). L'idée n'est pas testée.

**Production électrique au gaz en temps réel** : seulement si W01 réussit ; ces données sont révisées après coup.

## 3. Données

| Série | Source | Période |
|---|---|---|
| Prévisions d'ensemble GEFS : température à 2 mètres, moyenne des membres | NOAA, archive publique | janvier 2017 → décembre 2021 pour la découverte ; la suite ne sera téléchargée que si la découverte passe |
| Fonds de gaz UNG, bougies de 5 minutes de 9 h 30 à 16 h, à la place du contrat MNG | déjà en main | 4 janv. 2016 → 20 oct. 2026 |

- **Deux prévisions par séance** : celle de 12 h UTC du jour de Bourse **précédent**, connue avant la clôture de la veille, et celle de 0 h UTC de la séance, publiée vers 1 h du matin à New York.
- **Heures de mise en ligne vérifiées** sur 839 séances, de septembre 2018 à décembre 2021 : la prévision de 0 h est en ligne vers 5 h 30 UTC (0 h 30 ou 1 h 30 à New York), et presque toujours avant 6 h 30 UTC. Une seule fois, le 25 septembre 2020, juste après le changement de version, elle n'est arrivée que le soir. **Règle** : une prévision mise en ligne après 9 h 35 est absente, et la séance n'est pas jouée. Avant septembre 2018, l'heure réelle est inconnue : l'archive a été versée en bloc. L'heure est lue sur un seul fichier par prévision, celui du 12e jour, le dernier publié.
- **Échéances** : température à 0 h UTC (19 h ou 20 h à New York la veille au soir) des jours 1 à 12 après la date de la séance.
- **Moyenne des membres** : avant le 23 septembre 2020 à 12 h UTC, l'archive ne la donne pas ; elle est refaite avec les 21 membres (contrôle et 20 perturbés). Ensuite, le fichier officiel de la moyenne est lu.
- Chaque message porte sa date, son heure et son échéance : ils sont vérifiés un par un. Un fichier dont le contenu ne correspond pas à son nom est écarté et noté ; la moyenne se fait alors avec les membres restants. De 2017 à 2021, c'est arrivé pour un seul fichier (un membre sur 21, le 29 novembre 2018).
- Sur 30 192 moyennes, 3 sont absentes (7 janvier 2019) et 17 sont faites avec 11 à 20 membres au lieu de 21. Elles sont gardées ; un jour absent ne compte pas.
- **Villes** : les 50 plus grandes agglomérations américaines, point de grille le plus proche, pondérées par leur population de 2020 (valeurs approchées).

## 4. La mesure

1. **Demande prévue** d'un jour : moyenne des villes, pondérée par la population, de |température en Fahrenheit − 65|. Trop froid : chauffage. Trop chaud : climatisation, faite en partie avec du gaz.
2. **Révision de la nuit** : somme sur les 12 jours de (demande selon la prévision de 0 h − demande selon la prévision de la veille à 12 h), sur les mêmes jours. Un jour absent d'une des deux prévisions ne compte pas ; il faut au moins 8 jours sur 12.
   Après un week-end ou un jour férié, la prévision « de la veille » a trois ou quatre jours : la révision est alors deux à trois fois plus grande (écart type 9,6 après trois jours, 4,6 après un seul). C'est voulu : c'est la taille de la nouvelle qui compte, pas le jour. Mais ces séances donneront environ 44 % des signaux pour 22 % des séances. **Leur résultat sera donc rendu à part.**
3. **z** : (révision − moyenne) ÷ écart type (n − 1), calculés sur les 60 séances de Bourse **précédentes** (demi-séances comprises), dont au moins 36 ont une révision.

## 5. La règle

- Si |z| ≥ 1 : position dans le sens de z (achat si la demande prévue augmente), sens direct ; le contraire pour le sens inverse. Sinon rien.
- **Entrée** : ouverture de la bougie de 9 h 35. **Sortie** : ouverture de la bougie de 15 h 55. Un seul trade par séance, tout est fermé le soir. Si l'une de ces deux bougies manque, pas de trade.
- **Séances** : jours pleins du CME ; les demi-séances ne sont pas jouées (même calendrier que la batterie 1).
- **Unité** : gain (prix de sortie ÷ prix d'entrée − 1, fois la position) ÷ mouvement habituel, racine de la moyenne des carrés des 30 dernières variations présentes de 9 h 35 à 15 h 55 (au moins 20).
- **Frais** : 14,41 points de base l'aller-retour (contrat MNG : 2 commissions et 2 ticks, prix moyens depuis octobre 2023). **Frais sévères** : le double.

## 6. Périodes

| | Séances |
|---|---|
| Découverte | 3 janvier 2017 → 31 décembre 2021 (premiers trades au printemps 2017) |
| Validation, ouverte une seule fois, seulement si un sens passe | 3 janvier 2022 → 20 octobre 2026 |

Pendant la découverte, aucun prix postérieur à 2021 n'est chargé, et la météo de 2022 à 2026 n'est même pas téléchargée.

## 7. Statistiques et décision

Mêmes formules que la batterie 1. **t net** : moyenne m des n gains nets des séances jouées, divisée par son erreur. Pour chaque séance k de la période, e(k) = gain net − m si elle est jouée, 0 sinon. Erreur simple au carré : Σ e(k)² ÷ [n (n − 1)]. Erreur de Newey-West au carré : [Σ e(k)² + 2 Σ (1 − v ÷ 6) Σ e(k) e(k − v)] ÷ [n (n − 1)], pour v de 1 à 5. On garde le t le plus proche de zéro.

Aussi rendus : intervalle à 95 % par blocs de 10 séances, facteur de profit, Sharpe, Sortino, baisse maximale, résultat par année, hiver (novembre à mars) et reste de l'année, séances qui suivent un week-end ou un jour férié et autres séances. Ces découpages sont donnés pour information : ils ne changent pas la décision.

**Référence au hasard** : la même suite de positions, décalée en rond dans la période de tous les décalages d'au moins 20 séances.

**Pour information** : la variation entre la clôture de la veille et 9 h 35, dans le sens joué, en mouvements habituels, et son t. Elle dit si le marché a déjà réagi avant l'entrée.

**Décision**, comme pour la batterie 2 :

1. **rejetée à la découverte** si le t net y est inférieur à **2** ;
2. en validation : **non conclue** s'il y a moins de 31 trades, quel que soit le signe ; sinon **rejetée** si le gain net est négatif ou nul ; **non conclue** s'il est positif avec un t inférieur à **2** ;
3. **indice** si le t net atteint 2 en découverte **et** en validation ;
4. **retenue** si, en plus, le t net atteint **4,4** sur l'ensemble et si les cinq conditions de solidité sont remplies : mieux que 95 % des décalages ; deux tiers des années positives ; encore positive en validation sans ses 5 meilleures séances ; positive avec toutes les règles voisines et au moins la moitié du gain en moyenne ; positive avec les frais sévères.

**Règles voisines** : seuil 0,75 et 1,25 ; mémoire de 40 et 120 séances ; 7 jours de prévision au lieu de 12 ; entrée à 10 h 05.

**Risque d'erreur** : la part de ces deux essais dans les 5 % du laboratoire est 5 % × (1/77 − 1/79) = 0,0016 %, soit 0,0008 % par essai. La règle 2 / 2 / 4,4 donne moins que cela.

**Chances de détection** : 317 trades dans chaque sens pendant la découverte. « Indice » dans 3 % des cas pour un vrai Sharpe de 0,5, 33 % à 1, 81 % à 1,5. Un rejet ne prouve pas l'absence d'un petit avantage.

## 8. Comptes simulés

Seulement si l'hypothèse passe la validation, avec les offres qui ferment chaque soir (Topstep, Phidias, Bulenox), comme dans la batterie 1.

## 9. Contrôles faits avant le scellement

- 349 mondes inventés sans avantage : le programme ne trouve rien (4,3 % de t au-delà de 2, attendu 4,6 %).
- 303 mondes avec un avantage caché de 0,30 : retrouvé (0,314).
- Futur remplacé par n'importe quoi : aucune position ne change.
- Second programme, écrit par un autre à partir de ce texte : mêmes révisions et mêmes 317 positions.
- **Météo seule, sans prix** (1 253 séances) : la révision de la nuit n'annonce pas celle de la journée suivante (corrélation −0,02, t −0,7). La révision de la journée est même suivie, la nuit d'après, d'une légère révision contraire (−0,07, t −2,5). Les révisions ne se suivent donc pas : tenir le gaz plusieurs jours n'a pas de mécanisme.

## 10. Limites connues d'avance

- Le gaz se négocie la nuit. Le fonds UNG n'a pas de prix avant 9 h 30 : on ne mesure que ce qui reste après l'ouverture.
- Une température par jour, en fin de journée à New York, remplace la moyenne de la journée.
- Les professionnels utilisent aussi la prévision européenne, qui est payante.
- La demande de gaz dépend aussi du vent, du soleil et des exportations, absents ici.
- L'auteur connaît l'histoire générale du gaz : froid de février 2021, crise de 2022.
- Près de la moitié des signaux suivent un week-end. L'information est alors publique depuis longtemps : le gaz cote dès le dimanche à 18 h.

## 11. Ce que la contre-lecture a changé

Une remarque importante, quatre mineures, aucune bloquante. La remarque importante porte sur les lundis (parties 4 et 7) : la règle n'a pas changé, le résultat sera rendu à part. Les autres précisent des phrases. La règle d'heure de mise en ligne a été ajoutée par l'auteur avant la contre-lecture. Aucun prix n'a servi à ces choix.
