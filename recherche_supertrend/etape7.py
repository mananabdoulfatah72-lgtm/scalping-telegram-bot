"""Etape 7 : axes 1 et 2, regimes de marche et trades perdants, 2011-2022. Regles : PROTOCOLE.md.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape7.py <dossier prepare par preparer.sh>"""
import csv, json
import numpy as np, pandas as pd
from numba import njit
from etape1 import DEV, R, VAL, W, charger, mesures, trades
from etape3 import volumes, wilder
REG = ["instable", "retournement", "forte hausse", "forte baisse", "expansion", "compression", "lateral", "intermediaire"]
VARS = ["VWAP", "structure", "force dans le sens", "agitation", "volume", "amplitude bougie", "corps bougie", "distance Supertrend", "heure", "retournements", "duree precedente", "rang du trade", "efficacite seance"]
rang = lambda x: pd.Series(x).rank().to_numpy()


@njit(cache=True)
def supertrend(h, l, c):
    """Sens et ligne du Supertrend 10-3 a chaque bougie, comme MoteurST.cs."""
    n = len(c); D, Y = np.zeros(n), np.zeros(n); atr = hb = lb = 0.0; d = 1
    for i in range(n):
        if i:
            tr = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])); atr = tr if i == 1 else (atr * 9 + tr) / 10; u, v = (h[i] + l[i]) / 2 + 3 * atr, (h[i] + l[i]) / 2 - 3 * atr
            if i > 1:
                if not (u < hb or c[i - 1] > hb): u = hb
                if not (v > lb or c[i - 1] < lb): v = lb
                if d > 0 and c[i] < v: d = -1
                elif d < 0 and c[i] > u: d = 1
            hb, lb = u, v
        D[i] = d; Y[i] = lb if d > 0 else hb
    return D, Y


@njit(cache=True)
def structure(h, l, k=3):
    """+1 : deux derniers sommets et creux confirmes montants ; -1 : descendants ; 0 sinon."""
    n = len(h); z = np.zeros(n); s1 = s2 = c1 = c2 = np.nan
    for i in range(2 * k, n):
        p = i - k
        if h[p] == h[p - k:i + 1].max(): s2, s1 = s1, h[p]
        if l[p] == l[p - k:i + 1].min(): c2, c1 = c1, l[p]
        z[i] = 1 if s1 > s2 and c1 > c2 else -1 if s1 < s2 and c1 < c2 else 0
    return z


