# Phase 12 : outil de décision manuel

26 décembre 2026. L'outil n'envoie aucun ordre. Il prévoit la volatilité, en déduit une taille maximale, et refuse toute stratégie sous le niveau E4.

## La prévision de volatilité est utile

Comparée à la moyenne des 20 dernières séances, jusqu'à fin 2022 (2023-2026 à part) :

| Marché | Erreur typique avant | Erreur typique après | Score QLIKE, gain | Gain 2023-2026 | p corrigé | Niveau |
|---|---|---|---|---|---|---|
| NQ | 32 % | 23 % | 48 % | 44 % | < 0,1 % | E3 |
| ES | 34 % | 23 % | 50 % | 48 % | < 0,1 % | E3 |
| YM | 32 % | 22 % | 52 % | 52 % | < 0,1 % | E3 |
| RTY | 27 % | 19 % | 50 % | 49 % | < 0,1 % | E3 |
| GC | 26 % | 24 % | 18 % | 13 % | 0,1 % | E3 |
| CL | 24 % | 19 % | 24 % | 40 % | 1,5 % | E2 |
| 6E | 28 % | 28 % | 12 % | 6 % | 1,5 % | E2 |

L'erreur typique est mesurée sur toute la période. **Ce n'est pas un gain d'argent** : cela sert à régler la taille avant la séance. La séance dépasse encore 2 fois la volatilité prévue dans 5 à 6 % des cas, donc la « séance adverse » de la fiche n'est pas un maximum.

L'écart d'ouverture n'est connu qu'à 9 h 30 : ces scores valent pour une prévision faite à l'ouverture. Avant, la fiche suppose un écart habituel et sera moins précise ; cette version n'a pas été notée séparément.

## Exemple de fiche, sortie réelle de l'outil

### Fiche de décision

Capital 50000 $, perte acceptée 1.0 % par séance, soit 500 $. Prévision pour la prochaine séance, écart d'ouverture supposé habituel.

| Marché | Dernière séance connue | Volatilité prévue | 1 micro, séance adverse | Micros au plus |
|---|---|---|---|---|
| NQ | 2026-12-23 | 0.93 % | 1 051 $ | 0 |
| ES | 2026-09-25 | 0.55 % | 432 $ | 1 |
| YM | 2026-09-25 | 0.65 % | 340 $ | 1 |
| RTY | 2026-09-25 | 0.81 % | 233 $ | 2 |
| GC | 2026-09-25 | 0.81 % | 701 $ | 0 |
| CL | 2026-09-25 | 2.07 % | 382 $ | 1 |
| 6E | 2026-09-25 | 0.21 % | 61 $ | 8 |

### Stratégies autorisées

**Aucune.** Les 17 hypothèses de direction du registre sont sous le niveau E4. La fiche ne propose donc aucun sens d'achat ou de vente.

**FICHE PÉRIMÉE, à ne pas utiliser :** données de plus de 5 jours pour ES, YM, RTY, GC, CL, 6E.

**Lecture :** avec 500 $ de perte acceptée, même 1 MNQ est trop gros pour une séance adverse. Seule la ligne NQ est récente ; les six autres datent de septembre et l'outil le signale.

## Usage

```bash
python labo/decision.py fiche 50000 1
```

**Critère rempli :** fiches manuelles, refus automatique vérifié par un test. Le montage des données demande l'accès à l'historique Git du dépôt.
