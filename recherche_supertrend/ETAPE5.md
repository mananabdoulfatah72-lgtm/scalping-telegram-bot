# Étape 5 : le Supertrend d'origine peut-il réussir un challenge 50K avec 1 MNQ ?

**Réponse : la probabilité est insuffisante.** Avec un plancher EOD : 45 % de réussite sur 2011-2026, 41 % sur 2023-2026. Avec un plancher trailing en temps
réel : 40 % et 36 %. Aucun des trois scénarios n'atteint le seuil fixé avant le calcul (60 % de réussite, 30 % de comptes perdus au plus).

Tout est simulé, sur de vrais prix. Aucun ordre n'a été exécuté. Règles écrites avant le calcul : `PROTOCOLE.md`, étape 5.
Calcul : `etape5.py`, `etape5_complement.py`. Tous les résultats : `resultats/etape5_*.csv`.

## Ce qui est simulé

- Objectif +3 000 $, perte permise 2 500 $, 1 MNQ, signaux et réglages d'origine. Aucune firme précise : à refaire avec les règles exactes de la vôtre.
- Frais et glissement 3 $ par aller-retour, 1 point de plus si une limite coupe le trade. Fermeture à 15 h 55, aucune nuit.
- **Fixe** : plancher à 47 500 $. **EOD** : plancher qui suit le meilleur solde du soir, vérifié en séance. **EOD vérifié le soir** : même plancher, regardé
  seulement à la clôture. **Trailing** : plancher qui suit le plus haut du compte à la minute, gains en cours compris.
- **A** originale. **B** perte du jour limitée à 25 % de la marge restante, arrêt définitif si cette limite passe sous 150 $. **C** limite de 400 $ par jour, arrêt
  jusqu'au lendemain après 2 pertes de suite.

## Monte Carlo : 10 000 comptes par case, sans limite pratique de durée

Journées tirées par blocs de 5. « Échec » : plancher touché ; pour B, arrêt définitif avant l'objectif. Durées moyennes en séances.

| Scénario | Plancher | Réussite 2011-2026 | Réussite 2023-2026 | Échec 2011-2026 | Échec 2023-2026 | Durée si réussite | Durée si échec |
|---|---|---|---|---|---|---|---|
| A | fixe | 61 % | 56 % | 39 % | 44 % | 35 | 31 |
| A | EOD | 45 % | 41 % | 55 % | 59 % | 25 | 23 |
| A | EOD vérifié le soir | 53 % | 47 % | 47 % | 53 % | 28 | 27 |
| A | trailing | 40 % | 36 % | 60 % | 64 % | 23 | 19 |
| B | fixe | 52 % | 47 % | 48 % | 53 % | 34 | |
| B | EOD (les deux) | 35 % | 30 % | 65 % | 70 % | 24 | |
| B | trailing | 28 % | 24 % | 72 % | 76 % | 22 | |
| C | fixe | 62 % | 54 % | 38 % | 46 % | 48 | 47 |
| C | EOD | 47 % | 40 % | 53 % | 60 % | 34 | 34 |
| C | EOD vérifié le soir | 50 % | 43 % | 50 % | 57 % | 36 | 36 |
| C | trailing | 41 % | 36 % | 59 % | 64 % | 31 | 28 |

Durées sur 2011-2026. Sans objectif de durée, tous les comptes finissent : l'échec est donc aussi la probabilité de toucher le plancher avant l'objectif.

- **Incertitude** (90 %) pour A : EOD 39 à 51 % sur 2011-2026, 32 à 48 % sur 2023-2026 ; trailing 34 à 44 % et 28 à 42 %.
- **Sens tiré à pile ou face**, mêmes trades et mêmes frais, A : EOD 33 %, trailing 29 %. La stratégie ajoute 12 et 10 points sur 2011-2026, 8 et 7 points sur 2023-2026.
- **Coûts sévères** (7 $, 3 points), A : EOD 40 % puis 36 %, trailing 35 % puis 32 %.
- **Perte permise de 2 000 $** au lieu de 2 500 $, A : EOD 37 % puis 32 %, trailing 31 % puis 27 %.
- Réussite en 21 séances (environ 30 jours), A, EOD : 22 % puis 20 %. Pour C : 16 % puis 15 %.
- Blocs de 1 ou 20 journées au lieu de 5 : EOD A 45 % et 46 %. Le résultat ne dépend presque pas de ce choix.

## Histoire, dans l'ordre réel

Un départ à chaque séance, suivi 504 séances au plus : 3 474 départs, dont 485 depuis 2023. Ils se chevauchent beaucoup.

| Scénario | EOD 2011-2026 | EOD depuis 2023 | Trailing 2011-2026 | Trailing depuis 2023 |
|---|---|---|---|---|
| A | 44 % | 36 % | 36 % | 25 % |
| B | 38 % | 18 % | 31 % | 17 % |
| C | 41 % | 27 % | 40 % | 26 % |

Selon l'année de départ, A avec EOD va de 16 % (2024) à 77 % (2018). La date de départ compte énormément.

**Votre départ du 28 septembre 2026** : A aurait réussi en 29 séances, le 5 novembre, sous les quatre planchers et avec la consistency. C'est un seul départ,
dans une période meilleure que 98,4 % des périodes de même longueur depuis 2011. En ne tirant que dans ces 61 séances, on trouverait 83 % de réussite avec
EOD, contre 45 % sur toute l'histoire : voilà l'erreur que l'on ferait en s'y fiant.

