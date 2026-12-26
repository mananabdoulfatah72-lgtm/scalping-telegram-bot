# Étape 10 : axe 4, les sorties

Calculée le 26 décembre 2026, règles enregistrées avant dans `PROTOCOLE.md`. Branche `claude/nifty-cerf-5cnum7-axe-4`. 1 MNQ simulé sur des prix NQ, 3 $ par aller-retour, 1 point de plus par stop. Séances 2011 à
2022. Les deux références, **A** (Supertrend original) et **C inverse**, ne sont pas modifiées.

## Verdict

**Aucune sortie n'est retenue, aucune n'est prometteuse.** 35 réglages dans 10 familles, jugés sur l'ensemble, les achats et les ventes, pour les deux références : 210 tests, 0 réussite.

**Aucun des 210 tests ne réduit la baisse de 20 % dans les deux périodes**, même sans regarder le gain. La sortie d'origine reste la meilleure base connue. Aucune combinaison (I) n'a été testée, puisque aucun mécanisme n'a
démontré sa contribution.

## 1. Diagnostic des sorties actuelles

| 2011-2018 puis 2019-2022 | A, achats | A, ventes | C inverse, achats | C inverse, ventes |
|---|---|---|---|---|
| Durée médiane des gagnants | 250 min puis 248 min | 205 min puis 220 min | 250 min puis 240 min | 200 min puis 230 min |
| Durée médiane des perdants | 80 min puis 80 min | 80 min puis 80 min | 85 min puis 85 min | 80 min puis 85 min |
| MFE moyen des gagnants | 365 $ puis 515 $ | 486 $ puis 659 $ | 364 $ puis 515 $ | 484 $ puis 647 $ |
| MFE moyen des perdants | 99 $ puis 156 $ | 119 $ puis 188 $ | 100 $ puis 158 $ | 115 $ puis 175 $ |
| MAE moyen des gagnants | −87 $ puis −129 $ | −89 $ puis −131 $ | −87 $ puis −133 $ | −88 $ puis −135 $ |
| MAE moyen des perdants | −201 $ puis −310 $ | −198 $ puis −312 $ | −202 $ puis −309 $ | −193 $ puis −299 $ |
| Bénéfice abandonné par gagnant | 128 $ puis 168 $ | 202 $ puis 269 $ | 126 $ puis 168 $ | 195 $ puis 265 $ |
| Part du MFE gardée par les gagnants | 65 % puis 67 % | 59 % puis 59 % | 65 % puis 67 % | 60 % puis 59 % |
| Gagnants après un recul de 1 ATR | 41 % puis 44 % | 49 % puis 46 % | 42 % puis 44 % | 49 % puis 48 % |
| Gagnants après un recul de 2 ATR | 14 % puis 16 % | 13 % puis 14 % | 14 % puis 15 % | 13 % puis 15 % |

| 2011-2022 | A | C inverse |
|---|---|---|
| Pertes fermées par un retournement | −775 268 $ | −575 322 $ |
| Pertes fermées à 15 h 55 | −57 857 $ | −47 827 $ |
| dont perdants qui avaient gagné 3 ATR ou plus | −34 983 $ | −26 475 $ |
| Trades fermés par retournement : résultat réel | −530 770 $ | −391 296 $ |
| Les mêmes gardés jusqu’à 15 h 55 | −560 444 $ | −413 926 $ |
| Gagnants fermés par retournement : résultat réel | +244 498 $ | +184 026 $ |
| Les mêmes gardés jusqu’à 15 h 55 | +240 703 $ | +181 795 $ |
| Gagnants qui avaient reculé de 1 ATR ou plus | +351 030 $ | +281 838 $ |
| Gagnants qui avaient reculé de 2 ATR ou plus | +105 638 $ | +80 474 $ |

- **La sortie n'est pas la cause principale des pertes.** Les perdants qui avaient gagné au moins 3 ATR avant de tout rendre ne font que 4 % de l'argent perdu, sur A comme sur C inverse. L'essentiel vient de trades qui ne
  sont jamais vraiment partis (étape 7).
