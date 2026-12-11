# Tableau de bord des robots (argent virtuel)

Chaque robot suit un compte **virtuel** de 50 000 $ : aucun ordre reel, aucun argent engage. Cette page est mise a jour chaque soir de semaine apres la cloture americaine (GitHub Actions).

| Robot | Ce qu'il fait | Demarre le | Solde virtuel | Dernier jour | Depuis le depart | Detail |
|---|---|---|---|---|---|---|
| Melange tendance + achat | futures, 19 marches, garde la nuit | 2026-09-25 | 48,067 $ | +377 $ (2026-12-10) | -1,933 $ | [detail](tendance/robot/TABLEAU_DE_BORD.md) |
| Tendance seule | futures, 19 marches, garde la nuit | 2026-09-25 | 50,905 $ | +1,232 $ (2026-12-10) | +905 $ | [detail](tendance/robot/TABLEAU_DE_BORD.md) |
| Version 7 | 5 actions technologie par mois, 50 % investi | 2026-09-29 | 40,657 $ | -746 $ (2026-12-10) | -9,343 $ | [detail](version7/robot/TABLEAU_DE_BORD.md) |
| Zone de bruit + challenge Phidias 50K | Nasdaq MNQ, intraday | 2026-09-28 | 54,085 $ (challenge n°2) | +658 $ (2026-12-10) | +2,036 $ | [detail](zone/robot/TABLEAU_DE_BORD.md) |

## Resultat de chaque jour ($)

| Date | Melange tendance + achat | Tendance seule | Version 7 | Zone de bruit + challenge Phidias 50K |
|---|---|---|---|---|
| 2026-12-10 | +377 | +1,232 | -746 | +658 |
| 2026-12-09 | -360 | -998 | -331 | -165 |
| 2026-12-08 | +96 | +294 | +255 | +0 |
| 2026-12-07 | -190 | -283 | -257 | +0 |
| 2026-12-04 | -22 | -15 | -479 | +8 |
| 2026-12-03 | +36 | +140 | +236 | +2 |
| 2026-12-02 | +29 | -41 | +39 | +0 |
| 2026-12-01 | +21 | +225 | +50 | +0 |
| 2026-11-30 | +65 | +460 | +361 | +0 |
| 2026-11-27 | +57 | +34 | +706 | +0 |
| 2026-11-25 | -14 | -293 | -555 | +0 |
| 2026-11-24 | -82 | +246 | -1,296 | +0 |
| 2026-11-23 | +62 | -483 | +2,052 | +0 |
| 2026-11-20 | -39 | -144 | -1,953 | +1,706 |
| 2026-11-19 | -66 | +204 | -825 | +278 |

Pour juger un robot, il faut plusieurs mois : des jours et des semaines negatifs sont normaux. Le detail de chaque robot compare son resultat a ce que donnait son historique.

Recherche et backtests : branche `claude/keen-babbage-r686cl`.
