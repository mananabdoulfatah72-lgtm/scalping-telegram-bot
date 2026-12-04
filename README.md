# Tableau de bord des robots (argent virtuel)

Chaque robot suit un compte **virtuel** de 50 000 $ : aucun ordre reel, aucun argent engage. Cette page est mise a jour chaque soir de semaine apres la cloture americaine (GitHub Actions).

| Robot | Ce qu'il fait | Demarre le | Solde virtuel | Dernier jour | Depuis le depart | Detail |
|---|---|---|---|---|---|---|
| Melange tendance + achat | futures, 19 marches, garde la nuit | 2026-09-25 | 48,231 $ | +36 $ (2026-12-03) | -1,769 $ | [detail](tendance/robot/TABLEAU_DE_BORD.md) |
| Tendance seule | futures, 19 marches, garde la nuit | 2026-09-25 | 50,701 $ | +140 $ (2026-12-03) | +701 $ | [detail](tendance/robot/TABLEAU_DE_BORD.md) |
| Version 7 | 5 actions technologie par mois, 50 % investi | 2026-09-29 | 42,214 $ | +236 $ (2026-12-03) | -7,786 $ | [detail](version7/robot/TABLEAU_DE_BORD.md) |
| Zone de bruit + challenge Phidias 50K | Nasdaq MNQ, intraday | 2026-09-28 | 53,584 $ (challenge n°2) | +2 $ (2026-12-03) | +1,535 $ | [detail](zone/robot/TABLEAU_DE_BORD.md) |

## Resultat de chaque jour ($)

| Date | Melange tendance + achat | Tendance seule | Version 7 | Zone de bruit + challenge Phidias 50K |
|---|---|---|---|---|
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
| 2026-11-18 | +3 | +634 | +159 | +0 |
| 2026-11-17 | -8 | -94 | -338 | -454 |
| 2026-11-16 | -135 | +377 | -1,227 | -266 |
| 2026-11-13 | +18 | +363 | -771 | +34 |
| 2026-11-12 | +103 | +475 | -70 | +0 |

Pour juger un robot, il faut plusieurs mois : des jours et des semaines negatifs sont normaux. Le detail de chaque robot compare son resultat a ce que donnait son historique.

Recherche et backtests : branche `claude/keen-babbage-r686cl`.
