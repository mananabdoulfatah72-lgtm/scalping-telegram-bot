"""Critere 7 : Sharpe de chaque candidate contre celui de chaque strategie existante, memes seances, intervalle a 95 % par blocs de 20 seances tires ensemble (les deux strategies gardent leur lien)."""
import chemins
import os, sys, json; sys.path.insert(0, os.environ["AUD"]); os.chdir(os.environ["AUD"])
from base import *
z = np.load(os.environ["REGULARITE_CACHE"] + "/ouverture_controle.npz"); assert (z["J"] == J).all(); an = np.array([int(j[:4]) for j in J]); I = z["ok"] & (an >= 2014)
t, inv = A.supertrend(S); E = {"Zone + C2 + Q1": reel(jeu("Zone + C2 + Q1"))[0], "Zone + Q1, Supertrend en secours": reel(jeu("Zone + Q1, Supertrend en secours"))[0], "Zone + Q1, C inverse en secours": reel(jeu("Zone + Q1, C inverse en secours"))[0], "Supertrend": reel(F.Jeu(A.journees(S, t, limite=1000.0)))[0], "C inverse": reel(F.Jeu(A.journees(S, t[inv], limite=1000.0)))[0]}
from numba import njit
@njit(cache=False)
def blocs(graine, n, taille, moyenne):
    np.random.seed(graine); r = np.empty((n, taille), np.int64)
    for i in range(n):
        x = np.random.randint(0, taille)
        for j in range(taille): r[i, j] = x; x = np.random.randint(0, taille) if np.random.random() < 1.0 / moyenne else (x + 1) % taille
    return r
R = {}; sh = lambda v: v.mean(-1) / v.std(-1) * 252 ** .5
for p, (a, b) in {"2014-2026": (2014, 2026), "2019-2026": (2019, 2026), "2023-2026": (2023, 2026)}.items():
    i = I & (an >= a) & (an <= b); s = blocs(7, 4000, int(i.sum()), 20.0); R[p] = {"seances": int(i.sum()), "reperes": {k: float(sh(v[i])) for k, v in E.items()}, "ecarts": {}}; B = {k: sh(v[i][s]) for k, v in E.items()}
    for n in ("K1", "K2", "K3", "K4", "K5"):
        g = z[n + "_250"][i]; bg = sh(g[s]); R[p]["ecarts"][n] = {k: dict(ecart=float(sh(g) - sh(v[i])), bas=float(np.quantile(bg - B[k], .025)), haut=float(np.quantile(bg - B[k], .975)), part_mieux=float((bg > B[k]).mean())) for k, v in E.items()}
        q = R[p]["ecarts"][n]["Zone + Q1, Supertrend en secours"]; w = R[p]["ecarts"][n]["Zone + C2 + Q1"]; print(p, n, round(float(sh(g)), 2), "| contre Supertrend en secours", {u: round(v, 2) for u, v in q.items()}, "| contre Zone + C2 + Q1", {u: round(v, 2) for u, v in w.items()})
    print(p, {k: round(v, 3) for k, v in R[p]["reperes"].items()})
json.dump(R, open(os.environ["REG"] + "/resultats/critere7.json", "w"), ensure_ascii=False, indent=1)
