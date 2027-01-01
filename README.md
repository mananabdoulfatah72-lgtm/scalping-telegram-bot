# Tableau de bord des robots (argent virtuel)

Chaque robot suit un compte **virtuel** de 50 000 $ : aucun ordre reel, aucun argent engage. Cette page est mise a jour chaque soir de semaine apres la cloture americaine (GitHub Actions).

| Robot | Ce qu'il fait | Demarre le | Solde virtuel | Dernier jour | Depuis le depart | Detail |
|---|---|---|---|---|---|---|
| Melange tendance + achat | futures, 19 marches, garde la nuit | 2026-09-25 | 48,035 $ | +47 $ (2026-12-30) | -1,965 $ | [detail](tendance/robot/TABLEAU_DE_BORD.md) |
| Tendance seule | futures, 19 marches, garde la nuit | 2026-09-25 | 51,171 $ | -10 $ (2026-12-30) | +1,171 $ | [detail](tendance/robot/TABLEAU_DE_BORD.md) |
| Version 7 | 5 actions technologie par mois, 50 % investi | 2026-09-29 | 40,958 $ | -139 $ (2026-12-30) | -9,042 $ | [detail](version7/robot/TABLEAU_DE_BORD.md) |
| Zone de bruit + challenge Phidias 50K | Nasdaq MNQ, intraday | 2026-09-28 | 51,008 $ (finance n°2) | -88 $ (2026-12-30) | +3,044 $ | [detail](zone/robot/TABLEAU_DE_BORD.md) |

## Resultat de chaque jour ($)

| Date | Melange tendance + achat | Tendance seule | Version 7 | Zone de bruit + challenge Phidias 50K |
|---|---|---|---|---|
| 2026-12-30 | +47 | -10 | -139 | -88 |
| 2026-12-29 | +75 | +367 | -27 | +0 |
| 2026-12-28 | +116 | +323 | -3 | +0 |
| 2026-12-24 | -53 | -273 | +125 | +0 |
| 2026-12-23 | +49 | +86 | +122 | +0 |
| 2026-12-22 | -264 | -627 | -217 | -120 |
| 2026-12-21 | -115 | -412 | -81 | +0 |
| 2026-12-18 | +75 | +268 | +383 | +466 |
| 2026-12-17 | -124 | -637 | +629 | +897 |
| 2026-12-16 | +168 | +316 | +151 | +0 |
| 2026-12-15 | +27 | +108 | -220 | +0 |
| 2026-12-14 | +156 | +871 | -376 | -334 |
| 2026-12-11 | -45 | +3 | -47 | +188 |
| 2026-12-10 | +377 | +1,232 | -746 | +658 |
| 2026-12-09 | -360 | -998 | -331 | -165 |

Pour juger un robot, il faut plusieurs mois : des jours et des semaines negatifs sont normaux. Le detail de chaque robot compare son resultat a ce que donnait son historique.

Recherche et backtests : branche `claude/keen-babbage-r686cl`.
