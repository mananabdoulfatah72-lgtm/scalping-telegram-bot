"""Puissance du protocole propose, calcul theorique sans prix. Trois tests decisifs, un par piste : seuil unilateral 5 % / 3.
Passage : signe positif dans chacune des deux parties ET t de l'ensemble >= seuil. 4 millions de tirages, graine fixee."""
import numpy as np, json, math, os
from scipy.stats import norm
M = 3; S = norm.ppf(1 - .05 / M); fin = "2026-12-23"; print("derniere seance complete en main :", fin, "| seuil t :", round(S, 2))
# seances completes de chaque periode, comptees une fois sur le calendrier prive ; recomptees ici quand ce calendrier est present
SEANCES = {"H01 enchere": (1188, 741), "H02 nouvelles": (1749, 989), "H09 rééquilibrage": (557, 370)}
P = {"H01 enchere": (("2019-04-01", "2023-12-31"), ("2024-01-01", "2026-12-31")), "H02 nouvelles": (("2016-01-01", "2022-12-31"), ("2023-01-01", "2026-12-31")), "H09 rééquilibrage": (("2023-04-01", "2025-06-30"), ("2025-07-01", "2026-12-31"))}
if os.environ.get("REGULARITE_CACHE"):
    D = np.load(os.environ["REGULARITE_CACHE"] + "/donnees.npz", allow_pickle=True); J = D["J"].astype(str); ok = D["NQ_complete"].astype(bool); assert J[ok][-1] == fin
    for k, v in P.items(): assert SEANCES[k] == tuple(int((ok & (J >= a) & (J <= b)).sum()) for a, b in v), k
    print("nombres de seances recomptes : identiques")
rng = np.random.default_rng(20261227); e = rng.standard_normal((2, 4_000_000)); R = {"seuil_t": round(float(S), 3), "derniere_seance": fin}
for k, (a, b) in P.items():
    n1, n2 = SEANCES[k]; r = {}
    for s in (0, .5, .7, 1, 1.5, 2):
        t1 = e[0] + s * math.sqrt(n1 / 252); t2 = e[1] + s * math.sqrt(n2 / 252); T = (t1 * math.sqrt(n1) + t2 * math.sqrt(n2)) / math.sqrt(n1 + n2); r[str(s)] = round(float(((t1 > 0) & (t2 > 0) & (T >= S)).mean()), 3)
    mini = (S + norm.ppf(.8)) * math.sqrt(252 / (n1 + n2)); nul = 1.645 * math.sqrt(252 / (n1 + n2)); R[k] = dict(validation=n1, final=n2, reussite_selon_sharpe=r, sharpe_minimal_80=round(mini, 2), borne_haute_si_effet_nul=round(nul, 2)); print(k, R[k])
al = float(S and norm.sf(S)); print("probabilite qu'un test reussi soit un vrai effet (croyance de depart, puissance 80 %) :", {f"{p:.0%}": round(p * .8 / (p * .8 + (1 - p) * al), 2) for p in (.03, .05, .08, .10)})
R["vrai_si_reussi"] = {f"{p}": round(p * .8 / (p * .8 + (1 - p) * al), 2) for p in (.03, .05, .08, .10)}
# suivi futur en trois lectures (125, 250, 500 seances), 5 % au total, bornes d'O'Brien-Fleming : c * racine(500 / n)
f_ = rng.standard_normal((3, 4_000_000)); inc = (125, 125, 250); cum = np.cumsum([math.sqrt(k) * f_[i] for i, k in enumerate(inc)], 0); n_ = (125, 250, 500)
def passe(c, s): return np.any([(cum[i] / math.sqrt(k) + s * math.sqrt(k / 252)) >= c * math.sqrt(500 / k) for i, k in enumerate(n_)], 0)
lo, hi = 1.5, 2.2
for _ in range(40): c = (lo + hi) / 2; p = float(passe(c, 0).mean()); lo, hi = (c, hi) if p > .05 else (lo, c)
R["futur"] = {"seuils": {str(k): round(c * math.sqrt(500 / k), 2) for k in n_}, "reussite_selon_sharpe": {str(s): round(float(passe(c, s).mean()), 2) for s in (.7, 1, 1.5, 2)}}; print("futur", R["futur"])
v = lambda s, k: .05 * R[k]["reussite_selon_sharpe"][s] / (.05 * R[k]["reussite_selon_sharpe"][s] + .95 * R[k]["reussite_selon_sharpe"]["0"]); R["vrai_si_reussi"] = {k: {s: round(v(s, k), 2) for s in ("0.7", "1", "1.5")} for k in P}; print("vrai si reussi", R["vrai_si_reussi"])
json.dump(R, open(os.path.dirname(os.path.abspath(__file__)) + "/../portes.json", "w"), indent=1, ensure_ascii=False)
f = S + norm.ppf(.8); print("effets minimaux, 3 tests (pb par jour joue) :", {k: round(float(f * sd / math.sqrt(m)), 1) for k, m, sd in (("H01 16h NQ, moitie des seances", 1929 / 2, 26.6), ("H01 16h ES", 1929 / 2, 19.1), ("H02 NQ 11h05-15h55", 2738, 83.3), ("H09 ES seance, moitie", 927 / 2, 85), ("H09 NQ seance, moitie", 927 / 2, 115))})
