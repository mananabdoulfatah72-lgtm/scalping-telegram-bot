"""Ecart achat-vente rapporte a l'ecart-type du mouvement de 9 h a 15 h, sur la fenetre ou des barres de 5 minutes existent (12 aout - 21 octobre 2026). Mesure de FRAIS seulement."""
import json, os, sys
import numpy as np, pandas as pd
P0 = os.environ["P"]; sys.path[:0] = [f"{P0}/lab01/paquets", f"{P0}/lab01/essai"]; from bidask import edge
import donnees as D, regle as R, calendrier as K
P = json.load(open(f"{P0}/lab01/essai/parametres.json")); d0 = f"{P0}/lab01/donnees"; rng = np.random.default_rng(20261228)
print("marche | jours | ecart en pb [95 %] | ecart-type du jour en pb sur la meme fenetre | part = ecart / ecart-type [95 %] | un cran en part")
for m in P["paniers"]["validation"]["marches"]:
    T = D.futures(d0, m, P); s = R.sigma_passee(T.jour, T.propre, P); c = P["contrats"][m]
    for fic in ([m] + (["M" + m] if m in ("CL", "GC") else [])):
        d = pd.read_csv(f"{d0}/cinq/{fic}.csv.gz", parse_dates=["t"]).set_index("t"); d = d[(d.index.hour >= 9) & (d.index.hour < 15) & (d.v > 0)]; bons = T.index[T.propre]; q, v = [], []
        for j, x in d.groupby(d.index.normalize()):
            if j not in bons or len(x) < 30: continue
            e = edge(x.o.values, x.h.values, x.l.values, x.c.values, sign=True)
            if e == e: q.append(np.sign(e) * e * e * 1e8 / s[j] ** 2); v.append((np.sign(e) * e * e * 1e8, s[j], x.c.median()))
        q = np.array(q); v = np.array(v); f = lambda a: np.sign(a.mean()) * np.sqrt(abs(a.mean())); b = [f(rng.choice(q, len(q))) for _ in range(2000)]; lo, hi = np.percentile(b, [2.5, 97.5])
        print(f"{fic:4} {len(q):3} | {f(v[:, 0]):5.2f} | {v[:, 1].mean():6.1f} | {f(q):.4f} [{lo:.4f} ; {hi:.4f}] | {c['cran'] / v[:, 2].mean() * 1e4 / v[:, 1].mean():.4f}")
for m in ("GC", "CL"):
    u = pd.read_csv(f"{d0}/minute/{m}.csv.gz", parse_dates=["t"]).set_index("t"); j1 = u.groupby(u.index.normalize())
    for a, b in (("2016", "2019"), ("2020", "2023"), ("2024-06", "2025-06"), ("2025-07", "2026-09")):
        q = []; amp = []
        for j, x in u.loc[a:b].groupby(u.loc[a:b].index.normalize()):
            if len(x) < 30: continue
            e = edge(x.o.values, x.h.values, x.l.values, x.c.values, sign=True); q.append(np.sign(e) * e * e if e == e else np.nan); amp.append(np.log(x.c.iloc[-1] / x.o.iloc[0]))
        q = np.array(q); q = q[np.isfinite(q)]; print(f"vrais {m} {a}..{b}: ecart {np.sign(q.mean()) * np.sqrt(abs(q.mean())) * 1e4:5.2f} pb ; ecart-type du mouvement de la seance {np.std(amp) * 1e4:6.1f} pb ; part {np.sqrt(abs(q.mean())) / np.std(amp):.4f}")
