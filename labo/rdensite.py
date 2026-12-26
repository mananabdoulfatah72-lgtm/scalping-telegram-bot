"""Densite quotidienne de R. R = gain net du jour / risque connu avant la seance (volatilite de seance des 20 jours precedents, pour la meme position).
Melange : masse des jours sans trade + corps empirique lisse + queues de Pareto generalisees."""
import numpy as np
from numba import njit
from scipy.stats import genpareto
VERSION = "1.0"


class Densite:
    def __init__(s, x, queue=.07):
        x = np.asarray(x, float); s.p0 = (x == 0).mean(); s.x = np.sort(x[x != 0]); n = len(s.x); s.q = queue; s.g, s.d = np.quantile(s.x, [queue, 1 - queue]); s.pg = s._gpd(s.g - s.x[s.x < s.g]); s.pd = s._gpd(s.x[s.x > s.d] - s.d)
        c = s.x[(s.x >= s.g) & (s.x <= s.d)]; s.corps = c; s.h = .5 * c.std() * len(c) ** -.2

    @staticmethod
    def _gpd(e):
        """Moments ponderes (PWM), stables sur petits echantillons ; xi borne a [-0,3 ; 0,45] : moyenne et variance finies."""
        e = np.sort(e); n = len(e); a0 = e.mean(); a1 = (e * (n - np.arange(1, n + 1) + .35) / n).mean(); xi = np.clip(2 - a0 / max(a0 - 2 * a1, 1e-9), -.3, .45); return xi, a0 * (1 - xi)

    def tirer(s, n, r):
        u = r.random(n); o = np.zeros(n); k = r.random(n) >= s.p0; v = r.random(n); c = r.choice(s.corps, n) + s.h * r.normal(size=n); o[k] = np.clip(c, s.g, s.d)[k]; i = k & (v < s.q); o[i] = s.g - genpareto.ppf(u[i], s.pg[0], scale=s.pg[1]); j = k & (v > 1 - s.q); o[j] = s.d + genpareto.ppf(u[j], s.pd[0], scale=s.pd[1]); return o


def pit(x, ech, r): e = np.sort(ech); a, b = np.searchsorted(e, x, "left"), np.searchsorted(e, x, "right"); return (a + r.random(len(x)) * (b - a)) / len(e)


def crps(x, ech): e = np.sort(ech); n = len(e); g = 2 * ((2 * np.arange(1, n + 1) - n - 1) * e).sum() / n ** 2; return np.array([np.abs(e - v).mean() for v in x]) - g / 2


@njit(cache=True)
def indices(n, B, bloc, graine):
    np.random.seed(graine); o = np.empty((B, n), np.int64)
    for b in range(B):
        i = 0
        while i < n:
            a = np.random.randint(n)
            for j in range(bloc):
                if i < n: o[b, i] = (a + j) % n; i += 1
    return o


def resume(x, B=500, bloc=20, graine=1):
    """Mesures et intervalles a 90 % par blocs de seances."""
    x = np.asarray(x, float); f = lambda z: np.stack([z.mean(-1), z.std(-1), (z < -1).mean(-1), np.quantile(z, .05, -1), np.sort(z, -1)[..., :max(1, int(.05 * z.shape[-1]))].mean(-1)], -1); a = f(x); b = f(x[indices(len(x), B, bloc, graine)]); return dict(zip(("moyenne", "ecart_type", "p_perte_1R", "quantile_5", "perte_moyenne_5pc"), zip(a, *np.quantile(b, [.05, .95], 0))))
