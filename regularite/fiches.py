"""Tout ce que demande le rapport, par candidate, a 250 $ par seance en contrats entiers : trades, seances, meilleures journees, tailles, intervalles, preuves. Ecrit resultats/fiches.json."""
import json, time
import numpy as np, pandas as pd
import prix, gele, chaine as Ch, challenge as Cp, familles as Fa, moteur as M, modele2 as M2, mesures as Me, candidates as Po, enregistrer as En
PER = {"2014-2026": (2014, 2026), "2019-2026": (2019, 2026), **Ch.PERIODES}


def episodes(D, dt, i):
    """Un trade = une position du meme sens, de son ouverture a sa fermeture (les changements de taille en font partie). Rend (seance, gain net, minutes, contrats au plus fort)."""
    L = []; q, e = D.NQ, D.ES; px = M.executions(q); d = M.dollars(q)
    def lire(A, P, dd, f, s, pas):
        x = np.r_[0.0, A[s], 0.0]; c = np.sign(x); b = np.flatnonzero(np.diff(c) != 0)
        for a, z in zip(b[:-1], b[1:]):
            if c[a + 1] != 0: p = x[a + 1:z + 1]; g = (p * np.diff(P[s, a:z + 1])).sum() * dd[s] - f * (abs(p[0]) + np.abs(np.diff(p)).sum() + abs(p[-1])); L.append((s, g, (z - a) * pas, np.abs(p).max()))
    for s in i:
        lire(dt["jour"], px, d, M.FRAIS["NQ"], s, 1)
        if q.nuit[s] and np.abs(dt["nuit"][s]).any(): lire(dt["nuit"], q.no, [prix.NOTIONNEL["NQ"] / q.no[s, 0]] * (s + 1), M.FRAIS_NUIT["NQ"], s, 60)
        if e.nuit[s] and np.abs(dt["nuit_es"][s]).any(): lire(dt["nuit_es"], e.no, [prix.NOTIONNEL["ES"] / e.no[s, 0]] * (s + 1), M.FRAIS_NUIT["ES"], s, 60)
    return np.array(L)


def intervalles(g, J, B=4000):
    """Intervalles a 95 % par blocs de 20 seances : Sharpe, gain par seance, semaines et mois positifs (semaines et mois : blocs de 4 semaines, 3 mois)."""
    x = g[Cp.blocs(3, B, len(g), len(g), 20.0)]; s = x.mean(1) / x.std(1) * 252 ** .5; d = pd.Series(g, pd.to_datetime(J)); q = lambda v: [round(float(a), 4) for a in np.quantile(v, [.025, .975])]; w = d.resample("W-FRI"); w = (w.sum()[w.count() > 0] > 0).to_numpy(float); m = (d.resample("MS").sum() > 0).to_numpy(float)
    return dict(sharpe=q(s), par_seance=q(x.mean(1)), semaines=q(w[Cp.blocs(4, B, len(w), len(w), 4.0)].mean(1)), mois=q(m[Cp.blocs(5, B, len(m), len(m), 3.0)].mean(1)))


