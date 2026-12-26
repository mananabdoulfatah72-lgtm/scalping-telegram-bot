# Étape 9 : contrôle final de C inverse

Calculé le 26 décembre 2026, une seule ouverture de 2023 au 25 septembre 2026, conditions figées avant dans `PROTOCOLE.md`. Branche `claude/nifty-cerf-5cnum7-axe-3`. 1 MNQ simulé sur des prix NQ, 3 $ par
aller-retour. La stratégie d'origine n'est pas modifiée.

La règle : refuser un signal si les deux derniers sommets et les deux derniers creux confirmés vont déjà dans son sens.

## Verdict

**Contrôle réussi : les quatre conditions sont remplies. Mais le progrès est petit et le hasard peut encore l'expliquer.** C inverse reste une piste prometteuse. Ce n'est pas une amélioration prouvée.

| | Base | C inverse | Condition |
|---|---|---|---|
| Gain net | +15 135 $ | +19 447 $ | positif et au moins 80 % : oui |
| Pire baisse à la minute | −8 793 $ | −7 725 $ | plus petite : oui, de 12 % |
| Rapport gain / variation par an | 0,47 | 0,66 | supérieur : oui |
| Profit factor | 1,06 | 1,10 | |
| Espérance par trade | 6,7 $ | 11,3 $ | |
| Trades gagnants | 42 % | 42 % | |
| Gain moyen / perte moyenne | 296 $ / −199 $ | 299 $ / −200 $ | |
| Trades | 2 260 | 1 725 | |
| Achats / ventes | +18 411 $ / −3 276 $ | +15 073 $ / +4 374 $ | |
| Mois gagnants | 51 % | 51 % | |
| Gain à 7 $ par trade | +6 095 $ | +12 547 $ | |

| Année | Base | C inverse |
|---|---|---|
| 2023 | +3 142 $ | +3 811 $ |
| 2024 | +1 255 $ | +1 330 $ |
| 2025 | +6 620 $ | +9 690 $ |
| 2026, jusqu'au 25 septembre | +4 117 $ | +4 616 $ |

## Les réserves

- **L'écart de gain est de +4 312 $, avec un intervalle à 90 % de −6 972 à +15 334 $.** Il contient zéro.
- **Des refus au hasard font aussi bien dans 17 % des tirages.**
- L'écart de gain vient entièrement des ventes (+7 650 $). Aux achats, la règle coûte 3 338 $.
- La baisse recule moins que sur 2011-2022 (26 % puis 23 %) et reste **trois fois** plus grande que les 2 500 $ permis.
- La régularité mensuelle ne change pas.

## Depuis le 28 septembre 2026, pour information

| | Base | C inverse |
|---|---|---|
| Gain net | +9 562 $ | +3 864 $ |
| Pire baisse à la minute | −3 342 $ | −3 974 $ |
| Trades | 128 | 93 |

Sur ces trois mois, **la règle aurait fait perdre 5 698 $ de gain**. La période est courte et n'entre pas dans le verdict, mais elle montre que C inverse peut être moins bonne pendant des mois.

## Suite

- C inverse est gardée telle quelle, à côté de l'originale. Sa définition ne doit plus être retouchée.
- 2023-2026 est maintenant ouvert : ces années ne sont plus un contrôle neuf pour les axes 4 et 5.

## Contrôles

- 9 705 trades identiques au moteur C#. Second programme écrit autrement : mêmes décisions sur les 2 260 signaux, mêmes gains, mêmes baisses. Seconde exécution : fichiers identiques.
- L'intervalle et la comparaison aux refus au hasard n'ont pas eu de second programme.

Calcul : `etape9.py`. Résultats : `resultats/etape9_*`.
