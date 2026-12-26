"""Melanges pour un challenge 50K : un seul contrat, limite du jour sur l'ensemble, relais selon la marge, somme de deux robots."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import challenge as C, challenge_melange as M


class Faux:
    """Deux seances de 390 minutes, prix plats, deux strategies ecrites a la main."""
    J = np.array(["2026-01-05", "2026-01-06"]); T = {"P": (np.array([0]), np.array([1.0]), np.array([100]), np.array([200])), "S": (np.array([0, 0, 1]), np.array([1.0, -1.0, -1.0]), np.array([50, 250, 5]), np.array([250, -384, -384]))}


def test_un_seul_contrat_et_priorite():
    d, e, a, b = M.un_contrat(Faux, "P", "S"); assert list(zip(d, e, a, b)) == [(0, 1, 50, 250), (0, -1, 250, -384), (1, -1, 5, -384)]      # meme sens au relais : aucun ordre de plus
    F = type("F", (Faux,), {"T": Faux.T | {"P": (np.array([0]), np.array([-1.0]), np.array([100]), np.array([200]))}}); d, e, a, b = M.un_contrat(F, "P", "S")
    assert list(zip(d, e, a, b)) == [(0, 1, 50, 100), (0, -1, 100, 200), (0, 1, 200, 250), (0, -1, 250, -384), (1, -1, 5, -384)]


def jour(gain, bas=None, n=390):
    x = np.linspace(0, gain, n); return (np.minimum(x, 0) if bas is None else np.full(n, float(bas)))[None], np.maximum(x, 0)[None], np.array([float(gain)]), np.array([1])


def test_limite_du_jour_sur_l_ensemble():
    j = jour(-2000); mi, ma, g, nt = M.plafond(j); k = int(np.argmax(j[0][0] <= -1000)); assert g[0] == -1004 and (mi[0, k + 1:] == -1004).all() and (ma[0, k + 1:] == -1004).all() and mi[0, k] == j[0][0, k]
    assert j[2][0] == -2000 and M.plafond(jour(500))[2][0] == 500      # l'original n'est pas modifie ; sans depassement, rien ne change


def test_relais_change_de_robot_selon_la_marge_du_soir():
    P = C.pile(jour(-800), jour(-800), jour(100)); s = np.zeros((1, 60), int); r = C.jouer(P, s, C.EOD, **M.FREIN); q = C.jouer(P, s, C.EOD)
    assert q[0, 0] == 1 and q[0, 1] == 4                               # sans relais : quatre jours a -800 $
    m, n = 2500.0, 0
    while 0 < m and n < 60: m += 100 if m < 1750 else -800; n += 1     # marge suivie a la main : -800, puis +100 jusqu'a 1 750, puis -800...
    assert r[0, 0] == (0 if m > 0 else 1) and abs(r[0, 2] - (m - 2500)) < 1e-9


def test_un_doublement_est_la_somme():
    a = jour(300); b = C.somme(a, a); assert np.array_equal(b[0], 2 * a[0]) and b[2][0] == 600 and b[3][0] == 2