- **Le retournement ferme au bon moment en moyenne.** Garder ces trades jusqu'à 15 h 55 aurait coûté plus cher, sur les deux références. Les gagnants fermés par retournement n'auraient pas produit davantage non plus.
- **Le bénéfice abandonné est réel mais difficile à reprendre.** Les gagnants gardent environ 60 à 65 % de leur meilleur moment. Ce meilleur moment n'est connu qu'après.
- **Les reculs sont normaux.** Près de la moitié des gagnants ont d'abord perdu 1 ATR ou plus. C'est ce que les stops coupent.
- **Achats et ventes diffèrent un peu.** Les ventes vont plus loin (MFE plus grand), durent moins longtemps et rendent davantage avant la sortie.

## 2. Résultats comparés, achats et ventes ensemble

F (moitié-moitié) demande 2 MNQ : ses chiffres sont ramenés à 1 contrat, mais **elle est impossible à la taille de référence**.

### Entrées originales (A)

| Sortie (valeur choisie sur 2011-2018) | Gain 2011-2018 | PF | Pire baisse | Gain 2019-2022 | PF | Pire baisse | Marche en avant 2015-2022 | p seul / corrigé |
|---|---|---|---|---|---|---|---|---|
| **A. Sortie originale** | +42 891 $ | 1,09 | −11 466 $ | +36 335 $ | 1,10 | −18 083 $ | +63 785 $ | |
| B. stop ATR dynamique, 6 | +41 305 $ | 1,08 | −11 760 $ | +35 721 $ | 1,10 | −18 083 $ | +57 716 $ | 91 % / 100 % |
| C1. trailing ATR, 6 | +46 067 $ | 1,10 | −11 420 $ | +35 314 $ | 1,10 | −17 824 $ | +61 213 $ | 20 % / 100 % |
| C2. trailing progressif, 0,7 | +42 021 $ | 1,09 | −12 285 $ | +36 250 $ | 1,11 | −15 866 $ | +57 710 $ | 38 % / 100 % |
| D. break-even conditionnel, 3 | +44 830 $ | 1,09 | −11 408 $ | +34 895 $ | 1,10 | −18 088 $ | +63 491 $ | 38 % / 100 % |
| E. objectif adaptatif, 1 | +41 501 $ | 1,09 | −12 629 $ | +43 655 $ | 1,13 | −12 274 $ | +63 745 $ | 16 % / 100 % |
| F. sortie partielle, 1 | +42 196 $ | 1,09 | −11 346 $ | +39 995 $ | 1,11 | −13 644 $ | +62 524 $ | 12 % / 100 % |
| G1. stagnation, 36 | +33 333 $ | 1,07 | −12 461 $ | +27 342 $ | 1,08 | −18 033 $ | +46 679 $ | 100 % / 100 % |
| G2. perte de force, 0,5 | +41 725 $ | 1,09 | −13 768 $ | +22 831 $ | 1,07 | −14 915 $ | +43 384 $ | 89 % / 100 % |
| H1. regime de tendance, 0,8 | +42 665 $ | 1,09 | −14 017 $ | +39 842 $ | 1,12 | −18 083 $ | +66 989 $ | 16 % / 100 % |
| H2. regime de structure, 4 | +19 394 $ | 1,04 | −16 080 $ | +10 985 $ | 1,03 | −20 329 $ | +13 906 $ | 100 % / 100 % |

### Entrées C inverse

