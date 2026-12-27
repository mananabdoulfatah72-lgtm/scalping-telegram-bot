"""Le modele enrichi (M2) : les 21 mesures de M, plus la position des cinq familles de continuation, plus la tendance de 10, 20 et 40 seances, plus le croisement des deux.
Meme apprentissage que M : NQ et ES ensemble, seul le passe, reappris chaque 1er janvier. Le croisement suit une explication publiee (Baltussen et al. 2021) : le prolongement en seance est plus fort quand les teneurs de marche ont un gamma negatif, ce qui arrive surtout apres une baisse."""
import os
import numpy as np, xgboost as xgb
import familles as Fa, moteur as M, modele as Mo
DM, PREMIERE, COUPURE = Mo.DM, Mo.PREMIERE, Mo.COUPURE; CONT = ("F1", "F2", "F3", "F4", "F5"); TENDANCES = (10, 20, 40)
GROUPES = {"base": [*range(21)], "familles": [*range(21, 26)], "croisement": [*range(26, 31)], "tendance": [31, 32, 33]}


def rendements_soir(X):
    """Rendement de cloture a cloture des seances completes (de l'ouverture a la cloture si le contrat change), cumule ; rang de la premiere seance complete a partir de chaque seance."""
    m = X.m; r = np.flatnonzero(m.complete)
    with np.errstate(invalid="ignore", divide="ignore"): lr = np.where(X.prec >= 0, np.log(m.c[:, -1] / X.pc), np.log(m.c[:, -1] / m.o[:, 0]))
    return np.cumsum(lr[r]), np.searchsorted(r, np.arange(len(m.complete)))


def tendance(X):
    """Mouvement des 10, 20 et 40 seances precedentes, en volatilites attendues ; et part des trois fenetres qui baissent."""
    C, k = rendements_soir(X); T = np.column_stack([np.where(k > j, C[np.maximum(k - 1, 0)] - C[np.maximum(k - 1 - j, 0)], np.nan) / (X.s20 * np.sqrt(j)) for j in TENDANCES]); return T, np.where(np.isnan(T).all(1), 0.0, np.nansum(T < 0, 1) / np.maximum((~np.isnan(T)).sum(1), 1))


def mesures(D, X, P=None):
    """34 mesures par decision. P : positions des familles deja calculees (sinon refaites sur le marche demande)."""
    T, b = tendance(X); p = [(P[c] if P is not None else M.famille(c, D, X)[0])[:, DM + 1] for c in CONT]; n = len(DM)
    return np.concatenate([Mo.mesures(D, X), np.stack(p + [x * b[:, None] for x in p] + [np.repeat(T[:, j:j + 1], n, 1) for j in range(3)], 2)], 2).astype(np.float32)


def cible(X, h):
    """Mouvement de l'ouverture suivante a h minutes plus tard (h = 390 : jusqu'a 16 h), en volatilites attendues."""
    p = M.executions(X.m); a = DM + 1; z = np.minimum(a + h, 390)
    with np.errstate(invalid="ignore", divide="ignore"): return np.clip(np.log(p[:, z] / p[:, a]) / (X.s20[:, None] * np.sqrt((z - a) / 390)), -4, 4)


def previsions(an, X, Y, FX, FY, fin, horizons=(60, 390), graines=(1,), colonnes=None, ridge=True, arbres=True, marches=("NQ", "ES"), nb=200, fils=None, **reglages):
    """Prevision par seance et decision, en ecarts-types d'apprentissage. Avant PREMIERE : valeurs d'apprentissage du premier modele, utiles seulement pour mesurer un risque."""
    c = slice(None) if colonnes is None else list(colonnes); A_, B_ = FX[:, :, c], FY[:, :, c]; nf = A_.shape[2]; n = len(DM); Z = np.full((len(an), n), np.nan); f0 = Mo.ARBRES | reglages | dict(nthread=fils or Mo.FILS)
    for a in range(PREMIERE, fin + 1):
        passe = np.flatnonzero(an < a)[-COUPURE:].min(); av = np.arange(len(an)) < passe; e = [(np.flatnonzero(X.ok & av), A_, X), (np.flatnonzero(Y.ok & av), B_, Y)]; e = [v for v, m in zip(e, ("NQ", "ES")) if m in marches]; A = np.concatenate([F[i].reshape(-1, nf) for i, F, _ in e]); q = np.flatnonzero(X.ok & ((an == a) if a > PREMIERE else (an <= a))); B = A_[q].reshape(-1, nf); s1 = s2 = 0.0; d = None
        for h in horizons:
            y = np.concatenate([cible(Q, h)[i].ravel() for i, _, Q in e])
            if ridge: f = Mo._ridge(A, y); u = f(A); s1 = s1 + u / u.std(); s2 = s2 + f(B) / u.std()
            if arbres:
                d = xgb.QuantileDMatrix(A, y, nthread=f0["nthread"], max_bin=f0.get("max_bin", 256)); u = v = 0.0
                for g in graines: b = xgb.train(f0 | dict(seed=g), d, nb); u = u + b.inplace_predict(A) / len(graines); v = v + b.inplace_predict(B) / len(graines)
                s1 = s1 + u / u.std(); s2 = s2 + v / u.std()
        Z[q] = (s2 / s1.std()).reshape(-1, n)
    return Z


def positions(X, Z, echelle=1.5, seuil=.2):
    V = np.clip(np.nan_to_num(Z) / echelle, -1, 1); C = np.zeros_like(V); a = np.zeros(len(V))
    for k in range(V.shape[1]): a = np.where(np.abs(V[:, k] - a) > seuil, V[:, k], a); C[:, k] = a
    return Fa.tenir(C * X.ok[:, None], DM, len(V))