if __name__ == "__main__":
    t0 = time.time(); D, X, Y, an, P, GS, K, z = gele.charger(controle=False); T, _ = M2.tendance(X); dv = X.ok & (an <= 2018); q1, q2 = np.nanquantile(X.s20[dv], [1 / 3, 2 / 3]); REG = {"volatilité basse": X.s20 < q1, "volatilité moyenne": (X.s20 >= q1) & (X.s20 < q2), "volatilité haute": X.s20 >= q2, "après une hausse de 20 séances": T[:, 1] >= 0, "après une baisse de 20 séances": T[:, 1] < 0}; S = {}; I = X.ok & (an >= 2014); i = np.flatnonzero(I); G = {}
    for n, k in K.items():
        g, dt = k.marche_avant(250, detail=True); G[n] = g; E = episodes(D, dt, i); assert abs(E[:, 1].sum() - g[i].sum()) < 1e-3, (n, E[:, 1].sum(), g[i].sum()); f = dict(periodes={}, annees={}, regimes={}, tailles={}, trades={})
        for p, (a, b) in PER.items():
            j = I & (an >= a) & (an <= b); r = {c: float(v) for c, v in Me.resume(g[j], D.J[j]).items()}; e = E[np.isin(E[:, 0].astype(int), np.flatnonzero(j))]; x = e[:, 1]; u = np.sort(x)[::-1]; mx = c = 0
            for v in x: c = c + 1 if v < 0 else 0; mx = max(mx, c)
            f["periodes"][p] = r; f["trades"][p] = dict(nombre=len(x), pf=float(x[x > 0].sum() / -x[x < 0].sum()), esperance=float(x.mean()), gagnants=float((x > 0).mean()), gain_moyen=float(x[x > 0].mean()), perte_moyenne=float(x[x < 0].mean()), minutes=float(np.median(e[:, 2])), contrats_max=float(e[:, 3].max()), pertes_suite=mx, sans2=float(u[2:].sum()), sans5=float(u[5:].sum()), sans10=float(u[10:].sum()), part10=float(u[:10].sum() / x.sum()), ordres=float(dt["ordres"][j].sum()))
        for a in range(2014, 2027): j = I & (an == a); f["annees"][a] = dict(total=float(g[j].sum()), t=float(Me.T.t_hac(g[j])) if g[j].std() > 0 else 0.0, seances=int(j.sum()))
        for c, m in REG.items(): j = I & m; f["regimes"][c] = dict(seances=int(j.sum()), par_seance=float(g[j].mean()), t=float(Me.T.t_hac(g[j])), sharpe=float(g[j].mean() / g[j].std() * 252 ** .5))
        for q in Po.RISQUES: y = k.marche_avant(q); r = Me.resume(y[I], D.J[I]); f["tailles"][q] = {c: float(r[c]) for c in ("total", "t", "sharpe", "ecart", "jouees", "semaines", "mois", "pf", "baisse")} | dict(sharpe_2019=float(y[I & (an >= 2019)].mean() / y[I & (an >= 2019)].std() * 252 ** .5))
        f["intervalles"] = {p: intervalles(g[I & (an >= a) & (an <= b)], D.J[I & (an >= a) & (an <= b)]) for p, (a, b) in PER.items() if p in ("2014-2026", "2019-2026")}; sr = f["periodes"]["2014-2026"]["sharpe"]; s19 = f["periodes"]["2019-2026"]["sharpe"]; f["preuve"] = dict(p_simple=float(Me.T.p_hac(g[I])), degonfle={str(N): Me.T.sharpe_degonfle(g[I], N) for N in (5, En.lectures(), 29_500_000)}, seances_pour_confirmer=Me.T.seances_necessaires(max(s19, .05))); S[n] = f; print(n, "trades", len(E), "sharpe", round(sr, 2), "depuis 2019", round(s19, 2), f["intervalles"]["2019-2026"]["sharpe"], round(time.time() - t0), "s", flush=True)
    A = np.column_stack([G[n][I] for n in K]); t, p = Me.T.max_t(A, B=4999)
    for n, a, b in zip(K, t, p): S[n]["preuve"] |= dict(t=float(a), p_corrige_5=float(b))
    B = np.column_stack([GS[c][I] for c in Fa.NOMS] + [GS["M2"][I]]); t, p = Me.T.max_t(B, B=1999); S["familles"] = {c: dict(nom=Fa.NOMS.get(c, "Modèle enrichi (M2)"), t=float(a), p_corrige=float(b), **{q: float(Me.T.t_hac(GS[c][I & (an >= u) & (an <= v)])) for q, (u, v) in Ch.PERIODES.items()}) for c, a, b in zip([*Fa.NOMS, "M2"], t, p)}
    json.dump(S, open("resultats/fiches.json", "w"), ensure_ascii=False, indent=1); print(pd.DataFrame(S["familles"]).T.drop(columns="nom").astype(float).round(3).to_string())
