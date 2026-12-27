"""Etape 1, suite : les quatre candidates de 2014 a 2018, poids et tailles appris sur le seul passe. Rien n'est calcule apres 2018."""
import os, sys, time
import numpy as np, pandas as pd
import prix, familles as Fa, moteur as M, modele as Mo, mesures as Me, candidates as Po, developpement as De
D = prix.lire(); X = Fa.contexte(D.NQ, D.court); Y = Fa.contexte(D.ES, D.court); t = time.time(); P, G = De.sources(D, X, Y, 2018); P, GS = Po.preparer(D, X, P); an = np.array([int(j[:4]) for j in D.J]); i = X.ok & (an >= 2014) & (an <= 2018); L = []; K = {n: Po.Candidate(n, D, X, Y, P, GS, 2018) for n in Po.CANDIDATES}; pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print("sources", round(time.time() - t, 1), "s")
for n, k in K.items():
    for r in (150, 250, 400):
        g, dt = k.marche_avant(r, detail=True); R = Me.resume(g[i], D.J[i]); L.append(dict(candidate=n, risque=r, **{c: R[c] for c in ("total", "t", "sharpe", "ecart", "jouees", "semaines", "mois", "pf", "part10", "baisse")}, ordres=dt["ordres"][i].mean(), nuit=dt["g_nuit"][i].sum(), t_frais_doubles=Me.T.t_hac(k.marche_avant(r, frais=2.0)[i]), echelle=np.mean(list(k.k[r].values()))))
print(pd.DataFrame(L).round(2).to_string(index=False))
for n in ("K1", "K2"): print(n, "poids (parts de risque)"); print(pd.DataFrame({a: dict(zip(K[n].src, K[n].W[a][0])) for a in K[n].annees}).round(2).loc[lambda d: d.max(axis=1) > 0].to_string())
print("temps", round(time.time() - t, 1), "s")
