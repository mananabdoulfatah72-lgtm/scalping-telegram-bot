import re, sys
from pathlib import Path
import numpy as np, pytest
L = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(L))
import donnees as D, registre as G


def test_registre(tmp_path):
    h = lambda i, **k: G.hypothese(i, "x", "m", "q", [], "r", "h", ["NQ"], "c", 1, dossier=tmp_path, **k); h("H1", date="2026-12-26")
    assert G.statut_periode("H1", "NQ", "2027-01-04", "2027-03-01", tmp_path) == "vierge" and G.statut_periode("H1", "NQ", "2026-12-26", "2027-03-01", tmp_path) == "consommee"
    with pytest.raises(ValueError): h("H1")
    with pytest.raises(ValueError): G.experience("H1", 4, ("2023-01-01", "2026-09-25"), ["NQ"], tmp_path)
    G.experience("H1", 4, ("2027-01-04", "2027-03-01"), ["NQ"], tmp_path); G.ouvrir(["NQ"], "2027-01-04", "2027-03-01", "validation", "H1", tmp_path); assert G.statut_periode("H1", "NQ", "2027-02-01", "2027-04-01", tmp_path) == "consommee"
    h("H2", date="2027-03-02"); assert G.statut_periode("H2", "NQ", "2027-01-04", "2027-03-01", tmp_path) == "consommee"  # parametre change = nouvelle hypothese : l'ancienne periode ne compte plus
    f = tmp_path / "hypotheses.jsonl"; f.write_text(f.read_text().replace('"essais": 1', '"essais": 2', 1))
    with pytest.raises(ValueError): G.verifier("hypotheses", tmp_path)


@pytest.mark.parametrize("j", ["hypotheses", "experiences", "periodes"])
def test_chaine_reelle(j): G.verifier(j)


def test_proprete():
    """Aucune donnee de marche, aucun ordre, aucune dependance a une ancienne strategie."""
    for f in L.rglob("*"):
        if f.is_dir() or "__pycache__" in str(f) or ".pytest_cache" in str(f): continue
        assert f.suffix in {".py", ".md", ".txt", ".csv", ".json", ".jsonl", ".png", ".html"} and f.stat().st_size < 2_000_000, f
        if f.suffix == ".csv": assert not {"o", "h", "l", "c"} <= set(f.read_text().split("\n")[0].split(",")), f
        if f.suffix == ".py" and "tests" not in str(f): assert not re.search(r"import (etape\d|fluxes)|from (etape\d|fluxes|recherche_supertrend)|place_?order|send_?order|submit_?order", f.read_text(), re.I), f


def test_futur_efface():
    a, b = D.charger("NQ"), D.charger("NQ", "2019-06-28"); n = len(b.J)
    for k in "ohlcv": np.testing.assert_array_equal(getattr(a, k)[:n], getattr(b, k))


def test_agreger():
    m = D.charger("GC", "2016-06-30"); g = D.agreger(m, 5); assert g.debut == 500
    for s, k in [(0, 0), (7, 20), (50, 61)]:
        q = slice(k * 5, k * 5 + 5); assert g.o[s, k] == m.o[s, q][~np.isnan(m.o[s, q])][0] and g.c[s, k] == m.c[s, q][~np.isnan(m.c[s, q])][-1] and g.h[s, k] == np.nanmax(m.h[s, q]) and g.v[s, k] == np.nansum(m.v[s, q])


def test_aligner():
    n, e = D.charger("NQ"), D.charger("GC"); J, t, x = D.aligner([n, e]); assert t[0] == 570 and t[-1] == 809 and x["NQ"].c.shape == x["GC"].c.shape
    s = 1000; assert x["GC"].c[s, 0] == e.c[list(e.J).index(J[s]), 70] and x["NQ"].c[s, 239] == n.c[list(n.J).index(J[s]), 239]
