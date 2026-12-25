# Étape 2 : les sorties, une par une

Calculée le 25 décembre 2026 avec les règles de `PROTOCOLE.md`, enregistrées avant. Simulations, 1 MNQ au prix du 23 décembre 2026,
3 $ de frais par trade et 1 point de glissement en plus par stop.

## Verdict

**Aucune des 40 sorties n'est retenue.** Le Supertrend 10-3 garde sa sortie d'origine : retournement de la ligne, ou 15 h 55. Le contrôle
final 2023-2026 n'a pas été ouvert.

| Condition | Sorties qui la remplissent |
|---|---|
| 1. Baisse réduite de 20 % en gardant 80 % du gain, dans les deux périodes | 0 |
| 2. Deux tiers des voisines tiennent aussi | 0 |
| 3. Gain positif à 7 $ par trade et 3 points de glissement par stop | 21 |
| 4. Mieux que le hasard, nombre d'essais compris | 0 |

La meilleure valeur de chaque famille, par rapport gain / variation sur 2011-2022 :

| Sortie ajoutée | Gain 2011-2018 | Pire baisse | Gain 2019-2022 | Pire baisse | p corrigé |
|---|---|---|---|---|---|
| Aucune (base) | +42 891 $ | −11 466 $ | +36 335 $ | −18 083 $ | |
| Objectif fixe 800 $ | +49 577 $ | −10 676 $ | +47 489 $ | −13 096 $ | 60 % |
| Break-even après 2 ATR | +45 118 $ | −11 589 $ | +35 705 $ | −13 388 $ | 97 % |
| Objectif à 2 R | +44 370 $ | −12 410 $ | +32 965 $ | −16 961 $ | 99 % |
| Trailing 6 ATR | +45 235 $ | −10 789 $ | +36 462 $ | −17 758 $ | 99 % |
| Stop ATR 4 | +39 980 $ | −11 147 $ | +34 852 $ | −18 213 $ | 100 % |
| Stop fixe 600 $ | +35 295 $ | −11 466 $ | +34 084 $ | −18 030 $ | 100 % |
| Stop sur 24 bougies | +31 790 $ | −11 619 $ | +12 673 $ | −20 977 $ | 100 % |

## Ce que ces tests montrent

- **Les 17 stops testés baissent tous le rapport gain / variation.** Plus ils sont serrés, plus ils coûtent.
- **Un stop de 150 $** gagne +11 516 $ au lieu de +42 891 $ en développement, avec jusqu'à 29 pertes de suite au lieu de 14.
- **Les trailings serrés détruisent le gain** : −23 226 $ en développement à 1,5 ATR.
- **L'objectif de 800 $ est la seule piste intéressante.** Il gagne plus dans les deux périodes, mais ne réduit la baisse que de 7 % en
  développement (20 % exigés). Pris seul, p = 5 % ; avec les 40 essais, 60 %. Il n'est donc pas retenu.
- **Choisir la sortie chaque année fait moins bien** : +42 563 $ de 2015 à 2022, contre +63 784 $ avec la base.

## Suite donnée à l'objectif de 800 $

Il n'entre pas dans les étapes 3 et 4. Il sera seulement suivi à côté de la base à l'étape 6, sur les séances à partir du 28 décembre
2026, sans changer sa valeur.

## Contrôles

- Sans sortie ajoutée, le calcul redonne les 9 705 trades du moteur C#.
- Un second programme, construit autrement, donne les mêmes trades pour les 40 variantes. Un autre redonne le gain et la baisse à la
  minute de trois variantes sur les deux périodes.

**Limite :** avec des prix à la minute, l'ordre des prix dans une minute est inconnu. Une seule sortie est testée à la fois, donc un stop et
un objectif ne sont jamais en concurrence.

## Refaire

```bash
bash recherche_supertrend/preparer.sh /tmp/supertrend
uv run --no-project --with numba --with pandas python recherche_supertrend/etape2.py /tmp/supertrend
```

Résultats complets dans `resultats/` : `etape2_sorties.csv`, `etape2_repartition.csv` (par heure et par jour), `etape2_conditions.csv`,
`etape2_marche_en_avant.csv`, `etape2_controle.json`.
