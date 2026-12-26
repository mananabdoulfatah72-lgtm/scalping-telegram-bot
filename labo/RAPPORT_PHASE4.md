# Phase 4 : moteur statistique

26 décembre 2026. 2 000 mondes simulés par ligne, **sans aucun avantage** (sauf mention), avec volatilité variable et queues épaisses.
Un test réglé à 5 % doit se tromper entre 3 % et 7 % du temps.

| Test | Usage | Taux d'erreur mesuré | Verdict |
|---|---|---|---|
| Newey-West, 130 à 1 000 séances | moyenne d'une stratégie | 4,6 à 6,4 % | gardé |
| Newey-West, 60 séances | idem | 7,0 % | limite, évité |
| Tirage des signes, 60 à 250 séances | petits échantillons | 4,9 à 5,9 % | gardé |
| Bootstrap de blocs, 500 et 1 000 séances | jugement principal | 5,6 et 5,0 % | gardé |
| Bootstrap de blocs, 250 séances | | **7,5 %** | **refusé par le code sous 500 séances** |
| Max-T, 20 hypothèses liées | correction de famille | 4,6 % | gardé |
| Holm, 20 hypothèses liées | correction de famille | 4,2 % | gardé |
| Clark-West par séance | information incrémentale | 3,2 % | gardé, légèrement prudent |

**Détection.** Un vrai Sharpe de 1 sur 1 559 séances est retrouvé 84 % (Newey-West) et 82 % du temps (bootstrap) : l'objectif de 80 % est atteint.
Un effet d'information faible, choisi arbitrairement et non dimensionné à l'avance, est retrouvé 59 % du temps : un échec de ce test ne prouve donc pas l'absence totale d'effet.

**À retenir :** un R² hors échantillon positif apparaît 13 % du temps sans aucune information. Un R² positif seul ne prouve rien.

**Autres contrôles :** Newey-West, Holm et Benjamini-Hochberg égaux à statsmodels ; aucune prévision passée ne change quand le futur est remplacé.

**Critères de la phase remplis**, après retrait d'un usage qui échouait. Code : `stats.py`, `phase4.py`.
