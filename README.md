# Tableau de bord des robots (argent virtuel)

Chaque robot suit un compte **virtuel** de 50 000 $ : aucun ordre reel, aucun argent engage. Cette page est mise a jour chaque soir de semaine apres la cloture americaine (GitHub Actions).

| Robot | Ce qu'il fait | Demarre le | Solde virtuel | Dernier jour | Depuis le depart | Detail |
|---|---|---|---|---|---|---|
| Melange tendance + achat | futures, 19 marches, garde la nuit | 2026-09-25 | 48,066 $ | -115 $ (2026-12-21) | -1,934 $ | [detail](tendance/robot/TABLEAU_DE_BORD.md) |
| Tendance seule | futures, 19 marches, garde la nuit | 2026-09-25 | 51,304 $ | -412 $ (2026-12-21) | +1,304 $ | [detail](tendance/robot/TABLEAU_DE_BORD.md) |
| Version 7 | 5 actions technologie par mois, 50 % investi | 2026-09-29 | 41,096 $ | -81 $ (2026-12-21) | -8,904 $ | [detail](version7/robot/TABLEAU_DE_BORD.md) |
| Zone de bruit + challenge Phidias 50K | Nasdaq MNQ, intraday | 2026-09-28 | 51,216 $ (finance n°2) | +0 $ (2026-12-21) | +3,253 $ | [detail](zone/robot/TABLEAU_DE_BORD.md) |

## Resultat de chaque jour ($)

| Date | Melange tendance + achat | Tendance seule | Version 7 | Zone de bruit + challenge Phidias 50K |
|---|---|---|---|---|
| 2026-12-21 | -115 | -412 | -81 | +0 |
| 2026-12-18 | +75 | +268 | +383 | +466 |
| 2026-12-17 | -124 | -637 | +629 | +897 |
| 2026-12-16 | +168 | +316 | +151 | +0 |
| 2026-12-15 | +27 | +108 | -220 | +0 |
| 2026-12-14 | +156 | +871 | -376 | -334 |
| 2026-12-11 | -45 | +3 | -47 | +188 |
| 2026-12-10 | +377 | +1,232 | -746 | +658 |
| 2026-12-09 | -360 | -998 | -331 | -165 |
| 2026-12-08 | +96 | +294 | +255 | +0 |
| 2026-12-07 | -190 | -283 | -257 | +0 |
| 2026-12-04 | -22 | -15 | -479 | +8 |
| 2026-12-03 | +36 | +140 | +236 | +2 |
| 2026-12-02 | +29 | -41 | +39 | +0 |
| 2026-12-01 | +21 | +225 | +50 | +0 |

Pour juger un robot, il faut plusieurs mois : des jours et des semaines negatifs sont normaux. Le detail de chaque robot compare son resultat a ce que donnait son historique.

Recherche et backtests : branche `claude/keen-babbage-r686cl`.
