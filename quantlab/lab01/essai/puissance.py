"""Chances de chaque verdict, sur des mouvements INVENTES. Des vrais fichiers ne servent que : les seances utilisables, l'ecart-type passe, les frais, et les correlations entre marches (mesurees separement la nuit et le jour).
Effet suppose : mouvement du jour (en ecarts-types) = -beta x (nuit du marche - moyenne des marches) + bruit. Seule la condition « mieux que 95 % des tirages au hasard » est laissee de cote : elle est toujours remplie quand le t net atteint 2. `python puissance.py <beta> <graine> <tirages>`"""
import copy, json, os, sys
import numpy as np, pandas as pd
import donnees as D, mesures as M, regle as R
P = json.load(open("parametres.json")); B, S = P["paniers"], P["seuils"]; d0 = os.environ["DONNEES"]


def cadre():
    """Presence, ecarts-types, frais. Les mouvements reels sont effaces avant de sortir d'ici."""
    V = B["validation"]["marches"]; T = {m: D.futures(d0, m, P) for m in V}; X, X2 = (R.preparer(T, V, R.frais_futures(P, f), P) for f in (1., S["frais_double"])); u = np.where(X["ok"], X["jour"] / X["s"], np.nan); cor = {"nuit": pd.DataFrame(X["z"]).corr().values, "jour": pd.DataFrame(u).corr().values}
    Q = {m: D.cotations(d0, m, P) for m in B["decouverte"]["marches"]}; Y = R.preparer(Q, B["decouverte"]["marches"], R.frais_fixes(P["frais_pb_decouverte"]), P); F = {m: D.fonds(d0, m, P, "fonds") for m in B["fonds"]["marches"]}; G = R.preparer(F, B["fonds"]["marches"], R.frais_fixes({m: 0. for m in F}), P)
    N = copy.deepcopy(P); N["nettoyage"]["exclusions_apres_entree"] = False; X3 = R.preparer({m: D.futures(d0, m, N) for m in V}, V, R.frais_futures(P, 1.), P); assert (X3["ok"] | ~X["ok"]).all()          # la version connue a 9 h ecarte moins de seances
    for x in (X, X2, X3, Y, G): x.pop("z"); x.pop("jour"); x.pop("nuit")
    return V, X, X2, X3, Y, G, cor


def tirer(rng, ok, L, beta):
    n = len(ok); v = np.exp(.35 * rng.standard_normal((n, 1))); v /= np.sqrt(np.exp(2 * .35 ** 2)); choc = lambda A: (rng.standard_normal((n, len(A))) @ A.T) * v * np.sqrt(3 / rng.chisquare(5, (n, 1)))          # queues epaisses communes a la seance, variance 1
    z = np.where(ok, choc(L["nuit"]), np.nan); vu = ok.any(axis=1); c = np.zeros((n, 1)); c[vu, 0] = np.nanmean(z[vu], axis=1); return z, -beta * (z - c) + choc(L["jour"])


def un(rng, V, X, X2, X3, Y, G, cor, beta):
    ch = lambda noms: {k: np.linalg.cholesky(cor[k][np.ix_([V.index(m) for m in noms], [V.index(m) for m in noms])]) for k in cor}; out = {}; an = X["index"].year.values
    z3, u = tirer(rng, X3["ok"], ch(V), beta); z = np.where(X["ok"], z3, np.nan); _, b3, f3 = R.gains(R.positions(z3, B["validation"]["cotes"], B["validation"]["minimum"]), dict(X3, jour=u * X3["s"]), True); x = dict(X, jour=u * X["s"]); x2 = dict(X2, jour=u * X2["s"]); W = R.positions(z, B["validation"]["cotes"], B["validation"]["minimum"]); k, b, f = R.gains(W, x, True); f2 = R.gains(W, x2, True)[2]
    e = R.poids_etude(dict(X, nuit=z * X["s"]), 4); etude = R.gains(e, x, False)[1].mean() * 2
    c = [V.index(m) for m in B["compte"]["marches"]]; y = {q: x[q][:, c] for q in ("jour", "s", "frais", "ok")}; _, bm, fm = R.gains(R.positions(z[:, c], 1, 2), y, True)
    n3 = B["decouverte"]["marches"]; z, u = tirer(rng, Y["ok"], ch(n3), beta); _, bd, fd = R.gains(R.positions(z, 1, 3), dict(Y, jour=u * Y["s"]), True); n4 = B["fonds"]["marches"]; z, u = tirer(rng, G["ok"], ch(n4), beta); _, bf, _ = R.gains(R.positions(z, 1, 3), dict(G, jour=u * G["s"]), True)
    for s, g in R.SENS.items():
        net = g * b - f; t, tb, td = (float(M.t_prudent(q, P)) for q in (net, g * b, g * bd - fd)); haut = g * bd.mean() + 1.96 * bd.std(ddof=1) / len(bd) ** .5
        preuve = (t >= S["t_net"], td >= S["t_net"] and t >= S["t_net_confirmation"]); rejet = tb < S["t_brut_arret"] or (haut < fd.mean() and not preuve[0]); solide = dict(annees=all(net[an[k] == a].mean() > 0 for a in np.unique(an[k])), cotations=g * bd.mean() > 0, fonds=g * bf.mean() > 0, micros=(g * bm - fm).mean() > 0, ecart_double=(g * b - f2).mean() > 0, sans_5=np.sort(net)[:-S["meilleures_retirees"]].mean() > 0, connu_a_9h=(g * b3 - f3).mean() > 0)
        out[s] = dict(rejetee=rejet, suivre=not rejet and any(preuve) and all(solide.values()), voie1=preuve[0], voie2=preuve[1], t_net=t, t_brut=tb, t_net_dec=td, brut=float(g * b.mean()), net=float(net.mean()), sd=float(b.std()), micros_net=float((g * bm - fm).mean()), micros_sd=float(bm.std()), etude=g * etude, **{"s_" + q: v for q, v in solide.items()})
    return out


if __name__ == "__main__":
    beta, graine, n = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]); C = cadre(); rng = np.random.default_rng(graine); L = [un(rng, *C, beta) for _ in range(n)]
    for s in R.SENS:
        t = pd.DataFrame([x[s] for x in L]).astype(float); m = t.mean(); print(f"beta {beta:+.3f} {s:12}: rejetee {m.rejetee:.1%}, a suivre {m.suivre:.2%}, non tranchee {1 - m.rejetee - m.suivre:.1%} | voie 1 {m.voie1:.1%}, voie 2 {m.voie2:.1%} | brut {m.brut:+.4f}, net {m.net:+.4f}, ecart-type {m.sd:.3f} -> t brut {m.t_brut:+.2f}, t net {m.t_net:+.2f}, t net decouverte {m.t_net_dec:+.2f} | Sharpe net {m.net / m.sd * 252 ** .5:+.2f}, micros {m.micros_net / m.micros_sd * 252 ** .5:+.2f} | mesure de l'etude {m.etude:+.1f} pb | conditions " + ", ".join(f"{q[2:]} {m[q]:.0%}" for q in m.index if q.startswith("s_")))
