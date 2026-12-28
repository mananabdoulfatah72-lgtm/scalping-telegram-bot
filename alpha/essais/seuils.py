"""Seuils et chances de succes du protocole definitif : calcul theorique, sans prix. Graine fixee, 2 millions de tirages.
Niveau 1 : quatre tests decisifs (60/40, nouvelles continuation, nouvelles retour, encheres) partagent 5 % d'erreur.
Niveau 2 : les 453 experiences deja recensees et ces quatre tests partagent 5 % d'erreur (Bonferroni)."""
import json, math, os, sys, numpy as np
from scipy.stats import norm
S1, S2 = norm.ppf(1 - .05 / 4), norm.ppf(1 - .05 / 457); A = math.sqrt(252); rng = np.random.default_rng(20261228); e = rng.standard_normal((2, 2_000_000)); R = dict(niveau1=round(S1, 2), niveau2=round(S2, 2)); print("seuil niveau 1 :", round(S1, 3), "| niveau 2 :", round(S2, 3))
def passe(n1, n2, s, c):
    t1, t2 = e[0] + s * math.sqrt(n1 / 252), e[1] + s * math.sqrt(n2 / 252); T = (t1 * math.sqrt(n1) + t2 * math.sqrt(n2)) / math.sqrt(n1 + n2); return float(((t1 > 0) & (t2 > 0) & (T >= c)).mean())
ici = os.path.dirname(os.path.abspath(__file__)); a, b = json.load(open(ici + "/preparation.json")), json.load(open(ici + "/nouvelles/gdelt.json"))["periodes"]      # nombres de seances comptes, jamais recopies a la main
for k, (n1, n2) in {"60/40": (a["validation"]["seances"], a["final"]["seances"]), "nouvelles": (b["validation"]["utilisables"], b["final"]["utilisables"])}.items():
    if min(n1, n2) == 0: print(k, "pas encore compte"); continue
    R[k] = {str(s): (round(100 * passe(n1, n2, s, S1), 1), round(100 * passe(n1, n2, s, S2), 1)) for s in (0, .5, .7, 1, 1.5, 2)}; R[k]["seances"] = [n1, n2]; R[k]["mini80"] = [round(float((c + norm.ppf(.8)) * math.sqrt(252 / (n1 + n2))), 2) for c in (S1, S2)]; R[k]["borne_haute_effet_nul"] = round(1.645 * math.sqrt(252 / (n1 + n2)), 2); print(k, R[k])
# si l'effet n'existe pas : chances que le test finisse « rejete » (borne haute du Sharpe sous 0,7) ou « non conclu »
for k, (n1, n2) in {"60/40": (a["validation"]["seances"], a["final"]["seances"]), "nouvelles": (b["validation"]["utilisables"], b["final"]["utilisables"])}.items():
    if min(n1, n2): R[k]["rejet_si_nul"] = round(100 * float(norm.cdf(.7 * math.sqrt((n1 + n2) / 252) - 1.645)), 0); print(k, "rejet si effet nul", R[k]["rejet_si_nul"], "%")
# 60/40 : la chaine entiere. L'etape 1 garde un horaire si son t atteint 2 sur l'entrainement (A, sinon B). Hypotheses : meme force vraie aux deux horaires, bruits correles a 0,7
nc = a["choix"]["seances"]; q = np.random.default_rng(6040).standard_normal((2, 2_000_000)); q[1] = .7 * q[0] + math.sqrt(1 - .49) * q[1]
R["60/40"]["etape1"] = {str(s): round(100 * float((q.max(0) + s * math.sqrt(nc / 252) >= 2).mean()), 1) for s in (0, .5, .7, 1, 1.5, 2)}; R["60/40"]["chaine"] = {s: tuple(round(R["60/40"]["etape1"][s] * v / 100, 1) for v in R["60/40"][s]) for s in R["60/40"]["etape1"]}; print("etape 1 franchie", R["60/40"]["etape1"], "| chaine entiere", R["60/40"]["chaine"])
f = rng.standard_normal((3, 2_000_000)); cum = np.cumsum([math.sqrt(k) * f[i] for i, k in enumerate((125, 125, 250))], 0); N = (125, 250, 500)
def franchit(c, s): return float(np.any([cum[i] / math.sqrt(k) + s * math.sqrt(k / 252) >= c * math.sqrt(500 / k) for i, k in enumerate(N)], 0).mean())
for regles in (4, 5, 6):
    lo, hi = 1.5, 3.5
    for _ in range(30): c = (lo + hi) / 2; lo, hi = (c, hi) if franchit(c, 0) > .05 / regles else (lo, c)
    R[f"futur_{regles}"] = dict(seuils={str(k): round(c * math.sqrt(500 / k), 2) for k in N}, reussite={str(s): round(100 * franchit(c, s), 0) for s in (0, .7, 1, 1.5, 2)}); print("suivi futur,", regles, "regles suivies :", R[f"futur_{regles}"])
json.dump(R, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "seuils.json"), "w"), indent=1, ensure_ascii=False)
