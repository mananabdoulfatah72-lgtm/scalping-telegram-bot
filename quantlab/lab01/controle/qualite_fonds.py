"""Fonds cotes a New York (barres 5 minutes) : presence des barres utiles et activite. Comptes et volumes seulement. AUCUN lien nuit -> jour."""
import os
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees", "fonds"); cles = ["09:30", "09:35", "14:55", "15:55"]; ens = {}
for m in ("USO", "BNO", "UGA", "GLD", "SLV", "CPER", "PPLT"):
    d = pd.read_csv(f"{D}/{m}.csv.gz", parse_dates=["t"]); hm = d.t.dt.strftime("%H:%M"); j = d.t.dt.normalize(); T = pd.DataFrame({k: d[hm == k].groupby(j).size() for k in cles}); jours = pd.DatetimeIndex(sorted(j.unique())); T = T.reindex(jours).fillna(0) > 0
    n = d[hm.isin(["09:30", "09:35"])].groupby([j, hm]).n.sum().unstack().reindex(jours); an = jours.year; ens[m] = T["09:30"] & T["09:35"] & T["14:55"] & T["15:55"].shift(1, fill_value=False)
    print(f"{m} : {len(jours)} jours, {jours[0]:%Y-%m-%d} -> {jours[-1]:%Y-%m-%d} ; part des jours utilisables par annee", {int(k): round(float(v), 2) for k, v in ens[m].groupby(an).mean().items()})
    print("     transactions medianes 9 h 30 / 9 h 35 :", {int(k): (int(v["09:30"]) if v["09:30"] == v["09:30"] else 0, int(v["09:35"]) if v["09:35"] == v["09:35"] else 0) for k, v in n.groupby(an).median().iterrows()})
E = pd.DataFrame(ens).fillna(False); s6 = E[["USO", "UGA", "GLD", "SLV", "CPER", "PPLT"]]; k = s6.sum(axis=1); av = E.index < "2024-05-30"
print("avant le 30 mai 2024, seances avec 6 fonds :", int((k[av] == 6).sum()), "; au moins 5 :", int((k[av] >= 5).sum()), "; 4 fonds liquides (USO GLD SLV PPLT) :", int(E[["USO", "GLD", "SLV", "PPLT"]][av].all(axis=1).sum()), "| apres :", int((k[~av] >= 5).sum()))
