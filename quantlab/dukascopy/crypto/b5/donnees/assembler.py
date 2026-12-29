"""Batterie 5 : un fichier par mois avec, pour chaque seance D, les quatre previsions qui entourent la nuit : 12 h et 18 h UTC du jour CALENDAIRE precedent, 0 h et 6 h UTC de D.
moyenne[seance, passe, jour k = 1..12, ville] : temperature a 0 h UTC de D + k ; heures[seance, passe] : minute UTC (depuis 1970) ou les douze jours prevus sont tous en ligne (le plus tardif des fichiers de D + 1 a D + 12), -1 si inconnue ; heures9 : la meme pour D + 1 a D + 9. Sources : fichiers deja telecharges, lus sans modification."""
import glob, os, sys
SORTIE = sys.argv[1] if len(sys.argv) > 1 else "meteo"
import numpy as np, pandas as pd
P = os.environ["P"] + "/crypto/"; A = P + "b3/donnees/gefs/"; B = P + "b5/donnees/"; DEC = (-12, -6, 0, 6); CONNUES = pd.Timestamp("2018-09-01")

if __name__ == "__main__":
    H = pd.concat([pd.read_csv(f, parse_dates=["passe"]) for f in sorted(glob.glob(B + "heures_*.csv.gz"))]); H = H.set_index(["passe", "echeance"]).dernier; assert H.index.is_unique; os.makedirs(B + SORTIE, exist_ok=True)
    for f in sorted(glob.glob(A + "*.npz")):
        m = os.path.basename(f)
        if os.path.exists(B + SORTIE + "/" + m) or not os.path.exists(B + "passes/" + m): continue
        with np.load(f, allow_pickle=False) as a, np.load(B + "veille/" + m, allow_pickle=False) as v, np.load(B + "passes/" + m, allow_pickle=False) as p:
            j = a["jours"]; q = pd.DatetimeIndex(p["jours"]).get_indexer(pd.DatetimeIndex(j)); assert (q >= 0).all() and len(p["jours"]) - len(j) == (m == "2017-01.npz"); T = np.stack([a["moyenne"][:, 0], p["moyenne"][q, 0], a["moyenne"][:, 1], p["moyenne"][q, 1]], 1).astype(np.float32); jours = pd.DatetimeIndex(j); veille = pd.DatetimeIndex(a["veille"]); pause = (jours - veille).days > 1; assert (jours[pause] == pd.DatetimeIndex(v["jours"])).all(), m; T[pause, 0] = v["moyenne"]
        h, h9 = np.full(T.shape[:2], -1, np.int64), np.full(T.shape[:2], -1, np.int64)
        for i, d in enumerate(jours):
            for r, e in enumerate(DEC):
                passe = d + pd.Timedelta(hours=e)
                if passe < CONNUES: continue
                x = np.full(12, -1, np.int64)
                for k in range(1, 13):
                    if (passe, 24 * k - e) in H.index: x[k - 1] = pd.Timestamp(H[(passe, 24 * k - e)]).tz_localize(None).value // 60_000_000_000
                    else: assert np.isnan(T[i, r, k - 1]).all(), "prevision presente sans heure de mise en ligne"
                h[i, r], h9[i, r] = x.max(), x[:9].max()
        np.savez_compressed(B + SORTIE + "/" + m, jours=j, moyenne=T, heures=h, heures9=h9)
    print(len(glob.glob(B + SORTIE + "/*.npz")), "mois assembles")
