"""Audit : les candidates etudiees en detail, et ce que partagent les scripts suivants."""
import os, sys
os.environ.setdefault("NUMBA_NUM_THREADS", "1")
import numpy as np, pandas as pd
import prix, strategies as A, propfirm as F
S = prix.lire(); J = S.jours; OK = S.complete; TOUT = np.flatnonzero(OK)[14:]; q = lambda a, z="2026-12-31": TOUT[(J[TOUT] >= a) & (J[TOUT] <= z)]
PER = {"2011-2026": TOUT, "2011-2016": q("2011", "2016-12-31"), "2017-2022": q("2017", "2022-12-31"), "2023-2026": q("2023"), "depuis juin 2024": q("2024-06-01")}; DEUX = ("2011-2026", "depuis juin 2024"); G = F.charger("G", finance=False); H = 504
SIX = ["Zone", "Zone + Q1", "Zone + Q1, 2 MNQ", "Zone + Q1, 3 MNQ", "Zone + Q1, Supertrend en secours", "Zone + Q1, C inverse en secours"]; AUTRES = ["Zone + Q2", "Zone + Q1 + Q2", "Zone + C2", "Zone + C2 + Q1", "Zone + Q2, 2 MNQ"]; ONZE = SIX + AUTRES
REGLE = {"Zone": {}, "Zone + Q1": dict(q1=True), "Zone + Q2": dict(q2=True), "Zone + Q1 + Q2": dict(q1=True, q2=True), "Zone + C2": dict(c2=True), "Zone + C2 + Q1": dict(c2=True, q1=True)}


def lire_nom(nom):
    """'Zone + Q1, 2 MNQ' -> (regle de zone, taille, secours)."""
    b, *r = nom.split(", "); n = 1; s = None
    for x in r:
        if "MNQ" in x: n = int(x.split()[0])
        if "secours" in x: s = "C inverse" if "C inverse" in x else "Supertrend"
    return b, n, s


_c = {}
def trades(nom, st=(10, 3.0, 5), **k):
    b, n, s = lire_nom(nom); cle = (b, tuple(sorted(k.items()))); z = _c.setdefault(cle, A.zone(S, **(REGLE[b] | k))) if cle not in _c else _c[cle]
    if s is None: return z, None
    if ("st", st) not in _c: t, inv = A.supertrend(S, *st); _c["st", st] = (t, t[inv])
    return z, _c["st", st][1 if s == "C inverse" else 0]


def jeu(nom, frais=3.0, retard=0, n=None, limite=1000.0, vides=2, echelle=A.REFERENCE, gliss=2.0, st=(10, 3.0, 5), **k):
    z, s = trades(nom, st=st, **k); n = n or lire_nom(nom)[1]; r = (lambda t: A.retarder(S, t, retard)) if retard else (lambda t: t); f = lambda *t: A.journees(S, *t, n=n, frais=frais, limite=limite, gliss=gliss, echelle=echelle)
    a = f(r(z)); return F.Jeu(a) if s is None else F.Jeu(a, f(r(z), r(s)), secours=vides)


def reel(j, pool=None):
    """Gain et nombre de trades de chaque seance, dans l'ordre reel (regle du secours comprise)."""
    pool = np.flatnonzero(OK) if pool is None else pool; g = np.zeros(len(J)); nt = np.zeros(len(J), int); v = 0
    for d in pool: z = 1 if j.secours and v >= j.secours else 0; g[d] = j.G[z, d]; nt[d] = j.NT[z, d]; v = 0 if nt[d] else v + 1
    return g, nt


_t = {}
def tirage(p, moyenne=20, n=10_000, longueur=H, graine=1):
    c = (p, moyenne, n, longueur, graine)
    if c not in _t: _t[c] = F.tirages(PER[p] if isinstance(p, str) else np.array(p), n, longueur, moyenne, graine)
    return _t[c]


def taux(j, p, **k): r = F.simuler(j, tirage(p, **k), G); return float((r[:, 0] == F.REUSSI).mean()), float((r[:, 0] == F.PERDU).mean())
def lancer(f, l):
    """Reparti sur 4 processus."""
    from multiprocessing import get_context
    with get_context("fork").Pool(4) as p: return p.map(f, l, chunksize=1)
