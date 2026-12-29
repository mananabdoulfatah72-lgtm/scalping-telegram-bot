"""Fuite par la meteo : pour chaque seance et chaque signal, toute temperature dont LE FICHIER a ete mis en ligne apres E0 est remplacee par n'importe quoi. Les decisions (z, position, revisions composantes) doivent rester identiques. Heures lues dans les releves bruts, pas dans les fichiers assembles. Aucun cours."""
import glob, os, sys
import numpy as np, pandas as pd
P_ = os.environ["P"]; sys.path.insert(0, P_ + "/crypto/b5/essai"); import json, meteo as W
P = json.load(open(P_ + "/crypto/b5/essai/parametres.json")); p = P["demande"]; D = P_ + "/crypto/b5/donnees/"; j, T, H, w = W.lire(D + "meteo", P_ + "/crypto/b3/donnees/villes.csv", "2021-12-31"); S = W.signaux(j, T, H, w, p)
R = pd.concat([pd.read_csv(f, parse_dates=["passe"]) for f in sorted(glob.glob(D + "heures_*.csv.gz"))]); R["m"] = (pd.to_datetime(R.dernier, utc=True).dt.tz_localize(None).to_numpy().astype("datetime64[m]").astype(np.int64)); h = R.set_index(["passe", "echeance"]).m
L = np.full((len(j), 4, 12), np.nan)
for r, e in enumerate(W.PASSES):
    for k in range(1, 13): L[:, r, k - 1] = h.reindex(pd.MultiIndex.from_arrays([j + pd.Timedelta(hours=e), np.full(len(j), 24 * k - e)])).to_numpy()
L[j + pd.Timedelta(hours=min(W.PASSES)) < pd.Timestamp("2018-09-01")] = np.nan; rng = np.random.default_rng(1); mauvais = 0
for nom, x in S.items():
    E0 = 5 * np.ceil((x["connu"] + P["traitement"]) / 5); T2 = T.copy(); tard = np.nan_to_num(L, nan=-1) > E0[:, None, None]; n = tard & np.isfinite(E0)[:, None, None]; T2[n] = rng.normal(0, 40, (int(n.sum()), T.shape[-1])); d, d2 = W.demande(T, w, p), W.demande(T2, w, p); a, b, lus = W.SIGNAUX[nom]; r, r2 = W.revision(d, a, b, p, lus), W.revision(d2, a, b, p, lus); ok = np.isfinite(x["connu"]); x2 = W.signaux(j, T2, H, w, p)[nom]
    q = ok & ~np.isclose(r, r2, equal_nan=True); m = ok & (~np.isclose(x["z"], x2["z"], equal_nan=True)); g = ok & (np.sign(np.nan_to_num(x["morceaux"], nan=9)) != np.sign(np.nan_to_num(x2["morceaux"], nan=9))).any(1); mauvais += int(q.sum() + m.sum() + g.sum()); print(f"{nom:14s} seances avec signal {int(ok.sum()):5d} | temperatures en ligne apres E0 remplacees : {int(n.sum()):6d} | decisions changees : revision {int(q.sum())}, z {int(m.sum())}, morceaux {int(g.sum())}")
print("REUSSI" if mauvais == 0 else "ECHEC")
