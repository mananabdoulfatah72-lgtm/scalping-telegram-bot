"""Etape 3 : un filtre d'entree a la fois sur le Supertrend 10-3. Regles : PROTOCOLE.md.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape3.py <dossier prepare par preparer.sh>"""
import csv, json
import numpy as np, pandas as pd
from etape1 import DEV, FINAL, R, VAL, W, charger, mesures, trades
FAMILLES = {"volatilite basse exclue": (.2, .3, .4, .5, .6), "volatilite haute exclue": (.9, .8, .7, .6), "ATR relatif": (.7, .85, 1, 1.15, 1.3), "ADX": (15, 20, 25, 30, 35), "VWAP": (0, .5, 1, 1.5, 2), "EMA": (20, 50, 100, 200, 400), "volume": (.8, 1, 1.2, 1.5, 2)}
VARIANTES = [(f, v) for f in FAMILLES for v in FAMILLES[f]]; BASE = ("base", 0); ANNEES = {"developpement": DEV, "validation": VAL}


def volumes(J):
    d = pd.read_csv(W / "nq15.csv.gz", usecols=["t", "v"]); m = d.t.str[11:13].astype(int) * 60 + d.t.str[14:16].astype(int) - 570; q = (m >= 0) & (m < 390)
    V = np.zeros((len(J), 390)); V[np.searchsorted(J, d.t[q].str[:10]), m[q]] = d.v[q]; return V


def wilder(x, n, debut):
    """Moyenne de Wilder a partir de l'indice debut, amorcee par la premiere valeur."""
    y = np.full(len(x), np.nan); y[debut] = x[debut]
    for i in range(debut + 1, len(x)): y[i] = y[i - 1] + (x[i] - y[i - 1]) / n
    return y


def contexte(X, V, ok, T):
    """Une ligne par trade : la valeur de chaque indicateur a la derniere bougie finie avant l'entree (NaN : pas encore connu)."""
    O, H, L, C = X; S = len(ok); s = T[:, 0].astype(int); sens = T[:, 1]; b = s * 78 + T[:, 2].astype(int) // 5 - 1
    h, l, c, v = H.reshape(S, 78, 5).max(2).ravel(), L.reshape(S, 78, 5).min(2).ravel(), C[:, 4::5].ravel(), V.reshape(S, 78, 5).sum(2)
    pc = np.r_[np.nan, c[:-1]]; tr = np.fmax(h, pc) - np.fmin(l, pc); atr = wilder(tr, 10, 1); out = {}
    amp = pd.Series(np.where(ok, (H.max(1) - L.min(1)) / O[:, 0], np.nan)); am = amp.rolling(20, min_periods=15).mean().shift(1); out["volatilite"] = am.rolling(500, min_periods=250).rank(pct=True).to_numpy()[s]
    meme_heure = lambda x: (x / pd.DataFrame(x).rolling(20, min_periods=15).mean().shift(1).to_numpy()).ravel()[b]
    out["ATR relatif"] = meme_heure(atr.reshape(S, 78)); out["volume"] = meme_heure(v)
    up, dn = np.r_[0, np.diff(h)], np.r_[0, -np.diff(l)]; pdm, ndm = np.where((up > dn) & (up > 0), up, 0), np.where((dn > up) & (dn > 0), dn, 0)
    a, p, q = wilder(tr, 14, 1), wilder(pdm, 14, 1), wilder(ndm, 14, 1); dx = np.zeros(len(c)); z = np.where(p + q > 0)[0]; dx[z] = 100 * np.abs(p - q)[z] / (p + q)[z]; adx = wilder(dx, 14, 1); adx[:28] = np.nan; out["ADX"] = adx[b]
    typ = (H + L + C) / 3; vw = (typ * V).cumsum(1) / np.maximum(V.cumsum(1), 1); out["VWAP"] = sens * (c[b] - vw[s, T[:, 2].astype(int) - 1]) / atr[b]
    for n in FAMILLES["EMA"]: e = pd.Series(c).ewm(span=n, adjust=False).mean().to_numpy(copy=True); e[:n] = np.nan; out["EMA", n] = (sens * (c - e)[b])
    return out


def accepte(K, f, v):
    x = K["volatilite"] if f.startswith("volatilite") else K["EMA", v] if f == "EMA" else K[f]
    return np.isnan(x) | (x < v if f == "volatilite haute exclue" else x > (0 if f == "EMA" else v) if f in ("EMA", "volatilite basse exclue") else x >= v)


