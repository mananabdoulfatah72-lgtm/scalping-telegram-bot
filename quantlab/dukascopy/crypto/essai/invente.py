"""Prix et mesures inventes, de meme forme que les vrais, pour controler le programme. `effet` : hypothese dans laquelle on cache un vrai avantage, `taille` en mouvements habituels de la seance."""
import numpy as np
import pandas as pd
import donnees as DO


def monde(graine, debut="2017-08-17", fin="2023-12-30", carnet="2023-01-01"):
    rng = np.random.default_rng(graine); g = pd.date_range(debut, fin + " 23:55", freq="5min"); n = len(g); jours = n // 288
    vj = np.exp(np.cumsum(rng.normal(0, .12, jours)) * .5); vj = .0018 * vj / np.median(vj); vj = np.clip(vj, .0006, .006); v = np.repeat(vj, 288)[:n]; commun = rng.standard_t(4, n) / np.sqrt(2) * v; crypto = {}
    for s, b in (("BTC", 1.), ("ETH", 1.2)):
        r = b * commun * (.8 if s == "ETH" else 1.) + (rng.standard_t(4, n) / np.sqrt(2) * v * .5 if s == "ETH" else 0); p = np.exp(np.log(20000. if s == "BTC" else 1500.) + np.cumsum(r)); o = np.concatenate([[p[0]], p[:-1]]); e = np.abs(rng.normal(0, .3, (2, n))) * v; vol = np.exp(rng.normal(0, .5, n)) * 1e6; f = np.repeat(rng.normal(0, .05, jours + 1), 288)[:n]; part = np.clip(.5 + f + rng.normal(0, .1, n) + 6 * r, .02, .98); part2 = np.clip(.5 + np.repeat(rng.normal(0, .05, jours + 1), 288)[:n] + rng.normal(0, .1, n) + 6 * r, .02, .98)
        lent = lambda a, k: np.repeat(np.cumsum(rng.normal(0, a, n // k + 1)) * 1., k)[:n]; m = np.full(n, np.nan); q = np.arange(0, n, 96); m[q] = 1e-4 + np.repeat(rng.normal(0, 1e-4, len(q) // 12 + 1), 12)[:len(q)]
        x = lambda a: 1 + .5 * np.tanh(lent(a, 12)); d = pd.DataFrame(dict(o_c=o, h_c=np.maximum(o, p) * (1 + e[0]), b_c=np.minimum(o, p) * (1 - e[1]), c_c=p, v_c=vol, a_c=vol * part, v_p=vol * 3, a_p=vol * 3 * part2, prime=rng.normal(0, 3e-4, n) + .0003 * np.tanh(lent(.05, 288)), oi=8e4 * np.exp(.3 * np.tanh(lent(.02, 12))), top_positions=x(.03), foule=x(.03), coinbase=p * np.exp(rng.normal(0, 2e-4, n) + 3e-4 * np.tanh(lent(.05, 288))), financement=m), index=g)
        rng2 = np.random.default_rng([graine, len(crypto), 7]); pas = lambda a: np.repeat(np.cumsum(rng2.normal(0, a, jours + 1)), 288)[:n]; d["base"] = .08 + .1 * np.tanh(pas(.1)) + rng2.normal(0, .02, n); d["implicite"] = 60 * np.exp(.4 * np.tanh(pas(.08))) * np.exp(rng2.normal(0, .02, n)); d.loc[g < "2020-06-12", "base"] = np.nan; d.loc[g < "2023-06-20", "implicite"] = np.nan
        if s == "BTC": d.loc[g < "2020-01-01", ["v_p", "a_p", "prime", "financement"]] = np.nan; d.loc[g < "2020-09-01", ["oi", "top_positions", "foule"]] = np.nan
        crypto[s] = d
    gc = g[g >= carnet]; c = pd.DataFrame({k: 4000 * np.exp(rng.normal(0, .2, len(gc)) + .2 * np.repeat(rng.normal(0, 1, len(gc) // 288 + 1), 288)[:len(gc)]) for k in ("achat_1", "achat_2", "vente_1", "vente_2")}, index=gc); dollar = pd.Series(np.exp(rng.normal(0, 2e-4, n) + 5e-4 * np.tanh(np.repeat(np.cumsum(rng.normal(0, .1, jours + 1)), 288)[:n])), index=g)
    J = DO.seances("2017-08-21", fin); fonds = {}; z = rng.standard_t(4, (len(J), 78)) / np.sqrt(2)
    for s, (b, a) in dict(SPY=(1., .2), QQQ=(1.2, .4), VXX=(-3., 2.), GLD=(0., 1.), SLV=(0., 1.6), USO=(.3, 2.), UNG=(0., 3.), TLT=(-.2, .8)).items():
        r = 7e-4 * (b * z + a * rng.standard_t(4, z.shape) / np.sqrt(2)); nuit = np.exp(np.cumsum(rng.normal(0, .006, len(J)) + r.sum(1))) * 100; c_ = nuit[:, None] * np.exp(np.cumsum(r, 1) - r.sum(1, keepdims=True)); o = np.concatenate([(c_[:, :1] / np.exp(r[:, :1])), c_[:, :-1]], 1); fonds[s] = dict(o=o, c=c_, h=np.maximum(o, c_), l=np.minimum(o, c_), veille=np.concatenate([[np.nan], c_[:-1, -1]])[:, None])
    return dict(crypto=crypto, fonds=fonds, dollar=dollar, carnet=c)


def tableau(graine, **k): m = monde(graine, **k); return DO.Donnees(k.get("fin", "2023-12-30"), **m)
