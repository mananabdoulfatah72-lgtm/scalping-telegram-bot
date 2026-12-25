"""Etape 2 : une sortie ajoutee a la fois au Supertrend 10-3. Regles : PROTOCOLE.md.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape2.py <dossier prepare par preparer.sh>"""
import csv, json
import numpy as np, pandas as pd
from numba import njit
from etape1 import DEV, FINAL, R, VAL, W, charger, serie
FAMILLES = {"stop fixe": (100, 150, 200, 300, 400, 600), "stop ATR": (1, 1.5, 2, 2.5, 3, 4), "stop structurel": (3, 6, 12, 24, 78), "objectif fixe": (200, 300, 400, 600, 800, 1200),
            "objectif en R": (1, 1.5, 2, 3, 4), "trailing": (1.5, 2, 3, 4, 5, 6), "break-even": (1, 1.5, 2, 3, 4, 5)}
NOMS = list(FAMILLES); BASE = ("base", 0); VARIANTES = [BASE] + [(f, v) for f in NOMS for v in FAMILLES[f]]
RETOURNEMENT, SEANCE, STOP, OBJECTIF = 0, 1, 2, 3; ANNEES = {"developpement": DEV, "validation": VAL}


@njit(cache=True)
def trades(X, ok, fam, val, ref):
    """[seance, sens, entree, sortie, prix d'entree, prix de sortie, raison]. fam : rang dans FAMILLES, -1 pour la base."""
    O, H, L, C = X; S = len(ok); out = np.empty((S * 80, 7)); k = n = 0; atr = hb = lb = pc = 0.0; d = 1; INF = 1e18
    for s in range(S):
        pos = mi = bloque = ordre = 0; e = stop = but = mieux = ecart = 0.0
        for m in range(390):
            if m > 0 and m % 5 == 0:                                             # la bougie finit a m - 1, on agit a l'ouverture de m
                h, l, c = H[s, m - 5:m].max(), L[s, m - 5:m].min(), C[s, m - 1]
                if n >= 1:
                    tr = max(h - l, abs(h - pc), abs(l - pc)); atr = tr if n == 1 else (atr * 9 + tr) / 10
                    u, v = (h + l) / 2 + 3 * atr, (h + l) / 2 - 3 * atr
                    if n > 1:
                        if not (u < hb or pc > hb): u = hb
                        if not (v > lb or pc < lb): v = lb
                        if d > 0 and c < v: d = -1
                        elif d < 0 and c > u: d = 1
                    hb, lb = u, v
                sens = d if n >= 10 else 0; pc = c; n += 1
                if ok[s] and m <= 380 and sens != 0:
                    if bloque != 0 and sens != bloque: bloque = 0
                    if bloque == 0 and sens != pos:
                        if pos != 0: out[k] = np.array([float(s), pos, mi, m, e, O[s, m], 0.0]); k += 1; pos = 0
                        if m <= 360:
                            pos, mi, e = sens, m, O[s, m]; mieux = e; ecart = atr; stop = -pos * INF; but = pos * INF; pt = e / ref / 2
                            if fam == 0: stop = e - pos * val * pt
                            elif fam == 1: stop = e - pos * val * atr
                            elif fam == 2:
                                a = max(0, m - 5 * int(val)); stop = L[s, a:m].min() if pos > 0 else H[s, a:m].max()
                            elif fam == 3: but = e + pos * val * pt
                            elif fam == 4: but = e + pos * val * abs(e - (lb if pos > 0 else hb))
                            elif fam == 5: stop = e - pos * val * atr
            if m == 389:                                                         # derniere bougie : elle nourrit l'indicateur, sans trade
                h, l, c = H[s, 385:390].max(), L[s, 385:390].min(), C[s, 389]
                tr = max(h - l, abs(h - pc), abs(l - pc)) if n else 0.0
                if n >= 1:
                    atr = tr if n == 1 else (atr * 9 + tr) / 10; u, v = (h + l) / 2 + 3 * atr, (h + l) / 2 - 3 * atr
                    if n > 1:
                        if not (u < hb or pc > hb): u = hb
                        if not (v > lb or pc < lb): v = lb
                        if d > 0 and c < v: d = -1
                        elif d < 0 and c > u: d = 1
                    hb, lb = u, v
                pc = c; n += 1
            if pos == 0 or m > 384: continue
            haut, bas = (H[s, m], L[s, m]) if pos > 0 else (L[s, m], H[s, m])    # meilleur et pire prix de la minute pour ce trade
            x = np.nan; raison = 0
            if pos * (bas - stop) <= 0: x = O[s, m] if pos * (O[s, m] - stop) <= 0 else stop; raison = 2
            elif pos * (haut - but) >= 0.25: x = but; raison = 3
            if raison: out[k] = np.array([float(s), pos, mi, m, e, x, raison]); k += 1; bloque = pos; pos = 0; continue
            if m == 384: out[k] = np.array([float(s), pos, mi, 385, e, C[s, 384], 1.0]); k += 1; pos = 0; continue
            if pos * (haut - mieux) > 0: mieux = haut
            if fam == 5: stop = mieux - pos * val * ecart
            elif fam == 6 and pos * (mieux - e) >= val * ecart: stop = e
    return out[:k]


