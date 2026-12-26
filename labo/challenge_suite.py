"""Challenge 50K, seconde vague. Hypotheses : CH-REGLAGES, CH-Q1-HASARD, CH-LECTURE. Usage : python labo/challenge_suite.py reglages|hasard|lecture"""
import sys
import numpy as np, pandas as pd
from challenge import *
from challenge import _chemins


def exclus(W):
    """Seances sans zone : VIX de la veille au niveau du VIX a 3 mois ou au-dessus (V) ; annonce de la Fed (N)."""
    f = lambda n: D.table(D._A, f"donnees_libres/yahoo/jour/{n}.csv.gz")[0].assign(j=lambda d: d.t.str[:10]).set_index("j").c.dropna(); x = pd.concat([f("VIX"), f("VIX3M")], axis=1, join="inner"); i = np.searchsorted(x.index.to_numpy(str), W.J.astype(str)) - 1
    fed = {l.strip() for l in D.octets(*D.FED).decode().splitlines() if l[:1] in "12"}; return (i >= 0) & (x.iloc[:, 0].to_numpy() >= x.iloc[:, 1].to_numpy())[np.maximum(i, 0)], np.array([j in fed for j in W.J])


def sans(W, nom, hors, limite=1000.0, **k):
    d = W.T[nom][0]; g = ~hors[d]; W.T["_"] = tuple(x[g] for x in W.T[nom]); return W.jeu("_", limite, **k)


def reglages():
    W = Monde(); v, n = exclus(W); fin = "2026-10-21"; E = D.charger("ES"); X, _ = mes(W); es = np.isin(W.J, E.J); POOL = {p: W.seances(a, min(z, fin)) for p, (a, z) in RES.items()}; r = np.random.default_rng(9); SQ = {p: tirer(q, NB, H, 5, r) for p, q in POOL.items()}; Z = pile(W.jeu("Zone", 1000))
    print("seances exclues", {p: (round(float(v[q].mean()), 3), round(float(n[q].mean()), 3)) for p, q in POOL.items()}); PE = {p: q[es[q]] for p, q in POOL.items()}; SE = {p: tirer(q, NB, H, 5, np.random.default_rng(10)) for p, q in PE.items()}
    # frein : la zone filtree, decidee sur le NQ et executee sur le MES
    p_ = {j: i for i, j in enumerate(E.J)}; k = np.array([p_.get(j, -1) for j in W.J]); f = lambda x: np.where(k[:, None] >= 0, x[k], np.nan); c = pd.DataFrame(f(E.c)).ffill(axis=1).to_numpy(); u = ~np.isnan(f(E.c)); XE = tuple(np.ascontiguousarray(np.nan_to_num(np.where(u, f(x), c), nan=1.0)) for x in (E.o, E.h, E.l)) + (np.ascontiguousarray(np.nan_to_num(c, nan=1.0)),); dE = 5 * float(E.c[E.valide][-1, -1])
    bq = sans(W, "Zone + C2 + Q1", v | n); J = {"V sans VIX inverse": (pile(sans(W, "Zone", v)), {}, POOL, SQ), "N sans jours de la Fed": (pile(sans(W, "Zone", n)), {}, POOL, SQ), "BQ reglages challenge, frein 0": (pile(bq), {}, POOL, SQ), "BF memes reglages, frein MES": (pile(bq, bq, sans(W, "Zone + C2 + Q1", v | n, X=XE, dollars=dE, frais=4.5)), dict(frein=1750.0), PE, SE)}
    a = lambda P, S_, **k: {(p, NOM[q]): (jouer(P, S_[p], q, **k)[:, 0] == 2).mean() for p, q in CASES}; HB = 300; moy = lambda P, sq, **k: np.mean([(jouer(P, sq, q, **k)[:, 0] == 2).mean() for q in (EOD, TRAIL)]); b = []; t = []
    for nom, (P, k_, pool, S_) in J.items():
        x, z = pd.Series(a(P, S_, **k_)), pd.Series(a(Z, S_)); e = x - z; d = []
        for p, q in CASES: t.append(dict(candidat=nom, periode=p, plancher=NOM[q], **resume(jouer(P, S_[p], q, **k_)), zone_seule=z[p, NOM[q]]))
        for i in range(HB): q_ = np.random.default_rng((1000 if k_ == {} else 5000) + i); sq = tirer(tirer(pool["2011-2022"], 1, len(pool["2011-2022"]), 60, q_)[0], 600, H, 5, q_); d.append(moy(P, sq, **k_) - moy(Z, sq))
        m = e.groupby(level=0).mean(); b.append(dict(hypothese="CH-REGLAGES", comparaison=nom, **{f"ecart {i[0]} {i[1]}": w for i, w in e.items()}, moyenne_2011_2022=m["2011-2022"], moyenne_2023_2026=m["2023-2026"], borne_5=np.quantile(d, .05), borne_95=np.quantile(d, .95), p=(1 + (np.array(d) <= 0).sum()) / (HB + 1), tailles_ok=bool((m >= .05).all() and (e >= 0).all())))
    A = pd.read_csv(R / "challenge_hypotheses.csv"); A = A[A.hypothese == "CH-AJOUT"]; Y = pd.concat([A.drop(columns=["p_holm", "verdict"]), pd.DataFrame(b)], ignore_index=True); Y["p_holm_9"] = S.holm(Y.p.to_numpy()); Y["verdict"] = np.where(Y.tailles_ok & (Y.p_holm_9 < .05), "critere rempli", "non"); Y.round(4).to_csv(R / "challenge_reglages.csv", index=False); T = pd.DataFrame(t); T.round(4).to_csv(R / "challenge_reglages_taux.csv", index=False); print(Y.round(3).to_string()); print(T.round(3).to_string())


