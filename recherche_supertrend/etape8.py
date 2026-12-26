"""Etape 8 : axe 3, architectures d'entree autour du Supertrend 10-3, 2011-2022. Regles : PROTOCOLE.md.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape8.py <dossier prepare par preparer.sh>"""
import csv, json
import numpy as np, pandas as pd
from numba import njit
from etape1 import R, VAL, W, baisse as baisse1, charger, serie, trades
from etape3 import volumes
from etape7 import contexte, supertrend
REGLES = ["B", "C", "C inverse", "D", "F", "G1", "G2", "G3"]


def sens_long(X, T, mn):
    """Sens du Supertrend 10-3 en bougies de mn minutes, a la derniere bougie finie avant l'entree (0 : pas encore connu)."""
    S = X.shape[1]; k = 390 // mn; n = k * mn; h, l, c = X[1][:, :n].reshape(S, k, mn).max(2).ravel(), X[2][:, :n].reshape(S, k, mn).min(2).ravel(), X[3][:, mn - 1:n:mn].ravel()
    D = supertrend(h, l, c)[0]; D[:9] = 0; b = T[:, 0].astype(int) * k + np.minimum(T[:, 2].astype(int) // mn, k) - 1; return np.where(b >= 0, D[b], 0)


@njit(cache=True)
def retarde(X, T, atr, mode, val):
    """mode 1 : stop a val ATR au-dela ; 2 : attente de val minutes ; 3 : limite a val ATR en retrait. Rend [minute, prix], minute -1 si pas d'entree."""
    r = np.full((len(T), 2), -1.0)
    for t in range(len(T)):
        s, q, a, b, p = int(T[t, 0]), T[t, 1], int(T[t, 2]), int(T[t, 3]), T[t, 4]
        if mode == 2:
            m = a + int(val)
            if m < b and m <= 360 and q * (X[3, s, m - 1] - p) > 0: r[t, 0] = m; r[t, 1] = X[0, s, m]
            continue
        niv = p + q * val * atr[t] * (1 if mode == 1 else -1)
        for m in range(a, min(b, 361)):
            loin, pres = (X[1, s, m], X[2, s, m]) if q > 0 else (X[2, s, m], X[1, s, m])
            if mode == 1 and q * (loin - niv) >= 0: r[t, 0] = m; r[t, 1] = X[0, s, m] if q * (X[0, s, m] - niv) > 0 else niv; break
            if mode == 3 and q * (niv - pres) >= 0.25: r[t, 0] = m; r[t, 1] = niv; break
    return r


@njit(cache=True)
def baisse(X, T, G, F, ref):
    """Pire baisse a la minute ; F : frais de chaque trade."""
    solde = haut = pire = 0.0
    for t in range(len(T)):
        s, a, b, e = int(T[t, 0]), int(T[t, 2]), int(T[t, 3]), T[t, 4]; q = 2 * ref / e * T[t, 1]
        for m in range(a, b): u, v = q * (X[1, s, m] - e) - F[t], q * (X[2, s, m] - e) - F[t]; haut = max(haut, solde + max(u, v)); pire = min(pire, solde + min(u, v) - haut)
        solde += G[t]; haut = max(haut, solde); pire = min(pire, solde - haut)
    return pire


def architectures(X, V, ok, T):
    """{nom: (pris, trades, stop ?)} ; T garde une ligne par signal de la base."""
    Z, atr = contexte(X, V, ok, T)[2:]; q = T[:, 1]; n = len(T); lg = {m: sens_long(X, T, m) * q for m in (15, 30, 60)}; vw, st, ag, co = Z[:, 0], Z[:, 1], Z[:, 3], Z[:, 6]; ag_ = lambda v: np.isnan(ag) | (ag >= v)
    vote = (lg[30] >= 0).astype(int) + (vw > 0) + ag_(1) + (co >= .5); f = lambda m: (m, T, False); out = {"A": f(np.ones(n, bool)), "B": f(lg[30] >= 0), "C": f(st > 0), "C inverse": f(st <= 0), "D": f((vw > 0) & ag_(1)), "F": f(vote >= 3)}
    def g(mode, v): r = retarde(X, T, atr, mode, float(v)); k = r[:, 0] >= 0; t = T.copy(); t[k, 2] = r[k, 0]; t[k, 4] = r[k, 1]; return k, t, mode == 1
    out |= {"G1": g(1, 1), "G2": g(2, 15), "G3": g(3, 1)}
    out |= {"B 15 min": f(lg[15] >= 0), "B 60 min": f(lg[60] >= 0), "D 0,9": f((vw > 0) & ag_(.9)), "D 1,1": f((vw > 0) & ag_(1.1)), "F 2 sur 4": f(vote >= 2), "F 4 sur 4": f(vote >= 4), "G1 0,5 ATR": g(1, .5), "G1 1,5 ATR": g(1, 1.5), "G2 10 min": g(2, 10), "G2 30 min": g(2, 30), "G3 0,5 ATR": g(3, .5), "G3 1,5 ATR": g(3, 1.5)}
    return out


if __name__ == "__main__":
    J, X, ok, ref = charger(); T = trades(X, ok, 10, 3.0, 5); vrai = [(r["jour"], *(float(r[k]) for k in ("sens", "m_in", "m_out", "entree", "sortie"))) for r in csv.DictReader(open(W / "st15.csv"))]; assert [(J[int(t[0])], *t[1:]) for t in T] == vrai
    S = int((J <= VAL[1]).sum()); V = volumes(J)[:S]; J, X, ok = J[:S], X[:, :S], ok[:S]; T = T[T[:, 0] < S]; s = T[:, 0].astype(int); an = np.array([int(x[:4]) for x in J[s]]); PER = {"dev": an <= 2018, "val": an >= 2019}; n = len(T); A = architectures(X, V, ok, T)
    def gain(k, t, stop, frais=3.0, points=1.0): return np.where(k, 2 * ref * t[:, 1] * (t[:, 5] - t[:, 4]) / t[:, 4] - frais - 2 * points * stop, 0.0)
    G = {a: gain(*v) for a, v in A.items()}; g0 = G["A"]; assert abs(baisse(X, T, g0, np.full(n, 3.0), ref) - baisse1(X, T, ref, 3.0)) < 1e-6
    lignes = []; top = g0 >= np.sort(g0)[-int(n * .05)]; pf = lambda x: x[x > 0].sum() / -x[x <= 0].sum()
    for a, (k, t, stop) in A.items():
        for p, w in PER.items():
            q = k & w; x = G[a][q]; F = np.full(q.sum(), 3.0 + 2 * stop); j = pd.Series(x).groupby(s[q]).sum(); c = np.r_[0, j.cumsum()]; mo = pd.Series(x).groupby([d[:7] for d in J[s[q]]]).sum(); d = (G[a] - g0)[w]; b0 = g0[w]; sn = t[q, 1]; br = gain(k, t, stop, 0, 0)[q]
            lignes.append(dict(architecture=a, periode=p, net=x.sum(), brut=br.sum(), net_severe=gain(k, t, stop, 7, 3)[q].sum(), pf_net=pf(x), pf_brut=pf(br), esperance=x.mean(), baisse_minute=baisse(X, t[q], x, F, ref), baisse_soir=(c - np.maximum.accumulate(c)).min(), mois_gagnants=(mo > 0).mean(), gagnants=(x > 0).mean(), gain_moyen=x[x > 0].mean(), perte_moyenne=x[x <= 0].mean(),
                               trades=int(q.sum()), garde=q.sum() / w.sum(), serie_pertes=serie(x), pire_jour=j.min(), achats=x[sn > 0].sum(), ventes=x[sn < 0].sum(), economie_perdants=d[b0 <= 0].sum(), cout_gagnants=d[b0 > 0].sum(), cout_top5=d[top[w]].sum(), top5_manques=(~k[w & top]).mean()))
    L = pd.DataFrame(lignes); L.round(3).to_csv(R / "etape8_architectures.csv", index=False)
    jr = np.where(ok)[0]; pos = np.full(S, -1); pos[jr] = np.arange(len(jr)); jour = pos[s]; Nj = len(jr); deb = np.flatnonzero(np.r_[True, np.diff(jour) > 0]); sh = lambda m, m2: m / np.sqrt(m2 - m * m) * 252 ** .5
    ratio = lambda Q: (lambda d: sh(d.sum(1) / Nj, (d * d).sum(1) / Nj))(np.add.reduceat(Q, deb, axis=1)); S0 = ratio(np.array([G[a] for a in A])); S0 = dict(zip(A, S0)); alea = np.random.default_rng(7); dec = alea.integers(50, n - 50, 2000); fil = [a for a in A if a[0] in "BCDF"]
    H = np.array([ratio(np.array([np.roll(A[a][0], d) * g0 for a in fil])) for d in dec]); p_h = {a: (1 + (H[:, i] >= S0[a]).sum()) / 2001 for i, a in enumerate(fil)}
    M = np.zeros((Nj, len(A))); M[jour[deb]] = np.add.reduceat(np.array([G[a] for a in A]), deb, axis=1).T; nb = -(-Nj // 20); PO = np.array([np.bincount(((alea.integers(0, Nj, nb)[:, None] + np.arange(20)) % Nj).ravel()[:Nj], minlength=Nj) / Nj for _ in range(2000)]); SB = sh(PO @ M, PO @ (M * M)); p_b = {a: (1 + ((SB[:, i] - SB[:, 0]) - (S0[a] - S0["A"]) >= S0[a] - S0["A"]).sum()) / 2001 for i, a in enumerate(A)}
    seul = {a: p_h.get(a, p_b[a]) for a in A if a != "A"}; ordre = sorted(REGLES, key=seul.get); holm, m_ = {}, 0.0
    for i, a in enumerate(ordre): m_ = max(m_, min(1, (8 - i) * seul[a])); holm[a] = m_
    P = L.set_index(["architecture", "periode"]); wf = np.isin(an, range(2015, 2023)); C = []
    for a in A:
        if a == "A": continue
        r, b = P.loc[a], P.loc["A"]; c1 = bool((r.baisse_minute >= .8 * b.baisse_minute).all() and (r.net >= .8 * b.net).all()); c2 = bool((r.net_severe > 0).all()); c4 = bool(G[a][wf].sum() > g0[wf].sum()); h = holm.get(a)
        C.append(dict(architecture=a, rapport=S0[a], rapport_base=S0["A"], p_seul=seul[a], p_base=p_b[a], p_holm=h, c1=c1, c2=c2, c3=None if h is None else h < .05, c4=c4, gain_2015_2022=G[a][wf].sum(), verdict="voisine" if h is None else "valide" if c1 and c2 and c4 and h < .05 and a != "C inverse" else "prometteur" if c1 and c2 and c4 and seul[a] < .05 else "echec"))
    C = pd.DataFrame(C); C.round(4).to_csv(R / "etape8_conditions.csv", index=False); aj = np.array([int(x[:4]) for x in J[jr]]); b = []; noms = list(A)[:9]
    for y in range(2015, 2023): w = (aj >= y - 4) & (aj < y); i = int((M[w][:, :9].mean(0) / M[w][:, :9].std(0)).argmax()); b.append(dict(annee=y, choix=noms[i], gain_du_choix=M[aj == y, i].sum(), **{a: M[aj == y, k].sum() for k, a in enumerate(noms)}))
    F_ = pd.DataFrame(b); F_.round().to_csv(R / "etape8_marche_en_avant.csv", index=False); (R / "etape8_bilan.json").write_text(json.dumps(dict(gain_base_2015_2022=round(g0[wf].sum(), 1), marche_en_avant=round(F_.gain_du_choix.sum(), 1), valides=C[C.verdict == "valide"].architecture.tolist(), prometteurs=C[C.verdict == "prometteur"].architecture.tolist()), indent=1))
    np.savez_compressed(W / "etape8.npz", **{a.replace(" ", "_"): np.c_[v[0], v[1][:, 2], v[1][:, 4], G[a]] for a, v in A.items()}); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)
    print(L.drop(columns=["brut", "pf_brut", "baisse_soir"]).round(2).to_string()); print(C.round(3).to_string()); print(F_.round().to_string()); print((R / "etape8_bilan.json").read_text())
