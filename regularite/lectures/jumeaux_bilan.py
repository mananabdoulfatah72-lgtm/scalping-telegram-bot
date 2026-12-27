"""Jumeaux de bruit : part des faux marches qui font aussi bien que le vrai, par candidate, et la meilleure des cinq."""
import chemins
import os, json, glob, numpy as np
R = [json.load(open(f)) for f in sorted(glob.glob(os.environ["REGULARITE_CACHE"] + "/jumeaux/*.json"), key=lambda f: int(os.path.basename(f)[:-5])) if int(os.path.basename(f)[:-5]) < 200]; V = json.load(open(os.environ["REG"] + "/resultats/fiches.json")) if os.path.exists(os.environ["REG"] + "/resultats/fiches.json") else None; N = ("K1", "K2", "K3", "K4", "K5"); S = {"nombre": len(R)}
for p in ("2014-2026", "2014-2018", "2019-2022", "2023-2026"):
    t = {n: np.array([r[n][p][0] for r in R]) for n in N}; s = {n: np.array([r[n][p][1] for r in R]) for n in N}; mx = np.max([t[n] for n in N], 0); S[p] = {}
    for n in N: S[p][n] = dict(t_moyen=float(t[n].mean()), t_ecart=float(t[n].std()), t_max=float(t[n].max()), sharpe_moyen=float(s[n].mean()), semaines=float(np.mean([r[n][p][2] for r in R])), **({} if V is None else dict(t_vrai=V[n]["periodes"][p]["t"], aussi_bien=int((t[n] >= V[n]["periodes"][p]["t"]).sum()), meilleure_des_5=int((mx >= V[n]["periodes"][p]["t"]).sum()))))
    print(p, len(R), {n: {k: round(v, 2) for k, v in S[p][n].items()} for n in N})
if V is not None: json.dump(S, open(os.environ["REG"] + "/resultats/jumeaux.json", "w"), indent=1)
