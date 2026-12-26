"""Challenge 50K, troisieme et quatrieme vagues : melanges de la zone + Q1 avec C inverse ou le Supertrend A. Hypotheses : CH-MELANGE, CH-RELAIS-A, CH-MELANGE-LECTURE. Usage : python labo/challenge_melange.py taux|test|lecture|autour"""
import sys
import numpy as np, pandas as pd
from challenge import *
REF_ = "C inverse seule"; TESTS = ["ME zone + C inverse ensemble", "MS zone + Supertrend ensemble", "MU un seul contrat", "MR relais selon la marge", "Z2 zone a 2 MNQ"]; MA = "MA relais Supertrend / zone"; FREIN = dict(frein=1750.0)


def positions(W, nom):
    """Position tenue pendant chaque minute de chaque seance : -1, 0 ou 1."""
    p = np.zeros((len(W.J), 390), np.int8)
    for d, s, a, b in zip(*W.T[nom]): p[d, a:(1 - b if b < 0 else b)] = s
    return p


def un_contrat(W, premier, second):
    """Jamais plus d'un contrat : la position de premier, sinon celle de second. Meme sens au relais : on garde le contrat, sans nouvel ordre."""
    a, b = positions(W, premier), positions(W, second); p = np.where(a != 0, a, b); T = []
    for d in np.flatnonzero((p != 0).any(1)):
        c = np.r_[0, np.flatnonzero(np.diff(p[d])) + 1, 390]
        for i, j in zip(c[:-1], c[1:]):
            if p[d, i]: T.append((d, float(p[d, i]), i, -389 if j == 390 else -384 if j == 385 and a[d, 384] == 0 else j))      # 385 : C inverse finit a la cloture de 15 h 54, comme seule
    x = np.array(T); return x[:, 0].astype(int), x[:, 1], x[:, 2].astype(int), x[:, 3].astype(int)


def jeux(W, **k):
    W.T["MU"] = un_contrat(W, "Zone + Q1", "C inverse"); q, c, a = W.jeu("Zone + Q1", 1000, **k), W.jeu("C inverse", **k), W.jeu("Supertrend A", **k)
    return {REF_: (pile(c), {}), "Supertrend A seul": (pile(a), {}), "Zone + Q1 seule": (pile(q), {}), TESTS[0]: (pile(somme(q, c)), {}), TESTS[1]: (pile(somme(q, a)), {}), TESTS[2]: (pile(W.jeu("MU", **k)), {}), TESTS[3]: (pile(c, c, q), FREIN), TESTS[4]: (pile(W.jeu("Zone + Q1", 1000, n=2, **k)), {}), MA: (pile(a, a, q), FREIN)}


def lire_(x):
    z, d = x[:, 0], x[:, 1]; o = dict(reussi=(z == 2).mean(), perdu=(z == 1).mean(), jours_reussite=np.median(d[z == 2]) if (z == 2).any() else np.nan, jours_perte=np.median(d[z == 1]) if (z == 1).any() else np.nan, challenges_pour_un=1 / max((z == 2).mean(), 1e-9), seances_pour_un=d.mean() / max((z == 2).mean(), 1e-9))
    for n in (21, 42, 63): o |= {f"reussi_{n}": ((z == 2) & (d <= n)).mean(), f"perdu_{n}": ((z == 1) & (d <= n)).mean()}
    return o


def taux_melange():
    W = Monde(); r = np.random.default_rng(7); SQ = {p: tirer(W.seances(*v), NB, 2 * H, 5, r) for p, v in RES.items()}; JX, JS = jeux(W), jeux(W, retard=1, frais=7.0, gliss=6.0); b = []
    for n, (P, k) in JX.items():
        for p, q in CASES: x = jouer(P, SQ[p][:, :H], q, **k); y = jouer(P, SQ[p][:, H:], q, objectif=0.0, retrait=3600.0, **k); b.append(dict(candidat=n, periode=p, plancher=NOM[q], **lire_(x), reussi_et_retire=(x[:, 0] == 2).mean() * (y[:, 0] == 2).mean(), perte_2000=(jouer(P, SQ[p][:, :H], q, perte=2000.0, **k)[:, 0] == 2).mean(), couts_severes=(jouer(JS[n][0], SQ[p][:, :H], q, **k)[:, 0] == 2).mean()))
    T = pd.DataFrame(b); T.round(4).to_csv(R / "challenge_melange_taux.csv", index=False); print(T.round(3).to_string())


