"""Strategies existantes, memes seances, memes tirages et meme regle que les candidates (regle de reference). Rien n'est modifie : lecture par le moteur de l'audit."""
import chemins
import os, sys, json; sys.path.insert(0, os.environ["AUD"]); os.chdir(os.environ["AUD"])
from base import *
import importlib.util as iu
spec = iu.spec_from_file_location("ch_reg", os.environ["REG"] + "/challenge.py"); sys.modules.pop("prix", None); sys.path.insert(0, os.environ["REG"]); Cp = iu.module_from_spec(spec); spec.loader.exec_module(Cp); import prix as PR; import familles as Fa
D = PR.lire(); assert (D.J == J).all(); X = Fa.contexte(D.NQ, D.court); an = np.array([int(j[:4]) for j in J]); i = np.flatnonzero(X.ok & (an >= 2014)); OUT = {}
t, inv = A.supertrend(S); L = {"Zone + C2 + Q1, 1 MNQ": jeu("Zone + C2 + Q1"), "Zone + C2 + Q1, 2 MNQ": jeu("Zone + C2 + Q1", n=2), "Zone + Q1, Supertrend en secours, 1 MNQ": jeu("Zone + Q1, Supertrend en secours"), "Zone + Q1, Supertrend en secours, 2 MNQ": jeu("Zone + Q1, Supertrend en secours", n=2), "Zone + Q1, C inverse en secours, 1 MNQ": jeu("Zone + Q1, C inverse en secours"), "Supertrend 10-3, 1 MNQ": F.Jeu(A.journees(S, t, limite=1000.0)), "C inverse, 1 MNQ": F.Jeu(A.journees(S, t[inv], limite=1000.0))}
for n, j in L.items():
    OUT[n] = {}
    for p, a in {"2014-2026": 2014, "2019-2026": 2019, "2023-2026": 2023}.items():
        k = i[an[i] >= a]; r = F.simuler(j, k[Cp.blocs(1, 10_000, 504, len(k), 20.0)], G); q = np.arange(len(k))[:, None] + np.arange(504); u = F.simuler(j, np.where(q < len(k), k[np.minimum(q, len(k) - 1)], -1), G); f = lambda r: dict(reussi_63=float(((r[:, 0] == F.REUSSI) & (r[:, 1] <= 63)).mean()), reussi_126=float(((r[:, 0] == F.REUSSI) & (r[:, 1] <= 126)).mean()), reussi_252=float(((r[:, 0] == F.REUSSI) & (r[:, 1] <= 252)).mean()), reussi=float((r[:, 0] == F.REUSSI).mean()), perdu=float((r[:, 0] == F.PERDU).mean()), delai_median=float(np.median(r[r[:, 0] == F.REUSSI, 1]))); OUT[n][p] = f(r); OUT[n][p]["reels"] = f(u); v = OUT[n][p]
        print(f"{n:42s} {p}: 3 mois {v['reussi_63']:.1%}  6 mois {v['reussi_126']:.1%}  1 an {v['reussi_252']:.1%}  fin {v['reussi']:.1%}  perdu {v['perdu']:.1%} | vrais departs 3 mois {v['reels']['reussi_63']:.1%} perdu {v['reels']['perdu']:.1%}", flush=True)
json.dump(OUT, open(os.environ["REG"] + "/resultats/challenge_reperes.json", "w"), ensure_ascii=False, indent=1)
