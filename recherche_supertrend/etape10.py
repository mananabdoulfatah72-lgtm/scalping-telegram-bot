"""Etape 10 : axe 4, les sorties, achats et ventes separes, sur A et C inverse, 2011-2022. Regles : PROTOCOLE.md.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape10.py <dossier prepare par preparer.sh>"""
import csv, json
import numpy as np, pandas as pd
from numba import njit, prange
from etape1 import R, VAL, W, baisse as baisse1, charger, trades
from etape3 import wilder
from etape7 import structure, supertrend
FAM = {"B stop ATR dynamique": (2, 3, 4, 6), "C1 trailing ATR": (3, 4, 6, 8), "C2 trailing progressif": (.3, .5, .7), "D break-even conditionnel": (1, 2, 3, 4), "E objectif adaptatif": (.5, .75, 1, 1.25), "F sortie partielle": (.5, .75, 1, 1.25),
       "G1 stagnation": (12, 24, 36), "G2 perte de force": (.3, .5, .7), "H1 regime de tendance": (.5, .67, .8), "H2 regime de structure": (2, 3, 4)}
NOMS = list(FAM); VAR = [(f, v) for f in NOMS for v in FAM[f]]; SENS = ("ensemble", "achats", "ventes"); REFS = ("A", "C inverse")


@njit(cache=True)
def pivots(h, l, k=3):
    """Dernier creux et dernier sommet confirmes a chaque bougie : prix et rang de la bougie."""
    n = len(h); P = np.full((n, 4), np.nan); a = np.full(4, np.nan)
    for i in range(2 * k, n):
        p = i - k
        if l[p] == l[p - k:i + 1].min(): a[0], a[1] = l[p], p
        if h[p] == h[p - k:i + 1].max(): a[2], a[3] = h[p], p
        P[i] = a
    return P


def bougies(X, ok):
    """Tout ce qui est connu a la cloture de chaque bougie de 5 minutes."""
    S = len(ok); h, l, c = X[1].reshape(S, 78, 5).max(2).ravel(), X[2].reshape(S, 78, 5).min(2).ravel(), X[3][:, 4::5].ravel(); pc = np.r_[np.nan, c[:-1]]; atr = wilder(np.fmax(h, pc) - np.fmin(l, pc), 10, 1)
    ret = lambda x, k: np.r_[np.full(k, np.nan), x[k:] - x[:-k]]; bouge = np.r_[0, np.abs(np.diff(c))].cumsum(); E = ret(c, 78) / ret(bouge, 78); M = np.abs(E).reshape(S, 78); f = np.full((S, 78), np.nan)
    for q in range(120, S): w = M[max(0, q - 250):q]; k = ~np.isnan(w); nb = k.sum(0); f[q] = np.where((nb >= 120) & ~np.isnan(M[q]), (np.where(k, w, np.inf) <= M[q]).sum(0) / np.maximum(nb, 1), np.nan)
    amp = pd.Series(np.where(ok, (X[1].max(1) - X[2].min(1)) / X[0][:, 0], np.nan)).rolling(20, min_periods=10).mean().shift(1).to_numpy()
    return dict(atr=atr, P=pivots(h, l), amp=amp, vide=np.zeros(len(c)), g2=ret(c, 12) / ret(bouge, 12), h1=np.sign(E) * f.ravel(), **{f"h2_{k}": structure(h, l, k) for k in (2, 3, 4)})


