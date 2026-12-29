"""Mondes inventes pour la batterie 5 : meteo et cours fabriques, meme forme que les vrais. Aucune donnee reelle de prix n'est lue."""
import os, sys, json
import numpy as np, pandas as pd
P_ = os.environ["P"]; sys.path.insert(0, P_ + "/crypto/b5/essai")
import nuit as X, cours as C, meteo as W
with open(P_ + "/crypto/b5/essai/parametres.json") as f: P = json.load(f)
_g = {}


def calendrier(coupe="2021-12-31"):
    """Minutes ouvertes (dimanche 18 h -> vendredi 17 h a New York, pause de 17 h a 18 h) et heure de New York de chacune."""
    if coupe not in _g:
        t = pd.date_range("2016-12-01", pd.Timestamp(coupe) + pd.Timedelta(days=1), freq="min", tz="UTC"); n = t.tz_convert("America/New_York"); h, j = n.hour.to_numpy(), n.dayofweek.to_numpy(); o = ((j < 4) & (h != 17)) | ((j == 4) & (h < 17)) | ((j == 6) & (h >= 18)); jours = pd.bdate_range("2017-01-03", coupe); _g[coupe] = (t.tz_localize(None).to_numpy().astype("datetime64[m]").astype(np.int64)[o], h[o], jours)
    return _g[coupe]


def meteo(rng, coupe="2021-12-31", retards=True):
    """Quatre passes par seance : une base commune, puis une revision independante a chaque passe, plus grande pour les jours lointains."""
    j = calendrier(coupe)[2]; n = len(j); w = pd.read_csv(X.VILLES).millions.to_numpy(float); s = 8 * np.cos(2 * np.pi * (j.dayofyear.to_numpy() - 200) / 365); base = 14 + s[:, None, None] + rng.normal(0, 3, (n, 12, 1)) + rng.normal(0, 1, (n, 12, 50)); T = np.empty((n, 4, 12, 50)); T[:, 0] = base; e = np.linspace(.2, 1.2, 12)[None, :, None]
    for r in range(1, 4): T[:, r] = T[:, r - 1] + e * (rng.normal(0, 1, (n, 1, 1)) + rng.normal(0, .7, (n, 12, 1)) + rng.normal(0, .7, (n, 12, 50)))
    d = j.to_numpy().astype("datetime64[m]").astype(np.int64)[:, None] + 60 * np.array(W.PASSES); H = d + 322 + rng.integers(-5, 25, d.shape); H9 = H - rng.integers(8, 31, H.shape); inconnue = j < "2018-09-01"
    if retards: tard = rng.random(H.shape) < .005; H[tard] += 1500; H9[tard] += 1500
    H[inconnue] = H9[inconnue] = -1; return j, T, np.stack([H, H9], -1), w


def cours(rng, M=None, **k): return C.Cours(*brut(rng, M, **k))


def brut(rng, M=None, coupe="2021-12-31", effet=0., signal="0h", debut=0, saut=0.):
    """Marche au hasard, plus calme la nuit. `effet` : derive cachee, en mouvements habituels par unite de z, etalee de E0 + debut a la prochaine seance. `saut` : reaction immediate, avant E0."""
    t, h, _ = calendrier(coupe); v = np.where((h >= 9) & (h < 15), 1.6e-3, np.where((h >= 7) & (h < 18), 1.0e-3, 5e-4)); r = rng.standard_t(4, len(t)) / np.sqrt(2) * v
    if effet or saut:
        D = X.charger(P, "decouverte", meteo=lambda c: M, cours=lambda c: C.Cours(t[:2], np.ones((2, 10)))); N = X.Nuit(D, P); z, e = N.S[signal]["z"], N.E0[signal]; i = np.searchsorted(t, e + debut); f = np.searchsorted(t, D["seance"]); a = np.searchsorted(t, e - 60); cv = np.concatenate([[0.], np.cumsum(v ** 2)])
        for k in np.flatnonzero(np.isfinite(z) & np.isfinite(e)):
            if f[k] > i[k]: r[i[k]:f[k]] += effet * z[k] * np.sqrt(cv[f[k]] - cv[i[k]]) / (f[k] - i[k])
            if saut and i[k] > a[k]: r[a[k]:i[k]] += saut * z[k] * np.sqrt(cv[f[k]] - cv[i[k]]) / (i[k] - a[k])
    m = 2.8 * np.exp(np.cumsum(r) - np.cumsum(r)[-1] * np.linspace(0, 1, len(r))); o = np.r_[m[0], m[:-1]]; e = .5 * np.where((h >= 9) & (h < 15), .003, .006); H, L = np.maximum(o, m) * (1 + 1e-4), np.minimum(o, m) * (1 - 1e-4); x = np.column_stack([o - e, H - e, L - e, m - e, o + e, H + e, L + e, m + e, np.ones(len(o)), np.ones(len(o))]); return t, x
