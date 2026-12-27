"""Controles du moteur : egalite avec le moteur de l'audit, absence de futur, comptes a la main."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import copy
import numpy as np, pytest
import familles as Fa, moteur as M, prix
D = prix.lire(); X = Fa.contexte(D.NQ, D.court); Y = Fa.contexte(D.ES, D.court)
TOUTES = [*Fa.JOUR, *Fa.NUIT, *Fa.AUTRES, *Fa.CROISE]


def test_nombre_de_variantes():
    n = {k: len(list(Fa.variantes(k, D, X, Y))) for k in TOUTES}; assert n == {"F1": 9, "F2": 8, "F3": 8, "F4": 8, "F5": 12, "F6": 8, "F7": 8, "F8": 12, "F9": 8, "F10": 6, "F11": 4, "F12": 8, "F13": 6, "F14": 4, "F15": 8, "F16": 4} and sum(n.values()) == 121


def _coupe(D, s, m):
    """Les memes prix, mais tout ce qui suit la cloture de la minute m de la seance s est remplace par un autre avenir."""
    E = copy.deepcopy(D); r = np.random.default_rng(s * 1000 + m)
    for x in (E.NQ, E.ES):
        n = len(x.o) - s; f = np.exp(np.cumsum(r.normal(0, .001, (n, 390)), 1)) * np.exp(r.normal(0, .02, (n, 1)))
        for k in ("o", "h", "l", "c"):
            A = getattr(x, k); g = f.copy(); g[0, :m + 1] = 1; A[s:] = A[s:] * g
        x.v[s, m + 1:] *= 3; x.v[s + 1:] *= 3
        for k in ("no", "nh", "nl", "nc"): A = getattr(x, k); A[s + 1:] = A[s + 1:] * np.exp(r.normal(0, .02, A[s + 1:].shape))
        x.no[s + 1:, 16] = x.o[s + 1:, 0]
    return E


@pytest.mark.parametrize("cle", TOUTES)
def test_aucun_futur(cle):
    ref = list(Fa.variantes(cle, D, X, Y)); r = np.random.default_rng(7); vues = 0
    for s, m in [(int(a), int(b)) for a, b in zip(r.choice(np.flatnonzero(X.ok & (np.arange(len(X.ok)) > 300) & Y.m.complete), 3, replace=False), (61, 187, 344))]:
        E = _coupe(D, s, m); X2, Y2 = Fa.contexte(E.NQ, E.court), Fa.contexte(E.ES, E.court)
        for (n, p), (_, q) in zip(ref, Fa.variantes(cle, E, X2, Y2)):
            assert np.array_equal(p[:s], q[:s]), (cle, n, "seances passees")
            if cle in Fa.NUIT: assert np.array_equal(p[s], q[s]), (cle, n, "nuit deja jouee")
            else: assert np.array_equal(p[s, :m + 2], q[s, :m + 2]), (cle, n, s, m); vues += int(not np.array_equal(p[s:], q[s:]))
    if cle not in Fa.NUIT and cle != "F11": assert vues > 0          # le nouvel avenir change bien la suite : le controle n'est pas vide


def test_nuit_sans_futur():
    """Changer une heure de la nuit ne change aucune position deja prise."""
    s = int(np.flatnonzero(D.NQ.nuit & X.ok)[1500])
    for k in (3, 9, 13):
        E = copy.deepcopy(D); r = np.random.default_rng(k); E.NQ.no[s, k + 1:16] *= np.exp(r.normal(0, .02, 15 - k)); E.NQ.nc[s, k:] *= np.exp(r.normal(0, .02, 15 - k)); X2 = Fa.contexte(E.NQ, E.court)
        for cle in Fa.NUIT:
            for (n, p), (_, q) in zip(Fa.variantes(cle, D, X), Fa.variantes(cle, E, X2)): assert np.array_equal(p[s, :k + 1], q[s, :k + 1]), (cle, n, k)


def test_gain_a_la_main():
    r = np.random.default_rng(3); pos = np.zeros((len(D.J), 390), np.float32); S = np.flatnonzero(X.ok)[r.choice(3000, 40, replace=False)]
    for s in S: a, b, c = np.sort(r.choice(np.arange(5, 389), 3, replace=False)); pos[s, a:b] = 1; pos[s, b:c] = -.5
    g, n = M.gains(D.NQ, pos)
    for s in S:
        p = pos[s]; k = [(i, p[i] - (p[i - 1] if i else 0)) for i in range(390) if p[i] != (p[i - 1] if i else 0)]; d = 28143.5 * 2 / D.NQ.o[s, 0]; att = sum(-q * D.NQ.o[s, i] for i, q in k) * d - 1.5 * sum(abs(q) for _, q in k); assert abs(att - g[s]) < 1e-3 and abs(n[s] - 3) < 1e-9
    assert (np.delete(g, S) == 0).all()


@pytest.mark.skipif("AUD" not in os.environ, reason="moteur de l'audit absent")
def test_zone_comme_l_audit(tmp_path, monkeypatch):
    import importlib.util, numba
    monkeypatch.setenv("NUMBA_CACHE_DIR", str(tmp_path)); numba.config.reload_config()          # cache a part : ailleurs, le meme fichier est charge sous un autre nom
    f = lambda n: importlib.util.spec_from_file_location("aud_" + n, os.path.join(os.environ["AUD"], n + ".py")); ch = lambda n: (lambda s, m: (s.loader.exec_module(m), m)[1])(f(n), importlib.util.module_from_spec(f(n)))
    class S: pass
    A = ch("strategies"); S.o, S.h, S.l, S.c, S.v, S.complete, S.contrat, S.jours = D.NQ.o, D.NQ.h, D.NQ.l, D.NQ.c, D.NQ.v, D.NQ.complete, D.NQ.contrat, D.J
    P = dict(Fa.variantes("F1", D, X))
    for a, p in ((1.0, 30), (.8, 15), (1.2, 5)):
        if p == 5: continue          # le moteur de l'audit reserve 16 trades par seance : insuffisant a pas 5
        t = A.zone(S, largeur=a, pas=p); q = np.zeros((len(D.J), 390), np.float32)
        for x in t: q[int(x[0]), int(x[2]):int(x[3]) + 1] = x[1]
        z = P[f"a={a} pas={p}"]; e = np.flatnonzero((q != z).any(1)); assert len(e) <= 6 and (e < 25).all(), (a, p, D.J[e][:10])