## Consistency de 50 %

| A | Valide sans | Valide avec | Premier retrait sans | Premier retrait avec | Valide puis retire, avec |
|---|---|---|---|---|---|
| EOD, 2011-2026 | 45 % | 43 % | 38 % | 37 % | 16 % |
| EOD, 2023-2026 | 41 % | 40 % | 33 % | 32 % | 13 % |
| Trailing, 2011-2026 | 40 % | 38 % | 33 % | 32 % | 12 % |
| Trailing, 2023-2026 | 36 % | 35 % | 28 % | 28 % | 10 % |

La consistency coûte 1 à 2 points à la validation, environ 2 séances de plus, et moins de 1 point au retrait. Ce n'est pas l'obstacle principal : c'est le plancher.
Premier retrait simulé : 1 000 $, après 10 séances au moins, à partir de 53 600 $. Règle générique, à remplacer par celle de votre firme.

## Risque de ruine et distribution, sans objectif

| Scénario, EOD | Plancher touché ou arrêt, 126 séances | 252 séances | Solde à 126 séances : 5 % / 25 % / médiane / 75 % / 95 % |
|---|---|---|---|
| A, 2011-2026 | 74 % | 78 % | −2 500 / −1 613 / −90 / +2 757 / +11 523 $ |
| B, 2011-2026 | 82 % | 85 % | −1 975 / −1 421 / −194 / +651 / +10 244 $ |
| C, 2011-2026 | 67 % | 73 % | −2 500 / −1 585 / +20 / +3 924 / +9 440 $ |
| A, 2023-2026 | 77 % | 80 % | −2 500 / −1 776 / −427 / +100 / +11 022 $ |
| B, 2023-2026 | 85 % | 88 % | −1 982 / −1 504 / −473 / +620 / +9 271 $ |
| C, 2023-2026 | 74 % | 80 % | −2 500 / −1 795 / −436 / +1 956 / +8 882 $ |

La moyenne est positive (+1 319 $ pour A sur 2011-2026) mais la médiane est à peu près nulle ou négative : quelques très bons comptes tirent la moyenne.

## Les compromis

| | A. Originale | B. Risque restreint | C. 400 $ et 2 pertes |
|---|---|---|---|
| Gain moyen par an sans compte, 2011-2026 | 6 583 $ | dépend du compte | 4 913 $ |
| Même chose, 2023-2026 | 6 293 $ | | 3 099 $ |
| Pire baisse du soir, 2011-2026 | −16 336 $ | | −10 203 $ |
| Pire journée | −5 385 $ | | −402 $ |
| Réussite EOD, 2011-2026 puis 2023-2026 | 45 % puis 41 % | 35 % puis 30 % | 47 % puis 40 % |
| Plancher touché avant l'objectif, EOD | 55 % puis 59 % | 0 %, mais arrêt dans 65 % puis 70 % | 53 % puis 60 % |

- **B** protège le compte mais l'arrête trop souvent avant l'objectif : 10 points de réussite en moins.
- **C** supprime les journées catastrophiques, baisse un peu la ruine sur 126 séances, coûte 25 % du gain annuel (51 % depuis 2023) et ne change pas nettement la
  réussite : +1 point sur 2011-2026, −1 point sur 2023-2026.
- Les sept variantes de sensibilité vont de 23 à 46 % avec EOD : aucune n'approche 60 %.

## Provenance des données

- **Toutes les années utilisent le NQ, jamais le MNQ.** Ce n'est ni un CFD ni l'indice.
- 3 janvier 2011 → 29 septembre 2026 : barres d'une minute du CME, fournies par Databento (GLBX.MDP3, `NQ.v.0`, contrat le plus échangé), prix non ajustés.
- Depuis le 30 septembre 2026 : contrat NQ en cours chez Yahoo, car Databento a bloqué le compte. **Presque tout votre test de trois mois vient de Yahoo**, pas encore
  recoupé avec Databento. Un prix faux du 30 octobre a déjà été corrigé.
- Le MNQ existe depuis le 6 mai 2019. 5 121 trades sur 9 705 sont antérieurs : ce sont des équivalents « 1 MNQ » calculés sur le NQ. Sur la seule période
  2019-2026, A donne 45 % avec EOD et 39 % en trailing : la conclusion est la même.
- Les gains sont ramenés au prix actuel du Nasdaq. L'écart achat-vente et l'exécution réels du MNQ n'ont pas été mesurés.

## Contrôles

- 9 705 trades identiques à ceux du moteur C#. Second simulateur écrit à part : 1 152 comptes comparés, 0 différence. Seconde exécution complète d'`etape5.py` : fichiers identiques.
- Une première exécution s'est arrêtée sur une erreur de type, avant tout résultat.
- `etape5_complement.py` (distribution et départ du 28 septembre) a été écrit après les premiers résultats ; il ne sert pas à la décision.

## Limites

- Monte Carlo rejoue le passé dans le désordre : il ne prévoit pas un marché nouveau.
- La période 2023-2026 a maintenant été vue pour A, B et C : elle ne peut plus servir de contrôle neuf. Seules les séances à partir du 28 décembre 2026 le peuvent.
- Validation et retrait sont supposés indépendants. Prix du challenge, partage des gains et règles sur les robots ne sont pas comptés.
