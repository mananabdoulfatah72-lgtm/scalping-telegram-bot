"""Lecture sans effet sur le verdict : le modele M2, appris comme dans la chaine (NQ et ES, seul le passe), joue tel quel sur l'ES, le YM et le RTY. Une moitie des annees par processus."""
import chemins
import os, sys, io, gzip, json; sys.path.insert(0, os.environ["REG"]); os.chdir(os.environ["REG"])
import warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, xgboost as xgb, prix, familles as Fa, moteur as M, modele as Mo, modele2 as M2, mesures as Me
D = prix.lire(); X, Y = Fa.contexte(D.NQ, D.court), Fa.contexte(D.ES, D.court); an = np.array([int(j[:4]) for j in D.J]); vide = np.full((len(D.J), 17), np.nan)
prix.NOTIONNEL |= {"YM": 52057 * .5, "RTY": 2851.3 * 5}; M.FRAIS |= {"YM": 1.5, "RTY": 1.5}
def marche(nom, fichier):
    d = pd.read_csv(io.BytesIO(gzip.decompress(prix._git(prix.K, fichier))))[["t", "o", "h", "l", "c", "v", "contrat"]]; d = d[np.isin(d.t.str[:10].to_numpy(), D.J)].reset_index(drop=True); o, h, l, c, v, ct, ok = prix._ranger(d, D.J); return prix.Marche(nom, o, h, l, c, v, ct, ok, vide, vide[:, :15], vide[:, :15], vide[:, :15], np.zeros(len(D.J), bool))
Q = {"ES": Y, "YM": Fa.contexte(marche("YM", "zone_multi/donnees/dow_1min.csv.gz"), D.court), "RTY": Fa.contexte(marche("RTY", "zone_multi/donnees/russell_1min.csv.gz"), D.court)}; F = {"NQ": M2.mesures(D, X), **{k: M2.mesures(D, q) for k, q in Q.items()}}; Q["NQ"] = X; n = len(M2.DM); k_, m_ = int(sys.argv[1]), int(sys.argv[2]); Z = {k: np.full((len(an), n), np.nan) for k in Q}
for a in [2014 + j for j in range(13) if j % m_ == k_]:
    passe = np.flatnonzero(an < a)[-5:].min(); av = np.arange(len(an)) < passe; ex, ey = np.flatnonzero(X.ok & av), np.flatnonzero(Y.ok & av); A = np.concatenate([F["NQ"][ex].reshape(-1, 34), F["ES"][ey].reshape(-1, 34)]); s1 = 0.0; s2 = {k: 0.0 for k in Q}; q = {k: np.flatnonzero(x.ok & (an == a)) for k, x in Q.items()}
    for h in (60, 390):
        y = np.concatenate([M2.cible(X, h)[ex].ravel(), M2.cible(Y, h)[ey].ravel()]); d = xgb.QuantileDMatrix(A, y, nthread=1); b = xgb.train(Mo.ARBRES | dict(nthread=1, seed=1), d, 200)
        for f in (Mo._ridge(A, y), lambda B: b.inplace_predict(B)):
            u = f(A); s1 = s1 + u / u.std()
            for k in Q:
                if len(q[k]): s2[k] = s2[k] + f(F[k][q[k]].reshape(-1, 34)) / u.std()
    for k in Q:
        if len(q[k]): Z[k][q[k]] = (s2[k] / s1.std()).reshape(-1, n)
np.savez(os.environ["REGULARITE_CACHE"] + f"/autres_{k_}.npz", **Z); print("part", k_, "finie")
