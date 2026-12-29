"""Batterie 5, periode de confirmation (2022-2026) : memes fichiers mensuels que `meteo/` (memes fonctions de lecture que la batterie 3, moyenne d'ensemble GEFS lue telle quelle). Quatre passes par seance D : 12 h et 18 h UTC du jour calendaire precedent, 0 h et 6 h UTC de D ; temperature a 0 h UTC de D + 1 a D + 12 dans 50 agglomerations. heures / heures9 : minute UTC ou les 12 (les 9) premiers jours sont tous en ligne. Meteo seulement, aucun prix.
usage : telecharger_suite.py AAAA-MM AAAA-MM piece/pieces"""
import os, sys, time
import numpy as np, pandas as pd
P = os.environ["P"]; ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, P + "/crypto/b3/donnees")
import telecharger_gefs as G
from concurrent.futures import ThreadPoolExecutor
G.ICI = ICI; H = pd.Timedelta(hours=1); DEC = (-12, -6, 0, 6); minute = lambda q: pd.to_datetime(q, utc=True).value // 60_000_000_000


def mois(jours):
    A, ou = [], []
    for i, d in enumerate(jours):
        for r, e in enumerate(DEC):
            for k in range(1, 13): h = 24 * k - e; A.append((d + e * H, h, G.cles(d + e * H, h)[0])); ou.append((i, r, k - 1))
    with ThreadPoolExecutor(int(os.environ["FILS"])) as x: R = list(x.map(G.lire, A, chunksize=8))
    T = np.full((len(jours), 4, 12, len(G.V)), np.nan, np.float32); Q = np.full(T.shape[:3], -1, np.int64)
    for (i, r, k), (t, quand) in zip(ou, R):
        if t is not None: T[i, r, k], Q[i, r, k] = t, minute(quand)
    return T, Q


if __name__ == "__main__":
    a, b, piece = sys.argv[1:]; i, n = map(int, piece.split("/")); os.makedirs(ICI + "/meteo_suite", exist_ok=True); u = pd.read_csv(P + "/labo/donnees/etf5/UNG.csv.gz", usecols=["t"]); J = pd.DatetimeIndex(sorted(pd.to_datetime(u.t).dt.normalize().unique())); X = [d for d in J if a <= str(d)[:7] <= b]; assert X[0] - 12 * H > G.NEUF; M = sorted({str(d)[:7] for d in X}); t0 = time.time()
    for m in M[i::n]:
        f = f"{ICI}/meteo_suite/{m}.npz"
        if os.path.exists(f): continue
        jours = [d for d in X if str(d)[:7] == m]; T, Q = mois(jours); np.savez_compressed(f, jours=np.array([str(d.date()) for d in jours]), moyenne=T, heures=Q.max(2), heures9=Q[:, :, :9].max(2)); print(m, len(jours), "seances | cases vides", int((Q < 0).sum()), "|", round(time.time() - t0), "s", flush=True)