def test():
    W = Monde(); r = np.random.default_rng(7); SQ = {p: tirer(W.seances(*v), NB, 2 * H, 5, r)[:, :H] for p, v in RES.items()}; JX = jeux(W); f = lambda n: pd.DataFrame([dict(p=p, q=NOM[q], **lire_(jouer(JX[n][0], SQ[p], q, **JX[n][1]))) for p, q in CASES]).set_index(["p", "q"]); T = {n: f(n) for n in [REF_, *TESTS, MA, "Supertrend A seul"]}
    pool = W.seances(*RES["2011-2022"]); HB = 300; moy = lambda n, sq: np.mean([(jouer(JX[n][0], sq, q, **JX[n][1])[:, 0] == 2).mean() for q in (EOD, TRAIL)]); d = {n: [] for n in [*TESTS, MA]}
    for i in range(HB):
        q_ = np.random.default_rng(1000 + i); sq = tirer(tirer(pool, 1, len(pool), 60, q_)[0], 600, H, 5, q_); z = moy(REF_, sq)
        for n in d: d[n].append(moy(n, sq) - z)
    b = []
    for n in d:
        e = T[n].reussi - T[REF_].reussi; m = e.groupby(level=0).mean(); j = T[n].jours_reussite.xs("EOD", level=1); b.append(dict(melange=n, **{f"ecart {i[0]} {i[1]}": v for i, v in e.items()}, moyenne_2011_2022=m["2011-2022"], moyenne_2023_2026=m["2023-2026"], jours_2011_2022=j["2011-2022"], jours_2023_2026=j["2023-2026"], borne_5=np.quantile(d[n], .05), borne_95=np.quantile(d[n], .95), p=(1 + (np.array(d[n]) <= 0).sum()) / (HB + 1), gain_ok=bool((m >= .05).all() and (e >= 0).all()), vitesse_ok=bool((j <= 42).all())))
    Y = pd.DataFrame(b); Y["p_holm"] = np.r_[S.holm(Y.p.to_numpy()[:5]), S.holm(Y.p.to_numpy())[5]]; Y["verdict"] = np.where(Y.gain_ok & Y.vitesse_ok & (Y.p_holm < .05), "critere rempli", "non"); Y.round(4).to_csv(R / "challenge_melange_test.csv", index=False); print(Y.round(3).to_string()); print("MA moins Supertrend A seul (sans verdict)", (T[MA].reussi - T["Supertrend A seul"].reussi).round(3).to_dict())


def lecture():
    W = Monde(); r = np.random.default_rng(13); JX = jeux(W); p = W.seances("2024-06-01", "2026-12-23"); sq = tirer(p, NB, H, 5, r); tout = W.seances("2011", "2026-12-23"); b, g = [], []
    for n, (P, k) in JX.items():
        for q in (EOD, TRAIL): b.append(dict(candidat=n, departs="depuis juin 2024, blocs", plancher=NOM[q], **lire_(jouer(P, sq, q, **k))))
        for nom, a, z in (("2011-2022, ordre reel", "2011-02", "2022-12-31"), ("2023-2026, ordre reel", "2023", "2026-11-20"), ("oct. 2025 - nov. 2026, ordre reel", "2025-10-01", "2026-11-20")):
            i = np.flatnonzero((W.J[tout] >= a) & (W.J[tout] <= z)); s = np.array([np.r_[tout[j:j + H], np.full(max(0, H - len(tout[j:j + H])), -1)] for j in i])
            for q in (EOD, TRAIL): b.append(dict(candidat=n, departs=nom, plancher=NOM[q], **lire_(jouer(P, s, q, **k))))
        if n not in (TESTS[3], MA):
            for nom, v in RES.items(): y = P[2][0][W.seances(*v)]; g.append(dict(candidat=n, periode=nom, gain_par_seance=y.mean(), ecart_type=y.std(), sharpe=y.mean() / y.std() * 252 ** .5, seances_sans_trade=(P[3][0][W.seances(*v)] == 0).mean(), gain_par_risque=1e4 * 2 * y.mean() / y.var()))
    L, K_ = pd.DataFrame(b), pd.DataFrame(g); q, c, a = (JX[n][0][2][0] for n in ("Zone + Q1 seule", REF_, "Supertrend A seul")); C_ = pd.DataFrame([dict(periode=n, zone_c_inverse=np.corrcoef(q[k], c[k])[0, 1], zone_supertrend=np.corrcoef(q[k], a[k])[0, 1]) for n, k in ((n, W.seances(*v)) for n, v in RES.items())])
    for n, x in (("lecture", L), ("gains", K_), ("correlation", C_)): x.round(4).to_csv(R / f"challenge_melange_{n}.csv", index=False); print(x.round(3).to_string())


