"""Semaines et mois gagnants a chaque niveau de risque, avec l'arret du jour a 1 000 $ des simulations de challenge (les fiches, elles, sont sans arret). 2014-2026. Lecture seulement."""
import chemins
import json, os, sys
import numpy as np, pandas as pd
os.chdir(chemins.REG); sys.path.insert(0, str(chemins.REG)); import gele, challenge as Cp, profils as Pf
D, X, Y, an, P, GS, K, z = gele.charger(controle=False); i = np.flatnonzero(X.ok & (an >= 2014)); J = pd.to_datetime(D.J[i]); O = {}
for n in K:
    O[n] = {}
    for r in Pf.NIV: g = pd.Series(Cp.chemins(D, K[n].marche_avant(r, detail=True)[1], i, 1000.0)[2], index=J); O[n][r] = dict(total=float(g.sum()), sharpe=float(g.mean() / g.std() * 252 ** .5), semaines=float((g.groupby(g.index.to_period("W-FRI")).sum() > 0).mean()), mois=float((g.groupby(g.index.to_period("M")).sum() > 0).mean()))
    print(n, {r: f"{x['sharpe']:.2f} {x['semaines']:.1%} {x['mois']:.1%}" for r, x in O[n].items()}, flush=True)
json.dump(O, open("resultats/semaines_arret.json", "w"), ensure_ascii=False, indent=1)
