"""Etape 1 : les 16 familles et le modele, de 2011 a 2018 seulement (M : 2014 a 2018). Rien n'est lu apres le 31 decembre 2018.
Mesure principale : position de la famille x ajustement a la volatilite, comme dans les candidates. La taille constante (1 MNQ) est donnee a cote."""
import json, os, sys
import numpy as np, pandas as pd
import prix, familles as Fa, moteur as M, modele as Mo, mesures as Me
FIN = "2018-12-31"


def sources(D, X, Y, fin=None):
    """Position et variantes de chaque source."""
    P, G = {}, {}
    for c in Fa.NOMS:
        if c == "M": P[c] = Mo.positions(X, Mo.previsions(D, X, Y, fin)); G[c] = {"M": M.gains(X.m, P[c])[0]}
        else: P[c], G[c] = M.famille(c, D, X, Y)
    return P, G


def gain(X, cle, p, lev=None, **k): return (M.gains_nuit if cle in Fa.NUIT else M.gains)(X.m, p if lev is None else p * lev[:, None].astype(np.float32), **k)


if __name__ == "__main__":
    D = prix.lire(); X = Fa.contexte(D.NQ, D.court); Y = Fa.contexte(D.ES, D.court); lev = M.levier(X); le = M.levier(Y); P, G = sources(D, X, Y, 2018); dev = (D.J <= FIN) & X.ok; dm = dev & (D.J >= "2014"); L = []; S = {}
    for c in Fa.NOMS:
        i = dm if c == "M" else dev; nuit = c in Fa.NUIT; g, n = gain(X, c, P[c], lev); S[c] = g; r = Me.resume(g[i], D.J[i]); brut = gain(X, c, P[c], lev, frais=0.0)[0][i]; dbl = gain(X, c, P[c], lev, frais=2 * (M.FRAIS_NUIT if nuit else M.FRAIS)["NQ"])[0][i]; c1 = Me.resume(gain(X, c, P[c])[0][i], D.J[i]); v = [Me.resume(x[i], D.J[i])["total"] > 0 for x in G[c].values()]; es = np.nan
        if c in Fa.JOUR: q, _ = M.famille(c, D, Y); j = (D.J <= FIN) & Y.ok; es = Me.resume(M.gains(D.ES, q * le[:, None].astype(np.float32))[0][j], D.J[j])["t"]
        L.append(dict(famille=c, nom=Fa.NOMS[c], total=r["total"], t=r["t"], sharpe=r["sharpe"], semaines=r["semaines"], mois=r["mois"], pf=r["pf"], ordres=n[i].mean(), t_sans_frais=Me.T.t_hac(brut), t_frais_doubles=Me.T.t_hac(dbl), t_1mnq=c1["t"], variantes_positives=np.mean(v), t_ES=es, part10=r["part10"]))
    d = pd.DataFrame(L); A = np.column_stack([S[c][dev] for c in Fa.NOMS if c != "M"]); d["p_famille"] = np.r_[Me.T.max_t(A, B=1999)[1], np.nan]; cor = pd.DataFrame({c: S[c][dm] for c in Fa.NOMS}).corr(); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40); print(d.round(2).to_string(index=False)); print(cor.round(2).to_string())
    os.makedirs("resultats", exist_ok=True); d.round(4).to_csv("resultats/developpement_familles.csv", index=False); cor.round(3).to_csv("resultats/developpement_correlations.csv")
