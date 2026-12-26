"""Challenge 50K : zone contre le total publie du robot, regles du compte contre des cas calcules a la main, et contre un second simulateur ecrit simplement."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import benchmarks as B, challenge as C
W = C.Monde(); K = 390


def test_zone_identique_au_robot():
    """bot3en1/README.md : 2023 - 25 septembre 2026, sans filtre, 21 767,0 $ dont 11 098,5 $ de RSI(2) ; 1,5 point de frais."""
    for k, n, total in (({}, 828, 10668.5),):
        z = B.zone(W.m, **k); z = z[(z.jour >= "2023-01-03") & (z.jour <= "2026-09-25")]; assert len(z) == n and abs(((z.sens * (z.sortie - z.entree) - 1.5) * 2).sum() - total) < .01
    o0, un = W.m.o[:, 0], B.zone(W.m, q1=True); deux = B.zone(W.m); assert set(zip(un.jour, un.m_in, un.sens)) <= set(zip(deux.jour, deux.m_in, deux.sens)); assert (B.zone(W.m, permis=np.ones(len(W.J))).sens == 1).all()


def test_zone_ne_regarde_pas_le_futur():
    """Changer tous les prix apres 13 h d'une seance ne change aucune decision prise avant."""
    import copy
    m = copy.deepcopy(W.m.coupe("2026-01-02", "2026-03-31")); a = B.zone(m); j = a.jour.iloc[-1]; d = list(m.J).index(j)
    for x in (m.o, m.h, m.l, m.c): x[d, 211:] *= 1.05
    b = B.zone(m); f = lambda t: t[(t.jour < j) | ((t.jour == j) & (t.m_in <= 210))][["jour", "sens", "m_in", "entree"]].reset_index(drop=True); assert f(a).equals(f(b)) and len(f(a)) > 5


def jeu(jours):
    """jours : (plus bas, plus haut, gain, trades) ; le plus haut arrive a la minute 100, le plus bas a la minute 200."""
    mi, ma = np.zeros((len(jours), K)), np.zeros((len(jours), K))
    for d, (b, h, g, _) in enumerate(jours): ma[d, 100], mi[d, 200] = h, b
    return mi, ma, np.array([x[2] for x in jours], float), np.array([x[3] for x in jours], np.int64)


def test_regles_du_compte():
    f = lambda j, q, seq=None, **k: tuple(C.jouer(C.pile(jeu(j)), np.array([seq or list(range(len(j)))]), q, **k)[0, :2]); E, T = C.EOD, C.TRAIL
    assert f([(-2499, 0, -2000, 1), (-499, 0, 0, 1)], E) == (0, 2) and f([(-2500, 0, 0, 1)], E) == (1, 1)            # plancher de depart
    j = [(0, 1000, 0, 1), (-1600, 0, 0, 1)]; assert f(j, E) == (0, 2) and f(j, T) == (1, 2)                          # gain latent rendu : seul le trailing monte
    assert f([(0, 0, 2000, 1), (-1950, 0, -100, 1)], E) == (0, 2) and f([(0, 0, 2000, 1), (-2500, 0, 0, 1)], E) == (1, 2)      # plancher suivi le soir : 2 000 - 2 500 = -500
    assert f([(0, 0, 2900, 1), (-2790, 0, 0, 1)], E) == (0, 2) and f([(0, 0, 2900, 1), (-2800, 0, 0, 1)], E) == (1, 2)         # bloque a +100
    assert f([(0, 3050, 0, 1)], E) == (2, 1) and f([(0, 3049, 2999, 1)], E) == (0, 1) and f([(0, 0, 3000, 1)], E) == (2, 1)    # objectif
    v = (0, 0, 0, 0); assert f([v] * 6, E, inactif=5) == (3, 5) and f([v] * 4 + [(0, 0, 1, 1)] + [v] * 4, E, inactif=5) == (0, 9)
    P = C.pile(jeu([v] * 3), jeu([(0, 0, 3000, 1)] * 3)); assert tuple(C.jouer(P, np.array([[0, 1, 2]]), E, secours=2)[0, :2]) == (2, 3)      # secours : la seance qui suit 2 seances vides
    P = C.pile(jeu([(0, 0, -800, 1)] * 2), jeu([v] * 2), jeu([(0, 0, 3850, 1)] * 2)); assert tuple(C.jouer(P, np.array([[0, 1]]), E, frein=1750.0)[0, :2]) == (2, 2)      # frein sous 1 750 $ de marge


def test_chemins_a_la_main():
    """Un trade, puis une limite du jour touchee. 1 point = 2 $ quand l'entree est au prix de reference."""
    O = np.full((1, K), W.ref); X = (O, O + 10.0, O - 5.0, O + 1.0); un = lambda b, lim=1e12: C._chemins(*X, np.array([0]), np.array([1.0]), np.array([30]), np.array([b]), 2 * W.ref, 3.0, lim, 2.0)
    mi, ma, g, n = un(60); assert abs(g[0] + 3) < 1e-9 and abs(mi[0, 45] + 13) < 1e-9 and abs(ma[0, 45] - 17) < 1e-9 and mi[0, 29] == 0 and abs(mi[0, 60] + 3) < 1e-9 and n[0] == 1
    mi, ma, g, n = un(-389); assert abs(g[0] + 1) < 1e-9                                                             # sortie a la cloture : +1 point - 3 $
    mi, ma, g, n = un(60, 10.0); assert abs(g[0] + 12) < 1e-9 and abs(mi[0, 30] + 13) < 1e-9                         # limite de 10 $ : -10 $, puis 1 point de glissement


def test_pile_ou_face():
    """Sens tires au hasard : les chances restent loin de celles de la zone."""
    p = W.seances("2011", "2022-12-31"); q = C.tirer(p, 2000, 300, 5, np.random.default_rng(1)); t = lambda **k: (C.jouer(C.pile(W.jeu("Zone", 1000, **k)), q, C.EOD)[:, 0] == 2).mean(); f = np.mean([t(faces=np.random.default_rng(i).random(len(W.T["Zone"][0])) < .5) for i in range(5)]); assert f < .4 < .55 < t()
