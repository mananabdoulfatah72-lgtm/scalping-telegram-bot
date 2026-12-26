"""Remplacer le futur par n'importe quoi ne change aucune variable passee."""
import sys
from pathlib import Path
import numpy as np, pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import donnees as D, phase6 as F, variables as V


def test_panneau(monkeypatch):
    F.panneau.cache_clear(); J, t, a = F.panneau(1); vrai = D.charger; S, K = 700, 120; coupe = J[S]

    def faux(n, fin=None):
        m = vrai(n); s = int(np.searchsorted(m.J, coupe)); k = t[0] + K - m.debut
        for x in (m.o, m.h, m.l, m.c): x[s, k:] *= 1.5; x[s + 1:] *= 1.5
        return m
    monkeypatch.setattr(D, "charger", faux); F.panneau.cache_clear(); _, _, b = F.panneau(1); F.panneau.cache_clear()
    for n in a:
        for c in ("r", "v30", "v5"): np.testing.assert_array_equal(a[n][c][:S], b[n][c][:S]); np.testing.assert_array_equal(a[n][c][S, :K], b[n][c][S, :K])
        assert not np.array_equal(a[n]["r"][S + 1:], b[n]["r"][S + 1:]) or not np.array_equal(a[n]["prix"][S + 1:], b[n]["prix"][S + 1:])


def test_flux(monkeypatch):
    J, ok, a = V.flux(("NQ_flux_3",)); vrai = D.charger_flux; lim = f"{J[20]} 11:30"

    def faux(n):
        d, e = vrai(n); k = d.t >= lim
        for c in ("bid", "ask", "achat", "bid_q"): d[c] = d[c].astype(float); d.loc[k, c] *= 1.5
        return d, e
    monkeypatch.setattr(D, "charger_flux", faux); _, _, b = V.flux(("NQ_flux_3",))
    for c in a: np.testing.assert_array_equal(a[c][:20], b[c][:20]); np.testing.assert_array_equal(a[c][20, :120], b[c][20, :120])
    assert not np.array_equal(a["ofi"][21:], b["ofi"][21:])


def test_recul_avenir():
    x = np.arange(20.0).reshape(2, 10); assert V.recul(x, 3)[0, 4] == 2 + 3 + 4 and V.avenir(x, 2)[1, 0] == 2 and np.isnan(V.avenir(x, 2)[0, 9])
