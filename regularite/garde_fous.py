"""Garde-fous du point 9 du protocole, hors jumeaux : `python garde_fous.py hasard|frais|decomposition|explication`. Rien n'est regle ici : lectures sur la chaine gelee."""
import json, os, sys, time
import numpy as np, pandas as pd
from numba import njit, prange
import prix, gele, chaine as Ch, familles as Fa, moteur as M, modele2 as M2, mesures as Me, candidates as Po
PER = {"2014-2026": (2014, 2026), **Ch.PERIODES}


@njit(cache=True, parallel=True)
def _tirages(seg, deb, px, no, mo, d, dq, de, groupe, B, graine):
    """Memes positions, mouvements d'une autre seance du meme groupe (permutation dans chaque groupe). seg : (type, debut, fin, position)."""
    S = len(deb) - 1; NG = groupe.max() + 1; out = np.zeros((B, S))
    for b in prange(B):
        np.random.seed(graine + b); ech = np.arange(S)
        for g in range(NG): ix = np.flatnonzero(groupe == g); ech[ix] = ix[np.random.permutation(len(ix))]
        for s in range(S):
            j = ech[s]; t = 0.0
            for k in range(deb[s], deb[s + 1]):
                q, a, z, p = seg[k]; a = int(a); z = int(z)
                t += p * (px[j, z] - px[j, a]) * d[j] if q == 0 else p * (no[j, z] - no[j, a]) * dq[j] if q == 1 else p * (mo[j, z] - mo[j, a]) * de[j]
            out[b, s] = t
    return out


def segments(dt, i):
    L = []; deb = [0]
    for s in i:
        for q, A in ((0, dt["jour"]), (1, dt["nuit"]), (2, dt["nuit_es"])):
            x = A[s]; c = np.flatnonzero(np.diff(np.r_[0.0, x, 0.0]))
            for a, z in zip(c[:-1], c[1:]):
                if x[a] != 0: L.append((q, a, z, x[a]))
        deb.append(len(L))
    return np.array(L or [(0, 0, 0, 0)], float), np.array(deb)


def hasard(B=10_000):
    D, X, Y, an, P, GS, K, z = gele.charger(controle=False); i = np.flatnonzero(X.ok & (an >= 2014)); q, e = D.NQ, D.ES; w = lambda m: np.where(m.nuit[i], prix.NOTIONNEL[m.nom] / np.where(m.nuit[i], m.no[i, 0], 1), 0.0); f = lambda m: np.where(m.nuit[i][:, None], m.no[i], 0.0); per = np.digitize(an[i], [2019, 2023]); gr = np.zeros(len(i), np.int64); n = 0
    for p in range(3):          # groupes de 40 seances de volatilite voisine, dans la meme periode ; nuits absentes a part
        for nu in (False, True):
            k = np.flatnonzero((per == p) & (q.nuit[i] == nu)); o = k[np.argsort(X.s20[i][k])]
            for u in np.array_split(o, max(1, len(o) // 40)): gr[u] = n; n += 1
    R = {}
    for nom, k in K.items():
        g, dt = k.marche_avant(250, detail=True); brut = k.marche_avant(250, frais=0.0); cout = (brut - g)[i]; sg, db = segments(dt, i); O = _tirages(sg, db, M.executions(q)[i], f(q), f(e), M.dollars(q)[i], w(q), w(e), gr, B, 11) - cout; v = O.sum(1); vrai = g[i].sum(); R[nom] = dict(gain=float(vrai), hasard_moyen=float(v.mean()), hasard_ecart=float(v.std()), hasard_max=float(v.max()), p=float((1 + (v >= vrai).sum()) / (B + 1)), **{f"p_{a}": float((1 + (O[:, an[i] >= a].sum(1) >= g[i][an[i] >= a].sum()).sum()) / (B + 1)) for a in (2019, 2023)}); print(nom, {a: round(b, 4) for a, b in R[nom].items()}, flush=True)
    return R


def frais():
    D, X, Y, an, P, GS, K, z = gele.charger(controle=False); L = []
    for nom, k in K.items():
        for quoi, a in (("3 $ (reference)", {}), ("6 $", dict(frais=2.0)), ("9 $", dict(frais=3.0)), ("sans frais", dict(frais=0.0)), ("retard 1 min", dict(retard=1)), ("retard 5 min", dict(retard=5)), ("6 $ et retard 1 min", dict(frais=2.0, retard=1))):
            g = k.marche_avant(250, **a)
            for p, (u, v) in PER.items(): i = X.ok & (an >= u) & (an <= v); r = Me.resume(g[i], D.J[i]); L.append(dict(candidate=nom, essai=quoi, periode=p, **{c: round(float(r[c]), 4) for c in ("total", "t", "sharpe", "semaines", "mois", "pf")}))
    return L


def decomposition():
    D, X, Y, an, P, GS, K, z = gele.charger(controle=False); L = []; un = np.where(X.ok, 1.0, 0.0)
    def ligne(quoi, g):
        for p, (u, v) in PER.items(): i = X.ok & (an >= u) & (an <= v); r = Me.resume(g[i], D.J[i]); L.append(dict(quoi=quoi, periode=p, **{c: round(float(r[c]), 4) for c in ("total", "t", "sharpe", "semaines", "mois", "pf", "part10")}))
    for c in ("C", "M", "M2", "F12", "F1"): ligne(f"{c}, fraction, taille ajustee", GS[c]); ligne(f"{c}, 1 MNQ constant", (M.gains_nuit if c in Fa.NUIT else M.gains)(D.NQ, P[c])[0])
    for nom, src in (("C", ("C",)), ("C + M", ("C", "M")), ("C + M + nuit (= K3)", ("C", "M", "F12")), ("M + nuit", ("M", "F12")), ("C + nuit", ("C", "F12")), ("M seul", ("M",)), ("M2 (= K5)", ("M2",)), ("C + M2 + nuit", ("C", "M2", "F12"))): ligne(f"{nom}, contrats entiers, 250 $", Po.Candidate(nom, D, X, Y, P, GS, 2026, sources=src).marche_avant(250))
    for n in ("K1", "K2", "K3", "K4", "K5"):
        k = K[n]; g = np.zeros(len(an))
        for a in k.annees: q = np.flatnonzero(X.ok & (an == a)); j, nu = k.cibles(a, q); g[q] = M._gains(j, M.executions(D.NQ)[q], M.dollars(D.NQ)[q], M.FRAIS["NQ"])[0] + Po.nuits(D.NQ, nu, q, M.FRAIS_NUIT["NQ"])[0]
        ligne(f"{n}, fractions", g * 250)
    return L


if __name__ == "__main__":
    t = time.time(); r = globals()[sys.argv[1]](); json.dump(r, open(f"resultats/garde_{sys.argv[1]}.json", "w"), ensure_ascii=False, indent=1); print(sys.argv[1], round(time.time() - t), "s")
    if isinstance(r, list): d = pd.DataFrame(r); c = d.columns[0] if "essai" not in d else ["candidate", "essai"]; print(d.pivot(index=c, columns="periode", values="t").round(2).to_string()); print(d.pivot(index=c, columns="periode", values="sharpe").round(2).to_string())
