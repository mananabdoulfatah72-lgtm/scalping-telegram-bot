# Étape 11 : axe 5, le risque et le challenge 50K

Calculée le 26 décembre 2026, règles enregistrées avant dans `PROTOCOLE.md`. Branche `claude/nifty-cerf-5cnum7-axe-5`. 1 MNQ simulé sur des prix NQ, 3 $ par aller-retour, 1 point de plus quand une limite coupe.
A (Supertrend original) et C inverse ne sont pas modifiés. Challenge générique : +3 000 $ avant −2 500 $, sans règle propre à une firme.

## Verdict

- **Ni A ni C inverse n'atteint le seuil fixé** (60 % de réussite, 30 % de perte au plus, 10 points de mieux que pile ou face, avec EOD et trailing).
- **Aucune des sept protections n'est retenue ni prometteuse.** Aucune ne donne les 5 points de réussite exigés.
- C inverse améliore les chances de 3 à 8 points, mais elle échoue encore plus d'une fois sur deux sur la période la plus récente.

## 1. Chances de réussir le challenge

Monte Carlo, 10 000 comptes par case, 504 séances au plus. Tous les comptes finissent : l'échec est le reste.

| Plancher | A, 2011-2022 | C inverse, 2011-2022 | A, 2023-2026 | C inverse, 2023-2026 |
|---|---|---|---|---|
| Intraday fixe | 62 % | 70 % | 52 % | 56 % |
| EOD | 46 % | 54 % | 38 % | 42 % |
| EOD vérifié le soir | 54 % | 61 % | 43 % | 47 % |
| Trailing en temps réel | 40 % | 48 % | 34 % | 37 % |

- 2011-2022 **flatte C inverse**, qui y a été trouvée. 2023-2026 s'arrête au 25 septembre 2026 et est une période déjà consommée. Les chiffres de A diffèrent un peu de l'étape 5, qui incluait les trois derniers mois.
- Même trades, sens tiré à pile ou face, EOD : 31 % et 32 % sur 2011-2022, 27 % et 33 % sur 2023-2026.
- **Durée moyenne**, EOD, 2011-2022 : A, 25 séances pour réussir et 22 pour échouer ; C inverse, 30 et 28.
- **Valider puis atteindre un premier retrait** de 1 000 $, EOD : A 18 % puis 11 % ; C inverse 25 % puis 14 %. Règle de retrait générique, sans la consistency.

## 2. Les protections

Moyenne des chances de réussite sur EOD et trailing, 2011-2018 et 2019-2022. Référence : A 43,4 %, C inverse 50,6 %.

| Protection | A | C inverse | Ce qui se passe |
|---|---|---|---|
| L1. 400 $ par jour | +3,2 points | +0,1 | baisse du soir 2019-2022 de A : −6 345 $ au lieu de −16 336 $ ; mais 36 % du gain 2011-2018 de A disparaît |
| L2. 25 % de la marge | −9,5 | −12,1 | arrête le compte avant l'objectif |
| P1. Pause après 4 pertes | +0,2 | +1,1 | presque neutre ; avec 3 pertes, les chances baissent |
| P2. Arrêt sous la moyenne du gain | −6,3 | −3,9 | s'arrête après la baisse et manque la reprise |
| P3. Risque par trade limité à 300 $ | −3,6 | −10,0 | sur A, transforme 2011-2018 en perte |
| P4. Protéger la moitié du gain du jour | −0,5 | −2,2 | coupe les longues journées gagnantes |
| P5. Protéger la moitié du gain acquis | +1,0 | +0,2 | effet trop petit |

- p le plus bas sans correction : 18 % (P5 sur A). Après correction : 100 % partout.
- **P1 et P2 confirment l'étape 6** : une mauvaise période n'annonce pas la suivante. S'arrêter après des pertes enlève autant de bons jours que de mauvais.
- L1 est la seule protection vraiment utile contre les journées catastrophiques : pire journée 2019-2022 ramenée de −5 385 $ à −402 $ sur A. C'est une assurance, payée en gain. Elle ne rend pas le challenge
  probable.
- Aucune combinaison testée : aucun élément n'a passé les critères.

## 3. Et si les variations étaient plus petites en dollars ?

Tailles fictives, **impossibles à trader**. Plancher EOD, 504 séances au plus.

| | 1 MNQ | 0,5 | 0,25 |
|---|---|---|---|
| A, 2011-2022 | 46 % | 56 % | 64 % |
| C inverse, 2011-2022 | 54 % | 68 % | 76 % |
| A, 2023-2026 | 38 % | 42 % | 46 % |
| C inverse, 2023-2026 | 42 % | 48 % | 53 % |
| Durée moyenne d'une réussite | 25 à 32 séances | 85 à 111 | 243 à 261 |

- Une taille plus petite aide, mais **ne suffit pas sur 2023-2026**, même divisée par quatre, et il faudrait environ un an.
- Le problème n'est donc pas seulement la taille. **L'avantage par trade est trop petit** face aux variations. Un contrat plus calme comme le MES ne réglerait pas la question à lui seul.

## Décision

| | |
|---|---|
| A et C inverse | gardées telles quelles |
| L1 à P5 | rejetées comme moyen de réussir un challenge |
| Challenge 50K avec cette stratégie et 1 MNQ | **non recommandé** |

## Axes 6 et 7 : où en est la recherche

- 224 règles essayées dans le projet. Une seule candidate : C inverse, contrôle 2023-2026 réussi mais écart encore explicable par le hasard.
- Il n'y a rien d'autre à combiner. Le meilleur compromis connu entre rendement et baisse est C inverse avec sa sortie d'origine, et il ne respecte pas la limite de 2 500 $.
- **Suite recommandée : tester A et C inverse, sans rien changer, sur l'ES**, dont les prix à la minute sont déjà dans le projet. C'est un marché qui n'a pas servi à trouver C inverse. Si la règle y échoue, elle était
  probablement un hasard du Nasdaq. Limite : l'ES et le NQ montent et descendent souvent ensemble, ce ne serait pas une preuve totalement indépendante.
- Si ce test échoue aussi, la conclusion raisonnable sera que ce Supertrend ne convient pas à un challenge 50K, et qu'il faut chercher un avantage d'une autre nature.

## Contrôles

- 9 705 trades identiques au moteur C#. Le nouveau simulateur redonne celui de l'étape 5 sur 1 200 comptes avec limite de 400 $.
- Second simulateur écrit autrement, depuis les minutes brutes : 2 112 comptes comparés, avec toutes les protections et leurs voisines, 0 différence ; mêmes trades gardés par P1, P2 et P3.
- Seconde exécution complète : fichiers identiques. Les valeurs de p et la comparaison à pile ou face n'ont pas eu de second programme.

**Limites.** Monte Carlo rejoue le passé dans le désordre. Prix du challenge, partage des gains, règles de la firme et consistency ne sont pas comptés ici.

Calcul : `etape11.py`. Résultats : `resultats/etape11_*`.