def hasard(B_=20000, C=200):
    W = Monde(); m = W.m; n = len(W.J); ok = W.seances("2011", "2026-12-23"); f = lambda s: _chemins_zone(W, s); L = {s: f(np.full(n, s)) for s in (-1, 0, 1)}; o0 = m.o[:, 0]; ve = np.full(n, np.nan)
    c = pd.DataFrame(m.c).ffill(axis=1).to_numpy()
    for s in range(1, n):
        i = next((i for i in range(s - 1, -1, -1) if W.ok[i] or m.contrat[i] != m.contrat[s]), None); ve[s] = c[i, -1] if i is not None and m.contrat[i] == m.contrat[s] else np.nan
    q1 = np.nan_to_num(np.sign(o0 - ve)).astype(int); vrai = W.jeu("Zone + Q1", 1000); G = {s: L[s][2] for s in L}; g = lambda x: np.where(x > 0, G[1], np.where(x < 0, G[-1], G[0])); assert np.abs(g(q1) - vrai[2]).max() < 1e-9
    t = lambda y: y.mean() / y.std() * len(y) ** .5; an = np.array([j[:4] for j in W.J]); act = ok[q1[ok] != 0]; gr = [act[an[act] == a] for a in np.unique(an[act])]; r = np.random.default_rng(11); PER = {"2011-2026": ok, "2011-2022": ok[W.J[ok] <= "2022-12-31"], "2023-2026": ok[W.J[ok] >= "2023"]}; T0 = {p: t(vrai[2][k]) for p, k in PER.items()}; tire = {p: np.zeros(B_) for p in PER}
    for b in range(B_):
        x = q1.copy()
        for k in gr: x[k] = q1[r.permutation(k)]
        y = g(x)
        for p, k in PER.items(): tire[p][b] = t(y[k])
    l = [dict(mesure="t par seance", periode=p, zone_seule=t(G[0][k]), q1=T0[p], hasard_moyen=tire[p].mean(), hasard_95=np.quantile(tire[p], .95), p=(1 + (tire[p] >= T0[p]).sum()) / (B_ + 1)) for p, k in PER.items()]
    SQ = {p: tirer(W.seances(*v), 1000, H, 5, np.random.default_rng(12)) for p, v in RES.items()}; taux_ = lambda P: np.array([(jouer(P, SQ[p], q)[:, 0] == 2).mean() for p, q in CASES]); v0, z0 = taux_(pile(vrai)), taux_(pile(L[0])); h = []
    for b in range(C):
        x = q1.copy()
        for k in gr: x[k] = q1[r.permutation(k)]
        h.append(taux_(pile(tuple(np.where((x > 0).reshape(-1, *[1] * (L[0][i].ndim - 1)), L[1][i], np.where((x < 0).reshape(-1, *[1] * (L[0][i].ndim - 1)), L[-1][i], L[0][i])) for i in range(4)))))
    h = np.array(h); l += [dict(mesure=f"reussite {NOM[q]}", periode=p, zone_seule=z0[i], q1=v0[i], hasard_moyen=h[:, i].mean(), hasard_95=np.quantile(h[:, i], .95), p=(1 + (h[:, i] >= v0[i]).sum()) / (C + 1)) for i, (p, q) in enumerate(CASES)]
    Y = pd.DataFrame(l); Y["p_fois_170"] = np.where(Y.mesure == "t par seance", np.minimum(1, Y.p * 170), np.nan); Y.round(6).to_csv(R / "challenge_q1_hasard.csv", index=False); print(Y.round(4).to_string())
    # trades gardes et trades refuses par Q1
    d, e, a, b = W.T["Zone"]; k = e * q1[d] < 0; X = W.X; g_ = 2 * W.ref * e / X[0][d, a] * (np.where(b < 0, X[3][d, np.where(b < 0, -b, 0)], X[0][d, np.minimum(np.abs(b), 389)]) - X[0][d, a]) - 3
    F_ = pd.DataFrame([dict(periode=p, trades=nom, nombre=int((c_ & np.isin(d, q)).sum()), gain_moyen=g_[c_ & np.isin(d, q)].mean(), gagnants=(g_[c_ & np.isin(d, q)] > 0).mean()) for p, q in PER.items() for nom, c_ in (("dans le sens de l'ouverture", ~k), ("a contre-sens", k))]); F_.round(4).to_csv(R / "challenge_q1_trades.csv", index=False); print(F_.round(3).to_string())


