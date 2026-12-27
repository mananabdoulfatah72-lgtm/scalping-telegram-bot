"""Bilan des cinq candidates de 2014 a 2026 : mesures du protocole, par periode, annee et regime, et les sept criteres. Lit les gains deja calcules a l'ouverture (rien n'est recalcule)."""
import json
import numpy as np, pandas as pd
import prix, chaine as Ch, familles as Fa, moteur as M, modele2 as M2, mesures as Me
z = np.load(prix.CACHE / "ouverture_controle.npz"); D = prix.lire(); X = Fa.contexte(D.NQ, D.court); an = np.array([int(j[:4]) for j in D.J]); I = X.ok & (an >= 2014); PER = {"2014-2026": (2014, 2026), **Ch.PERIODES}; NOMS = ("K1", "K2", "K3", "K4", "K5")
per = lambda p: I & (an >= PER[p][0]) & (an <= PER[p][1]); T20, _ = M2.tendance(X); dv = X.ok & (an <= 2018); q1, q2 = np.nanquantile(X.s20[dv], [1 / 3, 2 / 3])
REGIMES = {"volatilite basse": X.s20 < q1, "volatilite moyenne": (X.s20 >= q1) & (X.s20 < q2), "volatilite haute": X.s20 >= q2, "20 seances en hausse": T20[:, 1] >= 0, "20 seances en baisse": T20[:, 1] < 0}


def table(G, r=250):
    L = []
    for n in G:
        for p in PER: L.append(dict(candidate=n, periode=p, **{k: float(v) for k, v in Me.resume(G[n][per(p)], D.J[per(p)]).items()}))
    return pd.DataFrame(L)


if __name__ == "__main__":
    v = np.load(prix.CACHE / "ouverture_validation.npz"); j = I & (an <= 2022); print("ecart entre les deux ouvertures sur 2014-2022 ($, somme des ecarts absolus) :", {n: round(float(np.abs(z[f"{n}_250"][j] - v[f"{n}_250"][j]).sum()), 2) for n in NOMS})
    G = {n: z[f"{n}_250"] for n in NOMS}; T = table(G); pd.set_option("display.width", 280); pd.set_option("display.max_columns", 50); c = ["candidate", "periode", "seances", "total", "t", "sharpe", "ecart", "jouees", "semaines", "mois", "annees", "n_annees", "pf", "gagnantes", "gain_moyen", "perte_moyenne", "sans2", "sans5", "sans10", "part10", "baisse", "attente", "pertes_suite"]; print(T[c].round(2).to_string(index=False)); T.round(4).to_csv("resultats/bilan_250.csv", index=False)
    print(pd.DataFrame({n: {int(a): round(float(G[n][I & (an == a)].sum())) for a in range(2014, 2027)} for n in NOMS}).to_string())
    R = pd.DataFrame([dict(candidate=n, regime=r, seances=int((I & i).sum()), gain_moyen=G[n][I & i].mean(), t=float(Me.T.t_hac(G[n][I & i])), sharpe=G[n][I & i].mean() / G[n][I & i].std() * 252 ** .5) for n in NOMS for r, i in REGIMES.items()]); print(R.pivot(index="candidate", columns="regime", values="t").round(2).to_string()); R.round(4).to_csv("resultats/bilan_regimes.csv", index=False)
    A = np.column_stack([G[n][I] for n in NOMS]); t, p = Me.T.max_t(A, B=1999); print("max-T, 5 candidates :", dict(zip(NOMS, zip(t.round(2), p.round(4))))); print("Sharpe corrige (probabilite) :", {n: {k: round(Me.T.sharpe_degonfle(G[n][I], N), 3) for k, N in (("5 candidates", 5), ("373 lectures", 373), ("29,5 millions", 29_500_000))} for n in NOMS})