| Sortie (valeur choisie sur 2011-2018) | Gain 2011-2018 | PF | Pire baisse | Gain 2019-2022 | PF | Pire baisse | Marche en avant 2015-2022 | p seul / corrigé |
|---|---|---|---|---|---|---|---|---|
| **A. Sortie originale** | +55 881 $ | 1,15 | −8 478 $ | +46 129 $ | 1,19 | −13 973 $ | +86 114 $ | |
| B. stop ATR dynamique, 4 | +56 363 $ | 1,15 | −7 978 $ | +42 528 $ | 1,17 | −13 467 $ | +83 395 $ | 75 % / 100 % |
| C1. trailing ATR, 6 | +58 265 $ | 1,16 | −7 651 $ | +44 809 $ | 1,18 | −13 973 $ | +83 496 $ | 29 % / 100 % |
| C2. trailing progressif, 0,7 | +53 750 $ | 1,15 | −9 862 $ | +48 156 $ | 1,20 | −11 404 $ | +84 689 $ | 32 % / 100 % |
| D. break-even conditionnel, 3 | +56 714 $ | 1,15 | −8 584 $ | +45 819 $ | 1,19 | −13 973 $ | +85 721 $ | 34 % / 100 % |
| E. objectif adaptatif, 1,25 | +52 962 $ | 1,14 | −9 391 $ | +50 635 $ | 1,20 | −11 871 $ | +85 324 $ | 30 % / 100 % |
| F. sortie partielle, 1,25 | +54 421 $ | 1,15 | −8 823 $ | +48 382 $ | 1,20 | −12 560 $ | +84 512 $ | 24 % / 100 % |
| G1. stagnation, 36 | +49 625 $ | 1,14 | −9 370 $ | +39 172 $ | 1,16 | −13 592 $ | +72 574 $ | 100 % / 100 % |
| G2. perte de force, 0,5 | +54 781 $ | 1,15 | −9 293 $ | +35 688 $ | 1,15 | −10 759 $ | +77 606 $ | 81 % / 100 % |
| H1. regime de tendance, 0,8 | +55 778 $ | 1,15 | −10 736 $ | +48 291 $ | 1,20 | −13 973 $ | +87 981 $ | 19 % / 100 % |
| H2. regime de structure, 4 | +35 281 $ | 1,10 | −8 095 $ | +23 996 $ | 1,11 | −10 826 $ | +46 859 $ | 100 % / 100 % |

### Mesures détaillées, 2011-2018 puis 2019-2022

**Entrées originales (A)**

| Sortie | Trades gagnants | Espérance | Gain moyen / perte moyenne | MFE / MAE moyens | Durée moyenne | Trades | Mois gagnants | Achats | Ventes |
|---|---|---|---|---|---|---|---|---|---|
| **A. Originale** | 41 % puis 44 % | 9 $ puis 15 $ | 258 / −167 puis 366 / −262 $ | 237 / −153 puis 352 / −231 $ | 153 puis 159 min | 7 317 | 52 % puis 65 % | +27 786 puis +28 687 $ | +15 105 puis +7 648 $ |
| B, 6 | 41 % puis 44 % | 8 $ puis 15 $ | 258 / −167 puis 367 / −261 $ | 237 / −153 puis 352 / −231 $ | 152 puis 158 min | 7 317 | 53 % puis 65 % | +25 931 puis +28 309 $ | +15 373 puis +7 411 $ |
| C1, 6 | 42 % puis 44 % | 9 $ puis 15 $ | 257 / −166 puis 368 / −258 $ | 237 / −151 puis 351 / −228 $ | 150 puis 156 min | 7 317 | 54 % puis 67 % | +28 229 puis +28 835 $ | +17 838 puis +6 479 $ |
| C2, 0,7 | 47 % puis 49 % | 9 $ puis 15 $ | 216 / −178 puis 318 / −275 $ | 227 / −150 puis 340 / −227 $ | 139 puis 146 min | 7 317 | 54 % puis 65 % | +32 860 puis +29 720 $ | +9 160 puis +6 530 $ |
| D, 3 | 40 % puis 43 % | 9 $ puis 15 $ | 262 / −162 puis 373 / −252 $ | 237 / −152 puis 351 / −230 $ | 151 puis 157 min | 7 317 | 51 % puis 67 % | +28 698 puis +28 509 $ | +16 132 puis +6 387 $ |
| E, 1 | 41 % puis 44 % | 8 $ puis 18 $ | 257 / −167 puis 369 / −261 $ | 219 / −153 puis 330 / −230 $ | 144 puis 151 min | 7 317 | 53 % puis 67 % | +20 114 puis +31 191 $ | +21 387 puis +12 463 $ |
| F, 1 | 41 % puis 44 % | 9 $ puis 17 $ | 257 / −167 puis 365 / −261 $ | 237 / −153 puis 352 / −231 $ | 153 puis 159 min | 7 317 | 52 % puis 67 % | +23 950 puis +29 939 $ | +18 246 puis +10 056 $ |
| G1, 36 | 41 % puis 44 % | 7 $ puis 11 $ | 251 / −165 puis 356 / −258 $ | 232 / −153 puis 345 / −231 $ | 144 puis 149 min | 7 317 | 49 % puis 65 % | +20 437 puis +21 022 $ | +12 897 puis +6 319 $ |
| G2, 0,5 | 41 % puis 43 % | 8 $ puis 10 $ | 251 / −160 puis 352 / −246 $ | 231 / −148 puis 342 / −223 $ | 137 puis 142 min | 7 317 | 56 % puis 67 % | +30 350 puis +21 339 $ | +11 375 puis +1 492 $ |
| H1, 0,8 | 41 % puis 44 % | 9 $ puis 17 $ | 257 / −164 puis 367 / −254 $ | 235 / −151 puis 347 / −227 $ | 149 puis 154 min | 7 317 | 52 % puis 60 % | +27 802 puis +30 559 $ | +14 864 puis +9 283 $ |
| H2, 4 | 41 % puis 43 % | 4 $ puis 5 $ | 229 / −151 puis 325 / −234 $ | 211 / −143 puis 314 / −217 $ | 120 puis 124 min | 7 317 | 52 % puis 62 % | +12 316 puis +9 330 $ | +7 077 puis +1 655 $ |

