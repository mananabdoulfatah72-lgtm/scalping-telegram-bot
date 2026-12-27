"""Regularite, en detail : semaines gagnantes, perdantes, sans trade ; gain et perte moyens d'une semaine ; plus longue suite de semaines sans gain ; plus long delai entre deux plus hauts. Candidates et strategies existantes, memes seances (2014-2026)."""
import chemins
import os, sys, json; sys.path.insert(0, os.environ["AUD"]); os.chdir(os.environ["AUD"])
from base import *
z = np.load(os.environ["REGULARITE_CACHE"] + "/ouverture_controle.npz"); an = np.array([int(j[:4]) for j in J]); I = z["ok"] & (an >= 2014); t, inv = A.supertrend(S)
E = {**{n: z[n + "_250"] for n in ("K1", "K2", "K3", "K4", "K5")}, "Zone + C2 + Q1": reel(jeu("Zone + C2 + Q1"))[0], "Zone + Q1, Supertrend en secours": reel(jeu("Zone + Q1, Supertrend en secours"))[0], "Zone + Q1, C inverse en secours": reel(jeu("Zone + Q1, C inverse en secours"))[0], "Supertrend": reel(F.Jeu(A.journees(S, t, limite=1000.0)))[0], "C inverse": reel(F.Jeu(A.journees(S, t[inv], limite=1000.0)))[0]}; R = {}
for n, g in E.items():
    for p, a in (("2014-2026", 2014), ("2023-2026", 2023)):
        i = I & (an >= a); d = pd.Series(g[i], pd.to_datetime(J[i])); w = d.resample("W-FRI"); w = w.sum()[w.count() > 0]; m = d.resample("MS").sum(); s = np.cumsum(g[i]); h = np.maximum.accumulate(np.r_[0, s])[1:]; hors = 0; mx = 0
        for x, y in zip(s, h): hors = 0 if x >= y else hors + 1; mx = max(mx, hors)
        suite = lambda v: max((len(k) for k in "".join("1" if x <= 0 else " " for x in v).split()), default=0); u = np.sort(g[i])[::-1]
        R[f"{n} | {p}"] = dict(semaines_plus=float((w > 0).mean()), semaines_zero=float((w == 0).mean()), semaines_moins=float((w < 0).mean()), gain_semaine=float(w[w > 0].mean()), perte_semaine=float(w[w < 0].mean()), semaines_sans_gain=suite(w), mois_plus=float((m > 0).mean()), mois_sans_gain=suite(m), par_mois=float(m.mean()), hors_sommet=int(mx), baisse=float((np.maximum.accumulate(np.r_[0, s]) - np.r_[0, s]).max()), sharpe=float(g[i].mean() / g[i].std() * 252 ** .5), ecart=float(g[i].std()), total=float(s[-1]), part10=float(u[:10].sum() / s[-1]), part5=float(u[:5].sum() / s[-1]), part2=float(u[:2].sum() / s[-1]), jouees=float((g[i] != 0).mean()))
d = pd.DataFrame(R).T; print(d.round(2).to_string()); json.dump(R, open(os.environ["REG"] + "/resultats/regularite.json", "w"), ensure_ascii=False, indent=1)
