import sys
from pathlib import Path
import numpy as np, pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import decision as X, donnees as D, registre as G


def test_futur_coupe(monkeypatch):
    fed = set(D.octets(*D.FED).decode().split()); vrai = D.charger; b, v = X.tableau(); monkeypatch.setattr(D, "charger", lambda n, fin=None: vrai(n, "2021-03-31")); b2, v2 = X.tableau()
    for n in ("NQ", "CL"): J, y, x, nf = X.variables(n, b, v, fed); J2, y2, x2, nf2 = X.variables(n, b2, v2, fed); k = len(J2); np.testing.assert_allclose(X.prevision(J, y, x)[:k], X.prevision(J2, y2, x2)); np.testing.assert_allclose(nf[:k], nf2)


def test_prochaine():
    """La prevision d'avant-seance, avec le vrai ecart, n'utilise que le passe et suit la volatilite realisee."""
    fed = set(D.octets(*D.FED).decode().split()); b, v = X.tableau(); J, r, lc, lo, ec, m = b["ES"]; k = len(J) - 300; c = dict(b); c["ES"] = (J[:k], r[:k], lc[:k], lo[:k], ec[:k], m); w = v[v.index < J[k]]; f = X.prochaine("ES", c, w, fed, J[k], ec[k] / 100); y, x = X.variables("ES", b, v, fed)[1:3]; g = X.S._ridge(x[60:k], y[60:k], 1e-3); assert abs(np.log(f) - (g(x[k:k + 1])[0] + .5 * np.log(np.mean(np.exp(2 * (y[60:k] - g(x[60:k]))))))) < .02


def test_taille_et_refus(tmp_path):
    assert X.taille(50000, 1, 73, 30891.5, 2) == 0 and X.taille(50000, 2, 73, 30891.5, 2) == 1
    G.hypothese("P8-Z", "x", "m", "q", [], "r", "h", ["NQ"], "c", 1, dossier=tmp_path, date="2026-01-01"); G.experience("P8-Z", 3, ("2020-01-01", "2020-02-01"), ["NQ"], tmp_path); assert not X.autorisee("P8-Z", tmp_path); G.experience("P8-Z", 4, ("2026-02-01", "2026-03-01"), ["NQ"], tmp_path); assert X.autorisee("P8-Z", tmp_path)
    assert not any(X.autorisee(h["id"]) for h in G.lire("hypotheses"))


def test_fiche_perimee(): assert "PÉRIMÉE" in X.fiche(50000, 1, "2027-06-01") and "Aucune" in X.fiche(50000, 1, "2027-06-01")