def plafond(j, limite=1000.0, gliss=4.0):
    """Limite de perte du jour sur l'ensemble du compte : tout est ferme a -limite, moins le glissement, et plus rien jusqu'au soir."""
    mi, ma, g, nt = (x.copy() for x in j)
    for d in np.flatnonzero((mi <= -limite).any(1)): k = int(np.argmax(mi[d] <= -limite)); g[d] = -limite - gliss; mi[d, k + 1:] = ma[d, k + 1:] = g[d]
    return mi, ma, g, nt


def autour():
    W = Monde(); r = np.random.default_rng(7); SQ = {p: tirer(W.seances(*v), NB, 2 * H, 5, r) for p, v in RES.items()}; SQ["depuis juin 2024"] = tirer(W.seances("2024-06-01", "2026-12-23"), NB, 2 * H, 5, np.random.default_rng(13)); q, z, c, a = W.jeu("Zone + Q1", 1000), W.jeu("Zone", 1000), W.jeu("C inverse"), W.jeu("Supertrend A"); cl, al = W.jeu("C inverse", 1000), W.jeu("Supertrend A", 1000); z2 = W.jeu("Zone + Q1", 1000, n=2)
    J = {"a zone d'origine + C inverse ensemble": (pile(somme(z, c)), {}), "a zone d'origine + Supertrend ensemble": (pile(somme(z, a)), {}), "a relais C inverse / zone d'origine": (pile(c, c, z), FREIN), "a relais Supertrend / zone d'origine": (pile(a, a, z), FREIN), "a zone d'origine a 2 MNQ": (pile(W.jeu("Zone", 1000, n=2)), {}),
         "b C inverse a 2 MNQ": (pile(W.jeu("C inverse", n=2)), {}), "b Supertrend A a 2 MNQ": (pile(W.jeu("Supertrend A", n=2)), {}),
         "c C inverse, limite du jour": (pile(cl), {}), "c Supertrend A, limite du jour": (pile(al), {}), "c zone + C inverse ensemble, limite du jour": (pile(plafond(somme(q, c))), {}), "c zone + Supertrend ensemble, limite du jour": (pile(plafond(somme(q, a))), {}), "c relais C inverse / zone, limite du jour": (pile(cl, cl, q), FREIN), "c relais Supertrend / zone, limite du jour": (pile(al, al, q), FREIN),
         "d zone + Q1, C inverse en secours": (pile(q, somme(q, c)), dict(secours=2)), "d zone + Q1, Supertrend en secours": (pile(q, somme(q, a)), dict(secours=2))}
    b = [dict(lecture=n, periode=p, plancher=NOM[t], **lire_(jouer(P, SQ[p][:, :H], t, **k))) for n, (P, k) in J.items() for p in SQ for t in (EOD, TRAIL)]
    for n, (P, k) in {"e zone + C inverse ensemble, puis zone + Q1": (pile(somme(q, c)), {}), "e relais Supertrend / zone, puis zone + Q1": (pile(a, a, q), FREIN), "e zone a 2 MNQ, puis zone + Q1": (pile(z2), {})}.items():
        for p in SQ:
            for t in (EOD, TRAIL): x, y, w = jouer(P, SQ[p][:, :H], t, **k), jouer(pile(q), SQ[p][:, H:], t, objectif=0.0, retrait=3600.0), jouer(P, SQ[p][:, H:], t, objectif=0.0, retrait=3600.0, **k); u = (x[:, 0] == 2).mean(); b.append(dict(lecture=n, periode=p, plancher=NOM[t], reussi=u, retrait_ensuite_zone=(y[:, 0] == 2).mean(), jours_retrait_zone=np.median(y[y[:, 0] == 2, 1]), retrait_ensuite_meme=(w[:, 0] == 2).mean(), jours_retrait_meme=np.median(w[w[:, 0] == 2, 1]), total_puis_zone=u * (y[:, 0] == 2).mean(), total_meme=u * (w[:, 0] == 2).mean()))
    T = pd.DataFrame(b); T.round(4).to_csv(R / "challenge_melange_autour.csv", index=False); e = T.lecture.str[0] == "e"; print(T[~e].dropna(axis=1, how="all").round(3).to_string()); print(T[e].dropna(axis=1, how="all").round(3).to_string())


if __name__ == "__main__": pd.set_option("display.width", 330); pd.set_option("display.max_columns", 60); dict(taux=taux_melange, test=test, lecture=lecture, autour=autour)[sys.argv[1]]()
