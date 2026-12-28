"""Prix et articles INVENTES, aucun effet : le gain moyen par trade doit etre l'oppose des frais, pour les deux tests des nouvelles et pour le 60/40. Aucun vrai prix."""
import sys, os, time, numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]; import piste_nouvelles as T, piste6040 as S6, donnees6040 as D6, epreuve as E
J = np.array(D6.seances("2015-02-19", "2026-12-23")).astype("U10"); n = len(J); t0 = time.time(); G = {k: [] for k in ("continuation", "retour", "60/40 A", "60/40 B")}
for graine in range(40):
    g = np.random.default_rng(1000 + graine); lis, comp = g.random(n) > .02, g.random(n) > .01; f = 15000 * np.exp(np.cumsum(g.normal(0, .0005, (n, 390)), 1)); o = np.c_[np.full(n, 15000.0), f[:, :-1]]; mat = np.where(comp, f[:, 89] / o[:, 0] - 1, np.nan); fin = E.prix.NOTIONNEL["NQ"] * (o[:, 385] / o[:, 95] - 1)
    for t in ("continuation", "retour"): s = T.regles(t, J, g.gamma(3, 1, n), g.gamma(3, 1, n), lis, mat)["sens"]; G[t].append(E.net(s, fin, 3.0)[s != 0])
    nuit, jour = g.normal(0, .004, n), g.normal(0, .008, n); es, zn = np.cumsum(nuit + jour), np.cumsum(g.normal(0, .003, n)); P, _ = S6.signaux(J, es, zn); s = P.sens.reindex(J).fillna(0).to_numpy().astype(int); N = E.prix.NOTIONNEL["ES"]; G["60/40 A"].append(E.net(s, N * np.expm1(jour), 4.5)[s != 0]); G["60/40 B"].append(E.net(s, N * np.expm1(nuit + jour), 5.75)[s != 0])
for k, v in G.items(): x = np.concatenate(v); c = {"60/40 A": -4.5, "60/40 B": -5.75}.get(k, -3.0); z = (x.mean() - c) / (x.std() / np.sqrt(len(x))); print(f"{k:14s}{len(x):8d} trades | gain moyen {x.mean():7.2f} $ | attendu {c:6.2f} $ | ecart {z:5.2f} erreurs-types"); assert abs(z) < 3.5
print("duree", round(time.time() - t0), "s")