@njit(cache=True)
def sorties(X, T, fam, v, atr, P, amp, sig):
    """Par trade : [minute de sortie, prix, raison, minute partielle, prix partiel]. Raisons : 0 retournement, 1 15 h 55, 2 stop, 3 objectif, 4 marche."""
    O, H, L, C = X; r = np.empty((len(T), 5)); INF = 1e18
    for t in range(len(T)):
        s, q, a, b, e = int(T[t, 0]), T[t, 1], int(T[t, 2]), int(T[t, 3]), T[t, 4]; i0 = s * 78 + a // 5 - 1; A0 = atr[i0]; r[t] = np.array([float(b), T[t, 5], 1.0 if b == 385 else 0.0, -1.0, 0.0])
        stop, but = -q * INF, q * INF; mieux = e; der = a; vu = False; i = i0
        if fam == 0: stop = e - q * v * A0
        elif fam == 1: stop = e - q * v * A0
        elif fam in (4, 5) and not np.isnan(amp[s]): but = e + q * v * amp[s] * e
        if fam >= 8: vu = not (q * sig[i0] <= -v if fam == 8 else q * sig[i0] < 0)
        for m in range(a, b):
            if m > a and m % 5 == 0:
                i = s * 78 + m // 5 - 1; k = False
                if fam == 0: stop = e - q * v * atr[i]
                elif fam == 1: z = mieux - q * v * atr[i]; stop = z if q * (z - stop) > 0 else stop
                elif fam == 3 and q * (mieux - e) >= v * A0:
                    p, w = (P[i, 0], P[i, 1]) if q > 0 else (P[i, 2], P[i, 3])
                    if w > i0 and q * (p - e) > 0: stop = e
                elif fam == 6: k = m - der > 5 * v
                elif fam == 7: k = q * sig[i] <= -v
                elif fam >= 8: contre = q * sig[i] <= -v if fam == 8 else q * sig[i] < 0; k = contre and vu; vu = vu or not contre
                if k: r[t, 0], r[t, 1], r[t, 2] = m, O[s, m], 4; break
            haut, bas = (H[s, m], L[s, m]) if q > 0 else (L[s, m], H[s, m])
            if q * (bas - stop) <= 0: r[t, 0], r[t, 1], r[t, 2] = m, (O[s, m] if q * (O[s, m] - stop) <= 0 else stop), 2; break
            if r[t, 3] < 0 and q * (haut - but) >= .25:
                if fam == 5: r[t, 3], r[t, 4] = m, but
                else: r[t, 0], r[t, 1], r[t, 2] = m, but, 3; break
            if q * (haut - mieux) > 0: mieux = haut; der = m
            if fam == 2 and q * (mieux - e) >= 3 * A0: stop = e + (1 - v) * (mieux - e)
    return r


def gains(T, r, ref, frais=3.0, points=1.0):
    u = 2 * ref * T[:, 1] / T[:, 4]; g = u * (r[:, 1] - T[:, 4]); p = r[:, 3] >= 0; g = np.where(p, (g + u * (r[:, 4] - T[:, 4])) / 2, g); return g - frais - 2 * points * (r[:, 2] == 2)


@njit(cache=True)
def baisse(X, T, r, G, ref):
    solde = haut = pire = 0.0
    for t in range(len(T)):
        s, a, e, ra = int(T[t, 0]), int(T[t, 2]), T[t, 4], int(r[t, 2]); b = int(r[t, 0]); q = 2 * ref / e * T[t, 1]
        for m in range(a, b + (ra == 2 or ra == 3)):
            x, y = q * (X[1, s, m] - e), q * (X[2, s, m] - e); x, y = max(x, y), min(x, y)
            if r[t, 3] >= 0 and m >= r[t, 3]:
                f = q * (r[t, 4] - e); x = (max(x, f) + f) / 2 if m == r[t, 3] else (x + f) / 2; y = (y + f) / 2 if m > r[t, 3] else y
            x -= 3; y -= 3
            if m == b and ra == 2: y = G[t]
            if m == b and ra == 3: x = G[t]
            haut = max(haut, solde + x); pire = min(pire, solde + y - haut)
        solde += G[t]; haut = max(haut, solde); pire = min(pire, solde - haut)
    return pire


@njit(cache=True)
def excursions(X, T, r, ref):
    """MFE et MAE en dollars pendant la vie du trade."""
    z = np.zeros((len(T), 2))
    for t in range(len(T)):
        s, a, e, ra = int(T[t, 0]), int(T[t, 2]), T[t, 4], int(r[t, 2]); q = 2 * ref / e * T[t, 1]
        for m in range(a, int(r[t, 0])): x, y = q * (X[1, s, m] - e), q * (X[2, s, m] - e); z[t, 0] = max(z[t, 0], x, y); z[t, 1] = min(z[t, 1], x, y)
        if ra >= 2: x = q * (r[t, 1] - e); z[t, 0] = max(z[t, 0], x); z[t, 1] = min(z[t, 1], x)
    return z


