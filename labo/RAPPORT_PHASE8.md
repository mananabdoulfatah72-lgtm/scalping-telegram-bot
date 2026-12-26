# Phase 8 : découverte de stratégies

26 décembre 2026. **Aucune stratégie trouvée.** Jugement jusqu'à fin 2022, 2023-2026 montré à part. Hypothèses inscrites avant calcul.

## Voie A : 12 idées fondées sur un mécanisme

Sharpe annuel après frais, et p corrigé pour les 12 essais.

| Idée | Sans frais | Après frais | Frais doublés | p corrigé | 2023-2026 |
|---|---|---|---|---|---|
| 1. Première demi-heure vers la dernière | −0,25 | −0,93 | −1,62 | 100 % | −0,95 |
| 2. Journée vers la dernière demi-heure | 0,56 | −0,12 | −0,79 | 100 % | −2,14 |
| 3. Idem, grands mouvements seulement | 0,43 | 0,11 | −0,22 | 100 % | −1,62 |
| 4. Cassure de 30 minutes avec volume | −0,17 | −0,35 | −0,54 | 100 % | −0,08 |
| 5. Retour après un mouvement extrême | −0,28 | −0,85 | −1,41 | 100 % | −1,09 |
| 6. Écart NQ-ES qui se referme | −0,61 | −1,33 | −2,01 | 100 % | −0,55 |
| 7. Retour après le fixing de Londres | 0,60 | −2,68 | −5,92 | 100 % | −2,42 |
| 8. Achat avant la Fed | −0,06 | −0,12 | −0,19 | 100 % | 0,05 |
| 9. Début de mois | −0,26 | −0,34 | −0,42 | 100 % | 0,90 |
| **10. Rééquilibrage de fin de mois, ES** | 0,89 | **0,83** | 0,77 | **9,4 %** | 0,37 |
| 11. Tendance d'un an, 7 marchés | 0,48 | 0,47 | 0,45 | 50 % | 0,41 |
| 12. Achat quand la volatilité est basse | 0,13 | −0,06 | −0,25 | 100 % | −0,34 |

**L'idée 10 est la plus proche, mais elle échoue** : 9,4 % au lieu de 5 %, et son résultat tient aux meilleures journées (t de 0,5 sans les cinq meilleures). Elle repose sur 160 journées. Elle reste exploratoire (E1), comme l'idée 11.

## Voie B : 3 360 règles contre du bruit

| | t |
|---|---|
| Meilleure règle réelle | 2,74 |
| Seuil à dépasser (maximum du bruit, 95 %) | 3,37 |
| Règles au-dessus du seuil | **0** |

La meilleure règle fait aussi bien que le hasard dans 60 % des cas, et elle perd en 2023-2026.

## Ce que ce test pouvait voir

1 057 séances jugées. Un avantage de Sharpe 3 aurait été vu presque sûrement, de Sharpe 2 dans 77 % des cas, **de Sharpe 1 dans 9 % des cas seulement**. Je peux donc écarter un gros avantage caché dans ces règles, pas un petit.

## Correction faite en cours de route

Mon premier calcul comptait les frais en points de l'époque, soit 12 fois plus lourds en 2011 qu'aujourd'hui. J'ai repris la convention de vos rapports (frais actuels rapportés au prix actuel), plus favorable aux stratégies. Le verdict est le même dans les deux cas ; les deux versions sont dans `resultats/phase8_voie_a.csv`.

**Critère non rempli : battre le bruit. La phase est terminée, avec une réponse négative.** Tests : couper l'historique ne change aucun gain, aucune variable et aucun seuil passés.
