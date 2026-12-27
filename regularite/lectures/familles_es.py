"""F1 a F11 refaites sur l'ES (protocole, point 5) : preuve en plus ou en moins, jamais une selection. Position moyenne des variantes, taille ajustee a la volatilite, frais compris."""
import chemins
import os, sys, json; sys.path.insert(0, os.environ["REG"]); os.chdir(os.environ["REG"])
import numpy as np, pandas as pd, prix, familles as Fa, moteur as M, mesures as Me, chaine as Ch
D = prix.lire(); X, Y = Fa.contexte(D.NQ, D.court), Fa.contexte(D.ES, D.court); an = np.array([int(j[:4]) for j in D.J]); L = []
for c in [f"F{k}" for k in range(1, 12)]:
    for nom, x in (("NQ", X), ("ES", Y)):
        p = M.famille(c, D, x)[0] * M.levier(x)[:, None]; g = M.gains(x.m if hasattr(x, "m") else getattr(D, nom), p.astype(np.float32))[0]
        for per, (a, b) in {"2011-2026": (2011, 2026), "2014-2026": (2014, 2026), **Ch.PERIODES}.items(): i = x.ok & (an >= a) & (an <= b); L.append(dict(famille=c, nom=Fa.NOMS[c], marche=nom, periode=per, seances=int(i.sum()), t=float(Me.T.t_hac(g[i])), sharpe=float(g[i].mean() / g[i].std() * 252 ** .5)))
d = pd.DataFrame(L); print(d.pivot(index="famille", columns=["marche", "periode"], values="t").round(2).loc[[f"F{k}" for k in range(1, 12)]].to_string()); json.dump(L, open("resultats/lectures_familles_es.json", "w"), ensure_ascii=False, indent=1)