def contexte(X, V, ok, T):
    """Regime exclusif, etats seuls, treize variables (une ligne par trade) et ATR a l'entree. Rien apres la derniere bougie finie."""
    O, H, L, C = X; S = len(ok); s, m = T[:, 0].astype(int), T[:, 2].astype(int); sens = T[:, 1]; b = s * 78 + m // 5 - 1
    o, h, l, c = O[:, ::5].ravel(), H.reshape(S, 78, 5).max(2).ravel(), L.reshape(S, 78, 5).min(2).ravel(), C[:, 4::5].ravel(); n = len(c)
    pc = np.r_[np.nan, c[:-1]]; tr = np.fmax(h, pc) - np.fmin(l, pc); atr = wilder(tr, 10, 1); D, Y = supertrend(h, l, c)
    rel = lambda x: (x / pd.DataFrame(x).rolling(20, min_periods=15).mean().shift(1).to_numpy()).ravel()
    ret = lambda x, k: np.r_[np.full(k, np.nan), x[k:] - x[:-k]]
    bouge = np.r_[0, np.abs(np.diff(c))].cumsum(); dep = ret(c, 78); E = dep / ret(bouge, 78)
    M = np.abs(E).reshape(S, 78); force = np.full((S, 78), np.nan)
    for q in range(120, S): w = M[max(0, q - 250):q]; k = ~np.isnan(w); nb = k.sum(0); force[q] = np.where((nb >= 120) & ~np.isnan(M[q]), (np.where(k, w, np.inf) <= M[q]).sum(0) / np.maximum(nb, 1), np.nan)
    force = force.ravel(); agit = rel(pd.Series(tr).rolling(12).mean().to_numpy().reshape(S, 78)); chg = np.r_[0, D[1:] != D[:-1]]; chg[:10] = 0; ncs = chg.cumsum(); flips = ncs - np.r_[np.zeros(78), ncs[:-78]]
    f12, d12, mv = np.r_[np.full(12, np.nan), force[:-12]], np.r_[np.full(12, np.nan), dep[:-12]], ret(c, 12)
    etats = np.array([flips >= 4, (f12 >= 2 / 3) & (mv * d12 < 0) & (np.abs(mv) >= np.abs(d12) / 3), (force >= 2 / 3) & (E > 0), (force >= 2 / 3) & (E < 0), agit >= 1.25, agit <= .8, force <= 1 / 3])[:, b]
    regime = np.where(etats.any(0), etats.argmax(0), 7)
    idx = np.arange(n); der = np.maximum.accumulate(np.where(chg > 0, idx, 0)); avant = np.r_[0, der[:-1]]                     # dernier changement avant la bougie i
    vw = (((H + L + C) / 3 * V).cumsum(1) / np.maximum(V.cumsum(1), 1)); vol = rel(V.reshape(S, 78, 5).sum(2)); ouv = O[s, 0]
    ch0 = np.abs(np.diff(np.c_[O[:, 0], C[:, 4::5]], axis=1)).cumsum(1).ravel()
    rg = np.ones(len(T)); 
    for i in range(1, len(T)): rg[i] = rg[i - 1] + 1 if s[i] == s[i - 1] else 1
    amp = h - l; Z = np.array([sens * (c[b] - vw[s, m - 1]) / atr[b], sens * structure(h, l)[b], sens * E[b], agit[b], vol[b], amp[b] / atr[b], sens * (c - o)[b] / np.maximum(amp[b], .25), sens * (c - Y)[b] / atr[b], m, flips[b], b - avant[b], rg, sens * (c[b] - ouv) / np.maximum(ch0[b], .25)])
    return regime, etats, Z.T, atr[b]


def auc(x, y):
    q = ~np.isnan(x); x, y = rang(x[q]), y[q]; n = y.sum(); return float((x[y].sum() - n * (n + 1) / 2) / (n * (~y).sum()))


