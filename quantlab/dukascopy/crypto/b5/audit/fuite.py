"""Etape 1, derniere verification de fuite : le t de 6,9 tient-il si l'on retire les nuits ou un fichier meteo n'etait pas encore en ligne a 9 h 35 ? Decouverte seulement."""
import glob, json, os, sys
import numpy as np, pandas as pd
P_ = os.environ["P"]; sys.path.insert(0, P_ + "/crypto/b3/essai"); import gaz
P = json.load(open(P_ + "/crypto/b3/essai/parametres.json")); D = gaz.charger(P, "decouverte"); d = gaz.jouer(D, P); Z = [np.load(f) for f in sorted(glob.glob(P_ + "/crypto/b5/donnees/meteo/*.npz"))]; j = pd.DatetimeIndex(np.concatenate([z["jours"] for z in Z])); h = pd.DataFrame(np.concatenate([z["heures"] for z in Z]), j).reindex(d.index)
limite = ((d.index + pd.Timedelta(hours=9, minutes=35)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)).to_numpy().astype("datetime64[m]").astype(np.int64); x = (d.position * d.nuit).to_numpy(); joue = d.joue.to_numpy() > 0; connu = (h[2] >= 0).to_numpy(); tard = connu & (np.maximum(h[0], h[2]).to_numpy() > limite)
f = lambda m: (round(float(np.nanmean(x[m])), 3), "t", round(float(np.nanmean(x[m]) / np.nanstd(x[m], ddof=1) * np.sqrt(np.isfinite(x[m]).sum())), 2), "n", int(np.isfinite(x[m]).sum()))
print("toutes :", f(joue)); print("nuits avec un fichier en ligne apres 9 h 35 :", int(tard.sum()), "dont jouees", int((tard & joue).sum())); print("sans elles :", f(joue & ~tard)); print("heures connues et toutes en ligne a temps :", f(joue & connu & ~tard))
