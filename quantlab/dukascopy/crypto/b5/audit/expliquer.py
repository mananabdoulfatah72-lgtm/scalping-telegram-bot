"""Etape 1 : d'ou vient le t de 6,9 de la batterie 3 ? Decouverte seulement (2017-2021), deja ouverte. Analyse descriptive : aucun gain de strategie n'est calcule ici.
Programmes scelles de la batterie 3 lus sans modification."""
import json, os, sys
import numpy as np, pandas as pd
P_ = os.environ["P"]; sys.path.insert(0, P_ + "/crypto/b3/essai")
import gaz, demande
P = json.load(open(P_ + "/crypto/b3/essai/parametres.json")); p = P["demande"]; D = gaz.charger(P, "decouverte"); d = gaz.jouer(D, P); H = P["mouvement_habituel"]


def t_(x):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; return x.mean(), x.mean() / x.std(ddof=1) * np.sqrt(len(x)), len(x)


def pente(y, *X):
    """Moindres carres avec constante, erreurs robustes a la variance inegale (White) ; rend (pente, t) pour chaque variable et le R2."""
    A = np.column_stack([np.ones(len(y)), *X]); ok = np.isfinite(A).all(1) & np.isfinite(y); A, y = A[ok], np.asarray(y)[ok]; Q = np.linalg.inv(A.T @ A); b = Q @ A.T @ y; e = y - A @ b; V = Q @ (A.T * e ** 2) @ A @ Q * len(y) / (len(y) - A.shape[1]); return [(round(x, 3), round(x / np.sqrt(v), 2)) for x, v in zip(b[1:], np.diag(V)[1:])], round(1 - e @ e / ((y - y.mean()) @ (y - y.mean())), 3), len(y)


