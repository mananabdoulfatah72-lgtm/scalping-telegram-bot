"""Surface de croissance de Kelly sous incertitude. L'avantage estime n'est jamais pris pour vrai :
1) retrecissement vers zero (a priori Sharpe annuel 0 +/- 0,5) ; 2) retrait du maximum attendu de N essais sans avantage ; 3) croissance jugee au 25e centile ;
4) mise nulle si P(avantage > 0) < 95 % ; 5) contrainte de perte maximale sur trajectoires tirees par blocs de seances."""
import numpy as np
from numba import njit
from scipy.stats import norm
import rdensite as RD
VERSION = "1.0"; TAU = .5 / np.sqrt(252)


def max_attendu(N): return 0.0 if N <= 1 else (1 - .5772156649) * norm.ppf(1 - 1 / N) + .5772156649 * norm.ppf(1 - 1 / (N * np.e))


def posterieur(x, essais=1):
    """Loi de l'avantage moyen par seance, en R. Renvoie moyenne, ecart-type, P(avantage > 0)."""
    import stats as S
    x = np.asarray(x, float); m, sd = x.mean(), x.std(); se = max(abs(m / S.t_hac(x)) if S.t_hac(x) != 0 else 0, sd / np.sqrt(len(x))); m = m - max_attendu(essais) * se if m > 0 else m; t = TAU * sd; w = t ** 2 / (t ** 2 + se ** 2); return w * m, np.sqrt(w) * se, float(norm.cdf(w * m / (np.sqrt(w) * se)))


@njit(cache=True)
def _croissance(X, F):
    """252 x moyenne de log(1 + f.R) ; X [tirage, seance, strategie], F [mise, strategie]. Ruine = -inf."""
    B, n, K = X.shape; o = np.empty((B, len(F)))
    for b in range(B):
        for j in range(len(F)):
            s = 0.0
            for i in range(n):
                z = 1.0
                for k in range(K): z += F[j, k] * X[b, i, k]
                if z <= 0: s = -np.inf; break
                s += np.log(z)
            o[b, j] = 252 * s / n
    return o


@njit(cache=True)
def _pire(X, F):
    B, n, K = X.shape; o = np.empty((B, len(F)))
    for b in range(B):
        for j in range(len(F)):
            v = h = 1.0; d = 0.0
            for i in range(n):
                z = 1.0
                for k in range(K): z += F[j, k] * X[b, i, k]
                v *= max(z, 0.0); h = max(h, v); d = max(d, 1 - v / h)
            o[b, j] = d
    return o


def tirages(X, essais, B=400, bloc=20, graine=1):
    """Mondes plausibles : seances entieres tirees par blocs (dependance dans le temps et entre strategies gardee), avantage de chacune retire de son posterieur."""
    X = np.asarray(X, float).reshape(len(X), -1); r = np.random.default_rng(graine); po = [posterieur(X[:, k], essais) for k in range(X.shape[1])]; Z = X[RD.indices(len(X), B, bloc, graine)]; c = np.linalg.cholesky(np.corrcoef(X.T).reshape(len(po), -1) + 1e-9 * np.eye(len(po))); m = np.array([p[0] for p in po]) + (r.normal(size=(B, len(po))) @ c.T) * np.array([p[1] for p in po]); return Z - X.mean(0) + m[:, None, :], po


def surface(X, F, essais=1, centile=.25, perte_max=.20, p_perte=.05, B=400, bloc=20, graine=1):
    """F : grille de mises (part du capital risquee par R). Renvoie la surface et la mise retenue (zero si rien ne passe)."""
    X = np.asarray(X, float).reshape(len(X), -1); F = np.asarray(F, float).reshape(len(F), -1); Z, po = tirages(X, essais, B, bloc, graine); g = _croissance(Z, F); an = Z[:, :min(252, Z.shape[1])]; d = _pire(np.ascontiguousarray(an), F); q = np.quantile(np.where(np.isfinite(g), g, -99), [.05, centile, .5, .95], 0); pd_ = (d > perte_max).mean(0)
    actif = np.array([p[2] >= .95 for p in po]); ok = (pd_ <= p_perte) & (q[1] > 0) & ~((F > 0) & ~actif).any(1); j = int(np.argmax(np.where(ok, q[1], -np.inf))) if ok.any() else -1
    return dict(mises=F, q05=q[0], q_choisi=q[1], mediane=q[2], q95=q[3], p_perte_max=pd_, posterieur=po, mise=F[j] if j >= 0 else np.zeros(F.shape[1]))


def classique(x): x = np.asarray(x, float); return max(0.0, x.mean() / x.var())


def contrats(mise, capital, risque_dollars): return int(np.floor(mise * capital / risque_dollars + 1e-9))
