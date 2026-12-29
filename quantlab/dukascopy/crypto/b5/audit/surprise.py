"""Etape 1, suite : revision des previsions, surprise constatee ou autre chose ? Quelle publication de la nuit ? Decouverte seulement (2017-2021). Analyse descriptive, aucun gain calcule."""
import glob, json, os, sys
import numpy as np, pandas as pd
P_ = os.environ["P"]; sys.path.insert(0, P_ + "/crypto/b3/essai"); sys.path.insert(0, P_ + "/crypto/b5/audit")
import gaz, demande
P = json.load(open(P_ + "/crypto/b3/essai/parametres.json")); p = P["demande"]; D = gaz.charger(P, "decouverte"); d = gaz.jouer(D, P); u = d.nuit.to_numpy(); w = D["poids"]; J = pd.DatetimeIndex(D["jours"]); N = len(J)


def pente(y, *X):
    A = np.column_stack([np.ones(len(y)), *X]); ok = np.isfinite(A).all(1) & np.isfinite(y); A, y = A[ok], np.asarray(y)[ok]; Q = np.linalg.inv(A.T @ A); b = Q @ A.T @ y; e = y - A @ b; V = Q @ (A.T * e ** 2) @ A @ Q * len(y) / (len(y) - A.shape[1]); return [(round(float(x), 3), round(float(x / np.sqrt(v)), 2)) for x, v in zip(b[1:], np.diag(V)[1:])], round(float(1 - e @ e / ((y - y.mean()) @ (y - y.mean()))), 3), len(y)


aligne = lambda x: pd.Series(x, J).reindex(d.index).to_numpy(); E = lambda x: aligne(demande.ecart(x, p)); dem = lambda T: (np.abs(T * 9 / 5 + 32 - 65) * w).sum(-1) / w.sum()
Z = [np.load(f, allow_pickle=False) for f in sorted(glob.glob(P_ + "/crypto/b5/donnees/passes/*.npz"))]; j = pd.DatetimeIndex(np.concatenate([z["jours"] for z in Z])); M = np.concatenate([z["moyenne"] for z in Z]).astype(float); C = np.concatenate([z["constat"] for z in Z]).astype(float); assert j.is_monotonic_increasing and j.is_unique; q = j.get_indexer(J); assert (q >= 0).all() and len(j) - N == 1, (len(j), N); M, C = M[q], C[q]           # une seance de plus (3 janvier 2017) : la batterie 3 commence le 4
V = [np.load(f, allow_pickle=False) for f in sorted(glob.glob(P_ + "/crypto/b5/donnees/veille/*.npz"))]; jv = pd.DatetimeIndex(np.concatenate([z["jours"] for z in V])); Mv = np.concatenate([z["moyenne"] for z in V]).astype(float)
T = np.stack([D["T"][:, 0], M[:, 0], D["T"][:, 1], M[:, 1]], 1)                       # 12 h de la veille de Bourse, 18 h de la veille calendaire, 0 h, 6 h
T12 = T[:, 0].copy(); T12[J.get_indexer(jv)] = Mv; q = dem(T); q12 = dem(T12)          # T12 : 12 h UTC de la veille CALENDAIRE
S = lambda x: np.where(np.isfinite(x).sum(1) >= p["jours_minimum"] if "jours_minimum" in p else np.isfinite(x).all(1), np.nansum(x, 1), np.nan)
r = {"12 h veille de Bourse -> 12 h veille calendaire (week-end)": S(q12 - q[:, 0]), "12 h -> 18 h": S(q[:, 1] - q12), "18 h -> 0 h": S(q[:, 2] - q[:, 1]), "0 h -> 6 h": S(q[:, 3] - q[:, 2])}
print("parametres de la batterie 3 :", {k: v for k, v in p.items() if not isinstance(v, (list, dict))}); print("1. Saut de la nuit explique par chaque publication (z a part, memoire de 60 seances)")
X = {k: E(v) for k, v in r.items() if "week" not in k}
for k, x in X.items(): print("   seule :", k, *pente(u, x))
print("   ensemble :", *zip(X, pente(u, *X.values())[0]), "R2", pente(u, *X.values())[1]); tout = E(S(q[:, 3] - q[:, 0])); print("   revision totale 12 h veille de Bourse -> 6 h :", *pente(u, tout))
pa = d.pause.to_numpy(bool); f = aligne(r["12 h veille de Bourse -> 12 h veille calendaire (week-end)"]); fin = aligne(S(q[:, 2] - q12)); nn = np.nanstd(fin[~pa]); print("2. Apres une pause (%d seances) : ce que les previsions du week-end avaient deja change et ce que la derniere nuit ajoute, meme unite :" % (pa & np.isfinite(u)).sum(), pente(u[pa], f[pa] / nn, fin[pa] / nn)); print("   lendemain ordinaire, derniere nuit :", pente(u[~pa], fin[~pa] / nn))
# surprise constatee : demande a 0 h UTC de D selon l'analyse, contre la prevision faite 1 a 12 jours avant (passe de 0 h de la seance d'avant)
Tc = pd.DataFrame(D["T"][:, 1].reshape(N, -1), J); o = {}
for k in (1, 3, 7, 10):
    a = np.full((N, 50), np.nan); i = J.searchsorted(J - pd.Timedelta(days=k), side="right") - 1; e = (J - J[np.maximum(i, 0)]).days.to_numpy(); ok = (i >= 0) & (e <= 12); a[ok] = D["T"][i[ok], 1, e[ok] - 1]; o[k] = dem(C) - dem(a)      # derniere seance situee au moins k jours avant : sa prevision pour ce jour-ci
