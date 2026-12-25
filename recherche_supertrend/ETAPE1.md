# Étape 1 : la référence et les réglages du Supertrend

Calculée le 25 décembre 2026 avec les règles de `PROTOCOLE.md`, enregistrées avant. Simulations, 1 MNQ au prix du 23 décembre 2026, 3 $ de frais.

## Verdict

**Aucun des 99 autres réglages n'est retenu.** Le réglage 10-3 en 5 minutes reste la base. Le contrôle final 2023-2026 n'a été ouvert
pour aucune variante.

| Condition | Réglages qui la remplissent |
|---|---|
| 1. Baisse réduite de 20 % en gardant 80 % du gain, dans les deux périodes | 3 |
| 2. Deux tiers des voisines tiennent aussi | 0 |
| 3. Gain positif à 7 $ par aller-retour | 70 |
| 4. Mieux que le hasard, nombre d'essais compris | 0 |

| Réglage | Gain 2011-2018 | Pire baisse | Gain 2019-2022 | Pire baisse | p corrigé | p seul (ajouté après) |
|---|---|---|---|---|---|---|
| 10-3, 5 min (référence) | +42 891 $ | −11 466 $ | +36 335 $ | −18 083 $ | | |
| 30-3, 5 min | +44 495 $ | −8 835 $ | +45 758 $ | −13 025 $ | 92 % | 26 % |
| 20-2, 10 min | +36 525 $ | −7 760 $ | +38 156 $ | −14 080 $ | 100 % | 52 % |
| 30-2, 10 min | +52 699 $ | −7 628 $ | +40 385 $ | −11 082 $ | 89 % | 20 % |

## Ce que la grille montre

- **La référence n'est pas un pic isolé.** 92 réglages sur 100 gagnent dans les deux périodes, dont ses six voisins ; 70 à 7 $.
- **Elle est quand même bien placée** : 6e gain sur 100 en développement, 15e en validation. Son gain passé peut être un peu flatteur.
- **Aucun réglage n'approche 2 500 $ de baisse.** Le meilleur descend à −11 082 $ dans sa pire période.
- **Les bougies de 3 minutes** coûtent cher : à 7 $, leur gain médian est négatif dans les deux périodes.
- **Réoptimiser chaque année fait moins bien** : +40 609 $ de 2015 à 2022, contre +63 784 $ sans toucher au réglage.

## Contrôles

- La référence redonne les 9 705 trades du moteur C#, au prix près.
- Un second calcul de la baisse à la minute donne les mêmes montants sur quatre réglages et deux périodes.

## Refaire

```bash
bash recherche_supertrend/preparer.sh /tmp/supertrend
uv run --no-project --with numba --with pandas python recherche_supertrend/etape1.py /tmp/supertrend
```

Pour les prix exacts de ce rapport : `PRIX=6c7731d` devant la première commande. Tous les résultats sont dans `resultats/` :
`etape1_grille.csv` (mesures des 100 réglages), `etape1_repartition.csv` (par heure et par jour), `etape1_conditions.csv`,
`etape1_marche_en_avant.csv` et `reference.json` (empreintes et mesures de la référence).
