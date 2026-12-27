"""Le simulateur de comptes : un risque fixe doit jouer le niveau demande, et une table constante doit donner la meme chose que ce niveau seul."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import challenge as Cp
NIVEAUX = (100, 150, 200, 250, 300, 400, 500)


def _jeux(S=400, graine=3):
    """Chemins au hasard, proportionnels au risque : seul le niveau change."""
    g = np.random.default_rng(graine); pas = g.standard_normal((S, 406)) / np.sqrt(406) + .15 / 406; e = np.cumsum(pas, 1); avant = np.hstack([np.zeros((S, 1)), e[:, :-1]]); lo, hi = np.minimum(avant, e) - .01, np.maximum(avant, e) + .01
    return [((lo * r).astype(np.float32), (hi * r).astype(np.float32), e[:, -1] * r, np.ones(S, np.int64)) for r in NIVEAUX]


def test_risque_fixe_joue_le_niveau_demande():
    L = _jeux(); J = Cp.Jeu(L); s = Cp.blocs(1, 2000, 200, 400, 20.0); d = np.zeros(400, np.int64); vus = []
    for k in range(len(NIVEAUX)):
        a = J.simuler(s, "Référence", np.full((1, 1), k, np.int16), d); b = Cp.Jeu([L[k]]).simuler(s, "Référence", np.zeros((1, 1), np.int16), d); assert np.array_equal(a, b), NIVEAUX[k]; vus.append(Cp.resume(a)["reussi_63"])
    assert vus[0] < vus[3] < vus[6]          # plus de risque : plus de reussites rapides


def test_table_constante_egale_risque_fixe():
    L = _jeux(); J = Cp.Jeu(L); s = Cp.blocs(2, 2000, 200, 400, 20.0); d = np.zeros(400, np.int64)
    for k in (0, 1, 6): assert np.array_equal(J.simuler(s, "Référence", np.full((1, 1), k, np.int16), d), J.simuler(s, "Référence", np.full((80, 140), k, np.int16), d))


def test_risque_fixe_conforme_a_la_theorie():
    """Seances normales de Sharpe 1, risque fixe : le taux de reussite simule doit rejoindre le calcul exact de taille.py (programmation dynamique, sans simulation).
    Les tables des profils, elles, ne sont pas comparables : elles supposent toujours le delai entier devant elles, donc elles freinent pres du but."""
    import taille as Ta
    g = np.random.default_rng(11); S = 12_000; x = g.standard_normal((S, 406)) / np.sqrt(406); f = x.sum(1); e = np.cumsum((x - f.mean() / 406) / f.std() + Ta.SHARPE / np.sqrt(252) / 406, 1)          # echantillon recentre : sinon 12 000 seances tirees peuvent valoir 1,2 de Sharpe au lieu de 1
    avant = np.hstack([np.zeros((S, 1)), e[:, :-1]]); m = .5826 / np.sqrt(406)      # correction de continuite (Broadie, Glasserman, Kou) : la minute ne voit pas tout
    J = Cp.Jeu([((np.minimum(avant, e) * r - m * r).astype(np.float32), (np.maximum(avant, e) * r + m * r).astype(np.float32), e[:, -1] * r, np.ones(S, np.int64)) for r in NIVEAUX]); d = np.zeros(S, np.int64)
    for T in (63, 126):
        for k in (1, 3, 5, 6): v = Ta._optimum(Ta.SHARPE, T, np.array([float(NIVEAUX[k])]), 2500.0, 100.0, 3000.0)[0]; u = float((J.simuler(g.integers(0, S, (40_000, T)), "Référence", np.full((1, 1), k, np.int16), d)[:, 0] == Cp.REUSSI).mean()); print(T, "seances", NIVEAUX[k], "$ : theorie", round(v, 3), "simule", round(u, 3)); assert abs(u - v) < .015


def test_limite_du_jour_avant_plancher_et_cible():
    """Une minute violente : la limite du jour (1 100 $) coupe avant un plancher plus loin et, par prudence, avant la cible. Un plancher plus proche qu'elle reste lu en premier."""
    s = lambda bas, haut, solde: Cp._seance(np.array([-900.0, bas]), np.array([0.0, haut]), 0.0, solde, 0.0, 2500.0, 0, 100.0, 1100.0, 3050.0)[:2]
    assert s(-2600.0, 0.0, 0.0) == (0, -1102.0) and s(-1150.0, 3100.0, 0.0) == (0, -1102.0) and s(-1150.0, 0.0, -1500.0) == (1, -1000.0)
