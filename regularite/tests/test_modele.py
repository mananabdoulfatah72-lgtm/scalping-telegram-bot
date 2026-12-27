"""Le modele ne voit pas le futur : ni dans ses mesures, ni dans son apprentissage."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, modele as Mo, familles as Fa
from test_moteur import D, X, Y, _coupe


def test_mesures_sans_futur():
    F = Mo.mesures(D, X)
    for s, m in ((900, 75), (2200, 195), (3100, 330)):
        while not X.ok[s]: s += 1
        E = _coupe(D, s, m); G = Mo.mesures(E, Fa.contexte(E.NQ, E.court)); k = int((Mo.DM <= m).sum()); assert np.array_equal(F[:s], G[:s], equal_nan=True) and np.array_equal(F[s, :k], G[s, :k], equal_nan=True) and not np.array_equal(F[s:], G[s:], equal_nan=True)


def test_apprentissage_sans_futur():
    """Changer tous les prix a partir de juin 2015 ne change aucune prevision anterieure."""
    s = int(np.searchsorted(D.J, "2015-06-15")); E = _coupe(D, s, 0); a = Mo.previsions(D, X, Y, 2015); b = Mo.previsions(E, Fa.contexte(E.NQ, E.court), Fa.contexte(E.ES, E.court), 2015); assert np.array_equal(a[:s], b[:s], equal_nan=True) and not np.array_equal(a[s:], b[s:], equal_nan=True)
