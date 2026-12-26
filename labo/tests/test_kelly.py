import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import kelly as K, portefeuille as W, rdensite as RD
r = np.random.default_rng(5); X = r.standard_t(5, (1500, 3)) / np.sqrt(5 / 3)


def test_croissance_exacte():
    x = np.tile([1.0, -1.0, 1.0], 100); g = K._croissance(x.reshape(1, -1, 1), np.array([[.2]]))[0, 0]; assert abs(g - 252 * (2 * np.log(1.2) + np.log(.8)) / 3) < 1e-9 and K._croissance(-np.ones((1, 5, 1)), np.array([[1.0]]))[0, 0] == -np.inf


def test_plus_d_essais_moins_de_mise(): x = X[:, 0] + .09; a = [K.surface(x, np.linspace(0, .05, 11), n)["mise"][0] for n in (1, 10, 1000)]; assert a[0] >= a[1] >= a[2] and a[0] > 0 and a[2] == 0


def test_perte_maximale(): x = np.array([.1, -.5, .1]).reshape(1, 3, 1); assert abs(K._pire(x, np.array([[1.0]]))[0, 0] - .5) < 1e-12


def test_densite():
    """La densite ajustee redonne la masse sans trade, l'ecart-type et les quantiles de son echantillon."""
    x = np.where(r.random(1500) < .3, 0, X[:, 0]); y = RD.Densite(x).tirer(200000, r); q = [.02, .1, .9, .98]; assert abs((y == 0).mean() - (x == 0).mean()) < .01 and abs(y.std() / x.std() - 1) < .05 and np.abs(np.quantile(y, q) - np.quantile(x, q)).max() < .12


def test_poids():
    Z = X * [1, 2, 4]
    for m in W.METHODES: w = W.poids(Z, m); assert abs(w.sum() - 1) < 1e-6 and (w >= -1e-9).all()
    from sklearn.covariance import ledoit_wolf
    w = W.poids(Z, "contributions egales"); c = w * (ledoit_wolf(Z)[0] @ w); assert c.max() / c.min() < 1.01 and abs(W.contributions(Z, w).sum() - 1) < 1e-9


def test_poids_sans_futur(): Z = X.copy(); a = W.avance(Z, "variance minimale")[1]; Z[1000:] *= -7; b = W.avance(Z, "variance minimale")[1]; np.testing.assert_array_equal(a[:500], b[:500])