def prepare(fin=VAL[1]):
    J, X, ok, ref = charger(); T = trades(X, ok, 10, 3.0, 5); vrai = [(r["jour"], *(float(r[k]) for k in ("sens", "m_in", "m_out", "entree", "sortie"))) for r in csv.DictReader(open(W / "st15.csv"))]; assert [(J[int(t[0])], *t[1:]) for t in T] == vrai
    S = int((J <= fin).sum()); J, X, ok = J[:S], X[:, :S].copy(), ok[:S]; T = T[T[:, 0] < S]; B = bougies(X, ok); b = T[:, 0].astype(int) * 78 + T[:, 2].astype(int) // 5 - 1; return J, X, ok, ref, T, B, T[:, 1] * B["h2_3"][b] <= 0, B["atr"][b]


def lance(X, T, B, f, v):
    k = NOMS.index(f); sig = B["g2"] if k == 7 else B["h1"] if k == 8 else B[f"h2_{v}"] if k == 9 else B["vide"]; return sorties(X, T, k, float(v), B["atr"], B["P"], B["amp"], sig)


def fiche(J, X, T, r, ref):
    g = gains(T, r, ref); s = T[:, 0].astype(int); j = pd.Series(g).groupby(s).sum(); c = np.r_[0, j.cumsum()]; mo = pd.Series(g).groupby([d[:7] for d in J[s]]).sum(); e = excursions(X, T, r, ref); q = T[:, 1]
    return dict(net=g.sum(), brut=gains(T, r, ref, 0, 0).sum(), net_severe=gains(T, r, ref, 7, 3).sum(), pf=g[g > 0].sum() / max(-g[g <= 0].sum(), 1e-9), gagnants=(g > 0).mean(), esperance=g.mean(), gain_moyen=g[g > 0].mean(), perte_moyenne=g[g <= 0].mean(), baisse=baisse(X, T, r, g, ref), baisse_soir=(c - np.maximum.accumulate(c)).min(),
                mfe=e[:, 0].mean(), mae=e[:, 1].mean(), duree=(r[:, 0] - T[:, 2]).mean(), trades=len(T), mois_gagnants=(mo > 0).mean(), achats=g[q > 0].sum(), ventes=g[q < 0].sum(), sortie_ajoutee=((r[:, 2] >= 2) | (r[:, 3] >= 0)).mean())


