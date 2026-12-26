# Phase 10 : portefeuille

26 décembre 2026. Huit séries : tendance d'un an sur 7 marchés, et C inverse. Poids recalculés tous les 63 jours sur les 500 séances précédentes, jugés ensuite : 788 séances jusqu'à fin 2022.

| Pondération | Sharpe | p corrigé contre parts égales | Perte moyenne des 5 % pires jours | Sharpe 2023-2026 |
|---|---|---|---|---|
| **Parts égales** | 1,34 | | −1,57 R | 0,55 |
| Volatilité inverse | 1,44 | 8 % | −1,50 R | 0,57 |
| Contributions égales | 1,52 | 27 % | −1,36 R | 0,58 |
| Variance minimale | 1,74 | 24 % | −1,26 R | 0,56 |
| Perte extrême minimale | 1,71 | 27 % | −1,25 R | 0,66 |
| Sharpe rétréci | 1,34 | 51 % | −1,37 R | 0,50 |

**Critère non rempli : aucune pondération ne bat significativement les parts égales, qui sont donc gardées.** Quatre méthodes sur cinq font un peu mieux et réduisent les pires jours, sans preuve suffisante. L'écart disparaît presque après 2022.

- **Attention aux Sharpe de ce tableau :** ils contiennent C inverse, choisie sur ce même historique. Ils sont flatteurs et ne prouvent rien.
- **Vrais doublons :** ES et YM ont une corrélation de 0,90 ; quand l'un vit un de ses pires jours, l'autre aussi dans 77 % des cas. NQ, ES et YM forment 62 % des pertes extrêmes du panier.
- **Vraie diversification :** C inverse est presque indépendante des autres (corrélations de −0,07 à 0,04). Sans elle, le Sharpe du panier passe de 1,11 à 0,84.
