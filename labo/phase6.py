"""Phase 6 : information entre marches. Hypotheses : registre P6-*. Usage : python labo/phase6.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import donnees as D, stats as S, variables as V
R = Path(__file__).parent / "resultats"; M7 = ("NQ", "ES", "YM", "RTY", "GC", "CL", "6E"); FIN = "2022-12-31"
FRAIS = dict(NQ=1.5, ES=.65, YM=6.0, RTY=.6, GC=.3, CL=.03, **{"6E": .00026})  # aller-retour au marche pour un micro, en points (un echelon d'ecart plus commissions, arrondi au-dessus)
REF = {'NQ': 30891.5, 'ES': 7804.75, 'YM': 52171.0, 'RTY': 2859.2, 'GC': 4321.3, 'CL': 92.24, '6E': 1.1437}  # cloture du 25 sept. 2026 : convertit les rendements en points et les frais en proportion


@lru_cache(1)
def panneau(pas=1):
    noms = M7 + (("IEF", "TLT") if pas == 5 else ()); ms = [D.charger(n) for n in noms]; ms = [D.agreger(m, 5) if pas == 5 and m.pas == 1 else m for m in ms]
    ok = {m.nom: set(m.J[m.valide]) for m in ms}; J, t, x = D.aligner(ms); g = np.array([all(j in ok[n] for n in noms) for j in J]); J = J[g]; o = {}
    for n in noms:
        m = x[n]; c = pd.DataFrame(m.c[g]).ffill(axis=1).to_numpy(); op = np.where(np.isnan(m.o[g]), np.c_[c[:, :1], c[:, :-1]], m.o[g]); lc, lo = np.log(c) * 1e4, np.log(op) * 1e4; r = np.nan_to_num(np.diff(lc, axis=1, prepend=lo[:, :1])); w = 30 // pas; q = 1 if pas == 5 else 5
        k = np.arange(r.shape[1]) + 1; v30 = np.sqrt(V.recul(r ** 2, w) / np.minimum(k, w)); v5 = np.sqrt(V.recul(r ** 2, q) / np.minimum(k, q)); bas = np.nanmedian(v30[:60]) * .1; o[n] = dict(r=r, ent=np.c_[lo[:, 1:], np.full(len(J), np.nan)], v30=np.maximum(v30, bas), v5=np.maximum(v5, bas), prix=op)
    return J, t, o


def juger(y, X0, X1, s, J, P):
    o, f, g, a, b = S.information(y, X0, X1, s, P); u = np.unique(s[~np.isnan(a)]); r = {}
    for nom, k in (("", J[u] <= FIN), ("_apres", J[u] > FIN)):
        z = ~np.isnan(a) & np.isin(s, u[k]); r |= {"r2" + nom: 100 * (1 - ((y - b)[z] ** 2).sum() / ((y - a)[z] ** 2).sum()), "t" + nom: S.t_hac(f[k]), "p" + nom: S.p_hac(f[k]), "seances" + nom: int(k.sum())}
        if nom == "": q = np.array_split(f[k], 4); r["quarts_positifs"] = sum(x.sum() > 0 for x in q); r["t_sans_5"] = S.t_hac(np.sort(f[k])[:-5])
    return r, a, b


def minute(a):
    quoi, n, h = a; pas = 5 if quoi == "taux" else 1; J, t, o = panneau(pas); x = o[n]; S_, K = x["r"].shape; w = [q // pas for q in ((5, 15, 30) if pas == 5 else (1, 5, 15, 30))]; hb = h // pas; nr = lambda z: np.stack([V.recul(z["r"], q) / z["v30"] / np.sqrt(q) for q in w], 2); vj = np.log(np.sqrt((x["r"] ** 2).mean(1))); vj = np.r_[np.nan, vj[:-1]][:, None] * np.ones(K)
    X0 = np.concatenate([V.heures(K, S_, 30 // pas), nr(x), np.stack([np.log(x["v30"]), np.log(x["v5"]), vj], 2)], 2); au = [m for m in o if m != n and m not in ("IEF", "TLT")]
    if quoi == "volatilite": X1 = np.concatenate([np.stack([np.log(o[m]["v30"]), np.log(o[m]["v5"])], 2) for m in au], 2); r2 = V.recul(x["r"] ** 2, hb); y = np.full((S_, K), np.nan); y[:, :-hb] = np.log(np.maximum(np.sqrt(r2[:, hb:] / hb), .1 * np.median(x["v30"][:60])))
    else: X1 = np.concatenate([nr(o[m]) for m in (("IEF", "TLT") if quoi == "taux" else au)], 2); br = V.avenir(x["ent"], hb); y = np.clip(br / (x["v30"] * np.sqrt(hb)), -8, 8)
    k = np.zeros((S_, K), bool); k[1:, 30 // pas - 1::max(1, (1 if h == 1 else 5) // pas)] = True; k &= ~np.isnan(y) & ~np.isnan(X0).any(2) & ~np.isnan(X1).any(2); s, _ = np.nonzero(k); r, p0, p1 = juger(y[k], X0[k], X1[k], s, J, S.plis(S_, 12, .2))
    if quoi != "volatilite": z = ~np.isnan(p1) & (J[s] <= FIN); d = p1[z]; e = np.abs(d) >= np.quantile(np.abs(d), .9); mv = br[k][z] / 1e4 * REF[n]; r |= dict(points_decile=float((np.sign(d) * mv)[e].mean()), frais=FRAIS[n])
    return dict(essai=quoi, marche=n, minutes=h, **r)


def jour(n):
    J = None; v = {}
    for m in M7: x = D.charger(m); x = D.Marche(x.nom, x.J[x.valide], *(q[x.valide] for q in (x.o, x.h, x.l, x.c, x.v, x.contrat)), x.debut, x.pas, x.tick, x.dollar, ""); c = pd.DataFrame(x.c).ffill(axis=1).to_numpy(); v[m] = pd.Series(np.log(np.sqrt((np.diff(np.log(c), axis=1) ** 2).sum(1)) * 100), x.J)
    f = pd.concat(v, axis=1).dropna(); vix = D.table(*D.JOURNALIER["VIX"])[0].set_index("t").c; f["VIX"] = np.log(vix.reindex(f.index)); f["VIX"] = f.VIX.ffill(); q = f.shift(1); y = f[n]; X0 = np.c_[q[n], y.shift(1).rolling(5).mean(), y.shift(1).rolling(22).mean()]; X1 = q[[c for c in f if c != n]].to_numpy(); k = ~np.isnan(X0).any(1) & ~np.isnan(X1).any(1); J = f.index.to_numpy()
    r, *_ = juger(y.to_numpy()[k], X0[k], X1[k], np.flatnonzero(k), J, S.plis(int(k.sum()), 12, .2)); return dict(essai="volatilite du jour", marche=n, minutes=390, **r)


def lance(a): return jour(a[1]) if a[0] == "jour" else minute(a)


if __name__ == "__main__":
    E = [("rendement", n, h) for n in M7 for h in (1, 5, 30)] + [("volatilite", n, 30) for n in M7] + [("jour", n, 0) for n in M7] + [("taux", n, 30) for n in ("NQ", "ES", "RTY", "GC", "6E")]
    with ProcessPoolExecutor(4) as p: d = pd.DataFrame(p.map(lance, E))
    d["decile_sur_frais"] = d.points_decile / d.frais; d["p_holm"] = S.holm(d.p); d["niveau"] = np.where((d.p_holm < .05) & (d.r2 > 0) & (d.r2_apres > 0) & (d.quarts_positifs >= 3) & (d.t_sans_5 > 1.65) & (d.t_apres > 0), 3, np.where(d.p_holm < .05, 2, 1)); d.round(4).to_csv(R / "phase6_information.csv", index=False); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40); print(d.round(3).to_string())
