"""Controle du moteur sur des prix INVENTES (marche au hasard), jamais sur les vrais. Chaque point a une reponse connue d'avance."""
import numpy as np, math, time, epreuve as E
g = np.random.default_rng(5); S = 900; t0 = time.time()
def marche(sens_cache=None, effet=0.0):
    pas = g.normal(0, .0005, (S, 406)); 
    if sens_cache is not None: pas[:, 21:401] += (sens_cache * effet / 380)[:, None]
    n = 5000 * np.exp(np.cumsum(pas, 1)); o = np.c_[np.full(S, 5000.0), n[:, :-1]]; b = np.abs(g.normal(0, .0003, (S, 406))); h, l = np.maximum(o, n) * (1 + b), np.minimum(o, n) * (1 - b); no = np.c_[o[:, :16], o[:, 16]]; return o[:, 16:], h[:, 16:], l[:, 16:], (no, h[:, :15], l[:, :15])
o, h, l, nuit = marche(); N = E.prix.NOTIONNEL["ES"]
assert (E.frais("ES", False, 1, 0), E.frais("ES", True, 1, 0), E.frais("NQ", False, 1, 0), E.frais("ES", False, 2, 0), E.frais("NQ", False, 1, 2)) == (4.5, 5.75, 3.0, 9.0, 5.0); print("frais : 4,50 $ ; 5,75 $ ; 3 $ ; doubles 9 $ ; +2 ticks 5 $")
b, t, f, av = E.trajet("ES", o, h, l, 5, 385, None); assert np.allclose(f, N * (o[:, 385] / o[:, 5] - 1)) and av == 21 and (b[:, :21] == 0).all() and (b[:, 21:401] <= t[:, 21:401]).all() and np.allclose(b[:, 21:401].min(1), N * (l[:, 5:385].min(1) / o[:, 5] - 1)); print("trajet de jour : entree 9 h 35, sortie 15 h 55, pire point exact")
b2, t2, f2, av2 = E.trajet("ES", o, h, l, 5, 385, nuit); no = nuit[0]; assert np.allclose(f2, N * (no[:, 16] / no[:, 0] - 1) + N * (o[:, 385] / o[:, 0] - 1)) and av2 == 0; print("trajet de nuit : 18 h a 15 h 55 exact")
s = g.choice([-1, 0, 1], S, p=[.25, .5, .25]); a = E.niveau(s, b, t, f, av, 4.5); assert np.allclose(a[2][s < 0], -f[s < 0] - 4.5) and np.allclose(a[0][s < 0][:, 200], (-t[s < 0][:, 200] - 4.5).astype(np.float32)) and (a[0][s == 0] == 0).all() and (a[0][:, :21] == 0).all(); print("vente = miroir de l'achat, frais retires une fois")
x = E.net(s, f, 4.5); m = E.mesures(s, f, 4.5); y = x[s != 0]; assert abs(m["net"] - y.sum()) < 1e-6 and m["trades"] == (s != 0).sum() and abs(m["facteur"] - y[y > 0].sum() / -y[y < 0].sum()) < 1e-9 and abs(m["sans_meilleures"] - (y.sum() - np.sort(y)[-math.ceil(len(y) / 100):].sum())) < 1e-6; print("mesures : recalcul direct identique")
gr = g.integers(0, 12, S); R = E.redistribuer(s, gr, g, 300); assert all((np.bincount(gr[r == k], minlength=12) == np.bincount(gr[s == k], minlength=12)).all() for r in R for k in (-1, 0, 1)) and (R != s).any(); print("redistribution : meme nombre d'achats, de ventes et de repos dans chaque groupe")
# aucun effet : la place parmi le hasard doit etre uniforme (5 % au-dessus de 95 %) ; effet plante : il doit etre retrouve
def essai(effet):
    c = g.choice([-1, 1], S); joue = g.random(S) < .5; o, h, l, _ = marche(c * joue, effet); f = E.prix.NOTIONNEL["ES"] * (o[:, 385] / o[:, 5] - 1); s = (c * joue).astype(int); v = E.totaux(s[None], f, 4.5)[0]; return E.rang(v, E.totaux(E.redistribuer(s, gr, g, 400), f, 4.5)), E.rang(v, E.totaux(E.sens_au_sort(s, g, 400), f, 4.5)), E.t_moyen(E.net(s, f, 4.5)[s != 0]), E.net(s, f, 4.5)[s != 0].mean()
Z = np.array([essai(0.0) for _ in range(200)]); print("aucun effet, 200 essais : au-dessus de 95 %% du hasard %.1f %% et %.1f %% (attendu 5 %%), t moyen %.2f, gain moyen %.1f $ (attendu -4,5 $)" % (*(100 * (Z[:, :2] > .95).mean(0)), Z[:, 2].mean(), Z[:, 3].mean())); assert (np.abs((Z[:, :2] > .95).mean(0) - .05) < .045).all() and abs(Z[:, 3].mean() + 4.5) < 5
W = np.array([essai(.002) for _ in range(30)]); print("effet plante de 0,20 %% : gain moyen %.1f $ (attendu %.1f $), place moyenne %.3f et %.3f" % (W[:, 3].mean(), .002 * N - 4.5, W[:, 0].mean(), W[:, 1].mean())); assert abs(W[:, 3].mean() - (.002 * N - 4.5)) < 6 and W[:, :2].mean() > .97
# pire baisse : second calcul, seance par seance puis minute par minute (le challenge a son propre controle : controle_bulenox.py)
niv = E.niveau(s, b, t, f, av, 4.5); p = E.pire_baisse(niv); solde = haut = pire = 0.0; ou = None
for i in range(S):
    creux = min(solde + float(niv[0][i].min()), solde + niv[2][i])
    if haut - creux > pire: pire, ou = haut - creux, i
    solde += niv[2][i]; haut = max(haut, solde)
assert abs(p["montant"] - pire) < .01 and p["creux"] == ou and p["montant"] >= E.mesures(s, f, 4.5)["pire_baisse"] - 1e-6; u = np.cumsum(niv[2]); m_ = -1 if p["sommet"] < 0 else p["sommet"]; assert (0.0 if m_ < 0 else u[m_]) == max(0.0, u[:p["creux"]].max() if p["creux"] else 0.0) and (p["retour"] is None or u[p["retour"]] >= (0.0 if m_ < 0 else u[m_]) > u[p["creux"]:p["retour"]].max(initial=-1e9)); print("pire baisse, seance comprise : second calcul identique, dates exactes")
k = dict(net=1.0, t=3.0, sharpe_haut=2.0, sans_meilleures=1.0, pire_baisse=900.0); ok = dict(reussi=.8, bas=.7); V = lambda **q: E.verdict(k, k, {**k, **q}, (.99, .99), 1.0, (0.0,), ok, (.99, .99))[0]
assert (V(), V(t=4.0), V(t=2.0), V(t=2.0, sharpe_haut=.5), E.verdict(k, k, {**k, "t": 4.0}, (.99, .99), 1.0, (0.0,), dict(reussi=.8, bas=.55), (.99, .99))[0], E.verdict({**k, "net": -1.0}, None, None, None, None, None)[0]) == ("indice a confirmer", "candidate", "non conclue", "rejetee", "indice a confirmer", "non conclue"); print("verdicts : six cas connus, six reponses justes | duree", round(time.time() - t0, 1), "s")