if __name__ == "__main__":
    J, X, ok, ref, T, B, inv, A0 = prepare(); s = T[:, 0].astype(int); an = np.array([int(x[:4]) for x in J[s]]); q = T[:, 1]; n = len(T); PER = {"dev": an <= 2018, "val": an >= 2019}; base = np.c_[T[:, 3], T[:, 5], (T[:, 3] == 385) * 1.0, np.full(n, -1.0), np.zeros(n)]
    g0 = gains(T, base, ref); assert abs(baisse(X, T, base, g0, ref) - baisse1(X, T, ref, 3.0)) < 1e-6; RS = {v: lance(X, T, B, *v) for v in VAR}; MR = {"A": np.ones(n, bool), "C inverse": inv}; MS = {"ensemble": q != 0, "achats": q > 0, "ventes": q < 0}
    # 1. diagnostic
    ex = excursions(X, T, base, ref); aD = 2 * ref / T[:, 4] * A0; mfe, mae = ex[:, 0], ex[:, 1]; garde = 2 * ref * q * (X[3][s, 384] - T[:, 4]) / T[:, 4] - 3; b = []; flip = T[:, 3] < 385; du = T[:, 3] - T[:, 2]; ga = g0 > 0
    for rn, mr in MR.items():
        for sn, ms in MS.items():
            for p, w in PER.items():
                m = mr & ms & w; f = lambda k: m & k; tot = lambda k, x=g0: x[f(k)].sum(); r2 = ga & (mae <= -2 * aD)
                b.append(dict(reference=rn, sens=sn, periode=p, trades=int(m.sum()), net=g0[m].sum(), duree_gagnants=np.median(du[f(ga)]), duree_perdants=np.median(du[f(~ga)]), mfe_gagnants=mfe[f(ga)].mean(), mfe_perdants=mfe[f(~ga)].mean(), mae_gagnants=mae[f(ga)].mean(), mae_perdants=mae[f(~ga)].mean(), abandon_gagnants=(mfe - g0)[f(ga)].mean(), abandon_perdants=(mfe - g0)[f(~ga)].mean(), part_gardee=tot(ga) / mfe[f(ga)].sum(),
                              pertes_retournement_n=int(f(flip & ~ga).sum()), pertes_retournement=tot(flip & ~ga), pertes_15h55=tot(~flip & ~ga), perdants_mfe_3atr_n=int(f(~ga & (mfe >= 3 * aD)).sum()), perdants_mfe_3atr=tot(~ga & (mfe >= 3 * aD)), gagnants_recul_1atr=f(ga & (mae <= -aD)).sum() / f(ga).sum(), gain_recul_1atr=tot(ga & (mae <= -aD)), gagnants_recul_2atr=f(r2).sum() / f(ga).sum(), gain_recul_2atr=tot(r2),
                              retournements=tot(flip), retournements_gardes_15h55=tot(flip, garde), gagnants_retournement=tot(flip & ga), gagnants_retournement_gardes=tot(flip & ga, garde), perdants_retournement_gardes=tot(flip & ~ga, garde)))
    D = pd.DataFrame(b); D.round(3).to_csv(R / "etape10_diagnostic.csv", index=False)
    # 2. toutes les valeurs
    jr = np.where(ok)[0]; pos = np.full(len(J), -1); pos[jr] = np.arange(len(jr)); jour = pos[s]; N = len(jr); aj = np.array([int(x[:4]) for x in J[jr]]); lignes, cle, G = [], [], []
    for rn, mr in MR.items():
        for sn, ms in MS.items():
            m = mr & ms
            for v in [("reference", 0)] + VAR:
                r = base if v[1] == 0 else RS[v]; gg = gains(T, r, ref); cle.append((rn, sn, *v)); G.append(np.bincount(jour[m], gg[m], N)); d = gg - g0
                for p, w in PER.items(): k = m & w; lignes.append(dict(reference=rn, sens=sn, famille=v[0], valeur=v[1], periode=p, **fiche(J, X, T[k], r[k], ref), economie_perdants=d[k & ~ga].sum(), cout_gagnants=d[k & ga].sum()))
    L = pd.DataFrame(lignes); L.round(3).to_csv(R / "etape10_sorties.csv", index=False); G = np.array(G); I = {c: i for i, c in enumerate(cle)}; rf = np.array([I[c[0], c[1], "reference", 0] for c in cle]); sh = lambda m, m2: m / np.sqrt(np.maximum(m2 - m * m, 1e-12)) * 252 ** .5
    S0 = sh(G.mean(1), (G * G).mean(1)); alea = np.random.default_rng(7); nb = -(-N // 20); PO = np.array([np.bincount(((alea.integers(0, N, nb)[:, None] + np.arange(20)) % N).ravel()[:N], minlength=N) / N for _ in range(2000)]); SB = sh(PO @ G.T, PO @ (G * G).T); e = S0 - S0[rf]; Z = SB - SB[:, rf] - e; sd = Z.std(0); vr = np.array([c[2] != "reference" for c in cle]); sd[~vr] = 1; mx = (Z / sd)[:, vr].max(1)
    ps = np.array([(1 + (Z[:, i] >= e[i]).sum()) / 2001 for i in range(len(cle))]); pc = np.array([(1 + (mx >= e[i] / sd[i]).sum()) / 2001 for i in range(len(cle))]); K = L.set_index(["reference", "sens", "famille", "valeur", "periode"])
    def c1(rn, sn, f, v): return all(K.loc[(rn, sn, f, v, p), "baisse"] >= .8 * K.loc[(rn, sn, "reference", 0, p), "baisse"] and K.loc[(rn, sn, f, v, p), "net"] >= .8 * K.loc[(rn, sn, "reference", 0, p), "net"] for p in PER)
    rap = lambda i, w: G[i][w].mean() / max(G[i][w].std(), 1e-9); C, WF = [], []
    for rn in REFS:
        for sn in SENS:
            i0 = I[rn, sn, "reference", 0]
            for f in NOMS:
                vs = FAM[f]; ii = [I[rn, sn, f, v] for v in vs]; k = int(np.argmax([rap(i, aj <= 2018) for i in ii])); v, i = vs[k], ii[k]; vo = [c1(rn, sn, f, vs[x]) for x in (k - 1, k + 1) if 0 <= x < len(vs)]; tw = 0.0
                for y in range(2015, 2023): z = ii[int(np.argmax([rap(x, (aj >= y - 4) & (aj < y)) for x in ii]))]; tw += G[z][aj == y].sum(); WF.append(dict(reference=rn, sens=sn, famille=f, annee=y, valeur=cle[z][3], gain=G[z][aj == y].sum(), gain_reference=G[i0][aj == y].sum()))
                tb = G[i0][aj >= 2015].sum(); a1 = c1(rn, sn, f, v); a2 = bool(all(K.loc[(rn, sn, f, v, p), "net_severe"] > 0 for p in PER)); a3 = float(np.mean(vo)) >= 2 / 3; a5 = bool(tw > tb); x = {f"{a}_{p}": K.loc[(rn, sn, f, v, p), a] for p in PER for a in ("net", "baisse")} | {f"{a}_ref_{p}": K.loc[(rn, sn, "reference", 0, p), a] for p in PER for a in ("net", "baisse")}
                C.append(dict(reference=rn, sens=sn, famille=f, valeur=v, **x, rapport=S0[i], rapport_ref=S0[i0], c1=a1, c2=a2, c3=a3, p_seul=ps[i], p_corrige=pc[i], marche=tw, marche_ref=tb, c5=a5, verdict="echec" if not (a1 and a2 and a3 and a5) else "retenue" if pc[i] < .05 else "prometteuse" if ps[i] < .05 else "echec"))
    C = pd.DataFrame(C); C.round(4).to_csv(R / "etape10_conditions.csv", index=False); pd.DataFrame(WF).round(1).to_csv(R / "etape10_marche_en_avant.csv", index=False)
    toutes = pd.DataFrame([dict(reference=c[0], sens=c[1], famille=c[2], valeur=c[3], rapport=S0[i], rapport_ref=S0[rf[i]], p_seul=ps[i], p_corrige=pc[i], c1=c1(*c)) for i, c in enumerate(cle) if vr[i]]); toutes.round(4).to_csv(R / "etape10_toutes.csv", index=False)
    O = dict(valeurs=len(VAR), tests=int(vr.sum()), critere_1_valeur_choisie=int(C.c1.sum()), critere_1_toutes=int(toutes.c1.sum()), p_seul_sous_5=int((toutes.p_seul < .05).sum()), p_corrige_minimal=float(toutes.p_corrige.min()), retenues=C[C.verdict == "retenue"][["reference", "sens", "famille", "valeur"]].values.tolist(), prometteuses=C[C.verdict == "prometteuse"][["reference", "sens", "famille", "valeur"]].values.tolist())
    (R / "etape10_bilan.json").write_text(json.dumps(O, indent=1, ensure_ascii=False)); np.savez_compressed(W / "etape10.npz", inv=inv, **{f"{NOMS.index(f)}_{v}": np.c_[r, gains(T, r, ref)] for (f, v), r in RS.items()})
    pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60); print(D.T.to_string()); print(C.drop(columns=["net_ref_dev", "net_ref_val", "baisse_ref_dev", "baisse_ref_val"]).round(3).to_string()); print(toutes[toutes.c1 | (toutes.p_seul < .05)].round(3).to_string()); print(json.dumps(O, indent=1, ensure_ascii=False)); print(K.xs("reference", level=2)[["net", "pf", "baisse", "baisse_soir", "esperance", "mois_gagnants"]].round(2).to_string())
