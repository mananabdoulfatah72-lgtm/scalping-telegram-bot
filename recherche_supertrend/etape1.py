"""Etape 1 : reference figee et reglages du Supertrend. Regles : PROTOCOLE.md.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape1.py <dossier prepare par preparer.sh>"""
import csv, hashlib, json, sys
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit
W, R = Path(sys.argv[1]), Path(__file__).resolve().parent / "resultats"
ATR, MULT, TF = (7, 10, 14, 20, 30), (2.0, 2.5, 3.0, 3.5, 4.0), (3, 5, 10, 15)
GRILLE = [(a, m, t) for t in TF for a in ATR for m in MULT]; REF = (10, 3.0, 5)
DEV, VAL = ("2011-01-01", "2018-12-31"), ("2019-01-01", "2022-12-31"); FINAL, RECENT = ("2023-01-01", "2026-09-25"), ("2026-09-28", "2026-12-27")


def charger():
    d = pd.read_csv(W / "nq15.csv.gz"); m = d.t.str[11:13].astype(int) * 60 + d.t.str[14:16].astype(int) - 570
    d = d[(m >= 0) & (m < 390)]; m = m[d.index].to_numpy(); j = d.t.str[:10]; J = np.array(sorted(j.unique()))
    X = np.full((4, len(J), 390), np.nan); X[:, np.searchsorted(J, j), m] = d[["o", "h", "l", "c"]].to_numpy().T
    vu = ~np.isnan(X[3]); ok = vu[:, 0] & vu[:, 389] & (vu.sum(1) >= 370)
    c = pd.DataFrame(X[3]).ffill(axis=1).bfill(axis=1).to_numpy()
    for k in range(4): X[k] = np.where(np.isnan(X[k]), c, X[k])
    return J, X, ok, float(d.c.iloc[-1])


