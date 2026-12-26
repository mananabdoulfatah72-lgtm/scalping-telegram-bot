"""Phase 7 : heure, ecart d'ouverture et Fed. Hypotheses : registre P7-*. Usage : python labo/phase7.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import donnees as D, phase6 as F, stats as S, variables as V


def base(n):
    m = D.charger(n); g = m.valide; c = pd.DataFrame(m.c).ffill(axis=1).to_numpy(); lc, lo = np.log(c) * 1e4, np.log(m.o) * 1e4; r = np.nan_to_num(np.diff(lc, axis=1, prepend=lo[:, :1])); fc = lc[:, -1]; ec = np.r_[np.nan, lo[1:, 0] - fc[:-1]]; ec[m.roulement] = np.nan; ec[1:][~g[:-1]] = np.nan
    return m.J[g], r[g], lc[g], np.where(np.isnan(lo[g]), np.c_[lc[g][:, :1], lc[g][:, :-1]], lo[g]), ec[g], m


def tache(n):
    J, r, lc, lo, ec, m = base(n); S_, K = r.shape; vj = np.log(np.sqrt((r ** 2).sum(1))); pv = pd.Series(vj); X0 = np.c_[pv.shift(1), pv.shift(1).rolling(5).mean(), pv.shift(1).rolling(22).mean()]; sg = np.exp(X0[:, 2]); l = []; P = S.plis(S_, 12, .3)
    b = np.arange(0, K - 30, 30); y = np.stack([(lo[:, k + 30] - lo[:, k]) for k in b], 1); y = y / np.sqrt(np.nanmean(y ** 2, 1, keepdims=True).cumsum(0) / np.arange(1, S_ + 1)[:, None]); s = np.repeat(np.arange(S_), len(b)); X = np.eye(len(b))[:, 1:][np.tile(np.arange(len(b)), S_)]; y = np.clip(y.ravel(), -8, 8); k = ~np.isnan(y)
    a, *_ = F.juger(y[k], np.zeros((k.sum(), 1)), X[k], s[k], J, P); l.append(dict(essai="heure", marche=n, **a))
    e = np.clip(ec / sg, -4, 4); y = np.clip((lc[:, -1] - lo[:, 1]) / sg, -8, 8); k = ~np.isnan(e) & ~np.isnan(X0).any(1) & ~np.isnan(y); ix = np.flatnonzero(k); Q = S.plis(len(ix), 12, .3)
    a, p0, p1 = F.juger(y[k], np.c_[X0[k][:, 0]], e[k][:, None], ix, J, Q); z = ~np.isnan(p1) & (J[k] <= F.FIN); d = p1[z]; w = np.abs(d - np.mean(d)) >= np.quantile(np.abs(d - np.mean(d)), .9); mv = ((lc[:, -1] - lo[:, 1])[k][z]) / 1e4 * np.exp(lo[k][z][:, 1] / 1e4); l.append(dict(essai="ecart, rendement", marche=n, points_decile=float((np.sign(d - np.mean(d)) * mv)[w].mean()), frais=F.FRAIS[n], **a))
    a, *_ = F.juger(vj[k], X0[k], np.c_[np.abs(e[k]), np.minimum(np.abs(e[k]), 1)], ix, J, Q); l.append(dict(essai="ecart, volatilite", marche=n, **a))
    if n in ("NQ", "ES", "YM", "RTY"):
        fed = set(D.octets(*D.FED).decode().split()); f = np.array([j in fed for j in J]); i = 840 - m.debut; am = np.log(np.sqrt((r[:, :i] ** 2).mean(1))); pm = np.log(np.sqrt((r[:, i:] ** 2).mean(1))); q = pm - am; norm = pd.Series(np.where(f, np.nan, q)).rolling(60, min_periods=20).mean().shift(1).to_numpy(); d = (q - norm)[f]; jf = J[f]; k = ~np.isnan(d); av = jf[k] <= F.FIN
        su = (np.sign(lo[:, i + 31] - lo[:, i]) * (lc[:, i + 114] - lo[:, i + 31]))[f]; ka = jf <= F.FIN
        for nom, x, u in (("Fed, volatilite", d[k], av), ("Fed, suite", su, ka)): pts = dict(points_decile=float(np.mean(x[u] / 1e4 * np.exp(lo[f][ka][:, i] / 1e4))), frais=F.FRAIS[n]) if nom == "Fed, suite" else dict(rapport=float(np.exp(x[u].mean()))); l.append(dict(essai=nom, marche=n, t=x[u].mean() / x[u].std(ddof=1) * np.sqrt(u.sum()), p=S.p_signes(x[u]), seances=int(u.sum()), t_apres=x[~u].mean() / x[~u].std(ddof=1) * np.sqrt((~u).sum()), seances_apres=int((~u).sum()), quarts_positifs=sum(v.sum() > 0 for v in np.array_split(x[u], 4)), t_sans_5=S.t_hac(np.sort(x[u])[:-5]), **pts))
    return l


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as p: d = pd.DataFrame([x for l in p.map(tache, F.M7) for x in l])
    d["decile_sur_frais"] = d.points_decile / d.frais; d["p_holm"] = S.holm(d.p); d["niveau"] = np.where((d.p_holm < .05) & ~(d.r2 <= 0) & ~(d.r2_apres <= 0) & (d.quarts_positifs >= 3) & (d.t_sans_5 > 1.65) & (d.t_apres > 0), 3, np.where(d.p_holm < .05, 2, 1)); d = d.sort_values(["essai", "marche"]); d.round(4).to_csv(F.R / "phase7_information.csv", index=False); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40); print(d.round(3).to_string())
