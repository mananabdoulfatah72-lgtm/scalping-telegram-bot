"""Moteur statistique. Unite de base : la seance. Aucun test n'est utilise ailleurs sans avoir passe phase4.py."""
import numpy as np
from numba import njit
from scipy.stats import norm
VERSION = "1.0"


def lag(n): return max(1, int(4 * (n / 100) ** (2 / 9)))


@njit(cache=True)
def _t(x, L):
    """t de Newey-West de la moyenne."""
    n = len(x); m = x.mean(); s = 0.0
    for i in range(n): s += (x[i] - m) ** 2
    for k in range(1, L + 1):
        g = 0.0
        for i in range(k, n): g += (x[i] - m) * (x[i - k] - m)
        s += 2 * (1 - k / (L + 1)) * g
    return m / np.sqrt(max(s, 1e-300)) * n


def t_hac(x, L=None): x = np.asarray(x, float); return _t(x, L or lag(len(x)))


def p_hac(x, L=None): return float(norm.sf(t_hac(x, L)))


@njit(cache=True)
def _tirages(X, B, bloc, L, graine):
    """t recentres de chaque colonne, memes blocs de seances pour toutes : la dependance entre hypotheses est gardee."""
    np.random.seed(graine); n, K = X.shape; r = np.empty((B, K)); ix = np.empty(n, np.int64)
    m = np.empty(K)
    for k in range(K): m[k] = X[:, k].mean()
    for b in range(B):
        i = 0
        while i < n:
            a = np.random.randint(n)
            for j in range(bloc):
                if i < n: ix[i] = (a + j) % n; i += 1
        for k in range(K): r[b, k] = _t(X[ix, k] - m[k], L)
    return r


def p_blocs(x, B=999, bloc=20, graine=1):
    """p unilateral (moyenne > 0), bootstrap de blocs studentise."""
    if len(x) < 500: raise ValueError("moins de 500 seances : trop de faux positifs (7,5 % mesures a 250), utiliser p_signes")
    x = np.ascontiguousarray(np.asarray(x, float)).reshape(-1, 1); L = lag(len(x)); r = _tirages(x, B, bloc, L, graine)[:, 0]; return float((1 + (r >= _t(x[:, 0], L)).sum()) / (B + 1))


def p_signes(x, B=1999, graine=1):
    """p unilateral pour petits echantillons : signe de chaque seance tire au hasard. Suppose des gains symetriques sans avantage."""
    x = np.asarray(x, float); x = x[x != 0]; e = np.random.default_rng(graine).choice([-1.0, 1.0], (B, len(x))); return float((1 + (e @ x >= x.sum()).sum()) / (B + 1))


def max_t(X, B=999, bloc=20, graine=1):
    """p corriges de toute la famille (Westfall-Young descendant). X : [seance, hypothese], unilateral."""
    X = np.ascontiguousarray(np.asarray(X, float)); L = lag(len(X)); t = np.array([_t(X[:, k].copy(), L) for k in range(X.shape[1])]); r = _tirages(X, B, bloc, L, graine); o = np.argsort(-t); p = np.empty(len(t)); q = 0.0
    m = np.maximum.accumulate(r[:, o[::-1]], axis=1)[:, ::-1]
    for i, k in enumerate(o): q = max(q, (1 + (m[:, i] >= t[k]).sum()) / (B + 1)); p[k] = q
    return t, p


def holm(p):
    p = np.asarray(p, float); o = np.argsort(p, kind="stable"); r = np.empty(len(p)); r[o] = np.minimum(1, np.maximum.accumulate((len(p) - np.arange(len(p))) * p[o])); return r


def bh(p):
    p = np.asarray(p, float); n = len(p); o = np.argsort(p); r = np.empty(n); r[o] = np.minimum(1, np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1]); return r


def plis(n, k=8, debut=.4, embargo=1):
    """Avance chronologique : apprendre sur tout le passe moins l'embargo, juger sur le bloc suivant. Unites : seances."""
    b = np.linspace(int(n * debut), n, k + 1).astype(int); return [(np.arange(0, a - embargo), np.arange(a, z)) for a, z in zip(b[:-1], b[1:])]


def _ridge(X, y, lam):
    m, s = X.mean(0), X.std(0); s = np.where(s < 1e-12, 1, s); Z = (X - m) / s; b = np.linalg.solve(Z.T @ Z + lam * len(y) * np.eye(Z.shape[1]), Z.T @ (y - y.mean())); return lambda Q: (Q - m) / s @ b + y.mean()


def prevoir(y, X, s, P, lam=1e-3):
    """Previsions hors echantillon. s : numero de seance de chaque ligne (croissant)."""
    r = np.full(len(y), np.nan)
    for a, z in P: i, j = s <= a[-1], (s >= z[0]) & (s <= z[-1]); r[j] = (_ridge(X[i], y[i], lam)(X[j]) if X.shape[1] else y[i].mean())
    return r


def information(y, X0, X1, s, P=None, lam=1e-3):
    """Gain d'information de X1 au-dela de X0, hors echantillon. R2 en %, test de Clark-West agrege par seance (unilateral)."""
    s = np.unique(s, return_inverse=True)[1]; P = P or plis(s.max() + 1); X1 = np.c_[X0, X1]; a, b = prevoir(y, X0, s, P, lam), prevoir(y, X1, s, P, lam); k = ~np.isnan(a); e, d = (y - a)[k], (b - a)[k]
    f = np.bincount(s[k], 2 * e * d); f = f[np.unique(s[k])]; g = np.bincount(s[k], e ** 2 - (e - d) ** 2)[np.unique(s[k])]
    return dict(r2=100 * (1 - ((e - d) ** 2).sum() / (e ** 2).sum()), t=t_hac(f), p=p_hac(f), n=int(k.sum()), seances=len(f)), f, g, a, b


def qlike(v, f): return v / f - np.log(v / f) - 1


def sharpe_degonfle(x, N):
    """Probabilite que le vrai Sharpe soit positif compte tenu de N essais independants (Bailey et Lopez de Prado)."""
    x = np.asarray(x, float); T = len(x); z = (x - x.mean()) / x.std(); S = x.mean() / x.std(); g = .5772156649; S0 = np.sqrt(1 / T) * ((1 - g) * norm.ppf(1 - 1 / N) + g * norm.ppf(1 - 1 / (N * np.e))) if N > 1 else 0
    return float(norm.cdf((S - S0) * np.sqrt(T - 1) / np.sqrt(max(1e-9, 1 - (z ** 3).mean() * S + ((z ** 4).mean() - 1) / 4 * S ** 2))))


def seances_necessaires(sharpe_annuel, alpha=.05, puissance=.8): return int(np.ceil((norm.ppf(1 - alpha) + norm.ppf(puissance)) ** 2 * 252 / sharpe_annuel ** 2))
