"""Les quatre candidates : poids et taille recalcules chaque 1er janvier sur le seul passe, contrats entiers, nuit en MES si la part est trop petite pour un MNQ."""
import numpy as np
from numba import njit, prange
from scipy.optimize import nnls
import prix, familles as Fa, moteur as M
PREMIERE = 2014; TAU = .5; RETRAIT = .5; PLAFOND = .4; SEUIL = .6; RISQUES = (100, 150, 200, 250, 300, 400, 500); RATIO = prix.NOTIONNEL["NQ"] / prix.NOTIONNEL["ES"]
CONTINUATION = ("F1", "F2", "F3", "F4", "F5"); CANDIDATES = {"K1": tuple(Fa.NOMS), "K2": tuple(c for c in Fa.NOMS if c in Fa.JOUR or c == "M"), "K3": ("C", "M", "F12"), "K4": ("C",)}


@njit(cache=True, parallel=True)
def entiers(T, seuil):
    """Contrats entiers : on ne bouge que si la cible s'ecarte de plus de `seuil` contrat de la position."""
    S, K = T.shape; n = np.zeros((S, K), np.float32)
    for s in prange(S):
        a = 0.0
        for m in range(K):
            if abs(T[s, m] - a) > seuil: a = np.round(T[s, m])
            n[s, m] = a
    return n


@njit(cache=True)
def _nuit_entiers(T, seuil, ratio):
    """Contrats de nuit : en MNQ si la premiere cible jouable atteint le seuil en MNQ, sinon en MES. L'instrument ne change pas pendant la nuit."""
    S, K = T.shape; q = np.zeros((S, K), np.float32); e = np.zeros((S, K), np.float32)
    for s in range(S):
        a = 0.0; mode = 0
        for k in range(K):
            t = T[s, k]
            if mode == 0: mode = 1 if abs(t) > seuil else 2 if abs(t) * ratio > seuil else 0
            if mode == 1:
                if abs(t - a) > seuil: a = np.round(t)
                q[s, k] = a
            elif mode == 2:
                if abs(t * ratio - a) > seuil: a = np.round(t * ratio)
                e[s, k] = a
    return q, e


def poids(G, n):
    """Parts de risque. G : gains passes [seance, source], NaN si la source n'existait pas ; n : nombre de seances connues."""
    sd = np.nanstd(G, 0); sr = np.where(sd > 0, np.nanmean(G, 0) / np.where(sd > 0, sd, 1), 0.0); m = np.nan_to_num(sr * TAU ** 2 / (TAU ** 2 + 252 / np.maximum(n, 1))); Z = np.nan_to_num((G - np.nanmean(G, 0)) / np.where(sd > 0, sd, 1)); v = ~np.isnan(G); C = (Z.T @ Z) / np.maximum(v.T.astype(float) @ v, 1); np.fill_diagonal(C, 1.0); C = (1 - RETRAIT) * C + RETRAIT * np.eye(len(C)); L = np.linalg.cholesky(C); a, _ = nnls(L.T, np.linalg.solve(L, m))
    if a.sum() <= 0: return a
    p = a / a.sum()
    for _ in range(20):
        h = p > PLAFOND + 1e-12; b = ~h & (p > 0)
        if not h.any() or not b.any(): break
        x = (p[h] - PLAFOND).sum(); p[h] = PLAFOND; p[b] *= 1 + x / p[b].sum()
    return p


