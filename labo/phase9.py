"""Phase 9 : couverture des intervalles et comportement de Kelly dans des mondes connus. Usage : python labo/phase9.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import kelly as K, rdensite as RD, phase4 as P4
R = Path(__file__).parent / "resultats"; N = 1000; GRILLE = np.r_[0, np.geomspace(.001, .3, 30)]


def monde_R(r, n, k=1):
    """Gains d'un monde sans avantage, divises par l'ecart-type des 20 seances precedentes : R tel que defini."""
    x = P4.monde(r, n + 20, k); c = np.cumsum(np.r_[np.zeros((1, k)), x ** 2], 0); return x[20:] / np.sqrt((c[20:-1] - c[:-21]) / 20)


def verite(): return np.concatenate([monde_R(np.random.default_rng(g), 1000, 500).T.ravel() for g in range(4)])


def bloc_essai(a):
    g, v, n, b = a; r = np.random.default_rng(90 + g); o = []
    for i in range(15): s = RD.resume(monde_R(r, n)[:, 0], 300, b, i + 1); o.append({k: s[k][1] <= v[k] <= s[k][2] for k in s})
    return (n, b), o


def lot(a):
    g, v, n = a; r = np.random.default_rng(500 + g); o = []
    for i in range((N if n == 1000 else 400) // 40):
        x = monde_R(r, n)[:, 0]; s = RD.resume(x, 300, graine=i + 1); l = {"couv_" + k: s[k][1] <= v[k] <= s[k][2] for k in v if k in s}
        z = x[RD.indices(n, 300, 20, i + 1)]; q = np.quantile(252 * np.log(np.maximum(1 + .02 * z, 1e-9)).mean(1), [.05, .95]); l["couv_croissance_2pc"] = q[0] <= v["croissance"] <= q[1]
        for nom, es, sh in (("sans avantage, 1 essai", 1, 0), ("sans avantage, meilleur de 20", 20, 0), ("Sharpe 1", 1, 1), ("Sharpe 2", 1, 2)):
            y = monde_R(r, n, es) if es > 1 else monde_R(r, n); y = y[:, y.mean(0).argmax()] + sh / np.sqrt(252); m = K.surface(y, GRILLE, es, B=200, graine=i + 1)["mise"][0]; k = min(K.classique(y), .3); gr = lambda f: 252 * np.log(np.maximum(1 + f * (v["grand"] + sh / np.sqrt(252)), 1e-9)).mean(); l |= {f"nulle|{nom}": m == 0, f"mise|{nom}": m, f"classique|{nom}": k, f"croissance|{nom}": gr(m), f"croissance_classique|{nom}": gr(k)}
        t = r.normal() * .5; y = monde_R(r, n)[:, 0] + t / np.sqrt(252); a, b, _ = K.posterieur(y); l["couv_avantage_posterieur"] = abs(t / np.sqrt(252) - a) <= 1.645 * b; o.append(l)
    return o


if __name__ == "__main__":
    x = verite(); s = np.sort(x); v = dict(moyenne=0.0, ecart_type=x.std(), p_perte_1R=(x < -1).mean(), quantile_5=np.quantile(x, .05), perte_moyenne_5pc=s[:len(s) // 20].mean(), croissance=252 * (np.log1p(.02 * x).mean() - .02 * x.mean()), grand=x[:200000] - x[:200000].mean()); T = []
    with ProcessPoolExecutor(4) as p:
        b = {}
        for k, o in p.map(bloc_essai, [(g, v, n, b) for n in (1000, 3000) for b in (5, 20, 60) for g in range(40)]): b.setdefault(k, []).extend(o)
        b = pd.DataFrame({k: pd.DataFrame(o).astype(float).mean() for k, o in b.items()}).T; b.index.names = ["seances", "bloc"]; b.round(4).to_csv(R / "phase9_blocs.csv"); print(b.round(3).to_string())
        for n in (1000, 3000): d = pd.DataFrame([z for l in p.map(lot, [(g, v, n) for g in range(40)]) for z in l]).astype(float).mean(); T.append(d.rename(n))
    d = pd.concat(T, axis=1); d.index.name = "mesure"; d.round(4).to_csv(R / "phase9_calibration.csv"); print(d.round(4).to_string())