@njit(cache=True)
def baisse(X, T, G, ref, frais):
    """Pire baisse a la minute ; dans la minute de sortie, le mieux est compte avant la sortie."""
    solde = haut = pire = 0.0
    for t in range(len(T)):
        s, sens, a, b, e, x, r = int(T[t, 0]), T[t, 1], int(T[t, 2]), int(T[t, 3]), T[t, 4], T[t, 5], int(T[t, 6]); q = 2 * ref / e * sens
        for m in range(a, b + (r >= 2)):
            hi, lo = q * (X[1, s, m] - e) - frais, q * (X[2, s, m] - e) - frais; hi, lo = max(hi, lo), min(hi, lo)
            if r >= 2 and m == b:
                if r == 2: lo = G[t]
                else: hi = G[t]
            haut = max(haut, solde + hi); pire = min(pire, solde + lo - haut)
        solde += G[t]; haut = max(haut, solde); pire = min(pire, solde - haut)
    return pire


def gains(T, ref, frais=3.0, points=1.0):
    return 2 * ref * T[:, 1] * (T[:, 5] - T[:, 4]) / T[:, 4] - frais - 2 * points * (T[:, 6] == STOP)


def mesures(X, J, T, p, ref):
    j = J[T[:, 0].astype(int)]; T = T[(j >= p[0]) & (j <= p[1])]; g = gains(T, ref); brut = gains(T, ref, 0, 0); s = pd.Series(g).groupby(T[:, 0]).sum(); cum = np.r_[0, s.cumsum()]; pf = lambda x: x[x > 0].sum() / -x[x <= 0].sum()
    return dict(net=g.sum(), brut=brut.sum(), net_severe=gains(T, ref, 7, 3).sum(), pf_net=pf(g), pf_brut=pf(brut), gagnants=(g > 0).mean(), trades=len(g), esperance=g.mean(), gain_moyen=g[g > 0].mean(), perte_moyenne=g[g <= 0].mean(),
                baisse_minute=baisse(X, T, g, ref, 3.0), baisse_soir=(cum - np.maximum.accumulate(cum)).min(), serie_pertes=serie(g), meilleur_jour=s.max(), pire_jour=s.min(), achats=g[T[:, 1] > 0].sum(), ventes=g[T[:, 1] < 0].sum(),
                part_sortie_ajoutee=(T[:, 6] >= 2).mean()), T, g


