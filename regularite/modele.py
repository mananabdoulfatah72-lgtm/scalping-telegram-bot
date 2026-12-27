"""Le modele appris (M) : 21 mesures du marche traite, deux horizons, moyenne d'une regression ridge et d'un XGBoost. Reappris chaque 1er janvier sur le seul passe (NQ et ES ensemble). Aucun reglage n'est cherche."""
import os
import numpy as np, xgboost as xgb
import familles as Fa, moteur as M
DM = np.arange(30, 346, 15); PREMIERE = 2014; COUPURE = 5; LAMBDA = .1; FILS = int(os.environ.get("FILS", "4"))
ARBRES = dict(max_depth=3, eta=.05, subsample=.5, colsample_bytree=.5, min_child_weight=500, tree_method="hist", objective="reg:squarederror", seed=1, verbosity=0)
MESURES = ["depuis l'ouverture", "depuis la veille", "5 min", "15 min", "30 min", "60 min", "120 min", "ecart d'ouverture", "distance au VWAP", "place dans le jour", "place dans la veille", "amplitude", "volume du jour", "volume 15 min", "veille", "5 seances", "20 seances", "volatilite 5/60", "rectitude", "heure", "jour"]


def mesures(D, X):
    """[seance, decision, mesure] : connues a la cloture de la minute de decision."""
    m, S, n = X.m, len(X.ok), len(DM); c = m.c[:, DM]; u = X.u[:, DM]; o = m.o[:, :1]; pc = X.pc[:, None]; h = lambda A: Fa.habituel(A, m.complete); r = np.flatnonzero(m.complete); F = np.full((S, n, 21), np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        F[:, :, 0] = (c / o - 1) / u; F[:, :, 1] = (c / pc - 1) / u
        for k, L in enumerate((5, 15, 30, 60, 120)): A = Fa._mouvement(X, L, DM); F[:, :, 2 + k] = A / h(A)
        F[:, :, 7] = (o / pc - 1) / X.s20[:, None]; F[:, :, 8] = (c / X.vw[:, DM] - 1) / u; hi, lo = np.maximum.accumulate(m.h, 1)[:, DM], np.minimum.accumulate(m.l, 1)[:, DM]; F[:, :, 9] = (c - lo) / (hi - lo) - .5
        H, L = Fa._extremes(m.h, m.l, X.prec, 1); F[:, :, 10] = np.clip((c - L[:, None]) / (H - L)[:, None] - .5, -2, 2); A = (hi - lo) / o; F[:, :, 11] = A / h(A); cv = np.cumsum(m.v, 1); A = cv[:, DM]; F[:, :, 12] = A / h(A); A = cv[:, DM] - cv[:, DM - 15]; F[:, :, 13] = A / h(A)
        lr = np.where(X.prec >= 0, np.log(m.c[:, -1] / X.pc), np.log(m.c[:, -1] / m.o[:, 0])); z = np.r_[0, np.cumsum(lr[r])]; k = np.searchsorted(r, np.arange(S)); se = np.r_[np.nan, np.log(m.c[r, -1] / m.o[r, 0])]
        F[:, :, 14] = (se[k] / X.s20)[:, None]
        for j, q in ((15, 5), (16, 20)): F[:, :, j] = (np.where(k >= q, z[k] - z[np.maximum(k - q, 0)], np.nan) / (X.s20 * np.sqrt(q)))[:, None]
        F[:, :, 17] = (X.s5 / X.s60)[:, None]; b = np.abs(np.diff(np.log(np.hstack([o, X.C5])), axis=1)).cumsum(1); F[:, :, 18] = np.abs(np.log(c / o)) / b[:, (DM + 1) // 5 - 1]
    F[:, :, 19] = DM / 390; F[:, :, 20] = np.array([np.datetime64(j).astype("datetime64[D]").astype(int) for j in D.J])[:, None] % 7; return F.astype(np.float32)


def cibles(X):
    """Mouvement de l'ouverture suivante a 60 minutes plus tard, et jusqu'a 16 h, en volatilites attendues."""
    p = M.executions(X.m); a = DM + 1; f = np.minimum(a + 60, 390); g = np.full(len(DM), 390)
    with np.errstate(invalid="ignore", divide="ignore"): return [np.clip(np.log(p[:, z] / p[:, a]) / (X.s20[:, None] * np.sqrt((z - a) / 390)), -4, 4) for z in (f, g)]


def _ridge(A, y):
    mu, sd = np.nanmean(A, 0), np.nanstd(A, 0) + 1e-9; Z = np.nan_to_num((A - mu) / sd).astype(np.float64); b = np.linalg.solve(Z.T @ Z + LAMBDA * len(Z) * np.eye(Z.shape[1]), Z.T @ (y - y.mean())); a = y.mean()
    return lambda B: a + np.nan_to_num((B - mu) / sd).astype(np.float64) @ b


def _arbres(A, y, dA):
    m = xgb.train(ARBRES | dict(nthread=FILS), xgb.QuantileDMatrix(A, y, ref=None, nthread=FILS), 200); return lambda B: m.inplace_predict(B)


def previsions(D, X, Y, fin=None):
    """Prevision par seance et decision, en ecarts-types d'apprentissage. Avant PREMIERE : previsions d'apprentissage du premier modele, utiles seulement pour mesurer un risque."""
    an = np.array([int(j[:4]) for j in D.J]); FX, FY = mesures(D, X), mesures(D, Y); TX, TY = cibles(X), cibles(Y); Z = np.full((len(an), len(DM)), np.nan); gx, gy = X.ok, Y.ok; n = len(DM)
    for a in range(PREMIERE, (fin or an.max()) + 1):
        passe = np.flatnonzero(an < a)[-COUPURE:].min(); av = np.arange(len(an)) < passe; ex, ey = np.flatnonzero(gx & av), np.flatnonzero(gy & av); A = np.concatenate([FX[ex].reshape(-1, 21), FY[ey].reshape(-1, 21)]); q = np.flatnonzero(gx & (an == a) if a > PREMIERE else gx & (an <= a)); B = FX[q].reshape(-1, 21); s1 = 0.0; s2 = 0.0
        for tx, ty in zip(TX, TY):
            y = np.concatenate([tx[ex].ravel(), ty[ey].ravel()])
            for f in (_ridge(A, y), _arbres(A, y, None)): e = f(A); sd = e.std(); s1 = s1 + e / sd; s2 = s2 + f(B) / sd
        Z[q] = (s2 / s1.std()).reshape(-1, n)
    return Z


def positions(X, Z):
    """Position = prevision / 1,5, bornee ; elle ne change que si l'ecart depasse 0,2."""
    V = np.clip(np.nan_to_num(Z) / 1.5, -1, 1); C = np.zeros_like(V); a = np.zeros(len(V))
    for k in range(V.shape[1]): a = np.where(np.abs(V[:, k] - a) > .2, V[:, k], a); C[:, k] = a
    return Fa.tenir(C * X.ok[:, None], DM, len(V))
