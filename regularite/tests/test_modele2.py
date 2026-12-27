"""Le modele enrichi ne voit pas le futur, et un jumeau de bruit garde tout sauf le sens des minutes."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, modele2 as M2, familles as Fa, jumeaux as Ju
from test_moteur import D, X, Y, _coupe
AN = np.array([int(j[:4]) for j in D.J])


def test_mesures_sans_futur():
    F = M2.mesures(D, X); assert F.shape[2] == 34
    for s, m in ((900, 75), (2200, 195), (3100, 330)):
        while not X.ok[s]: s += 1
        E = _coupe(D, s, m); G = M2.mesures(E, Fa.contexte(E.NQ, E.court)); k = int((M2.DM <= m).sum()); assert np.array_equal(F[:s], G[:s], equal_nan=True) and np.array_equal(F[s, :k], G[s, :k], equal_nan=True) and not np.array_equal(F[s:], G[s:], equal_nan=True)


def test_apprentissage_sans_futur():
    s = int(np.searchsorted(D.J, "2015-06-15")); E = _coupe(D, s, 0); XE, YE = Fa.contexte(E.NQ, E.court), Fa.contexte(E.ES, E.court); a = M2.previsions(AN, X, Y, M2.mesures(D, X), M2.mesures(D, Y), 2015); b = M2.previsions(AN, XE, YE, M2.mesures(E, XE), M2.mesures(E, YE), 2015); assert np.array_equal(a[:s], b[:s], equal_nan=True) and not np.array_equal(a[s:], b[s:], equal_nan=True)


def test_position_apres_la_decision():
    """La position ne change qu'a la minute qui suit une decision : minutes 31, 46, 61..."""
    r = np.random.default_rng(1); p = M2.positions(X, r.normal(size=(len(AN), len(M2.DM)))); c = np.flatnonzero((np.diff(p, axis=1) != 0).any(0)) + 1; assert set(c) <= set(M2.DM + 1) and (p[:, :31] == 0).all() and (p[~X.ok] == 0).all()


def test_jumeau():
    E = Ju.jumeau(D, 0)
    for a, b in ((D.NQ, E.NQ), (D.ES, E.ES)):
        i = a.complete; r = lambda m: np.log(m.c[i] / np.hstack([m.o[i, :1], m.c[i, :-1]])); x, y = r(a), r(b); assert np.allclose(np.abs(x), np.abs(y), atol=1e-9) and np.array_equal(a.v, b.v) and (b.h[i] >= b.l[i]).all() and (b.h[i] >= b.c[i] * (1 - 1e-9)).all() and (b.l[i] <= b.c[i] * (1 + 1e-9)).all(); assert .49 < (np.sign(x) == np.sign(y))[np.abs(x) > 0].mean() < .51
        n = a.nuit & i; assert np.allclose(np.abs(np.diff(np.log(a.no[n]))), np.abs(np.diff(np.log(b.no[n]))), atol=1e-9) and np.allclose(b.no[n, 16], b.o[n, 0])
    i = D.NQ.complete & D.ES.complete; f = lambda m, q: np.sign(np.log(m.c[i, 1:] / m.c[i, :-1])) * np.sign(np.log(q.c[i, 1:] / q.c[i, :-1])); a, b = f(D.NQ, E.NQ), f(D.ES, E.ES); z = (a != 0) & (b != 0); assert (a[z] == b[z]).all()
    p = Fa._precedente(D.NQ.complete, D.NQ.contrat); k = np.flatnonzero((p >= 0) & D.NQ.complete); assert np.allclose(np.abs(np.log(E.NQ.o[k, 0] / E.NQ.c[p[k], -1]))[~D.NQ.nuit[k]], np.abs(np.log(D.NQ.o[k, 0] / D.NQ.c[p[k], -1]))[~D.NQ.nuit[k]], atol=1e-9)
