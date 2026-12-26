"""Challenge lance a une date donnee : le second simulateur contre le premier, et les chemins a la minute, sur des seances tirees au hasard."""
import sys
from pathlib import Path
import numpy as np, pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from challenge import EOD, _chemins, jouer, pile
from challenge_depart import enchainer, libre, suivre
from challenge_depart_usine import chemins


def jeu(r, n=60, k=30, vides=.4, taille=60.0):
    g = np.cumsum(r.normal(0, taille, (n, k)), 1); a = r.uniform(0, taille, (n, k)); t = r.random(n) > vides; mi, ma = np.where(t[:, None], g - a, 0.0), np.where(t[:, None], g + a, 0.0)
    return mi, ma, np.where(t, g[:, -1], 0.0), t.astype(np.int64)


@pytest.mark.parametrize("regles", [{}, dict(secours=2), dict(frein=1750.0)])
def test_deux_simulateurs(regles):
    r = np.random.default_rng(3); vus = set()
    for i in range(150):
        P = pile(*(jeu(r) for _ in range(3))); s = np.arange(60); x = jouer(P, s[None], EOD, **regles)[0]; e, n, solde, marge, soirs = suivre(P, s, **regles); vus.add(e)
        assert ("en cours", "perdu", "reussi")[int(x[0])] == e and x[1] == n and x[2] == pytest.approx(solde) and len(soirs) == n and (marge == 0) == (e == "perdu")
    assert vus == {"en cours", "perdu", "reussi"}


def test_compte_connu():
    plat = lambda *g: pile((np.array([[min(x, 0.0)] for x in g]), np.array([[max(x, 0.0)] for x in g]), np.array(g, float), np.ones(len(g), np.int64)))
    assert suivre(plat(1000, 1000, 1000), range(3))[:3] == ("reussi", 3, 3000.0)
    assert suivre(plat(1000, -2400, -100), range(3))[:3] == ("perdu", 3, -1500.0)            # plancher a 1 000 - 2 500
    assert suivre(plat(2900, -2800), range(2))[:3] == ("perdu", 2, 100.0)                   # plancher bloque a +100
    assert suivre(plat(3200), range(1))[:3] == ("reussi", 1, 3050.0)                        # ferme des que l'objectif + 50 est touche
    assert libre(plat(1000, -2400, -100), range(3))[0] == -1500
    assert [(a, e) for a, _, _, e, _ in enchainer(plat(-2500, 3000, 500), np.arange(3))] == [("challenge", "perdu"), ("challenge", "reussi"), ("finance", "en cours")]


def test_chemins_des_positions():
    r = np.random.default_rng(5); n, k = 40, 60; C = 20000 + np.cumsum(r.normal(0, 8, (n, k)), 1); O = C + r.normal(0, 3, (n, k)); H, L = np.maximum(O, C) + r.uniform(0, 6, (n, k)), np.minimum(O, C) - r.uniform(0, 6, (n, k)); p = np.zeros((n, k), np.int64); T = []
    for d in range(n):
        m = 0
        while m < k - 1:
            s, e = int(r.integers(-1, 2)), min(k, m + int(r.integers(3, 20)))
            if s and not (T and T[-1][0] == d and T[-1][3] == m and T[-1][1] == s): p[d, m:e] = s; T.append((d, s, m, e))
            m = e
    d, s, a, b = (np.array(x) for x in zip(*T)); ref = 20000.0
    for limite in (1e12, 150.0):
        x, y = chemins(O, H, L, C, p, 3.0, limite, 2.0), _chemins(O, H, L, C, d, s * O[d, a] / ref, a, np.where(b == k, -(k - 1), b), 2 * ref, 3.0, limite, 2.0); assert all(np.allclose(u, v) for u, v in zip(x, y))
