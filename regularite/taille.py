"""Taille selon l'etat du compte : mathematique pure, aucun prix. Pour chaque solde et chaque plancher, le risque de la seance qui donne le plus de chances d'atteindre l'objectif avant le delai, en supposant un Sharpe de 1.
Seances normales independantes ; objectif le soir, ou 50 $ de plus en seance ; plancher = plus haut du soir - perte, bloque a `blocage`."""
from math import erf, exp, sqrt
import numpy as np
from numba import njit, prange
PAS = 50.0; SHARPE = 1.0
PROFILS = {"Prudent": dict(risques=(150,), stop=500.0, delai=None), "Équilibré": dict(risques=(100, 150, 200, 250, 300), stop=750.0, delai=126), "Agressif": dict(risques=(150, 200, 250, 300, 400, 500), stop=1000.0, delai=63)}


@njit(cache=True)
def _phi(x): return 0.5 * (1 + erf(x / 1.4142135623730951))


@njit(cache=True)
def _transition(b, h, s, mu, NB, perte, blocage, obj):
    """Probabilites de finir la seance a chaque solde sans toucher ni plancher ni cible (pont brownien), de perdre, de gagner."""
    pl = min(h - perte, blocage); p = np.zeros(NB); perdu = 0.0; gagne = 0.0; cib = obj + 50.0
    for i in range(NB):
        x = -perte + i * PAS; q = _phi((x + PAS / 2 - b - mu) / s) - _phi((x - PAS / 2 - b - mu) / s)
        if x <= pl: perdu += q; continue
        tb = exp(-2 * (b - pl) * (x - pl) / s ** 2); th = exp(-2 * (cib - b) * (cib - x) / s ** 2) if x < cib else 1.0
        if x >= obj: gagne += q * (1 - tb); perdu += q * tb; continue
        perdu += q * tb; gagne += q * (1 - tb) * th; p[i] = q * (1 - tb) * (1 - th)
    bas = _phi((-perte - PAS / 2 - b - mu) / s); haut = 1 - _phi((-perte + (NB - 1) * PAS + PAS / 2 - b - mu) / s); return p, perdu + bas, gagne + haut


@njit(cache=True, parallel=True)
def _optimum(sharpe, T, risques, perte, blocage, obj):
    NB = int(round((obj + perte) / PAS)) + 1; NH = int(round((min(perte + blocage, obj)) / PAS)) + 1; V = np.zeros((NH, NB)); pol = np.zeros((NH, NB), np.int16); R = len(risques)
    for t in range(T):
        W = np.zeros((NH, NB))
        for k in prange(NH):
            ih = np.int64(k); h = ih * PAS; pl = min(h - perte, blocage)
            for ib in range(NB):
                b = -perte + ib * PAS
                if b <= pl or b >= obj or (b > h and ih < NH - 1): continue
                mieux = -1.0; quoi = 0
                for r in range(R):
                    s = risques[r]; p, _, v = _transition(b, h, s, sharpe / sqrt(252.0) * s, NB, perte, blocage, obj)
                    for i in range(NB):
                        if p[i] > 0: x = -perte + i * PAS; j = ih if x <= h else np.int64(min(NH - 1, np.int64(np.round(x / PAS)))); v += p[i] * V[j, i]
                    if v > mieux + 1e-9: mieux = v; quoi = r
                W[ih, ib] = mieux; pol[ih, ib] = quoi
        V = W
    return V[0, int(round(perte / PAS))], pol


_C = {}
def politique(profil, perte=2500.0, blocage=100.0, objectif=3000.0):
    """Table [plus haut du soir / 50, (solde + perte) / 50] -> rang du risque. Prudent : un seul risque."""
    p = PROFILS[profil]; c = (profil, perte, blocage, objectif)
    if c not in _C: _C[c] = np.zeros((1, 1), np.int16) if p["delai"] is None else _optimum(SHARPE, p["delai"], np.array(p["risques"], float), perte, min(blocage, objectif), objectif)[1]
    return _C[c]
