"""Repartition des annees simulees selon l'issue : aucun challenge reussi, reussi sans retrait, un seul retrait, plusieurs. Memes tirages que final2.py (memes graines), donc memes moyennes."""
import json, os
import numpy as np
from grille import *
P = os.environ["P"]; N = 40000; F = {(r["offre"], r["lecture"], r["avantage"]): r for r in map(json.loads, open(f"{P}/quantlab/roi/final.jsonl"))}; S = ("hasard",) + AVANTAGES; R = []
for cle, d in OFFRES.items():
    o = d["regles"]
    for a in ("hasard", 0., 1.):
        f = F[cle, "lues", a]; m = Methode(f["k"], chance_neutre(f["k"]) if a == "hasard" else chance_pour(a, f["k"]), FRAIS, 1, f["risque_eval"] / o.perte, f["risque_finance"] / o.f_perte, GARDE)
        x = simuler(o, m, HORIZON, N, 8_000_000 + 100_000 * S.index(a)); net = x[:, 4] - x[:, 5]; assert abs(net.mean() - f["net"]) < 1e-6 * max(1, abs(f["net"])) + 1e-6, (cle, a, net.mean(), f["net"])
        G = dict(aucun_challenge=x[:, 1] == 0, sans_retrait=(x[:, 1] > 0) & (x[:, 3] == 0), un_retrait=x[:, 3] == 1, plusieurs=x[:, 3] > 1); assert sum(g.sum() for g in G.values()) == N
        R.append(dict(offre=cle, avantage=a, cout=x[:, 5].mean(), **{k: float(g.mean()) for k, g in G.items()}, **{"net_" + k: float(net[g].mean()) if g.any() else None for k, g in G.items()}))
json.dump(R, open(f"{P}/quantlab/roi/annees_types.json", "w"), indent=1)
for r in R:
    if r["offre"] in ("Lucid Flex 50K", "Tradeify Select Flex 50K", "Topstep 50K", "MFFU Rapid 50K", "Bulenox option 2 50K", "Phidias Fundamental 50K", "Lucid Flex 25K"): print(f"{r['offre']:28} {str(r['avantage']):7}", *[f"{k[:14]} {r[k]:.0%} ({r['net_' + k] or 0:+.0f} $)" for k in ("aucun_challenge", "sans_retrait", "un_retrait", "plusieurs")])
