# Phase 9 : densité quotidienne de R et surface de Kelly

26 décembre 2026. **R** = gain net du jour divisé par la volatilité de séance connue la veille. Une perte de 1 R est donc une séance adverse ordinaire.

## Le moteur dit-il vrai ? (mondes simulés, vérité connue)

Couverture des intervalles à 90 %, objectif 85 à 95 % :

| Mesure | 1 000 séances | 3 000 séances |
|---|---|---|
| Gain moyen | 88,8 % | 85,3 % |
| Croissance | 88,7 % | 85,3 % |
| Probabilité de perdre plus de 1 R | 93,2 % | 92,3 % |
| Perte moyenne des 5 % pires jours | 90,7 % | 91,8 % |
| Quantile à 5 % | 92,4 % | **95,3 %** |
| Écart-type | **98,8 %** | **99,5 %** |

Trois cases dépassent 95 % : l'intervalle y est trop large, donc trop prudent. **Le critère est rempli sauf sur ces trois cases.**

Premier essai raté : sur des gains bruts, non divisés par la volatilité, la couverture des pertes extrêmes tombait entre 40 et 63 %. **Il ne faut donc jamais utiliser ce moteur sur des dollars bruts** (`resultats/phase9_gains_bruts.csv`).

## Mise sans avantage réel

| Cas simulé (1 000 séances) | Mise nulle, notre moteur | Croissance annuelle, Kelly classique |
|---|---|---|
| Aucun avantage | 99,4 % | −7 % |
| Meilleure de 20 stratégies sans avantage | 100 % | **−58 %** |
| Vrai Sharpe 2 | 10 % | +90 % (contre +20 % pour nous) |

**Critère rempli** (au moins 90 % de mises nulles). Le prix de cette prudence : si l'avantage est vrai, on gagne moins vite. Et un vrai Sharpe de 1 est encore refusé 73 % du temps après 1 000 séances.

## Séries réelles (historique consommé : illustration, pas validation)

| Série | R moyen par séance (90 %) | Pire jour | P(avantage) si un seul essai | P(avantage) après correction | Mise |
|---|---|---|---|---|---|
| Supertrend A | 0,047 (0,024 à 0,071) | −10,0 R | 99 % | 47 % (224 essais) | **0** |
| C inverse | 0,060 (0,039 à 0,082) | −5,8 R | 99,98 % | 84 % (224 essais) | **0** |
| Fin de mois ES | 0,014 (0,006 à 0,024) | −3,9 R | 97 % | 67 % (12 essais) | **0** |
| Tendance d'un an | 0,025 (0,005 à 0,047) | −5,9 R | 95 % | 55 % (12 essais) | **0** |

C inverse reste la meilleure candidate, mais il faut 95 %. La surface jointe C inverse et tendance donne aussi zéro. La correction compte 224 règles ; le projet en a essayé bien plus, donc elle est plutôt indulgente.

La densité (jours sans trade, corps, queues épaisses) prévoit mieux que la loi normale sur les quatre séries, mais pas mieux que le simple historique : les queues modélisées n'apportent rien de mesurable ici.