**Entrées C inverse**

| Sortie | Trades gagnants | Espérance | Gain moyen / perte moyenne | MFE / MAE moyens | Durée moyenne | Trades | Mois gagnants | Achats | Ventes |
|---|---|---|---|---|---|---|---|---|---|
| **A. Originale** | 42 % puis 46 % | 14 $ puis 26 $ | 261 / −165 puis 363 / −256 $ | 239 / −151 puis 353 / −226 $ | 154 puis 162 min | 5 699 | 59 % puis 58 % | +29 643 puis +30 108 $ | +26 238 puis +16 022 $ |
| B, 4 | 42 % puis 45 % | 14 $ puis 24 $ | 261 / −163 puis 365 / −253 $ | 238 / −147 puis 350 / −222 $ | 151 puis 158 min | 5 699 | 60 % puis 56 % | +27 403 puis +29 031 $ | +28 960 puis +13 498 $ |
| C1, 6 | 42 % puis 45 % | 15 $ puis 25 $ | 259 / −164 puis 366 / −251 $ | 238 / −149 puis 352 / −223 $ | 151 puis 158 min | 5 699 | 58 % puis 62 % | +30 363 puis +30 401 $ | +27 903 puis +14 408 $ |
| C2, 0,7 | 48 % puis 50 % | 14 $ puis 27 $ | 218 / −176 puis 323 / −267 $ | 228 / −148 puis 343 / −223 $ | 140 puis 149 min | 5 699 | 56 % puis 58 % | +33 644 puis +31 089 $ | +20 106 puis +17 066 $ |
| D, 3 | 41 % puis 44 % | 14 $ puis 26 $ | 264 / −160 puis 372 / −246 $ | 238 / −150 puis 352 / −226 $ | 153 puis 161 min | 5 699 | 58 % puis 62 % | +30 170 puis +29 717 $ | +26 545 puis +16 102 $ |
| E, 1,25 | 42 % puis 46 % | 14 $ puis 28 $ | 259 / −165 puis 368 / −255 $ | 228 / −151 puis 341 / −226 $ | 150 puis 157 min | 5 699 | 56 % puis 56 % | +27 415 puis +32 764 $ | +25 547 puis +17 871 $ |
| F, 1,25 | 42 % puis 46 % | 14 $ puis 27 $ | 260 / −165 puis 365 / −255 $ | 239 / −151 puis 353 / −226 $ | 154 puis 162 min | 5 699 | 59 % puis 56 % | +28 529 puis +31 436 $ | +25 892 puis +16 946 $ |
| G1, 36 | 42 % puis 45 % | 13 $ puis 22 $ | 254 / −162 puis 355 / −251 $ | 233 / −151 puis 346 / −226 $ | 145 puis 152 min | 5 699 | 56 % puis 58 % | +27 057 puis +24 954 $ | +22 568 puis +14 218 $ |
| G2, 0,5 | 42 % puis 44 % | 14 $ puis 20 $ | 253 / −157 puis 352 / −237 $ | 232 / −146 puis 342 / −218 $ | 138 puis 144 min | 5 699 | 58 % puis 58 % | +34 032 puis +21 893 $ | +20 748 puis +13 795 $ |
| H1, 0,8 | 42 % puis 45 % | 14 $ puis 27 $ | 260 / −162 puis 365 / −247 $ | 236 / −148 puis 348 / −222 $ | 150 puis 156 min | 5 699 | 62 % puis 62 % | +30 055 puis +31 031 $ | +25 723 puis +17 259 $ |
| H2, 4 | 41 % puis 43 % | 9 $ puis 13 $ | 230 / −146 puis 324 / −223 $ | 210 / −140 puis 311 / −210 $ | 119 puis 123 min | 5 699 | 52 % puis 58 % | +17 599 puis +12 203 $ | +17 682 puis +11 793 $ |

