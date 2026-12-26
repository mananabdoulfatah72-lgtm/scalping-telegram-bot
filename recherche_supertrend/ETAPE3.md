# Étape 3 : les filtres d'entrée, un par un

Calculée le 26 décembre 2026 avec les règles de `PROTOCOLE.md`, enregistrées avant. Simulations, 1 MNQ au prix du 23 décembre 2026,
3 $ de frais par trade.

## Verdict

**Aucun des 34 filtres n'est retenu.** Le contrôle final 2023-2026 n'a pas été ouvert.

| Condition | Filtres qui la remplissent |
|---|---|
| 1. Baisse réduite de 20 % en gardant 80 % du gain, dans les deux périodes | 0 |
| 2. Deux tiers des voisins tiennent aussi | 0 |
| 3. Gain positif à 7 $ par trade | 29 |
| 4. Mieux que des filtres au hasard qui gardent autant de trades, nombre d'essais compris | 0 |

La meilleure valeur de chaque famille, par rapport gain / variation sur 2011-2022 :

| Filtre | Trades gardés | Gain 2011-2018 | Pire baisse | Gain 2019-2022 | Pire baisse | p corrigé |
|---|---|---|---|---|---|---|
| Aucun (base) | 100 % | +42 891 $ | −11 466 $ | +36 335 $ | −18 083 $ | |
| Volatilité haute exclue, 0,8 | 81 % | +29 801 $ | −11 466 $ | +46 693 $ | −4 614 $ | 20 % |
| ATR relatif, 0,85 | 66 % | +62 668 $ | −9 427 $ | +20 106 $ | −18 083 $ | 72 % |
| Volume, 0,8 | 81 % | +42 854 $ | −12 061 $ | +39 326 $ | −11 285 $ | 79 % |
| Volatilité basse exclue, 0,4 | 66 % | +43 466 $ | −7 829 $ | +35 519 $ | −18 083 $ | 90 % |
| EMA 200 | 61 % | +31 839 $ | −8 182 $ | +29 343 $ | −10 620 $ | 97 % |
| VWAP, bon côté | 71 % | +41 243 $ | −13 661 $ | +27 634 $ | −19 559 $ | 99 % |
| ADX 15 | 89 % | +33 959 $ | −10 860 $ | +26 353 $ | −15 300 $ | 100 % |

## Ce que ces tests montrent

- **L'ADX aggrave le résultat.** Les cinq seuils font moins bien que la base ; à 25, il reste +3 658 $ en développement.
- **Le VWAP et l'EMA** n'apportent rien de net : le Supertrend est déjà du même côté dans la plupart des trades.
- **Un volume plus fort n'est pas une confirmation.** Plus le seuil monte, plus le rapport gain / variation baisse.
- **Exclure la forte volatilité est la piste la plus proche** (p seul 1 %, corrigé 20 %), mais son effet vient surtout d'un seul mois.
  Il écarte les 55 trades de mars 2020, qui perdaient 11 279 $. Sur 2011-2018, il perd 31 % du gain sans réduire la baisse.
- **Exclure la faible volatilité**, piste du diagnostic, réduit la baisse avant 2019 mais pas du tout ensuite.
- **Choisir le filtre chaque année fait moins bien** : +45 539 $ de 2015 à 2022, contre +63 784 $ avec la base.

## Conséquence pour l'étape 4

L'étape 4 devait combiner les éléments validés. Aucun ne l'est aux étapes 1 à 3 : il n'y a rien à combiner. Essayer quand même des
combinaisons reviendrait à chercher un hasard heureux.

## Contrôles

- Sans filtre, le calcul redonne les 9 705 trades du moteur C#.
- **Pas de prix futur** : pour 105 trades tirés au sort, tous les prix et volumes après l'entrée ont été remplacés par des valeurs absurdes.
  Aucune des décisions des 34 filtres n'a changé.
- Un recalcul indépendant des indicateurs donne les mêmes valeurs, sauf pour un trade (la première bougie de l'historique, sans ATR).

## Refaire

```bash
bash recherche_supertrend/preparer.sh /tmp/supertrend
uv run --no-project --with numba --with pandas python recherche_supertrend/etape3.py /tmp/supertrend
```

Résultats complets dans `resultats/` : `etape3_filtres.csv`, `etape3_repartition.csv`, `etape3_conditions.csv`,
`etape3_marche_en_avant.csv`, `etape3_controle.json`.