if __name__ == "__main__":
    J, X, ok, ref = charger(); T = trades(X, ok, 10, 3.0, 5); vrai = [(r["jour"], *(float(r[k]) for k in ("sens", "m_in", "m_out", "entree", "sortie"))) for r in csv.DictReader(open(W / "st15.csv"))]; assert [(J[int(t[0])], *t[1:]) for t in T] == vrai
    S = int((J <= VAL[1]).sum()); Vo = volumes(J)[:S]; J, X, ok = J[:S], X[:, :S], ok[:S]; T = T[T[:, 0] < S]; reg, et, Z, atr = contexte(X, Vo, ok, T)           # rien apres 2022 n'entre dans le calcul
    s = T[:, 0].astype(int); j = J[s]; an = np.array([int(x[:4]) for x in j]); dev = an <= 2018; g = 2 * ref * T[:, 1] * (T[:, 5] - T[:, 4]) / T[:, 4] - 3; u = g * T[:, 4] / (2 * ref * atr); n = len(g); PER = {"dev": dev, "val": ~dev}; O = {}; alea = np.random.default_rng(7)
    dec = alea.integers(50, n - 50, 2000); pf = lambda x: x[x > 0].sum() / max(-x[x <= 0].sum(), 1e-9)
    # axe 1
    def fiche(nom, q): return dict(regime=nom, **{f"{k}_{p}": v for p, w in PER.items() for x, y, z in [(g[q & w], u[q & w], T[q & w, 1])] for k, v in dict(trades=len(x), net=x.sum(), moyenne=x.mean(), en_atr=y.mean(), pf=pf(x), gagnants=(x > 0).mean(), achats=x[z > 0].sum(), ventes=x[z < 0].sum()).items()})
    A = pd.DataFrame([fiche(r, reg == i) for i, r in enumerate(REG)] + [fiche("tous", reg >= 0)]); B = pd.DataFrame([fiche(REG[i], et[i]) for i in range(7)])
    def ecarts(I): k = I.sum(1); a = I @ u; return (a / k - (u.sum() - a) / (n - k)) / np.sqrt(1 / k + 1 / (n - k))
    for nom, tab, I in (("exclusifs", A, np.array([reg == i for i in range(8)], float)), ("seuls", B, et.astype(float))):
        z = ecarts(I); H = np.array([ecarts(np.roll(I, d, 1)) for d in dec]); sd = H.std(0); mx = np.abs(H / sd).max(1); tab.loc[: len(I) - 1, "p_seul"] = [(np.abs(H[:, i]) >= abs(z[i])).mean() for i in range(len(I))]; tab.loc[: len(I) - 1, "p_corrige"] = [(mx >= abs(z[i] / sd[i])).mean() for i in range(len(I))]
        aut = lambda i, w: u[w & (I[i] > 0)].mean() - u[w & (I[i] == 0)].mean(); tab.loc[: len(I) - 1, "meme_sens"] = [aut(i, dev) * aut(i, ~dev) > 0 for i in range(len(I))]; tab.round(3).to_csv(R / f"etape7_regimes_{nom}.csv", index=False)
    # pendant la seance
    js = np.where(ok)[0]; C5 = np.c_[X[0][js, 0], X[3][js][:, 4::5]]; mv = np.abs(np.diff(C5, axis=1)); h5, l5 = X[1].reshape(S, 78, 5).max(2).ravel(), X[2].reshape(S, 78, 5).min(2).ravel(); Dd = supertrend(h5, l5, X[3][:, 4::5].ravel())[0]; ch = np.r_[0, Dd[1:] != Dd[:-1]].reshape(S, 78)[js]; ds = J[js] <= DEV[1]; b = []; sp = lambda a, c: float(np.corrcoef(rang(a), rang(c))[0, 1])
    for mn in (30, 60, 90, 120, 180):
        k = mn // 5; e0 = np.abs(C5[:, k] - C5[:, 0]) / mv[:, :k].sum(1); e1 = np.abs(C5[:, -1] - C5[:, k]) / mv[:, k:].sum(1); f0 = ch[:, :k].sum(1); q = T[:, 2] > mn; ap = np.bincount(s[q], g[q], S)[js]; a = np.bincount(s[q], minlength=S)[js] > 0
        for nm, x in (("efficacite", e0), ("retournements", f0)): b.append(dict(minutes=mn, deja_vu=nm, **{f"{k_}_{p}": v for p, w in (("dev", ds), ("val", ~ds)) for k_, v in (("avec_efficacite_du_reste", sp(x[w], e1[w])), ("avec_gain_ensuite", sp(x[w & a], ap[w & a])))}))
    P = pd.DataFrame(b); P.round(3).to_csv(R / "etape7_seance.csv", index=False)
    # axe 2
    y = g > 0; F = np.where(np.isnan(Z), np.nanmedian(Z, 0), Z); RK = np.apply_along_axis(rang, 0, F) - (n + 1) / 2; k = y.sum(); norme = k * (n - k); a0 = RK.T @ y / norme; H = np.array([RK.T @ np.roll(y, d) for d in dec]) / norme; sd = H.std(0); mx = np.abs(H / sd).max(1); b, qt = [], []
    for i, v in enumerate(VARS):
        x = Z[:, i]; r = dict(variable=v, gagnants_mediane=np.nanmedian(x[y]), perdants_mediane=np.nanmedian(x[~y]), auc_dev=auc(x[dev], y[dev]), auc_val=auc(x[~dev], y[~dev]), p_seul=(np.abs(H[:, i]) >= abs(a0[i])).mean(), p_corrige=(mx >= abs(a0[i] / sd[i])).mean()); e = (r["auc_dev"] - .5, r["auc_val"] - .5)
        r["distingue"] = bool(e[0] * e[1] > 0 and min(map(abs, e)) >= .03 and r["p_corrige"] < .05); b.append(r); bd = np.unique(np.nanquantile(x[dev], [.2, .4, .6, .8])); c = np.where(np.isnan(x), -1, np.searchsorted(bd, x, side="right"))
        for t in range(len(bd) + 1):
            for p, w in PER.items():
                q = (c == t) & w
                if q.any(): qt.append(dict(variable=v, tranche=t + 1, minimum=x[q].min(), maximum=x[q].max(), periode=p, trades=int(q.sum()), net=g[q].sum(), moyenne=g[q].mean(), en_atr=u[q].mean(), gagnants=y[q].mean()))
    U = pd.DataFrame(b); U.round(3).to_csv(R / "etape7_variables.csv", index=False); QT = pd.DataFrame(qt); QT.round(3).to_csv(R / "etape7_tranches.csv", index=False)
    mfe, mae = np.array([(max(0, (t[1] * ((X[1] if t[1] > 0 else X[2])[int(t[0]), int(t[2]):int(t[3])] - t[4])).max()), min(0, (t[1] * ((X[2] if t[1] > 0 else X[1])[int(t[0]), int(t[2]):int(t[3])] - t[4])).min())) for t in T]).T / atr
    b = []
    for nm, q in (("perdant, moins de 1 ATR", ~y & (mfe < 1)), ("perdant, 1 a 3 ATR", ~y & (mfe >= 1) & (mfe < 3)), ("perdant, 3 ATR ou plus", ~y & (mfe >= 3)), ("gagnant, moins de 1 ATR", y & (mfe < 1)), ("gagnant, 1 a 3 ATR", y & (mfe >= 1) & (mfe < 3)), ("gagnant, 3 ATR ou plus", y & (mfe >= 3)), ("gagnant ayant recule de 1 ATR ou plus", y & (mae <= -1))):
        for p, w in PER.items(): b.append(dict(groupe=nm, periode=p, trades=int((q & w).sum()), net=g[q & w].sum(), duree_mediane=np.median((T[:, 3] - T[:, 2])[q & w])))
    TY = pd.DataFrame(b); TY.round(1).to_csv(R / "etape7_perdants.csv", index=False)
    pd.DataFrame(dict(jour=j, sens=T[:, 1].astype(int), entree_min=T[:, 2].astype(int), sortie_min=T[:, 3].astype(int), gain=g.round(2), gain_atr=u.round(3), meilleur_atr=mfe.round(2), pire_atr=mae.round(2), regime=np.array(REG)[reg], **{v: Z[:, i].round(3) for i, v in enumerate(VARS)})).to_csv(R / "etape7_journal.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    # regles de blocage
    def apprise(r, w): return ~np.isin(r, [i for i in range(8) if (r[w] == i).sum() >= 100 and g[w & (r == i)].mean() < 0])
    def combinee(F):
        q = np.ones(n, bool); note = np.full(n, np.nan)
        for a in range(2015, 2023):
            p, w = an < a, an == a; mu, sd = F[p].mean(0), F[p].std(0); N = np.clip((F - mu) / sd, -3, 3); t = np.clip(u[p], *np.quantile(u[p], [.01, .99])); A_ = N[p]; co = np.linalg.solve(A_.T @ A_ + .1 * p.sum() * np.eye(13), A_.T @ (t - t.mean())); z = N @ co; note[w] = z[w]; q[w] = z[w] > np.quantile(z[p], 1 / 3)
        return q, note
    q3, note = combinee(F); Q = np.array([np.ones(n, bool), apprise(reg, dev), ~np.isin(reg, [6, 5, 0]), q3]); NOM = ["base", "1 apprise", "2 theorique", "3 combinee"]; O["regimes refuses par la regle 1"] = [r for i, r in enumerate(REG) if not Q[1][reg == i].any()]
    jr = np.where(ok)[0]; pos = np.full(S, -1); pos[jr] = np.arange(len(jr)); jour = pos[s]; Nj = len(jr); deb = np.flatnonzero(np.r_[True, np.diff(jour) > 0]); sh = lambda m, m2: m / np.sqrt(m2 - m * m) * 252 ** .5
    def ratio(Q): d = np.add.reduceat(Q * g, deb, axis=1); return sh(d.sum(1) / Nj, (d * d).sum(1) / Nj)
    S0 = ratio(Q); D = np.array([ratio(np.array([apprise(np.roll(reg, d), dev), np.roll(Q[2], d), combinee(np.roll(F, d, 0))[0]])) for d in dec[:1000]]); z = (S0[1:] - D.mean(0)) / D.std(0); zm = ((D - D.mean(0)) / D.std(0)).max(1)
    G = np.zeros((Nj, 4)); G[jour[deb]] = np.add.reduceat(Q * g, deb, axis=1).T; nb = -(-Nj // 20); PO = np.array([np.bincount(((alea.integers(0, Nj, nb)[:, None] + np.arange(20)) % Nj).ravel()[:Nj], minlength=Nj) / Nj for _ in range(2000)]); SB = sh(PO @ G, PO @ (G * G)); eb = SB - SB[:, [0]]; ec = S0 - S0[0]
    b = []
    for i, nm in enumerate(NOM):
        for p, pp in (("dev", DEV), ("val", VAL)):
            r, t, x = mesures(X, J, T[Q[i]], pp, ref); mo = pd.Series(x).groupby([J[int(k_)][:7] for k_ in t[:, 0]]).sum(); b.append(dict(regle=nm, periode=p, garde=len(x) / PER[p].sum(), **r, mois_gagnants=(mo > 0).mean(), rapport_annuel=S0[i], p_hasard=(D[:, i - 1] >= S0[i]).mean() if i else None, p_hasard_corrige=(zm >= z[i - 1]).mean() if i else None, p_base=((eb[:, i] - ec[i]) >= ec[i]).mean() if i else None))
    RG = pd.DataFrame(b); RG.round(3).to_csv(R / "etape7_regles.csv", index=False)
    b = []
    for a in range(2015, 2023): w = an == a; q = apprise(reg, (an >= a - 4) & (an < a)); b.append(dict(annee=a, base=g[w].sum(), regle_1=g[w & q].sum(), regle_2=g[w & Q[2]].sum(), regle_3=g[w & Q[3]].sum(), auc_note_3=auc(note[w], y[w])))
    WF = pd.DataFrame(b); WF.round(3).to_csv(R / "etape7_marche_en_avant.csv", index=False); w = an >= 2015; O["AUC de la note combinee, 2015-2018 puis 2019-2022"] = [auc(note[w & dev], y[w & dev]), auc(note[~dev], y[~dev])]
    bs = RG[RG.regle == "base"].set_index("periode"); O["conditions"] = {nm: {"baisse et gain": bool(((r := RG[RG.regle == nm].set_index("periode")).baisse_minute >= .8 * bs.baisse_minute).all() and (r.net >= .8 * bs.net).all()), "couts 7 $": bool((r.net_7 > 0).all()), "p corrige": float(r.p_hasard_corrige.iloc[0]), "marche en avant": bool(WF[f"regle_{nm[0]}"].sum() > WF.base.sum())} for nm in NOM[1:]}
    (R / "etape7_bilan.json").write_text(json.dumps(O, indent=1, ensure_ascii=False)); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 50)
    for t in (A, B, P, U, TY, RG, WF): print(t.round(3).to_string())
    print(QT.pivot_table(index=["variable", "tranche"], columns="periode", values=["trades", "moyenne", "gagnants"]).round(2).to_string()); print(json.dumps(O, indent=1, ensure_ascii=False))
