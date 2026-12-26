"""Phase 4 : taux d'erreur du moteur statistique sur des mondes simules. Usage : python labo/phase4.py"""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import stats as S
R = Path(__file__).parent / "resultats"; N = 2000


def monde(r, n, k=1, commun=0.0):
    """Gains quotidiens sans avantage : volatilite variable (GARCH), queues epaisses (Student 5), dependance entre colonnes."""
    e = r.standard_t(5, (n + 200, k)) / np.sqrt(5 / 3); f = r.standard_t(5, (n + 200, 1)) / np.sqrt(5 / 3); e = np.sqrt(commun) * f + np.sqrt(1 - commun) * e; v = np.ones(k); x = np.empty_like(e)
    for t in range(n + 200): x[t] = np.sqrt(v) * e[t]; v = .02 + .1 * x[t] ** 2 + .88 * v
    return x[200:]


def lot(a):
    g, quoi = a; r = np.random.default_rng(1000 + g); o = []
    for i in range(N // 40):
        if quoi .startswith("moyenne"):
            x = monde(r, int(quoi[8:]))[:, 0]; o.append((S.p_hac(x) < .05, (S.p_blocs(x, 399, graine=i + 1) if len(x) >= 500 else S.p_signes(x, 799, i + 1)) < .05))
        elif quoi == "puissance": n = S.seances_necessaires(1); x = monde(r, n)[:, 0]; x = x + 1 / np.sqrt(252); o.append((S.p_hac(x) < .05, S.p_blocs(x, 399, graine=i + 1) < .05))
        elif quoi == "famille":
            x = monde(r, 750, 20, .4); t, p = S.max_t(x, 399, graine=i + 1); o.append((p.min() < .05, S.holm([S.p_hac(x[:, k]) for k in range(20)]).min() < .05))
        elif quoi in ("information", "information_vraie"):
            n, b = 1000, 8; v = np.exp(monde(r, n)[:, :1] * .3); y = v * r.standard_t(5, (n, b)); s = np.repeat(np.arange(n), b); X0 = r.normal(size=(n * b, 3)); X1 = r.normal(size=(n * b, 3)) * np.repeat(v, b, 0); y = y.ravel() + .05 * X0[:, 0]
            if quoi == "information_vraie": y = y + .06 * X1[:, 0]
            z = S.information(y, X0, X1, s)[0]; o.append((z["p"] < .05, z["r2"] > 0))
    return quoi, o


if __name__ == "__main__":
    Q = {"moyenne_60": ("HAC", "signes"), "moyenne_130": ("HAC", "signes"), "moyenne_250": ("HAC", "signes"), "moyenne_500": ("HAC", "bootstrap de blocs"), "moyenne_1000": ("HAC", "bootstrap de blocs"), "famille": ("max-T", "Holm"), "information": ("Clark-West", "R2 positif"), "puissance": ("HAC", "bootstrap de blocs"), "information_vraie": ("Clark-West", "R2 positif")}; b = {}
    with ProcessPoolExecutor(4) as p:
        for q, o in p.map(lot, [(g, q) for q in Q for g in range(40)]): b.setdefault(q, []).extend(o)
    l = [dict(essai=q, test=n, taux=float(np.mean([x[i] for x in b[q]])), mondes=len(b[q])) for q in Q for i, n in enumerate(Q[q])]; d = pd.DataFrame(l); d["marge_95"] = 1.96 * np.sqrt(d.taux * (1 - d.taux) / d.mondes)
    d.round(4).to_csv(R / "phase4_calibration.csv", index=False); print(d.round(4).to_string()); print({s: S.seances_necessaires(s) for s in (1, 2, 3)})
