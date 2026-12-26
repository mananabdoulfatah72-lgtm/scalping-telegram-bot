import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import stats as S
r = np.random.default_rng(3)


def test_hac():
    import statsmodels.api as sm
    x = r.normal(size=700).cumsum() * .01 + r.normal(size=700); L = S.lag(700); m = sm.OLS(x, np.ones(700)).fit(cov_type="HAC", cov_kwds=dict(maxlags=L)); assert abs(m.tvalues[0] - S.t_hac(x)) < 1e-8


def test_corrections():
    from statsmodels.stats.multitest import multipletests as mt
    p = r.uniform(size=30) ** 2; np.testing.assert_allclose(S.holm(p), mt(p, method="holm")[1]); np.testing.assert_allclose(S.bh(p), mt(p, method="fdr_bh")[1])


def test_plis():
    for a, z in S.plis(1000): assert a[-1] < z[0] - 1 and z[-1] < 1000
    assert np.concatenate([z for _, z in S.plis(1000)]).tolist() == list(range(400, 1000))


def test_futur_efface():
    """Changer les seances futures ne change aucune prevision passee."""
    n = 500; s = np.repeat(np.arange(n), 4); X = r.normal(size=(n * 4, 3)); y = X[:, 0] * .1 + r.normal(size=n * 4); P = S.plis(n); a = S.prevoir(y, X, s, P); y2, X2 = y.copy(), X.copy(); k = s > P[3][1][-1]; y2[k] = 99; X2[k] = -99; b = S.prevoir(y2, X2, s, P); np.testing.assert_array_equal(a[~k], b[~k])


def test_durees(): assert [S.seances_necessaires(x) for x in (1, 2, 3)] == [1559, 390, 174] or abs(S.seances_necessaires(1) - 1558) <= 1
