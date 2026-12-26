"""Couper l'historique ne change aucun gain passe : ni les 12 regles, ni les variables, ni les seuils du balayage."""
import sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import decouverte as C, donnees as D


@pytest.mark.parametrize("quoi", ["a", "b"])
def test_historique_coupe(monkeypatch, quoi):
    f = (lambda: C.voie_a(1.0)) if quoi == "a" else C.variables_b; a = f(); vrai = D.charger; monkeypatch.setattr(D, "charger", lambda n, fin=None: vrai(n, "2020-06-18")); b = f()  # coupe en milieu de mois
    if quoi == "a":
        for i in a:
            if i in (9, 10): continue  # le rang depuis la fin du mois vient du calendrier officiel, tronque ici : verifie hors du dernier mois
            pd.testing.assert_frame_equal(a[i][a[i].index <= "2020-06-18"], b[i], check_freq=False)
        for i in (9, 10): pd.testing.assert_frame_equal(a[i][a[i].index < "2020-06"], b[i][b[i].index < "2020-06"])
    else:
        n = len(b[0]); [np.testing.assert_allclose(x[:n], y, atol=1e-9) for x, y in zip(a[1:], b[1:])]; np.testing.assert_array_equal(C.seuils(a[1])[:n], C.seuils(b[1]))


def test_tstats():
    r = np.random.default_rng(1); E = r.random((300, 1, 1, 2, 2)) < .4; G = r.normal(size=(300, 1, 1, 2)); K = np.full((300, 1), .1); t = C.tstats(E, G, K); x = np.where(E[:, 0, 0, 1, 0], -G[:, 0, 0, 1] - .1, 0); assert abs(t[0, 0, 1, 0, 1, 1] - x.mean() / x.std() * np.sqrt(300)) < 1e-9