print("3. Surprise constatee (demande observee a 0 h UTC du jour, moins prevision faite k jours avant)"); z = d.z.to_numpy()
for k, x in o.items():
    y = aligne(x); s = pd.Series(y, d.index); s = ((s - s.rolling(60, min_periods=36).mean().shift(1)) / s.rolling(60, min_periods=36).std().shift(1)).to_numpy(); print(f"   k = {k:2d} jours, seule :", pente(u, s), "| avec la revision :", pente(u, z, s))
L = list(r.values())[1:]; co = lambda a, b: (lambda m: (round(float(np.corrcoef(a[m], b[m])[0, 1]), 3), int(m.sum())))(np.isfinite(a) & np.isfinite(b)); print("   Correlation des revisions qui se suivent : 12->18 h et 18->0 h", co(L[0], L[1]), "| 18->0 h et 0->6 h", co(L[1], L[2]), "| 0->6 h et 12->18 h du soir suivant", co(L[2][:-1], L[0][1:]))
niv = pd.Series(aligne(S(q[:, 2])), d.index); an = (niv - niv.rolling(60, min_periods=36).mean().shift(1)) / niv.rolling(60, min_periods=36).std().shift(1); print("4. Niveau de la demande prevue (pas la revision), seul :", pente(u, an.to_numpy()), "| avec la revision :", pente(u, z, an.to_numpy()))
jour = pd.Series(d.variation.to_numpy(), d.index); print("5. La seance de la veille (9 h 35 -> 15 h 55) annonce-t-elle la revision de la nuit ? revision expliquee par la seance d'avant :", pente(z, (jour / np.sqrt((jour ** 2).rolling(30, min_periods=20).mean())).shift(1).to_numpy()))
h = pd.Series(J).ge(pd.Timestamp("2018-09-04")).to_numpy(); hh = aligne(h.astype(float)) > 0; joue = d.joue.to_numpy() > 0; s = d.position.to_numpy(); x = (s * u); f = lambda m: (round(float(np.nanmean(x[m])), 3), round(float(np.nanmean(x[m]) / np.nanstd(x[m], ddof=1) * np.sqrt(np.isfinite(x[m]).sum())), 2), int(np.isfinite(x[m]).sum())); print("6. Heure de mise en ligne verifiee (depuis sept. 2018) :", f(joue & hh), "| heure inconnue (avant) :", f(joue & ~hh))