o, veille = D["o"], D["veille"]; saut = (o["09:35"] / veille - 1).to_numpy(); joue = d.joue.to_numpy() > 0; s = d.position.to_numpy(); u = d.nuit.to_numpy(); z = d.z.to_numpy(); an = d.index.year
print("1. Reproduction : moyenne %.3f, t %.2f, n %d (le coffre dit 0,453 ; 6,88 ; 317)" % t_((s * u)[joue])); m, t, n = t_((s * saut)[joue] * 1e4); print("   en points de base : %.1f (t %.2f) ; mouvement habituel du saut : %.0f pb" % (m, t, np.nanmedian(np.abs(saut / u)) * 1e4))
print("2. Toutes les seances, saut explique par z : pente, t", *pente(u, z)); r = pd.Series(z).rank(), pd.Series(u).rank(); ok = np.isfinite(z) & np.isfinite(u); print("   correlation des rangs %.3f" % pd.Series(z[ok]).corr(pd.Series(u[ok]), method="spearman"))
print("3. Valeurs extremes : sans les 10 plus grandes contributions, moyenne %.3f t %.2f n %d" % t_(np.sort((s * u)[joue])[:-10])); print("   part de sauts dans le sens prevu : %.1f %%" % (100 * np.mean((s * u)[joue] > 0)))
print("4. Par annee :", {int(a): tuple(round(x, 2) for x in t_((s * u)[joue & (an == a)])) for a in sorted(set(an))})
mois = d.index.month.to_numpy(); S = {"hiver nov-mars": np.isin(mois, [11, 12, 1, 2, 3]), "printemps avr-mai": np.isin(mois, [4, 5]), "ete juin-sept": np.isin(mois, [6, 7, 8, 9]), "octobre": mois == 10}; print("5. Par saison :", {k: tuple(round(x, 2) for x in t_((s * u)[joue & v])) for k, v in S.items()})
print("6. Hausse / baisse de la demande :", {k: tuple(round(x, 2) for x in t_((s * u)[joue & (s == v)])) for k, v in (("plus de demande", 1), ("moins de demande", -1))}); pa = d.pause.to_numpy(bool); print("7. Apres une pause / lendemain ordinaire :", {k: tuple(round(x, 2) for x in t_((s * u)[joue & v])) for k, v in (("pause", pa), ("ordinaire", ~pa))})
# temoins : la revision d'une autre nuit ne doit rien expliquer
for q, nom in ((1, "revision de la nuit SUIVANTE (futur)"), (-1, "revision de la nuit precedente"), (5, "revision 5 seances plus tard")): zz = pd.Series(z).shift(-q).to_numpy(); print("8. Temoin,", nom, ": pente, t", *pente(u, zz))
rng = np.random.default_rng(20261229); T = [t_((np.roll(s, k) * u)[(np.roll(s, k) != 0) & np.isfinite(u)])[1] for k in rng.choice(np.arange(20, len(s) - 20), 500, replace=False)]; print("9. 500 decalages en rond : t moyen %.2f, ecart type %.2f, maximum %.2f" % (np.mean(T), np.std(T), np.max(T)))
# quelle partie de la revision : echeances, chauffage ou climatisation, regions
F = D["T"] * 9 / 5 + 32; w = D["poids"]; V = pd.read_csv(P_ + "/crypto/b3/donnees/villes.csv"); J = D["jours"]; aligne = lambda x: pd.Series(x, J).reindex(d.index).to_numpy(); E = lambda x: aligne(demande.ecart(x, p)); moy = lambda X, ww: (X * ww).sum(-1) / ww.sum()
dj = moy(np.abs(F - 65), w); r = dj[:, 1] - dj[:, 0]; tr = {"jours 1-3": slice(0, 3), "jours 4-6": slice(3, 6), "jours 7-9": slice(6, 9), "jours 10-12": slice(9, 12)}; X = [E(r[:, k].sum(1)) for k in tr.values()]; print("10. Par echeance, seules :", {k: pente(u, x)[0][0] for k, x in zip(tr, X)}); print("    ensemble :", dict(zip(tr, pente(u, *X)[0])), "R2", pente(u, *X)[1])
ch, cl = moy(np.maximum(65 - F, 0), w), moy(np.maximum(F - 65, 0), w); X = [E((x[:, 1] - x[:, 0]).sum(1)) for x in (ch, cl)]; print("11. Chauffage et climatisation :", dict(zip(("chauffage", "climatisation"), pente(u, *X)[0])), "R2", pente(u, *X)[1]); tb = moy(F, w); print("    temperature simple (sans degres-jours) :", pente(u, E((tb[:, 1] - tb[:, 0]).sum(1)))[0])
lo, la = V.lon.to_numpy(), V.lat.to_numpy(); G = {"Nord-Est": (lo > -80.6) & (la > 38), "Centre-Nord": (lo <= -80.6) & (lo > -105) & (la > 38), "Sud": (lo > -105) & (la <= 38), "Ouest": lo <= -105}; X = [E((lambda y: (y[:, 1] - y[:, 0]).sum(1))(moy(np.abs(F[..., g] - 65), w[g]))) for g in G.values()]; print("12. Regions :", {k: int(g.sum()) for k, g in G.items()}, dict(zip(G, pente(u, *X)[0])), "R2", pente(u, *X)[1])
autres = {}
for f in ("SPY", "GLD", "USO"):
    c = P_ + f"/labo/donnees/etf5/{f}.csv.gz"
    if not os.path.exists(c): continue
    q = pd.read_csv(c, usecols=["t", "o", "c"]); q = q[q.t < "2022"]; q["j"], q["h"] = q.t.str[:10], q.t.str[11:16]; a = q[q.h == "09:35"].set_index("j").o; b = q.groupby("j").c.last().shift(1); g = (a / b - 1); g.index = pd.DatetimeIndex(g.index); g = g.reindex(d.index); autres[f] = pente((g / np.sqrt((g ** 2).rolling(30, min_periods=20).mean().shift(1))).to_numpy(), z)[0][0]
print("13. Temoin, autres marches (saut explique par z) :", autres)
