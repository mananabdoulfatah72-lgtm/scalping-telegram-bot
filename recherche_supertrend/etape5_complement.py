"""Etape 5, complement descriptif ecrit apres les premiers resultats : distribution des soldes et des durees, et depart reel du 28 septembre 2026.
Usage : comme etape5.py."""
import numpy as np, pandas as pd
from etape1 import R, charger, trades
from etape5 import H, NB, REGLES, SCENARIOS, chemins, comptes, phase, tirer
J, X, ok, ref = charger(); jours, D = chemins(X, trades(X, ok, 10, 3.0, 5), ref); dates = J[jours]; tout = np.arange(len(jours)); alea = np.random.default_rng(11); dist, reel = [], []
for pn, pool in {"2011-2026": tout, "2023-2026": tout[dates >= "2023-01-01"]}.items():
    seqs = tirer(pool, NB, H, 5, alea)
    for sn, sc in SCENARIOS.items():
        for rn, regle in REGLES.items():
            v = comptes(D, seqs, 126, regle, sc, 0.0, False, 0.0, 2.0, 2500.0, 100.0)[:, 2]; r = comptes(D, seqs, H, regle, sc, 3000.0, False, 0.0, 2.0, 2500.0, 100.0)
            d = dict(reservoir=pn, scenario=sn, plancher=rn, **{f"solde_{q}": np.quantile(v, q / 100) for q in (5, 25, 50, 75, 95)}, en_gain=(v > 0).mean())
            for nom, k in (("reussite", r[:, 0] == 2), ("echec", (r[:, 0] == 1) | (r[:, 0] == 3))): d |= {f"{nom}_jours_{q}": np.quantile(r[k, 1], q / 100) for q in (10, 50, 90)}
            dist.append(d)
a = int(np.searchsorted(dates, "2026-09-28"))
for sn, sc in SCENARIOS.items():
    for rn, regle in REGLES.items():
        for moitie in (False, True):
            i, n, solde, best = phase(D, tout, a, len(tout) - a, regle, sc, 3000.0, moitie, 0.0, 2.0, 2500.0, 100.0); reel.append(dict(scenario=sn, plancher=rn, consistency=moitie, issue=["pas fini", "perdu", "reussi", "arrete"][int(i)], seances=int(n), dernier_jour=dates[a + int(n) - 1], solde=solde, meilleur_jour=best))
pd.DataFrame(dist).round(3).to_csv(R / "etape5_distribution.csv", index=False); pd.DataFrame(reel).round(2).to_csv(R / "etape5_depart_reel.csv", index=False)
