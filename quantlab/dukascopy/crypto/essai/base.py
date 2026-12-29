"""Base des contrats a echeance trimestrielle : ecart entre leur prix et l'indice du comptant en dollars, ramene a une annee. A la fin de chaque bougie, contrat le plus proche parmi ceux qui ont encore au moins 14 jours. Echeance a 8 h UTC. Ligne t = connu a t + 5 minutes, fin de la bougie. Aucun rendement apres signal."""
import json, os
import numpy as np
import pandas as pd
import lecture as L

JOURS_MINIMUM = 14


def contrats(s):
    """Une colonne par echeance : derniere cloture de chaque bougie de 5 minutes."""
    M = {}
    for n, c in L.membres(f"{L.NEUF}/trimestriels_{s}USD.zip"): e = n.split("-")[0].split("_")[1]; a = pd.read_csv(L.io.BytesIO(c), header=None, skiprows=0 if c[:1].isdigit() else 1, usecols=[0, 4]); a["t"] = pd.to_datetime(a[0], unit="us" if a[0].iloc[0] > 1e14 else "ms"); M.setdefault(e, []).append(a.set_index("t")[4])
    d = {e: pd.concat(x) for e, x in M.items()}; assert all((x.index == x.index.floor("5min")).all() for x in d.values()); return pd.concat({e: x[~x.index.duplicated()].sort_index() for e, x in sorted(d.items())}, axis=1)


def base(s, g):
    F = contrats(s).reindex(g); I, q = L.bougies([f"{L.NEUF}/indice_{s}USD.zip"], {4: "indice"}); I = I["indice"].reindex(g); fin = pd.DatetimeIndex([pd.Timestamp(f"20{e[:2]}-{e[2:4]}-{e[4:]} 08:00") for e in F.columns]); r = np.full(len(g), np.nan); lequel = np.full(len(g), -1); f = g + pd.Timedelta(minutes=5)          # f : fin de la bougie
    for i in range(len(F.columns)):
        debut = fin[i - 1] - pd.Timedelta(days=JOURS_MINIMUM) if i else g[0]; k = (f > debut) & (f <= fin[i] - pd.Timedelta(days=JOURS_MINIMUM)); reste = (fin[i] - f[k]) / pd.Timedelta(days=1); r[k] = np.log(F.iloc[:, i].to_numpy()[k] / I.to_numpy()[k]) * 365 / reste; lequel[k] = i
    return pd.Series(r, index=g), F, lequel, q


if __name__ == "__main__":
    g = pd.date_range("2017-08-17", L.FIN, freq="5min"); R, Q = {}, {}
    for s in ("BTC", "ETH"): R[s], F, lq, q = base(s, g); d = R[s].loc["2020-08":]; Q[s] = dict(contrats=F.shape[1], debut=str(R[s].first_valid_index()), fin=str(R[s].last_valid_index()), trous=int(d.loc[R[s].first_valid_index():].isna().sum()), moyenne_par_an={int(a): round(float(x), 4) for a, x in d.groupby(d.index.year).mean().items()}, extremes=[round(float(x), 3) for x in d.quantile([0, .001, .01, .5, .99, .999, 1])])
    pd.DataFrame(R).to_pickle(L.P + "/crypto/donnees/panneau/base.pkl"); print(json.dumps(Q, indent=1))
