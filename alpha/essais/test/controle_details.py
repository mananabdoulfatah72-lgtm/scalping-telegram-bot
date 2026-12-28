"""Decoupages et regimes : second calcul, ecrit autrement, sur des nombres INVENTES. Puis dates des regimes : rien de la seance elle-meme."""
import os, sys, time, datetime as dt, collections, statistics, numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]; import epreuve as E, regimes as G, donnees6040 as D6
g = np.random.default_rng(9); t0 = time.time(); J = np.array(D6.seances("2016-01-04", "2022-12-30")).astype("U10"); n = len(J); s = g.choice([-1, 0, 1], n, p=[.3, .4, .3]); f = g.normal(0, 200, n); d = dict(J=J, sens=s, t=(None, None, f, 0), classe=g.integers(0, 3, n), hausse=(g.random(n) < .6).astype(float), fed=g.random(n) < .03); O = E.details(d, 4.5)
gains = [(dt.date.fromisoformat(J[i]), int(s[i]), s[i] * f[i] - 4.5, i) for i in range(n) if s[i]]; total = sum(x[2] for x in gains)
for k in ("annee", "mois", "jour de semaine", "volatilite", "tendance", "fed", "sens"): assert abs(sum(v["net"] for v in O[k].values()) - total) < 1e-6 and sum(v["trades"] for v in O[k].values()) == len(gains) and sum(v["seances"] for v in O[k].values()) == n
NOMS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi"]; cles = {"annee": lambda x: str(x[0].year), "mois": lambda x: f"{x[0].month:02d}", "jour de semaine": lambda x: NOMS[x[0].weekday()], "volatilite": lambda x: E.VOLATILITE[d["classe"][x[3]]], "fed": lambda x: "jour de Fed" if d["fed"][x[3]] else "autre jour", "sens": lambda x: "achats" if x[1] > 0 else "ventes"}
for k, c in cles.items():
    T = collections.defaultdict(list); [T[c(x)].append(x[2]) for x in gains]
    for v, l in T.items(): r = O[k][v]; assert r["trades"] == len(l) and abs(r["net"] - sum(l)) < 1e-6 and abs(r["gagnants"] - sum(y > 0 for y in l) / len(l)) < 1e-12 and abs(r["facteur"] - sum(y for y in l if y > 0) / -sum(y for y in l if y < 0)) < 1e-9 and abs(r["t"] - statistics.mean(l) / (statistics.stdev(l) / len(l) ** .5)) < 1e-9
for nom, c in (("semaines", lambda x: x[0].isocalendar()[:2]), ("mois civils", lambda x: (x[0].year, x[0].month))):
    T = collections.defaultdict(float)
    for x in gains: T[c(x)] += x[2]
    r = O["regularite " + nom]; v = list(T.values()); assert r["actifs"] == len(v) and abs(r["gagnants"] - sum(y > 0 for y in v) / len(v)) < 1e-12 and abs(r["mediane"] - statistics.median(v)) < 1e-6 and abs(r["pire"] - min(v)) < 1e-6
b = h = 0.0; att = pire = 0
for i in range(n):
    b += s[i] * f[i] - 4.5 if s[i] else 0.0
    if b >= h: h = b; att = 0
    else: att += 1
    pire = max(pire, att)
assert abs(O["plus_longue_attente_d_un_sommet"] - pire) <= 1, (O["plus_longue_attente_d_un_sommet"], pire); print("decoupages : identiques a un second calcul,", len(gains), "trades inventes")
x = 100 * np.exp(np.cumsum(g.normal(0, .01, n))); a = G.au_dessus_200(x); q = [float(x[i - 1] > sum(x[i - 200:i]) / 200) for i in range(200, n)]; assert np.isnan(a[:200]).all() and (a[200:] == q).all(); y = x.copy(); y[900:] = 1.0; assert (G.au_dessus_200(y)[200:901] == a[200:901]).all(); print("tendance : calculee avec les seances d'avant seulement")
o = np.full((6, 390), 100.0); c = np.full((6, 390), 101.0); o[3:], c[3:] = 200.0, 202.0; r = G.niveau_chaine(o, c, np.array([1, 1, 1, 2, 2, 2]), np.array([1, 1, 0, 1, 1, 1], bool)); assert np.allclose(np.log(r[[0, 1, 3, 4, 5]]), np.log(1.01) * np.array([1, 1, 2, 2, 2])) and np.isnan(r[2]); print("changement de contrat : l'ecart de prix n'entre pas dans le niveau")
v = G.vix_veille(np.array(["2016-01-04", "2020-03-16", "2026-12-23"])); print("VIX de la veille :", v, "| duree", round(time.time() - t0, 1), "s")
