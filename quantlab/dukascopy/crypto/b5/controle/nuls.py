"""Mondes inventes sans avantage : part de t au-dela de 2, risque d'erreur de la correction pour essais multiples, nombre de candidates choisies a tort. usage : nuls.py graine nombre"""
import sys, json, numpy as np, monde as K, nuit as X, bilan as B, mesure as M
a, n = map(int, sys.argv[1:]); P = dict(K.P); P["statistique"] = dict(P["statistique"], tirages=50, tirages_familles=200)
for g in range(a, a + n):
    rng = np.random.default_rng(1000 + g); m = K.meteo(rng); c = K.cours(rng, m); D = X.charger(P, "decouverte", meteo=lambda z: m, cours=lambda z: c); N, V, k = X.Nuit(D, P), X.variantes(P), B.periode(D, *P["periodes"]["decouverte"]); J = B.grille(N, V); vol = B.regime(N, P); R = [B.chiffres(x, k, P, D, vol) for x in J]; tard = [M.t_((x["brut"] - x["cout"])[k], x["joue"][k], 5)[0] for x in B.grille(X.Nuit(D, P, retard=5), V)]
    joue = B.tableau(J, k, "joue"); ok = joue.sum(1) > 30; tb, p, _ = B.familles(B.tableau(J, k, "brut")[ok], joue[ok], P); fam = np.array([v["famille"] for v in V])[ok]
    print(json.dumps(dict(graine=g, trades=[int(joue.sum(1).min()), int(np.median(joue.sum(1)))], haut=float((tb >= 2).mean()), bas=float((tb <= -2).mean()), corrige=bool(p.min() < .05), net2=int(sum(r["t"] is not None and r["t"] >= 2 for r in R)), candidates=len(B.choisir(V, R, tard, P)), familles={f: float(tb[fam == f].mean()) for f in np.unique(fam)})), flush=True)
