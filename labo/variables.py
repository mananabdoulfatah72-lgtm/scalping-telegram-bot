"""Variables datees. Chaque ligne = fin de la minute k ; toute variable n'utilise que les minutes <= k."""
import numpy as np, pandas as pd
import donnees as D
VERSION = "1.0"


def recul(x, w):
    """Somme des w dernieres minutes, k comprise, dans la seance ; depuis l'ouverture si moins."""
    c = np.cumsum(np.nan_to_num(x), 1); r = c.copy(); r[:, w:] -= c[:, :-w]; return r


def avenir(p, h):
    """p[k + h] - p[k] ; NaN si la seance est finie."""
    r = np.full(p.shape, np.nan); r[:, :-h] = p[:, h:] - p[:, :-h]; return r


def heures(n, S, bloc=30): k = np.arange(n) // bloc; return np.repeat((k[None, :, None] == np.arange(1, k.max() + 1)).astype(float), S, 0)


def relatif(x, w=20):
    """x divise par sa moyenne a la meme minute des w seances precedentes."""
    return x / pd.DataFrame(x).rolling(w, min_periods=10).mean().shift(1).to_numpy()


def flux(noms):
    """Matrices [seance, minute] tirees des transactions par seconde."""
    d = pd.concat([D.charger_flux(n)[0] for n in noms], ignore_index=True).sort_values("t", kind="stable"); j = d.t.str[:10].to_numpy(); m = (d.t.str[11:13].astype(int) * 60 + d.t.str[14:16].astype(int) - 570).to_numpy(); d["sec"] = d.t.str[17:19].astype(int)
    k = (m >= 0) & (m < 390); d, j, m = d[k], j[k], m[k]; J, s = np.unique(j, return_inverse=True); i = s * 390 + m; N = len(J) * 390; f = lambda x: x.reshape(len(J), 390)
    b, a, qb, qa = (d[x].to_numpy(float) for x in ("bid", "ask", "bid_q", "ask_q")); mi = (a + b) / 2; pr = np.r_[True, i[1:] != i[:-1]]; de = np.r_[i[1:] != i[:-1], True]; so = lambda w: f(np.bincount(i, w, N)); M = {}
    z = np.full(N, np.nan); z[i[pr]] = mi[pr]; M["debut"] = f(z)  # milieu a la premiere seconde de la minute
    z = np.full(N, np.nan); z[i[de]] = mi[de]; M["fin"] = f(z)
    nouv = np.r_[True, s[1:] != s[:-1]]; pb, pa, pqb, pqa = (np.r_[x[0], x[:-1]] for x in (b, a, qb, qa))
    e = (b >= pb) * qb - (b <= pb) * pqb - (a <= pa) * qa + (a >= pa) * pqa; e[nouv] = 0; M["ofi"] = so(e)
    M["achat"], M["vente"], M["n"] = so(d.achat.to_numpy(float)), so(d.vente.to_numpy(float)), so(d.n.to_numpy(float)); q = (qb - qa) / (qb + qa); w = (d.sec.to_numpy() >= 50).astype(float); M["carnet"] = so(q * w) / np.maximum(so(w), 1)
    z = np.zeros(N); z[i[de]] = q[de]; M["carnet_fin"] = f(z); M["ecart"] = so(a - b) / np.maximum(so(np.ones(len(d))), 1); M["taille"] = so(qa + qb) / np.maximum(so(np.ones(len(d))), 1)
    v = (M["achat"] + M["vente"]).sum(1); med = pd.Series(v).rolling(20, min_periods=3).median().shift(1).to_numpy(); ok = (~np.isnan(M["fin"])).sum(1) >= 380; ok &= ~(v < .4 * np.where(np.isnan(med), v, med)); return J, ok, M
