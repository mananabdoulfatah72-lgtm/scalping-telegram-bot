"""Challenge 50K EOD lance le 28 septembre 2026, suite : les strategies de la machine de veille qui ne lisent que les prix du NQ. Lecture CH-DEPART-USINE, a part : gain du soir seulement, le plancher n'est pas verifie a la minute.
Usage : python labo/challenge_depart_veille.py <dossier prepare par recherche_supertrend/preparer.sh> <dossier contenant flux/ et scalping/, tires de la branche claude/optimistic-ptolemy-xs24ra>. Aucun envoi, aucun reseau, aucun ordre."""
import sys, types
from pathlib import Path
import numpy as np, pandas as pd
W, V = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(); R = Path(__file__).parent / "resultats"; sys.path = [x for x in sys.path if Path(x or ".").resolve() != Path(__file__).resolve().parent]
sys.modules["requests"] = types.ModuleType("requests"); sys.path[:0] = [str(V / "flux"), str(V / "scalping")]; import veille as Ve
d = Ve.SD.minutes("NQ", chemin=W / "nq.csv.gz", debut="2025-06-01"); jours = pd.DatetimeIndex(d["jours"].astype("datetime64[D]")).strftime("%Y-%m-%d"); h = Ve.H.toutes(d)
M = pd.DataFrame({"Cassure ratee (S2b)": Ve.s2b(d), "Achat 13 h 30 en haut du range (radar)": Ve.r1(d), "Achat 13 h au-dessus de la veille (radar)": Ve.r2(d), "Cassure des 5 premieres minutes (H1)": h["H1"][0], "Cassure de la veille (H5)": h["H5"][0], "Supertrend 10-3 (H12)": h["H12"][0], "Pivots R1/S1 (F3)": Ve.F.toutes(d)["F3"][0]}, index=jours)
m = d["complete"] & (M.index >= "2026-09-28") & (M.index <= "2026-12-23"); b = []
for c in M:
    g = np.nan_to_num(M[c].to_numpy(float)[m]); g = np.where(g != 0, (g + 3) * d["o"][m, 0] / float(d["pref"]) - 3, 0); s = haut = 0.0; issue, j = "en cours", M.index[m][-1]      # du prix de reference au prix du jour
    for x, k in zip(g, M.index[m]):
        s += x
        if s >= 3000 or s <= min(haut - 2500, 100): issue, j = "reussi" if s >= 3000 else "perdu", k; break
        haut = max(haut, s)
    b.append(dict(strategie=c, seances=int(m.sum()), seances_avec_trade=int((g != 0).sum()), issue_au_soir=issue, date=j, solde=50000 + s, sans_regles=50000 + g.sum()))
T = pd.DataFrame(b); T.round(1).to_csv(R / "challenge_depart_veille.csv", index=False); print(T.round(0).to_string())
