"""Chance que chaque test de la premiere vague passe TOUTES ses conditions chiffrables a la fois, pas seulement son seuil t (remarque des audits du 28 decembre 2026).
Aucun prix lu, aucun rendement de strategie : gains supposes normaux et independants, bruit et frais de puissance.json. Les dates des seances communes de LAB-01 ne servent qu'a compter les seances par annee.
LAB-01 : t net >= 2,5 ET gain positif chacune des trois annees. Restent hors calcul : battre 95 % des tirages melanges, meme signe sur les fonds. Donc ces chances sont des maximums.
LAB-05 : t >= 2,5 ET correlation observee >= la correlation utile. Correlation supposee : celle d'un Sharpe de 1,5 avant frais, mon hypothese, pas un chiffre publie."""
import json, math, os
from statistics import NormalDist
import numpy as np, pandas as pd
P = os.environ["P"]; N = NormalDist(); L = json.load(open(f"{P}/quantlab/hypotheses/puissance.json"))["lignes"]; a = next(r for r in L if r["id"] == "LAB-01" and r["mesure"].startswith("panier de 7")); b = next(r for r in L if r["id"] == "LAB-05")
def dates(m):
    i = pd.read_csv(f"{P}/quantlab/donnees/heure/{m}.csv.gz", usecols=["t"], parse_dates=["t"]).t; return set(i[i.dt.hour == 9].dt.normalize()) & set(i[i.dt.hour == 14].dt.normalize())
J = sorted(set.intersection(*[dates(m) for m in ("CL", "RB", "HO", "NG", "GC", "SI", "HG", "PL")])); n = pd.Series(J).dt.year.value_counts().sort_index(); assert n.sum() == a["observations"], (n, a["observations"])
rng = np.random.default_rng(20261228); T = 1_000_000; out = {"LAB-01": {"seances_par_an": {str(k): int(v) for k, v in n.items()}}, "LAB-05": {}}; v = n.values
for q in ("publie", "moitie"):
    s = rng.normal(a[q]["effet_net_pb"] * v, a["bruit_pb"] * np.sqrt(v), (T, len(v))); t = s.sum(1) / (a["bruit_pb"] * math.sqrt(v.sum())); seul = float((t >= a["seuil_t"]).mean()); assert abs(seul - a[q]["chance_de_passer"]) < .01, (seul, a[q])
    out["LAB-01"][q] = dict(seuil_t_seul=round(seul, 3), toutes=round(float(((t >= a["seuil_t"]) & (s > 0).all(1)).mean()), 3))
    r = b[q]["correlation"]; e = 1 / math.sqrt(b["observations"]); barre = max(b["seuil_t"] * e, b["correlation_utile"]); out["LAB-05"][q] = dict(correlation=r, seuil_t_seul=round(1 - N.cdf(b["seuil_t"] - r / e), 3), toutes=round(1 - N.cdf((barre - r) / e), 3))
json.dump(out, open(f"{P}/quantlab/hypotheses/puissance_conditions.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))
