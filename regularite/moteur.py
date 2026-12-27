"""Gains d'une position : par minute en seance, par heure la nuit. Prix d'execution : ouverture de la minute qui suit la decision, cloture de 16 h pour la derniere sortie. Mouvements ramenes au prix d'aujourd'hui."""
import numpy as np
from numba import njit, prange
import prix
MIN = 390; FRAIS = {"NQ": 1.5, "ES": 2.25}; FRAIS_NUIT = {"NQ": 2.0, "ES": 3.5}      # $ par ordre et par micro : 1 $ de commission, 1 tick de glissement en seance, 2 la nuit


def executions(m): return np.hstack([m.o, m.c[:, -1:]])
def dollars(m): return prix.NOTIONNEL[m.nom] / m.o[:, 0]          # $ par point et par micro, au prix d'aujourd'hui


@njit(cache=True, parallel=True)
def _gains(pos, px, d, frais):
    S, K = pos.shape; g = np.zeros(S); ordres = np.zeros(S)
    for s in prange(S):
        a = 0.0; t = 0.0; n = 0.0
        for m in range(K):
            p = pos[s, m]
            if p != a: n += abs(p - a); a = p
            if p != 0: t += p * (px[s, m + 1] - px[s, m])
        n += abs(a); ordres[s] = n; g[s] = (t * d[s] if n > 0 else 0.0) - frais * n
    return g, ordres


def gains(m, pos, frais=None, retard=0):
    """Gain net et nombre d'ordres (en micros) par seance."""
    if retard: pos = np.hstack([np.zeros((len(pos), retard), pos.dtype), pos[:, :-retard]])
    return _gains(pos, executions(m), dollars(m), FRAIS[m.nom] if frais is None else frais)


def gains_nuit(m, pos, frais=None):
    d = prix.NOTIONNEL[m.nom] / m.no[:, 0]; return _gains(pos, np.where(m.nuit[:, None], m.no, 0.0), np.where(m.nuit, d, 0.0), FRAIS_NUIT[m.nom] if frais is None else frais)


def levier(X): return np.where(X.ok, np.clip(.01 / np.where(X.ok, X.s20, 1), .4, 2.5), 0.0)          # taille ajustee a la volatilite des 20 dernieres seances


def famille(cle, D, X, Y=None, m=None):
    """Position moyenne des variantes, et gain par seance de chaque variante (frais compris)."""
    tot = None; G = {}; m = m or X.m; import familles as Fa; nuit = cle in Fa.NUIT
    for n, p in Fa.variantes(cle, D, X, Y): G[n] = (gains_nuit if nuit else gains)(m, p)[0]; tot = p.astype(np.float64) if tot is None else tot + p
    return (tot / len(G)).astype(np.float32), G
