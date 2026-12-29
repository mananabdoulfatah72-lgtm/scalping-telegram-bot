"""Cours INVENTES au format des fichiers Dukascopy, sur la VRAIE meteo, pour comparer les deux programmes. Trous de cotation : minutes isolees la nuit, trous de quelques minutes et de plusieurs heures. usage : ecrire_monde.py graine dossier"""
import os, sys, numpy as np, pandas as pd, monde as K, nuit as X
g, dossier = int(sys.argv[1]), sys.argv[2]; rng = np.random.default_rng(g); M = X.W.lire(X.DOSSIER + "/meteo", X.VILLES, "2021-12-31"); t, x = K.brut(rng, M, effet=.15, saut=.4); n = len(t); garde = rng.random(n) > .03
for longueur, combien in ((9, 1500), (45, 300), (400, 20)):
    for i in rng.integers(0, n - longueur, combien): garde[i:i + longueur] = False
t, x = t[garde], x[garde]; m = pd.DatetimeIndex(t.astype("datetime64[m]")).strftime("%Y-%m").to_numpy(); os.makedirs(dossier, exist_ok=True)
for a in np.unique(m): q = m == a; np.savez_compressed(f"{dossier}/{a}.npz", t=t[q], x=x[q].astype(np.float32))
print(len(np.unique(m)), "mois inventes ;", round(1 - garde.mean(), 3), "de minutes manquantes")