if __name__ == "__main__":
    J, X, ok, ref = charger(); T = trades(X, ok, 10, 3.0, 5); K = contexte(X, volumes(J), ok, T)
    vrai = [(r["jour"], *(float(r[k]) for k in ("sens", "m_in", "m_out", "entree", "sortie"))) for r in csv.DictReader(open(W / "st15.csv"))]
    assert [(J[int(t[0])], *t[1:]) for t in T] == vrai; print(f"Base : {len(T)} trades identiques au moteur C#")
    masques = {BASE: np.ones(len(T), bool), **{v: accepte(K, *v) for v in VARIANTES}}; M, lignes, rep = {}, [], []
    for v, q in masques.items():
        for nom, p in ANNEES.items():
            r, t, g = mesures(X, J, T[q], p, ref); M[v, nom] = r; lignes.append(dict(famille=v[0], valeur=v[1], periode=nom, **r))
            for quoi, cle in (("heure_entree_NY", (570 + t[:, 2].astype(int)) // 60), ("jour_0_lundi", pd.to_datetime(J[t[:, 0].astype(int)]).day_of_week)):
                for w in np.unique(cle): x = g[cle == w]; rep.append(dict(famille=v[0], valeur=v[1], periode=nom, coupe=quoi, tranche=int(w), trades=len(x), net=round(x.sum(), 1)))
    c1 = {v: all(M[v, n]["baisse_minute"] >= .8 * M[BASE, n]["baisse_minute"] and M[v, n]["net"] >= .8 * M[BASE, n]["net"] for n in ANNEES) for v in masques}
    dedans = np.where(ok & (J <= VAL[1]))[0]; n = len(dedans); rang = np.full(len(J), -1); rang[dedans] = np.arange(n); q = rang[T[:, 0].astype(int)] >= 0; jour = rang[T[q, 0].astype(int)]
    g = 2 * ref * T[q, 1] * (T[q, 5] - T[q, 4]) / T[q, 4] - 3; Q = np.array([masques[v][q] for v in masques], float)          # filtres x trades
    rapport = lambda m, m2: m / np.sqrt(m2 - m * m); par_jour = lambda A: np.add.reduceat(A * g, np.flatnonzero(np.r_[True, np.diff(jour) > 0]), axis=1)
    def note(A): d = par_jour(A); return rapport(d.sum(1) / n, (d * d).sum(1) / n)
    S = note(Q); alea = np.random.default_rng(7); D = np.array([note(np.roll(Q[1:], int(k), axis=1)) for k in alea.integers(50, len(g) - 50, 2000)]); mu, sd = D.mean(0), D.std(0); z = (S[1:] - mu) / sd; zmax = ((D - mu) / sd).max(1)
    G = np.zeros((n, len(masques))); G[np.unique(jour)] = par_jour(Q).T; ecart = S - S[0]; nb = -(-n // 20); poids = np.array([np.bincount(((alea.integers(0, n, nb)[:, None] + np.arange(20)) % n).ravel()[:n], minlength=n) / n for _ in range(2000)])
    Sb = rapport(poids @ G, poids @ (G * G)); maxi = ((Sb - Sb[:, [0]]) - ecart)[:, 1:].max(1); bilan = []
    for i, v in enumerate(VARIANTES, 1):
        l = FAMILLES[v[0]]; k = l.index(v[1]); part = float(np.mean([c1[v[0], l[w]] for w in (k - 1, k + 1) if 0 <= w < len(l)])); c3 = all(M[v, a]["net_7"] > 0 for a in ANNEES); p = float((zmax >= z[i - 1]).mean())
        bilan.append(dict(famille=v[0], valeur=v[1], c1=c1[v], part_voisines=part, c2=part >= 2 / 3, c3=c3, rapport_annuel=S[i] * 252 ** .5, p_hasard_corrige=p, p_hasard_seul=float((D[:, i - 1] >= S[i]).mean()), c4=p < .05, p_base_corrige=float((maxi >= ecart[i]).mean()),
                          finaliste=bool(c1[v] and part >= 2 / 3 and c3 and p < .05), garde=Q[i].mean(), net_dev=M[v, "developpement"]["net"], dd_dev=M[v, "developpement"]["baisse_minute"], net_val=M[v, "validation"]["net"], dd_val=M[v, "validation"]["baisse_minute"]))
    B = pd.DataFrame(bilan).round(3); pd.DataFrame(lignes).round(4).to_csv(R / "etape3_filtres.csv", index=False); pd.DataFrame(rep).to_csv(R / "etape3_repartition.csv", index=False); B.to_csv(R / "etape3_conditions.csv", index=False)
    an = np.array([x[:4] for x in J[dedans]]).astype(int); wf = []
    for y in range(2015, 2023):
        w = (an >= y - 4) & (an < y); k = int((G[w].mean(0) / G[w].std(0)).argmax()); v = list(masques)[k]; wf.append(dict(annee=y, famille=v[0], valeur=v[1], net=round(G[an == y, k].sum()), base=round(G[an == y, 0].sum())))
    F = pd.DataFrame(wf); F.to_csv(R / "etape3_marche_en_avant.csv", index=False)
    print("base", {a: (round(M[BASE, a]["net"]), round(M[BASE, a]["baisse_minute"])) for a in ANNEES}, "rapport", round(S[0] * 252 ** .5, 3)); print(B.round(2).to_string()); print({k: int(B[k].sum()) for k in ("c1", "c2", "c3", "c4", "finaliste")}); print(F.to_string(), F.net.sum(), F.base.sum())
    fin = B[B.finaliste].sort_values(["part_voisines", "dd_val"], ascending=False).groupby("famille", sort=False).head(1); b = mesures(X, J, T, FINAL, ref)[0]; controle = []
    for _, f in fin.iterrows():
        r = mesures(X, J, T[masques[f.famille, next(v for v in FAMILLES[f.famille] if v == f.valeur)]], FINAL, ref)[0]; controle.append(dict(famille=f.famille, valeur=float(f.valeur), retenu=bool(r["net"] > 0 and r["net"] >= .8 * b["net"] and r["baisse_minute"] > b["baisse_minute"]), **{k: float(x) for k, x in r.items()}))
    (R / "etape3_controle.json").write_text(json.dumps(dict(finalistes=controle), indent=1)); print("controle final :", controle or "pas ouvert")
