"""Batterie 5 : pour chaque seance D, previsions GEFS de 18 h UTC du jour calendaire precedent et de 6 h UTC de D (temperature a 2 m a 0 h UTC des jours D+1 a D+12), et temperature constatee a 0 h UTC de D (analyse, membre de controle). Memes fonctions de lecture et de verification que la batterie 3. Aucun prix n'est lu ici.
usage : telecharger_passes.py AAAA-MM AAAA-MM piece/pieces"""
import os, sys, time, numpy as np, pandas as pd
P = os.environ["P"]; ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, P + "/crypto/b3/donnees")
import telecharger_gefs as G
from concurrent.futures import ThreadPoolExecutor
G.ICI = ICI; H = pd.Timedelta(hours=1)


def mois(m, jours):
    T = np.full((len(jours), 2, G.JOURS, len(G.V)), np.nan, np.float32); N = np.zeros(T.shape[:3], int); C = np.full((len(jours), len(G.V)), np.nan, np.float32); A, ou = [], []
    for i, d in enumerate(jours):
        for r, passe in enumerate((d - 6 * H, d + 6 * H)):
            for k in range(1, G.JOURS + 1):
                h = int((d + pd.Timedelta(days=k) - passe) / H)
                for c in G.cles(passe, h): A.append((passe, h, c)); ou.append((i, r, k - 1))
        A.append((d, 0, G.cles(d, 0)[0])); ou.append((i, -1, 0))
    with ThreadPoolExecutor(int(os.environ["FILS"])) as e: R = list(e.map(G.lire, A, chunksize=8))
    S = np.zeros(T.shape)
    for (i, r, k), (t, _) in zip(ou, R):
        if t is None: continue
        if r < 0: C[i] = t
        else: S[i, r, k] += t; N[i, r, k] += 1
    ok = N > 0; T[ok] = (S[ok] / N[ok][:, None]).astype(np.float32); np.savez_compressed(f"{ICI}/passes/{m}.npz", jours=np.array([str(d.date()) for d in jours]), moyenne=T, membres=N, constat=C); return N, C


if __name__ == "__main__":
    a, b, piece = sys.argv[1:]; i, n = map(int, piece.split("/")); u = pd.read_csv(P + "/labo/donnees/etf5/UNG.csv.gz", usecols=["t"]); J = pd.DatetimeIndex(sorted(pd.to_datetime(u.t).dt.normalize().unique())); X = [d for d in J if a <= str(d)[:7] <= b and d > pd.Timestamp("2017-01-02")]; M = sorted({str(d)[:7] for d in X}); t0 = time.time()
    for m in M[i::n]:
        if os.path.exists(f"{ICI}/passes/{m}.npz"): continue
        N, C = mois(m, [d for d in X if str(d)[:7] == m]); print(m, len(N), "seances ; membres lus", sorted(set(N.ravel().tolist())), "| cases vides", int((N == 0).sum()), "| constats absents", int(np.isnan(C[:, 0]).sum()), "|", round(time.time() - t0), "s", flush=True)