## 3. Achats et ventes séparés

| A, achats | Gain 2011-2018 | Pire baisse | Gain 2019-2022 | Pire baisse | Marche en avant |
|---|---|---|---|---|---|
| **Originale** | +27 786 $ | −5 833 $ | +28 687 $ | −9 862 $ | +45 440 $ |
| B, 6 | +25 931 $ | −6 240 $ | +28 309 $ | −9 862 $ | +41 864 $ |
| C1, 6 | +28 229 $ | −6 017 $ | +28 835 $ | −10 042 $ | +45 434 $ |
| C2, 0,5 | +34 438 $ | −5 644 $ | +29 748 $ | −9 923 $ | +47 153 $ |
| D, 3 | +28 698 $ | −5 611 $ | +28 509 $ | −9 862 $ | +44 853 $ |
| E, 1,25 | +25 501 $ | −5 938 $ | +30 752 $ | −9 174 $ | +44 480 $ |
| F, 1,25 | +26 643 $ | −5 884 $ | +29 719 $ | −9 174 $ | +44 960 $ |
| G1, 36 | +20 437 $ | −6 970 $ | +21 022 $ | −10 581 $ | +31 965 $ |
| G2, 0,5 | +30 350 $ | −4 678 $ | +21 339 $ | −8 830 $ | +41 078 $ |
| H1, 0,8 | +27 802 $ | −6 800 $ | +30 559 $ | −9 862 $ | +44 322 $ |
| H2, 4 | +12 316 $ | −7 928 $ | +9 330 $ | −10 571 $ | +6 550 $ |

| A, ventes | Gain 2011-2018 | Pire baisse | Gain 2019-2022 | Pire baisse | Marche en avant |
|---|---|---|---|---|---|
| **Originale** | +15 105 $ | −12 514 $ | +7 648 $ | −13 039 $ | +18 344 $ |
| B, 3 | +18 046 $ | −12 236 $ | −735 $ | −14 696 $ | +5 308 $ |
| C1, 4 | +17 349 $ | −9 125 $ | +4 634 $ | −11 847 $ | +17 917 $ |
| C2, 0,7 | +9 160 $ | −15 885 $ | +6 530 $ | −11 981 $ | +12 849 $ |
| D, 2 | +16 123 $ | −12 198 $ | +7 323 $ | −12 143 $ | +16 728 $ |
| E, 1 | +21 387 $ | −13 455 $ | +12 463 $ | −9 123 $ | +16 540 $ |
| F, 1 | +18 246 $ | −12 984 $ | +10 056 $ | −11 030 $ | +17 442 $ |
| G1, 36 | +12 897 $ | −11 598 $ | +6 319 $ | −12 598 $ | +17 483 $ |
| G2, 0,7 | +15 965 $ | −11 994 $ | +7 885 $ | −12 314 $ | +9 193 $ |
| H1, 0,8 | +14 864 $ | −12 517 $ | +9 283 $ | −12 698 $ | +20 914 $ |
| H2, 4 | +7 077 $ | −15 473 $ | +1 655 $ | −16 505 $ | +3 073 $ |