@njit(cache=True)
def trades(X, ok, per, mult, tf):
    """[seance, sens, minute d'entree, minute de sortie (385 = 15 h 55), prix d'entree, prix de sortie]. Meme calcul que MoteurST.cs."""
    O, H, L, C = X; S = len(ok); out = np.empty((S * 390 // tf, 6)); k = n = 0; atr = hb = lb = pc = 0.0; d = 1
    for s in range(S):
        pos = mi = 0; e = 0.0
        for f in range(tf - 1, 390, tf):
            h, l, c = H[s, f - tf + 1:f + 1].max(), L[s, f - tf + 1:f + 1].min(), C[s, f]
            if n >= 1:
                tr = max(h - l, abs(h - pc), abs(l - pc)); atr = tr if n == 1 else (atr * (per - 1) + tr) / per
                u, v = (h + l) / 2 + mult * atr, (h + l) / 2 - mult * atr
                if n > 1:
                    if not (u < hb or pc > hb): u = hb
                    if not (v > lb or pc < lb): v = lb
                    if d > 0 and c < v: d = -1
                    elif d < 0 and c > u: d = 1
                hb, lb = u, v
            sens = d if n >= per else 0; pc = c; n += 1; m = f + 1
            if ok[s] and m <= 380 and sens != 0 and sens != pos:
                if pos != 0: out[k] = np.array([float(s), pos, mi, m, e, O[s, m]]); k += 1; pos = 0
                if m <= 360: pos, mi, e = sens, m, O[s, m]
        if pos != 0: out[k] = np.array([float(s), pos, mi, 385, e, C[s, 384]]); k += 1
    return out[:k]


@njit(cache=True)
def baisse(X, T, ref, frais):
    """Pire baisse suivie a la minute, en dollars d'aujourd'hui."""
    solde = haut = pire = 0.0
    for t in range(len(T)):
        s, sens, a, b, e, x = int(T[t, 0]), T[t, 1], int(T[t, 2]), int(T[t, 3]), T[t, 4], T[t, 5]; q = 2 * ref / e
        for m in range(a, b):
            hi, lo = q * sens * (X[1, s, m] - e) - frais, q * sens * (X[2, s, m] - e) - frais
            haut = max(haut, solde + max(hi, lo)); pire = min(pire, solde + min(hi, lo) - haut)
        solde += q * sens * (x - e) - frais; haut = max(haut, solde); pire = min(pire, solde - haut)
    return pire


def serie(x):
    b = c = 0
    for v in x: c = c + 1 if v <= 0 else 0; b = max(b, c)
    return b


def mesures(X, J, T, p, ref):
    j = J[T[:, 0].astype(int)]; T = T[(j >= p[0]) & (j <= p[1])]; brut = 2 * ref * T[:, 1] * (T[:, 5] - T[:, 4]) / T[:, 4]; g = brut - 3
    s = pd.Series(g).groupby(T[:, 0]).sum(); cum = np.r_[0, s.cumsum()]; pf = lambda x: x[x > 0].sum() / -x[x <= 0].sum(); sens = T[:, 1]
    return dict(net=g.sum(), brut=brut.sum(), net_7=brut.sum() - 7 * len(g), pf_net=pf(g), pf_brut=pf(brut), gagnants=(g > 0).mean(), trades=len(g), esperance=g.mean(),
                gain_moyen=g[g > 0].mean(), perte_moyenne=g[g <= 0].mean(), baisse_minute=baisse(X, T, ref, 3.0), baisse_soir=(cum - np.maximum.accumulate(cum)).min(),
                serie_pertes=serie(g), meilleur_jour=s.max(), pire_jour=s.min(), achats=g[sens > 0].sum(), ventes=g[sens < 0].sum()), T, g


if __name__ == "__main__":
    R.mkdir(exist_ok=True); J, X, ok, ref = charger(); tous = {c: trades(X, ok, *c) for c in GRILLE}
    vrai = [(r["jour"], *(float(r[k]) for k in ("sens", "m_in", "m_out", "entree", "sortie"))) for r in csv.DictReader(open(W / "st15.csv"))]
    ici = [(J[int(t[0])], *t[1:]) for t in tous[REF]]; assert ici == vrai, "la reference ne redonne pas les trades du moteur C#"
    print(f"Reference : {len(ici)} trades identiques au moteur C# ; prix de reference {ref}, derniere seance {J[-1]}")
    lignes, rep, M = [], [], {}
    for c in GRILLE:
        for nom, p in (("developpement", DEV), ("validation", VAL)):
            r, T, g = mesures(X, J, tous[c], p, ref); M[c, nom] = r; lignes.append(dict(atr=c[0], multiple=c[1], minutes=c[2], periode=nom, **r))
            h = (570 + T[:, 2].astype(int)) // 60; jour = pd.to_datetime(J[T[:, 0].astype(int)]).day_of_week
            for quoi, cle in (("heure_entree_NY", h), ("jour_0_lundi", jour)):
                for v in np.unique(cle): x = g[cle == v]; rep.append(dict(atr=c[0], multiple=c[1], minutes=c[2], periode=nom, coupe=quoi, valeur=int(v), trades=len(x), net=round(x.sum(), 1)))
    # condition 1 et 2
    def c1(c): return all(M[c, n]["baisse_minute"] >= .8 * M[REF, n]["baisse_minute"] and M[c, n]["net"] >= .8 * M[REF, n]["net"] for n in ("developpement", "validation"))
    def voisines(c):
        for i, l in enumerate((ATR, MULT, TF)):
            k = l.index(c[i])
            for q in (k - 1, k + 1):
                if 0 <= q < len(l): yield (*c[:i], l[q], *c[i + 1:])
    # condition 4 : gains par seance, 2011-2022
    dedans = np.where(ok & (J <= VAL[1]))[0]; rang = np.full(len(J), -1); rang[dedans] = np.arange(len(dedans)); G = np.zeros((len(dedans), len(GRILLE)))
    for i, c in enumerate(GRILLE):
        T = tous[c]; q = rang[T[:, 0].astype(int)]; b = q >= 0; np.add.at(G[:, i], q[b], (2 * ref * T[:, 1] * (T[:, 5] - T[:, 4]) / T[:, 4] - 3)[b])
    n = len(G); i0 = GRILLE.index(REF); rapport = lambda m, m2: m / np.sqrt(m2 - m * m); S = rapport(G.mean(0), (G * G).mean(0)); ecart = S - S[i0]
    alea = np.random.default_rng(7); poids = np.zeros((2000, n)); nb = -(-n // 20)
    for b in range(2000): poids[b] = np.bincount(((alea.integers(0, n, nb)[:, None] + np.arange(20)) % n).ravel()[:n], minlength=n) / n
    Sb = rapport(poids @ G, poids @ (G * G)); maxi = ((Sb - Sb[:, [i0]]) - ecart).max(1); p = {c: float((maxi >= ecart[i]).mean()) for i, c in enumerate(GRILLE)}
    bilan = []
    for i, c in enumerate(GRILLE):
        v = list(voisines(c)); part = np.mean([c1(x) for x in v]); a = c1(c); c3 = all(M[c, n_]["net_7"] > 0 for n_ in ("developpement", "validation"))
        bilan.append(dict(atr=c[0], multiple=c[1], minutes=c[2], c1=a, part_voisines=round(float(part), 2), c2=bool(part >= 2 / 3), c3=c3, rapport_annuel=round(float(S[i] * 252 ** .5), 3), p=p[c], c4=p[c] < .05,
                          finaliste=bool(c != REF and a and part >= 2 / 3 and c3 and p[c] < .05)))
    B = pd.DataFrame(bilan); L = pd.DataFrame(lignes); L.round(4).to_csv(R / "etape1_grille.csv", index=False); pd.DataFrame(rep).to_csv(R / "etape1_repartition.csv", index=False); B.to_csv(R / "etape1_conditions.csv", index=False)
    # marche en avant
    an = np.array([x[:4] for x in J[dedans]]).astype(int); wf = []
    for y in range(2015, 2023):
        q = (an >= y - 4) & (an < y); s = G[q].mean(0) / G[q].std(0); k = int(s.argmax()); wf.append(dict(annee=y, atr=GRILLE[k][0], multiple=GRILLE[k][1], minutes=GRILLE[k][2], net=round(G[an == y, k].sum()), reference=round(G[an == y, i0].sum())))
    pd.DataFrame(wf).to_csv(R / "etape1_marche_en_avant.csv", index=False)
    figee = {n: {k: round(float(v), 4) for k, v in mesures(X, J, tous[REF], q, ref)[0].items()} for n, q in (("developpement", DEV), ("validation", VAL), ("controle", FINAL), ("recent", RECENT))}
    sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
    (R / "reference.json").write_text(json.dumps(dict(reglage="ATR 10, multiple 3, 5 minutes", derniere_seance=str(J[-1]), prix_reference=ref, trades=len(ici), sha256={"MoteurST.cs": sha(W / "bot3en1/Supertrend.Core/MoteurST.cs"), "trades du moteur": sha(W / "st15.csv")}, mesures=figee), indent=1, ensure_ascii=False))
    print("conditions remplies :", {k: int(B[k].sum()) for k in ("c1", "c2", "c3", "c4", "finaliste")})
    for n_ in ("developpement", "validation"):
        x = L[L.periode == n_].reset_index(drop=True); r = x.loc[i0]
        print(f"\n{n_} : reference net {r.net:.0f}, baisse {r.baisse_minute:.0f} ; rang de la reference par gain {int((x.net > r.net).sum()) + 1}/100, par baisse {int((x.baisse_minute > r.baisse_minute).sum()) + 1}/100 ; configurations gagnantes {int((x.net > 0).sum())}, a 7 $ {int((x.net_7 > 0).sum())} ; meilleure baisse {x.baisse_minute.max():.0f}")
        print(x.pivot_table(index="minutes", columns="multiple", values="net", aggfunc="median").round().to_string()); print(x.groupby("minutes")[["net", "net_7", "baisse_minute", "pf_net", "trades"]].median().round(2).to_string())
        print(x[x.minutes == 5].pivot(index="atr", columns="multiple", values="net").round().to_string()); print(x[x.minutes == 5].pivot(index="atr", columns="multiple", values="baisse_minute").round().to_string())
    D, V = (L[L.periode == n_].reset_index(drop=True) for n_ in ("developpement", "validation")); print("\ncorrelation de rang dev/validation du gain", round(D.net.rank().corr(V.net.rank()), 2))
    print(B.assign(net_d=D.net.round(), dd_d=D.baisse_minute.round(), net_v=V.net.round(), dd_v=V.baisse_minute.round())[lambda b: b.c1 | (b.p < .3) | b.index.isin([i0]) | b.index.isin(B.rapport_annuel.nlargest(6).index)].to_string())
    print(pd.DataFrame(wf).to_string(), "\ntotal", sum(w["net"] for w in wf), "reference", sum(w["reference"] for w in wf)); print(json.dumps(figee["recent"]), json.dumps(figee["controle"]))