def _chemins_zone(W, permis):
    t = B.zone(W.m, permis=permis); W.T["_"] = W.table(t.assign(m_in=t.m_in + 1, m_out=np.where(t.m_out == 389, 390, t.m_out + 1)), 390, 389); return W.jeu("_", 1000)


def lecture():
    W = Monde(); r = np.random.default_rng(13); JX = {n: W.jeu(n, 1000 if n[0] == "Z" else 1e12) for n in ("Zone", "Zone + Q1", "Zone + C2 + Q1", "C inverse", "Supertrend A")}; b = []
    p = W.seances("2024-06-01", "2026-12-23"); sq = tirer(p, NB, H, 5, r)
    for n, x in JX.items():
        y = x[2][p]; c = np.r_[0, y.cumsum()]; z = {NOM[q]: resume(jouer(pile(x), sq, q)) for q in (EOD, TRAIL)}; b.append(dict(candidat=n, seances=len(p), gain_par_an=252 * y.mean(), t=S.t_hac(y), pire_baisse_du_soir=(c - np.maximum.accumulate(c)).min(), reussi_EOD=z["EOD"]["reussi"], reussi_trailing=z["trailing"]["reussi"], jours_median_EOD=z["EOD"]["jours_median"]))
    A = pd.DataFrame(b); p = W.seances("2026-11-02", "2026-12-23"); JX["Zone + C2"] = W.jeu("Zone + C2", 1000); N_ = pd.DataFrame([dict(candidat=n, seances=len(p), trades=int(x[3][p].sum()), gain=x[2][p].sum(), pire_jour=x[2][p].min(), sans_les_2_meilleures=np.sort(x[2][p])[:-2].sum()) for n, x in JX.items()])
    b = []; POOL = {q: W.seances(*v) for q, v in RES.items()}; S21 = {q: tirer(v, NB, 21, 5, r) for q, v in POOL.items()}; tout = W.seances("2011", "2026-12-23"); vrai = {q: np.array([tout[i:i + 21] for i in range(len(tout) - 21) if RES[q][0] <= W.J[tout[i]] <= RES[q][1]]) for q in RES}
    for n in ("Zone", "Zone + Q1", "Zone + C2 + Q1", "C inverse", "Supertrend A"):
        for k in (1, 2, 3, 4, 6):
            P = pile(W.jeu(n, 1000, n=k))
            for q, f in CASES: x, y = jouer(P, S21[q], f)[:, 0], jouer(P, vrai[q], f)[:, 0]; b.append(dict(candidat=n, mnq=k, periode=q, plancher=NOM[f], reussi=(x == 2).mean(), perdu=(x == 1).mean(), expire=(x == 0).mean(), reussi_histoire=(y == 2).mean(), perdu_histoire=(y == 1).mean()))
    T30 = pd.DataFrame(b); b = []; SQ = {q: tirer(v, NB, H, 5, r) for q, v in POOL.items()}; Z = JX["Zone"]
    for n, P, k in (("Zone", pile(Z), {}), ("Zone + Q1", pile(JX["Zone + Q1"]), {}), ("Zone + C2 + Q1", pile(JX["Zone + C2 + Q1"]), {}), ("S1 zone + Supertrend A en secours", pile(Z, somme(Z, JX["Supertrend A"])), dict(secours=2)), ("S2 zone + C inverse en secours", pile(Z, somme(Z, JX["C inverse"])), dict(secours=2)), ("Zone + Q1 + C inverse en secours", pile(JX["Zone + Q1"], somme(JX["Zone + Q1"], JX["C inverse"])), dict(secours=2))):
        for q, f in CASES: x = jouer(P, SQ[q], f, inactif=5, **k)[:, 0]; y = jouer(P, SQ[q], f, **k); b.append(dict(candidat=n, periode=q, plancher=NOM[f], reussi_sans_regle=(y[:, 0] == 2).mean(), jours_median_sans_regle=np.median(y[y[:, 0] == 2, 1]), vides_20_seances=(y[:, 3] >= 20).mean(), reussi_regle_5=(x == 2).mean(), perdu_plancher=(x == 1).mean(), perdu_inactivite=(x == 3).mean()))
    I = pd.DataFrame(b)
    for n, x in (("depuis_publication", A), ("depuis_q1", N_), ("30_jours", T30), ("inactivite", I)): x.round(4).to_csv(R / f"challenge_{n}.csv", index=False)
    print(A.round(3).to_string()); print(N_.round(2).to_string()); print(T30.round(3).to_string()); print(I.round(3).to_string())


if __name__ == "__main__": pd.set_option("display.width", 330); pd.set_option("display.max_columns", 60); dict(reglages=reglages, hasard=hasard, lecture=lecture)[sys.argv[1]]()