if __name__ == "__main__":
    J, X, ok, ref = charger(); tous = {v: trades(X, ok, NOMS.index(v[0]) if v != BASE else -1, float(v[1]), ref) for v in VARIANTES}
    vrai = [(r["jour"], *(float(r[k]) for k in ("sens", "m_in", "m_out", "entree", "sortie"))) for r in csv.DictReader(open(W / "st15.csv"))]
    assert [(J[int(t[0])], *t[1:6]) for t in tous[BASE]] == vrai, "la base ne redonne pas les trades du moteur C#"; print(f"Base : {len(vrai)} trades identiques au moteur C#")
    M, lignes, rep = {}, [], []
    for v in VARIANTES:
        for nom, p in ANNEES.items():
            r, T, g = mesures(X, J, tous[v], p, ref); M[v, nom] = r; lignes.append(dict(famille=v[0], valeur=v[1], periode=nom, **r))
            for quoi, cle in (("heure_entree_NY", (570 + T[:, 2].astype(int)) // 60), ("jour_0_lundi", pd.to_datetime(J[T[:, 0].astype(int)]).day_of_week)):
                for w in np.unique(cle): x = g[cle == w]; rep.append(dict(famille=v[0], valeur=v[1], periode=nom, coupe=quoi, tranche=int(w), trades=len(x), net=round(x.sum(), 1)))
    c1 = {v: all(M[v, n]["baisse_minute"] >= .8 * M[BASE, n]["baisse_minute"] and M[v, n]["net"] >= .8 * M[BASE, n]["net"] for n in ANNEES) for v in VARIANTES}
    dedans = np.where(ok & (J <= VAL[1]))[0]; rang = np.full(len(J), -1); rang[dedans] = np.arange(len(dedans)); G = np.zeros((len(dedans), len(VARIANTES)))
    for i, v in enumerate(VARIANTES): q = rang[tous[v][:, 0].astype(int)]; b = q >= 0; np.add.at(G[:, i], q[b], gains(tous[v], ref)[b])
    n = len(G); rapport = lambda m, m2: m / np.sqrt(m2 - m * m); S = rapport(G.mean(0), (G * G).mean(0)); ecart = S - S[0]; alea = np.random.default_rng(7); poids = np.zeros((2000, n)); nb = -(-n // 20)
    for b in range(2000): poids[b] = np.bincount(((alea.integers(0, n, nb)[:, None] + np.arange(20)) % n).ravel()[:n], minlength=n) / n
    Sb = rapport(poids @ G, poids @ (G * G)); Z = (Sb - Sb[:, [0]]) - ecart; maxi = Z[:, 1:].max(1); bilan = []
    for i, v in enumerate(VARIANTES[1:], 1):
        l = FAMILLES[v[0]]; k = l.index(v[1]); part = float(np.mean([c1[v[0], l[q]] for q in (k - 1, k + 1) if 0 <= q < len(l)])); c3 = all(M[v, a]["net_severe"] > 0 for a in ANNEES); p = float((maxi >= ecart[i]).mean())
        bilan.append(dict(famille=v[0], valeur=v[1], c1=c1[v], part_voisines=part, c2=part >= 2 / 3, c3=c3, rapport_annuel=round(S[i] * 252 ** .5, 3), p_corrige=p, p_seul=float((Z[:, i] >= ecart[i]).mean()), c4=p < .05, finaliste=bool(c1[v] and part >= 2 / 3 and c3 and p < .05),
                          dd_dev=M[v, "developpement"]["baisse_minute"], dd_val=M[v, "validation"]["baisse_minute"], net_dev=M[v, "developpement"]["net"], net_val=M[v, "validation"]["net"], touche=M[v, "developpement"]["part_sortie_ajoutee"]))
    B = pd.DataFrame(bilan).round(3); L = pd.DataFrame(lignes).round(4); L.to_csv(R / "etape2_sorties.csv", index=False); pd.DataFrame(rep).to_csv(R / "etape2_repartition.csv", index=False); B.to_csv(R / "etape2_conditions.csv", index=False)
    an = np.array([x[:4] for x in J[dedans]]).astype(int); wf = []
    for y in range(2015, 2023):
        q = (an >= y - 4) & (an < y); k = int((G[q].mean(0) / G[q].std(0)).argmax()); wf.append(dict(annee=y, famille=VARIANTES[k][0], valeur=VARIANTES[k][1], net=round(G[an == y, k].sum()), base=round(G[an == y, 0].sum())))
    F = pd.DataFrame(wf); F.to_csv(R / "etape2_marche_en_avant.csv", index=False)
    print("base", {a: (round(M[BASE, a]["net"]), round(M[BASE, a]["baisse_minute"])) for a in ANNEES}, "rapport", round(S[0] * 252 ** .5, 3)); print(B.round(2).to_string()); print({k: int(B[k].sum()) for k in ("c1", "c2", "c3", "c4", "finaliste")}); print(F.to_string(), F.net.sum(), F.base.sum())
    fin = B[B.finaliste].sort_values(["part_voisines", "dd_val"], ascending=False).groupby("famille", sort=False).head(1); controle = []
    b = mesures(X, J, tous[BASE], FINAL, ref)[0]
    for _, f in fin.iterrows():
        r = mesures(X, J, tous[f.famille, next(v for v in FAMILLES[f.famille] if v == f.valeur)], FINAL, ref)[0]; controle.append(dict(famille=f.famille, valeur=float(f.valeur), retenu=bool(r["net"] > 0 and r["net"] >= .8 * b["net"] and r["baisse_minute"] > b["baisse_minute"]), **{k: float(x) for k, x in r.items()}))
    (R / "etape2_controle.json").write_text(json.dumps(dict(finalistes=controle), indent=1)); print("controle final :", controle or "pas ouvert")
