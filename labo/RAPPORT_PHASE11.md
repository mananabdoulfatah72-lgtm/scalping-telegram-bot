# Phase 11 : exécution réaliste et bilan global

26 décembre 2026. Le simulateur pas à pas redonne les mêmes trades que les calculs des phases 3 et 8, écrits séparément.

## Résistance à l'exécution (1 MNQ ou 1 MES, historique consommé)

| Stratégie | Scénario | Gain moyen par trade | Sharpe jusqu'à 2022 | Sharpe 2023-2026 |
|---|---|---|---|---|
| Supertrend A | normal | 12,0 $ | 0,77 | 0,72 |
| | sévère | 7,0 $ | 0,49 | 0,31 |
| C inverse | normal | 18,6 $ | 1,15 | 0,75 |
| | sévère | 12,7 $ | 0,83 | 0,38 |
| Cassure de 30 minutes, ES | normal | −7,5 $ | −0,37 | −0,10 |

Sévère = une minute de retard et frais doublés. **C inverse reste positive partout, même avec deux minutes de retard et des frais triplés**, mais elle perd la moitié de sa qualité récente dès que l'exécution se dégrade. L'écart achat-vente mesuré sur NQ est de 0,62 point en moyenne, compatible avec le 1,5 point compté.

## Bilan du registre

| Niveau atteint | Nombre de résultats | Lesquels |
|---|---|---|
| E1 exploratoire | 79 | toutes les stratégies, et presque toutes les prévisions de direction |
| E2 significatif | 14 | volatilité ; direction à 1 minute (ES, YM, CL), 12 fois trop faible pour les frais ou pire |
| E3 robuste | 20 | **uniquement la volatilité** |
| E4 validé hors échantillon | **0** | |
| E5 exploitable | **0** | |

26 hypothèses, 3 472 essais annoncés avant calcul.

**Critère non applicable aujourd'hui :** la validation finale exige des séances postérieures à l'inscription des hypothèses. Nos données s'arrêtent le 23 décembre 2026 : il y en a **zéro**. Le code refuse le niveau E4 à toute autre période.

Durée nécessaire pour valider sur séances neuves : environ 4 ans et demi si C inverse gardait un Sharpe de 1,15, environ 11 ans avec son Sharpe récent de 0,75.