| C inverse, achats | Gain 2011-2018 | Pire baisse | Gain 2019-2022 | Pire baisse | Marche en avant |
|---|---|---|---|---|---|
| **Originale** | +29 643 $ | −5 376 $ | +30 108 $ | −9 862 $ | +50 603 $ |
| B, 6 | +28 302 $ | −5 327 $ | +29 598 $ | −9 862 $ | +47 680 $ |
| C1, 4 | +29 393 $ | −4 664 $ | +26 659 $ | −9 068 $ | +45 276 $ |
| C2, 0,5 | +34 282 $ | −4 924 $ | +29 657 $ | −7 579 $ | +49 387 $ |
| D, 3 | +30 170 $ | −5 110 $ | +29 717 $ | −9 862 $ | +50 086 $ |
| E, 1,25 | +27 415 $ | −5 428 $ | +32 764 $ | −7 153 $ | +50 536 $ |
| F, 1,25 | +28 529 $ | −5 402 $ | +31 436 $ | −8 448 $ | +50 569 $ |
| G1, 24 | +26 720 $ | −5 116 $ | +22 730 $ | −9 862 $ | +42 313 $ |
| G2, 0,5 | +34 032 $ | −4 590 $ | +21 893 $ | −8 641 $ | +47 993 $ |
| H1, 0,8 | +30 055 $ | −6 171 $ | +31 031 $ | −9 862 $ | +51 243 $ |
| H2, 4 | +17 599 $ | −6 431 $ | +12 203 $ | −7 869 $ | +13 921 $ |

| C inverse, ventes | Gain 2011-2018 | Pire baisse | Gain 2019-2022 | Pire baisse | Marche en avant |
|---|---|---|---|---|---|
| **Originale** | +26 238 $ | −8 208 $ | +16 022 $ | −9 873 $ | +35 512 $ |
| B, 3 | +29 092 $ | −6 549 $ | +9 533 $ | −10 592 $ | +23 254 $ |
| C1, 6 | +27 903 $ | −8 085 $ | +14 408 $ | −10 347 $ | +30 088 $ |
| C2, 0,7 | +20 106 $ | −10 995 $ | +17 066 $ | −9 099 $ | +32 991 $ |
| D, 1 | +26 673 $ | −8 479 $ | +15 793 $ | −9 489 $ | +35 845 $ |
| E, 1,25 | +25 547 $ | −9 147 $ | +17 871 $ | −9 873 $ | +34 550 $ |
| F, 1,25 | +25 892 $ | −8 481 $ | +16 946 $ | −9 873 $ | +34 486 $ |
| G1, 36 | +22 568 $ | −8 250 $ | +14 218 $ | −9 697 $ | +31 723 $ |
| G2, 0,7 | +26 418 $ | −8 681 $ | +17 601 $ | −9 437 $ | +31 760 $ |
| H1, 0,8 | +25 723 $ | −10 004 $ | +17 259 $ | −9 142 $ | +37 295 $ |
| H2, 4 | +17 682 $ | −7 421 $ | +11 793 $ | −9 496 $ | +22 645 $ |

- **Achats** : le trailing progressif (C2, rend au plus 50 %) est le plus proche. Sur C inverse, il gagne 16 % de plus en 2011-2018, puis 1 % de moins ensuite. Il réduit la baisse de 8 % puis 23 %.
- **Ventes** : l'objectif adaptatif (E, 1 fois l'amplitude moyenne) est le plus proche sur A : +21 387 $ au lieu de +15 105 $, puis +12 463 $ au lieu de +7 648 $. Mais il aggrave la baisse de 2011-2018 et fait moins bien
  en marche en avant (+16 540 $ contre +18 344 $).
- **Des règles différentes selon le sens ne sont donc pas démontrées.** Les meilleures valeurs passées diffèrent, ce qui arrive aussi par hasard avec 35 réglages. La sortie d'origine reste la référence dans les deux sens.

## 4. Pourquoi ces sorties échouent

