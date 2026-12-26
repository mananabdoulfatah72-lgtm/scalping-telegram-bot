"""Deux programmes ecrits separement donnent les memes trades."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import benchmarks as B, decouverte as C, donnees as D, execution as E


def test_benchmark():
    m = B.nq_complet(); T = B.supertrend(m).iloc[:4000]; g = E.executer(m, [(a, b, c, d, np.nan) for a, b, c, d in zip(T.jour, T.sens, T.m_in, T.m_out)], ref=B.REF); k = (T.m_out < 385).to_numpy(); assert (np.abs(g - T.gain)[k] < 1e-6).mean() > .995 and abs(g.sum() / T.gain.sum() - 1) < .02


def test_cassure():
    m = D.charger("ES"); o = E.ordres_a04(m); k = C.Mkt("ES"); se, g = C.cassure(k); a = pd.Series(se, k.J); a = a[a != 0]; b = pd.Series([x[1] for x in o], [x[0] for x in o]); assert a.index.equals(b.index) and (a == b).all()
    x = E.executer(m, o, mult=0); y = (np.exp(pd.Series(se * g, k.J)[b.index] / 1e4 * b) - 1) * b * m.dollar * E.F.REF["ES"]; assert (np.abs(x - y) < 1e-6 * m.dollar * E.F.REF["ES"]).mean() > .995


def test_retard_et_stop():
    m = D.charger("NQ", "2011-01-31"); j = m.J[5]; a = E.executer(m, [(j, 1, 10, 50, np.nan)], mult=0, ref=1000)[0]; assert abs(a - 2 * 1000 * (m.o[5, 50] / m.o[5, 10] - 1)) < 1e-9
    b = E.executer(m, [(j, 1, 10, 50, m.o[5, 10] + 1e6)], mult=0, ref=1000)[0]; assert b == 0  # stop deja franchi : sortie a l'ouverture, jamais mieux que le marche