class Candidate:
    """Cibles [seance, minute] et [seance, heure de nuit] en MNQ pour un risque de 1 $ ; contrats entiers et gains a la demande."""
    def __init__(s, nom, D, X, Y, P, G, fin=None, sources=None):
        s.nom, s.D, s.X, s.Y = nom, D, X, Y; s.an = np.array([int(j[:4]) for j in D.J]); s.lev = M.levier(X); src = sources or CANDIDATES[nom]; s.src = src; S = len(s.an); s.annees = range(PREMIERE, (fin or s.an.max()) + 1); s.W = {}; s.jour = np.zeros((S, 390), np.float32); s.nuit = np.zeros((S, 16), np.float32); s.k = {}; s.P = P; s.G = G; s.frais = (None, None)
        for a in s.annees:
            av = X.ok & (s.an < a); H = np.column_stack([np.where((s.an >= PREMIERE) | (c != "M") | (nom not in ("K1", "K2")), G[c], np.nan) for c in src])[av]; n = (~np.isnan(H)).sum(0); sd = np.nanstd(H, 0); part = poids(H, n) if nom in ("K1", "K2") else np.full(len(src), 1 / len(src)); w = np.where(sd > 0, part / np.where(sd > 0, sd, 1), 0.0); s.W[a] = (part, w)
    def cibles(s, a, i):
        """Cible de l'annee a pour les seances i, avant mise a l'echelle."""
        j = np.zeros((len(i), 390), np.float32); q = np.zeros((len(i), 16), np.float32)
        for c, w in zip(s.src, s.W[a][1]):
            if w > 0:
                if c in Fa.NUIT: q += w * s.P[c][i]
                else: j += w * s.P[c][i]
        l = s.lev[i][:, None].astype(np.float32); return j * l, q * l
    def jouer(s, j, q, i, k, frais=1.0, retard=0, detail=False, seuil=SEUIL):
        """Gain net des seances i pour une cible multipliee par k."""
        D = s.D; n = entiers(j * np.float32(k), seuil); a, b = _nuit_entiers(q * np.float32(k), seuil, RATIO)
        if retard: n = np.hstack([np.zeros((len(n), retard), n.dtype), n[:, :-retard]])
        f = M.FRAIS; fn = M.FRAIS_NUIT; g1, o1 = M._gains(n, M.executions(D.NQ)[i], M.dollars(D.NQ)[i], f["NQ"] * frais); g2, o2 = nuits(D.NQ, a, i, fn["NQ"] * frais); g3, o3 = nuits(D.ES, b, i, fn["ES"] * frais); g = g1 + g2 + g3
        return (g, dict(jour=n, nuit=a, nuit_es=b, ordres=o1 + o2 + o3, g_jour=g1, g_nuit=g2 + g3)) if detail else g
    def regler(s, risque):
        """Echelle de chaque annee : l'ecart-type du gain par seance, sur le passe, vaut `risque`."""
        if risque in s.k: return s.k[risque]
        r = {}
        for a in s.annees:
            i = np.flatnonzero(s.X.ok & (s.an < a)); j, q = s.cibles(a, i); lo, hi = 0.0, 50.0 * risque
            if not (np.abs(j).max() > 0 or np.abs(q).max() > 0): r[a] = 0.0; continue
            for _ in range(22):
                k = (lo + hi) / 2; lo, hi = (k, hi) if s.jouer(j, q, i, k).std() < risque else (lo, k)
            r[a] = (lo + hi) / 2
        s.k[risque] = r; return r
    def marche_avant(s, risque, **k):
        """Gains de chaque annee avec les poids et l'echelle connus au 1er janvier."""
        g = np.zeros(len(s.an)); E = s.regler(risque); dt = {}
        for a in s.annees:
            i = np.flatnonzero(s.X.ok & (s.an == a)); j, q = s.cibles(a, i); r = s.jouer(j, q, i, E[a], **k)
            if k.get("detail"):
                g[i] = r[0]
                for c, v in r[1].items(): dt.setdefault(c, np.zeros((len(s.an), *v.shape[1:]), v.dtype))[i] = v
            else: g[i] = r
        return (g, dt) if k.get("detail") else g


def nuits(m, n, i, frais):
    no = m.no[i]; v = m.nuit[i]; d = np.where(v, prix.NOTIONNEL[m.nom] / np.where(v, no[:, 0], 1), 0.0); return M._gains(np.where(v[:, None], n, 0).astype(np.float32), np.where(v[:, None], no, 0.0), d, frais)


def preparer(D, X, P):
    """Ajoute la continuation (moyenne de F1 a F5) et rend le gain ajuste a la volatilite de chaque source."""
    P = dict(P); P["C"] = np.mean([P[c] for c in CONTINUATION], 0).astype(np.float32); l = M.levier(X)[:, None].astype(np.float32); return P, {c: (M.gains_nuit if c in Fa.NUIT else M.gains)(X.m, p * l)[0] for c, p in P.items()}