- **B, stop ATR dynamique** : serré, il coupe les reculs normaux ; large, il n'agit presque plus.
- **C1 et C2, trailings** : ils économisent sur les perdants à peu près ce qu'ils retirent aux gagnants.
- **D, break-even conditionnel** : attendre une structure favorable évite de couper trop tôt, mais il reste presque sans effet.
- **E et F, objectifs** : ils aident en 2019-2022, pas en 2011-2018. L'objectif de 800 $ de l'étape 2 allait dans le même sens, sans être prouvé.
- **G1, G2, H2** : la perte de force et la structure contraire arrivent souvent pendant un simple recul. H2 est la pire : elle détruit plus de la moitié du gain sur A et environ 40 % sur C inverse.
- **H1, tendance contraire** : fait mieux en marche en avant dans 5 cas sur 6, avec un écart faible, mais aggrave la baisse de 2011-2018 dans tous les cas sauf les ventes de A.

Les baisses sont des suites de trades mal partis, lentes (2012-2013, 2016-2017) ou violentes (mars 2020, printemps 2022). Changer la sortie ne change pas le nombre de ces mauvaises entrées.

## 5. Surapprentissage

- Sur 210 tests, 3 ont p sous 5 % sans correction. Le hasard seul en donnerait environ 10. Après correction, le meilleur est à 77 %.
- Rechoisir la valeur chaque année fait moins bien que la sortie d'origine dans 53 cas sur 60.
- 2019-2022 n'était pas neuve : elle a déjà servi aux 40 sorties de l'étape 2 et à la découverte de C inverse.
- **2023-2026 n'a pas été calculée pour ces sorties**, puisqu'il n'y a aucun finaliste. Elle reste consommée et ne sera pas présentée comme indépendante.
- La seule période intacte commence le 28 décembre 2026.
- Total du projet : 219 règles essayées. Aucune n'est prouvée ; C inverse reste la seule candidate.

## 6. Retenu et rejeté

| | Décision |
|---|---|
| Sortie originale, pour A et C inverse | gardée |
| B, C1, C2, D, E, G1, G2, H1, H2 | rejetées |
| F | rejetée, et impossible avec 1 MNQ |
| I. Combinaisons | non testées, aucune contribution démontrée |
| Sorties différentes à l'achat et à la vente | non démontrées |

## 7. Recommandations pour la prochaine phase

1. **Arrêter la recherche sur les sorties.** 75 réglages ont été essayés en deux étapes. Continuer produirait surtout un hasard heureux.
2. **Axe 5, avec un objectif précis** : mesurer les chances de réussite d'un challenge pour A et C inverse, puis tester seulement ce qui ne l'a pas été : pause après une série de pertes, protection des gains, arrêt selon la
   volatilité. Attente prudente : le gain d'une séance n'annonce pas la suivante (étape 6), et les limites de perte n'ont pas aidé (étape 5).
3. **Regarder la taille du risque en face.** La pire baisse va de 7 725 à 18 083 $ selon la période et la référence, pour 2 500 $ permis. Avec 1 MNQ, on ne peut pas réduire la taille. Si l'axe 5 échoue, la question à étudier sera
   un contrat dont les variations en dollars sont plus petites, par exemple le MES. Les prix ES à la minute sont déjà dans le projet. C'est une idée à tester, sans résultat à ce jour.

## Contrôles

- 9 705 trades identiques au moteur C#.
- Second programme écrit autrement, depuis les minutes brutes : 17 500 sorties recalculées (500 trades tirés au sort, 35 réglages), 0 différence. Pire baisse identique pour trois réglages sur les deux périodes.
- Pas de prix futur : 1 050 sorties, tout effacé après un instant choisi, 0 changement.
- Seconde exécution complète : fichiers identiques. Les valeurs de p n'ont pas eu de second programme.

**Limites.** L'ordre des prix dans une minute est inconnu. Une seule définition par famille : cela ne prouve pas qu'aucune sortie au monde ne marche, seulement qu'aucune de celles-ci n'est utile ici.

Calcul : `etape10.py`. Résultats : `resultats/etape10_*`, dont toutes les valeurs voisines dans `etape10_sorties.csv` et `etape10_toutes.csv`.
