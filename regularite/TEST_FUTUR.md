# Le test sur les séances futures

Écrit et scellé le 27 décembre 2026, avant la séance du 28. C'est le seul vrai test indépendant : tout le passé a déjà servi.

## Ce qui est suivi, sans aucun ordre réel

| Stratégie | Taille | Pourquoi |
|---|---|---|
| **K5** | 250 $ de risque par séance, contrats entiers | seule nouvelle candidate « à surveiller » |
| Zone + C2 + Q1 | 1 MNQ | repère demandé pour cette mission |
| Zone + Q1, Supertrend en secours | 1 MNQ | meilleur repère sur le passé |

K5 est gelée par empreintes (`gel.json`). Les deux repères sont ceux de l'audit du 26 décembre, sans changement (`existant/`). Le modèle de K5 est réappris chaque 1er janvier sur le seul passé, comme l'écrit le protocole. Rien d'autre ne bouge.

Prix : les minutes du NQ que le robot de la zone enregistre déjà sur la branche `main`. Séances complètes seulement. Frais : 3 $ l'aller-retour par MNQ. Mouvements ramenés au prix du 23 décembre 2026.

Limite connue : ce robot n'enregistre que le NQ. L'ES s'arrête au 28 septembre 2026, donc K5 réapprendra avec les nouvelles séances du NQ et l'ancien ES. Aucune autre source ne sera ajoutée en cours de test.

## Quatre lectures, à dates fixes

| Séances | Vers le | Confirmée si t dépasse | Abandonnée si t passe sous |
|---|---|---|---|
| 60 | 24 mars 2027 | 6,81 | −1,16 |
| 125 | fin juin 2027 | 4,65 | −0,94 |
| 250 | fin décembre 2027 | 3,19 | −0,65 |
| 500 | fin décembre 2028 | 2,13 | −0,24 |

- Les seuils du haut gardent 5 % de risque d'erreur au total, pour les trois stratégies et les quatre lectures ensemble (partage à la O'Brien-Fleming).
- La ligne du bas est celle sous laquelle une stratégie de Sharpe 1 n'aurait que 5 % de chances de se trouver.
- Entre deux lectures, le solde peut être regardé. Il ne permet aucune décision.
- À 500 séances sans confirmation, la stratégie est « non confirmée ».
- Toute nouvelle idée repart de zéro, avec une nouvelle ligne au registre. Ces séances ne pourront pas servir deux fois.

## Ce que ce test peut voir, et ce qu'il ne peut pas voir

| Vraie force de la stratégie | Confirmée à 250 séances | Confirmée à 500 séances | Abandonnée avant 500 séances |
|---|---|---|---|
| aucun avantage | 0,1 % | 1,6 % | 51 % |
| Sharpe 0,7 (K5 depuis 2019) | 0,6 % | 12 % | 21 % |
| Sharpe 1,06 (K5 sur tout le passé) | 1,6 % | 26 % | 12 % |
| Sharpe 1,43 (meilleur repère, flatté) | 3,9 % | 45 % | 6 % |
| Sharpe 2 | 12 % | 74 % | 3 % |

Il faut le savoir avant de commencer : deux ans de séances suffisent rarement à confirmer une stratégie de cette force. Ce test sert surtout à repérer une stratégie qui ne marche plus.

## Lancer une lecture

```bash
cd regularite && python suivi.py
```

Le script vérifie d'abord que le code gelé n'a pas changé, puis lit les prix et compare aux seuils ci-dessus. `python suivi.py --essai 2026-09-28` rejoue une période déjà connue, pour contrôler le calcul : ce n'est pas une preuve.
