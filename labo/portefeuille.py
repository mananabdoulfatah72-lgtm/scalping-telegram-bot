"""Phase 10 : ponderations jugees en avance chronologique, contributions au risque et pertes simultanees. Usage : python labo/portefeuille.py"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import rdensite as RD, stats as S
VERSION = "1.0"


def poids(X, methode):
    """X : passe seulement [seance, serie]. Poids positifs de somme 1."""
    from scipy.optimize import minimize
    from sklearn.covariance import ledoit_wolf
    K = X.shape[1]; e = np.ones(K) / K; V = ledoit_wolf(X)[0]; sd = np.sqrt(np.diag(V)); c = dict(type="eq", fun=lambda w: w.sum() - 1); b = [(0, 1)] * K
    if methode == "parts egales": return e
    if methode == "volatilite inverse": return 1 / sd / (1 / sd).sum()
    if methode == "variance minimale": return minimize(lambda w: w @ V @ w * 100, e, jac=lambda w: 200 * V @ w, bounds=b, constraints=c, method="SLSQP").x
    if methode == "contributions egales":
        w = minimize(lambda y: .5 * y @ V @ y / V.mean() - np.log(y).sum() / K, 1 / sd / (1 / sd).sum(), jac=lambda y: V @ y / V.mean() - 1 / y / K, bounds=[(1e-6, None)] * K, method="L-BFGS-B", options=dict(ftol=1e-13, gtol=1e-9)).x; return w / w.sum()
    if methode == "perte extreme minimale":
        import cvxpy as cp
        w, a, z = cp.Variable(K, nonneg=True), cp.Variable(), cp.Variable(len(X), nonneg=True); cp.Problem(cp.Minimize(a + cp.sum(z) / (.05 * len(X))), [z >= -X @ w - a, cp.sum(w) == 1]).solve(solver=cp.CLARABEL); return np.maximum(w.value, 0) / np.maximum(w.value, 0).sum()
    if methode == "Sharpe retreci": m = X.mean(0) / sd; m = (.5 * m + .5 * m.mean()) * sd; return minimize(lambda w: -(w @ m) / np.sqrt(w @ V @ w), e, bounds=b, constraints=c, method="SLSQP").x


METHODES = ("parts egales", "volatilite inverse", "variance minimale", "contributions egales", "perte extreme minimale", "Sharpe retreci")


def avance(X, methode, fen=500, pas=63):
    W = np.full(X.shape, np.nan)
    for a in range(fen, len(X), pas): W[a:a + pas] = poids(X[a - fen:a], methode)
    return (W * X).sum(1)[fen:], W[fen:]


def contributions(X, w):
    """Part de chaque serie dans la perte moyenne des 5 % pires jours du portefeuille. Somme = 1."""
    p = X @ w; k = np.argsort(p)[:max(1, int(.05 * len(p)))]; return (X[k] * w).sum(0) / p[k].sum()


def pertes_simultanees(X, q=.05):
    """P(serie j dans ses 5 % pires jours | serie i dans les siens). 5 % si independantes."""
    b = X <= np.quantile(X, q, 0); return (b[:, :, None] & b[:, None, :]).sum(0) / b.sum(0)[:, None]


def ecart_sharpe(a, b, B=4999, bloc=20, graine=1):
    """p unilateral de Sharpe(a) > Sharpe(b), blocs apparies, recentre."""
    f = lambda z: z.mean(-1) / z.std(-1); i = RD.indices(len(a), B, bloc, graine); d = f(a) - f(b); z = f(a[i]) - f(b[i]); return d * np.sqrt(252), float((1 + (z - z.mean() >= d).sum()) / (B + 1))


if __name__ == "__main__":
    import series
    x = series.toutes(); k = [c for c in x if c.startswith("Tendance ") and "7" not in c] + ["C inverse"]; x = x[k].dropna(); X, J = x.to_numpy(), x.index.to_numpy(); R = Path(__file__).parent / "resultats"; l = []; g = {m: avance(X, m) for m in METHODES}; J2 = J[500:]; av = J2 <= "2022-12-31"; sh = lambda z: z.mean() / z.std() * np.sqrt(252); es = lambda z: np.sort(z)[:int(.05 * len(z))].mean()
    for m in METHODES: z, w = g[m]; d, p = ecart_sharpe(z[av], g["parts egales"][0][av]) if m != METHODES[0] else (0, np.nan); l.append(dict(methode=m, seances=int(av.sum()), sharpe=sh(z[av]), ecart_sharpe=d, p=p, ecart_type=z[av].std(), perte_moyenne_5pc=es(z[av]), rotation_par_an=np.abs(np.diff(w, axis=0)).sum() / len(w) * 252, sharpe_2023=sh(z[~av]), perte_5pc_2023=es(z[~av])))
    d = pd.DataFrame(l); d.loc[1:, "p_holm"] = S.holm(d.p[1:]); d.round(4).to_csv(R / "phase10_ponderations.csv", index=False); pd.set_option("display.width", 230); pd.set_option("display.max_columns", 30); print(d.round(3).to_string())
    a = x[x.index <= "2022-12-31"].to_numpy(); c = pd.DataFrame(np.corrcoef(a.T), k, k); q = pd.DataFrame(pertes_simultanees(a), k, k); e = pd.DataFrame(dict(contribution_pertes=contributions(a, np.ones(len(k)) / len(k)), sharpe_seul=[sh(v) for v in a.T], sharpe_sans=[sh(np.delete(a, i, 1).mean(1)) for i in range(len(k))]), k)
    c.round(3).to_csv(R / "phase10_correlations.csv"); q.round(3).to_csv(R / "phase10_pertes_simultanees.csv"); e.round(4).to_csv(R / "phase10_contributions.csv"); print(e.round(3)); print(c.round(2).to_string()); print(q.round(2).to_string()); print("panier sharpe", sh(a.mean(1)))
