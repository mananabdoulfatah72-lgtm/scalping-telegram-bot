"""Batterie 5 : previsions GEFS de 12 h UTC du jour calendaire qui precede la seance, seulement quand ce jour n'est pas la seance precedente (lundis, lendemains de jours feries). Les autres jours, cette prevision est deja dans crypto/b3/donnees/gefs. Memes fonctions de lecture et de verification que la batterie 3. Aucun prix n'est lu ici.
usage : telecharger_veille.py AAAA-MM AAAA-MM piece/pieces"""
import os, sys, time, numpy as np, pandas as pd
P = os.environ["P"]; ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, P + "/crypto/b3/donnees")
import telecharger_gefs as G
from concurrent.futures import ThreadPoolExecutor
G.ICI = ICI                                  # journal des fichiers mal etiquetes : dans ce dossier


def mois(m, jours):
    T = np.full((len(jours), G.JOURS, len(G.V)), np.nan, np.float32); N = np.zeros((len(jours), G.JOURS), int); Q = np.full(len(jours), "", object); A, ou = [], []
    for i, d in enumerate(jours):
        passe = d - pd.Timedelta(hours=12)
        for k in range(1, G.JOURS + 1):
            for x, c in enumerate(G.cles(passe, 24 * k + 12)): A.append((passe, 24 * k + 12, c)); ou.append((i, k - 1, x))
    with ThreadPoolExecutor(int(os.environ["FILS"])) as e: R = list(e.map(G.lire, A, chunksize=8))
    S = np.zeros(T.shape)
    for (i, k, x), (t, quand) in zip(ou, R):
        if t is None: continue
        S[i, k] += t; N[i, k] += 1
        if k == G.JOURS - 1 and x == 0: Q[i] = quand
    ok = N > 0; T[ok] = (S[ok] / N[ok][:, None]).astype(np.float32); np.savez_compressed(f"{ICI}/veille/{m}.npz", jours=np.array([str(d.date()) for d in jours]), moyenne=T, membres=N, depot=Q.astype(str)); return N


if __name__ == "__main__":
    a, b, piece = sys.argv[1:]; i, n = map(int, piece.split("/")); u = pd.read_csv(P + "/labo/donnees/etf5/UNG.csv.gz", usecols=["t"]); J = pd.DatetimeIndex(sorted(pd.to_datetime(u.t).dt.normalize().unique()))
    X = [J[k] for k in range(1, len(J)) if a <= str(J[k])[:7] <= b and J[k - 1] >= pd.Timestamp("2017-01-01") and (J[k] - J[k - 1]).days > 1]; M = sorted({str(d)[:7] for d in X}); t0 = time.time()
    for m in M[i::n]:
        if os.path.exists(f"{ICI}/veille/{m}.npz"): continue
        N = mois(m, [d for d in X if str(d)[:7] == m]); print(m, len(N), "seances ; membres lus", sorted(set(N.ravel().tolist())), "| cases vides", int((N == 0).sum()), "|", round(time.time() - t0), "s", flush=True)
