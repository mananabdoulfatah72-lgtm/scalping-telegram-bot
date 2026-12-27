"""Ce que valent les niveaux de risque en contrats : plus grand nombre de MNQ tenu dans la seance, part des seances (2014-2026 et 2023-2026). Lecture seulement."""
import chemins
import json, os, sys
import numpy as np
os.chdir(chemins.REG); sys.path.insert(0, str(chemins.REG)); import gele, profils as Pf
D, X, Y, an, P, GS, K, z = gele.charger(controle=False); O = {}
for n in K:
    O[n] = {}
    for r in Pf.NIV:
        q = np.abs(K[n].marche_avant(r, detail=True)[1]["jour"]).max(1); O[n][r] = {}
        for p, a in (("2014-2026", 2014), ("2023-2026", 2023)): m = q[X.ok & (an >= a)]; O[n][r][p] = {"aucun de jour": float((m == 0).mean()), **{str(k): float((m == k).mean()) for k in range(1, int(m.max()) + 1)}}
json.dump(O, open("resultats/contrats.json", "w"), ensure_ascii=False, indent=1)
for n in O: print(n, {r: {k: round(v, 2) for k, v in O[n][r]["2014-2026"].items()} for r in (250, 400)})
