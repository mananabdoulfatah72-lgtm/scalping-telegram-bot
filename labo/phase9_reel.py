"""Phase 9, application : densite de R et mise de Kelly des benchmarks et des deux idees les moins mauvaises. Donnees consommees : illustration, pas validation."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import kelly as K, phase9 as P9, rdensite as RD, series, stats as S
R = Path(__file__).parent / "resultats"; ESS = {"Supertrend A": 224, "C inverse": 224, "Fin de mois ES": 12, "Tendance 7 marches": 12}
if __name__ == "__main__":
    x = series.toutes(); l, q, su = [], [], []; r = np.random.default_rng(1)
    for n, N in ESS.items():
        y = x[n].dropna(); s = RD.resume(y.to_numpy()); k1, kN = (K.surface(y.to_numpy(), P9.GRILLE, z) for z in (1, N)); pp = [k["posterieur"][0][2] for k in (k1, kN)]
        l.append(dict(serie=n, debut=y.index[0], fin=y.index[-1], seances=len(y), sans_trade=(y == 0).mean(), **{a: b[0] for a, b in s.items()}, moyenne_bas=s["moyenne"][1], moyenne_haut=s["moyenne"][2], pire_jour=y.min(), kelly_classique=K.classique(y), p_avantage_1_essai=pp[0], p_avantage_corrige=pp[1], mise_si_1_essai=k1["mise"][0], mise_retenue=kN["mise"][0], sharpe_degonfle=S.sharpe_degonfle(y, N)))
        su += [dict(serie=n, essais=z, mise=f, croissance_q05=a, croissance_q25=b, croissance_mediane=c, p_perte_20pc=d) for z, k in ((1, k1), (N, kN)) for f, a, b, c, d in zip(k["mises"][:, 0], k["q05"], k["q_choisi"], k["mediane"], k["p_perte_max"])]
        v = y.to_numpy(); u, cr = {m: [] for m in ("melange", "normale", "empirique")}, {m: [] for m in ("melange", "normale", "empirique")}
        for a in range(750, len(v), 125):
            z, f = v[:a], v[a:a + 125]; E = dict(melange=RD.Densite(z).tirer(8000, r), normale=r.normal(z.mean(), z.std(), 8000), empirique=z)
            for m in E: u[m].append(RD.pit(f, E[m], r)); cr[m].append(RD.crps(f, E[m]))
        for m in u: w = np.concatenate(u[m]); c = np.concatenate(cr[m]); d = c - np.concatenate(cr["normale"]); q.append(dict(serie=n, densite=m, seances=len(w), sous_1pc=(w < .01).mean(), sous_5pc=(w < .05).mean(), au_dessus_95pc=(w > .95).mean(), crps=c.mean(), t_contre_normale=S.t_hac(-d) if m != "normale" else 0))
    pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40)
    for n, d in (("phase9_series", l), ("phase9_densites", q), ("phase9_surface", su)): d = pd.DataFrame(d); d.round(5).to_csv(R / f"{n}.csv", index=False); print(d.round(4).to_string() if n != "phase9_surface" else "")
    y = x[["C inverse", "Tendance 7 marches"]].dropna().to_numpy(); g = np.array([(a, b) for a in np.linspace(0, .02, 9) for b in np.linspace(0, .04, 9)])
    for N in (1, 224): k = K.surface(y, g, N); print("surface jointe C inverse x tendance, essais", N, "mise", k["mise"], "croissance q25", round(float(k["q_choisi"].max()), 4), "P", [round(p[2], 3) for p in k["posterieur"]])
