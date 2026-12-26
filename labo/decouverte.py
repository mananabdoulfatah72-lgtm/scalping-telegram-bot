"""Phase 8 : voie A (12 hypotheses fondees) et voie B (3 360 regles contre 200 jumeaux de bruit). Registre P8-*. Usage : python labo/decouverte.py
Unite : gain net du jour divise par la volatilite de seance connue la veille. Frais : cout actuel d'un micro rapporte au prix actuel (convention du projet). Prix d'entree : ouverture de la minute qui suit la decision."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import donnees as D, phase6 as F, phase7 as P7, stats as S, variables as V
VERSION = "1.0"; I = ("NQ", "ES", "YM", "RTY")


class Mkt:
    def __init__(s, n, mult=1.0):
        s.n = n; s.J, s.r, s.lc, s.lo, s.ec, s.m = P7.base(n); s.K = s.r.shape[1]; s.vol = np.sqrt((s.r ** 2).sum(1)); s.u = pd.Series(s.vol).rolling(20).mean().shift(1).to_numpy(); s.frais = np.full(len(s.J), F.FRAIS[n] * mult / F.REF[n] * 1e4) if mult >= 0 else -F.FRAIS[n] * mult / np.exp(s.lc[:, 0] / 1e4) * 1e4; s.v = np.nan_to_num(s.m.v[s.m.valide]); s.h, s.l = (np.log(pd.DataFrame(x[s.m.valide]).to_numpy()) * 1e4 for x in (s.m.h, s.m.l)); s.h = np.where(np.isnan(s.h), s.lc, s.h); s.l = np.where(np.isnan(s.l), s.lc, s.l); s.seance = s.lc[:, -1] - s.lo[:, 0]
        s.veille = s.lo[:, 0] - s.ec; s.jour = np.where(np.isnan(s.ec), 0, s.ec) + s.seance

    def gain(s, sens, brut, n=1): sens = np.nan_to_num(sens); return pd.Series(np.where(np.isnan(s.u), np.nan, np.where(sens != 0, sens * np.nan_to_num(brut) - n * s.frais, 0) / s.u), s.J)


def cassure(m):
    a, b = m.h[:, :30].max(1), m.l[:, :30].min(1); q = m.v[:, :30].sum(1); ok = q > pd.Series(q).rolling(20).mean().shift(1).to_numpy(); g = np.zeros(len(m.J)); se = np.zeros(len(m.J))
    for s in np.flatnonzero(ok):
        c = m.lc[s, 30:-2]; i = np.flatnonzero((c > a[s]) | (c < b[s]))
        if not len(i): continue
        k = 30 + i[0]; d = 1 if m.lc[s, k] > a[s] else -1; e = m.lo[s, k + 1]; st = b[s] if d > 0 else a[s]; t = np.flatnonzero((m.l[s, k + 1:] <= st) if d > 0 else (m.h[s, k + 1:] >= st)); x = m.lc[s, -1]
        if len(t): j = k + 1 + t[0]; x = min(st, m.lo[s, j]) if d > 0 else max(st, m.lo[s, j])
        se[s], g[s] = d, x - e
    return se, g


def calendrier(J, tous):
    """Rang de la seance depuis le debut et depuis la fin du mois, calendrier des seances connu a l'avance."""
    t = pd.Series(tous, tous); g = t.groupby(t.str[:7]); return g.cumcount().reindex(J).to_numpy(), g.cumcount(ascending=False).reindex(J).to_numpy()


def voie_a(mult=1.0):
    M = {n: Mkt(n, mult) for n in F.M7}; o = {i: {} for i in range(1, 13)}; fed = set(D.octets(*D.FED).decode().split())
    for n, m in M.items():
        if n in I:
            fin = m.lc[:, -1] - m.lo[:, 360]; a, b = m.lc[:, 29] - m.veille, m.lc[:, 359] - m.veille; o[1][n] = m.gain(np.sign(a), fin); o[2][n] = m.gain(np.sign(b), fin); o[3][n] = m.gain(np.sign(b) * (np.abs(b) > m.u), fin); o[4][n] = m.gain(*cassure(m))
            o[8][n] = m.gain(np.array([j in fed for j in m.J], float), m.lc[:, 269] - m.lo[:, 0]); d, f = calendrier(m.J, m.m.J); o[9][n] = m.gain(((d <= 2) | (f == 0)).astype(float), m.seance)
            h = np.log(m.vol); p = pd.Series(h); pr = (p + p.rolling(5).mean() + p.rolling(22).mean()) / 3; o[12][n] = m.gain((pr < pr.rolling(252).median()).shift(1, fill_value=False).to_numpy(float), m.seance)
        g = 0
        for k in range(29, m.K - 30, 30): z = (m.lc[:, k] - m.lo[:, k - 29]) / (m.u * np.sqrt(30 / m.K)); g = g + m.gain(np.where(np.abs(z) > 2.5, -np.sign(z), 0), m.lc[:, k + 30] - m.lo[:, k + 1])
        o[5][n] = g
        if n in ("6E", "GC"): a = 630 - m.m.debut; o[7][n] = m.gain(-np.sign(m.lc[:, a + 29] - m.lo[:, a]), m.lc[:, a + 59] - m.lo[:, a + 30])
        x = np.r_[np.nan, np.sign(pd.Series(m.jour).rolling(252).sum().to_numpy())[:-1]]; x = np.nan_to_num(x); ch = np.abs(np.diff(x, prepend=0)) / 2 + m.m.roulement[m.m.valide]; o[11][n] = pd.Series(np.where(np.isnan(m.u), np.nan, (x * m.jour - ch * m.frais) / m.u), m.J)
    a, b = M["NQ"], M["ES"]; J, i, j = np.intersect1d(a.J, b.J, return_indices=True); be = pd.Series(a.seance[i]).rolling(60).cov(pd.Series(b.seance[j])) / pd.Series(b.seance[j]).rolling(60).var(); be = be.shift(1).to_numpy(); g = np.zeros(len(J)); B = range(59, 330, 60); e = np.stack([(a.lc[i, k] - a.lo[i, k - 59]) - be * (b.lc[j, k] - b.lo[j, k - 59]) for k in B], 1); sd = pd.Series(np.sqrt((e ** 2).mean(1))).rolling(60).mean().shift(1).to_numpy()
    for q, k in enumerate(B): z = np.nan_to_num(e[:, q] / sd); s = np.where(np.abs(z) > 2, -np.sign(z), 0); g += np.where(s != 0, s * ((a.lc[i, k + 60] - a.lo[i, k + 1]) - be * (b.lc[j, k + 60] - b.lo[j, k + 1])) - a.frais[i] - be * b.frais[j], 0)
    o[6]["NQ-ES"] = pd.Series(np.where(np.isnan(sd), np.nan, g / a.u[i]), J)
    m = M["ES"]; t = D.charger("TLT"); tc = pd.Series(np.log(pd.DataFrame(t.c).ffill(axis=1).to_numpy()[:, -1]) * 1e4, t.J).diff().reindex(m.J); f = pd.Series(m.jour, m.J) - tc; mois = pd.Series(m.J, m.J).str[:7]; av = f.fillna(0).groupby(mois).cumsum().groupby(mois).shift(1); d, fi = calendrier(m.J, m.m.J); x = m.gain(np.where((fi <= 1) & (m.J >= "2016-02"), -np.sign(av), 0), m.seance); o[10]["ES"] = x[x.index >= "2016-02"]
    return {i: pd.concat(x, axis=1).sort_index() for i, x in o.items()}


def fiche(x):
    a = x[x.index <= F.FIN].to_numpy(); b = x[x.index > F.FIN].to_numpy(); sh = lambda z: z.mean() / z.std() * np.sqrt(252) if z.std() > 0 else np.nan
    return dict(debut=x.index[0], seances=len(a), jours_actifs=int((a != 0).sum()), gain_par_jour_actif=a.sum() / max(1, (a != 0).sum()), sharpe=sh(a), t=S.t_hac(a), p=S.p_blocs(a, 4999), quarts_positifs=sum(q.sum() > 0 for q in np.array_split(a, 4)), t_sans_5=S.t_hac(np.sort(a)[:-5]), sharpe_2023=sh(b), jours_2023=int((b != 0).sum()))


def variables_b():
    M = {n: Mkt(n) for n in F.M7}; J = M["NQ"].J
    for m in M.values(): J = np.intersect1d(J, m.J)
    X, G, C = [], [], []; T = (600, 660, 720)
    q = {n: np.searchsorted(m.J, J) for n, m in M.items()}; dep = {n: np.stack([m.lc[q[n], t - m.m.debut - 1] - m.lo[q[n], 0] for t in T], 1) / m.u[q[n]][:, None] for n, m in M.items()}
    for n, m in M.items():
        i = q[n]; x = []; g = []; dec = lambda z, w=1: pd.Series(z).rolling(w).sum().shift(1).to_numpy()[i]; hj, lj = m.h.max(1), m.l.min(1); vw = np.cumsum((m.h + m.l + m.lc) / 3 * m.v, 1) / np.maximum(np.cumsum(m.v, 1), 1); cv = np.cumsum(m.v, 1); lv = pd.Series(np.log(m.vol)); rap = {}
        for a, t in enumerate(T):
            k = t - m.m.debut - 1; c = m.lc[i, k]; u = m.u[i]; H, L = m.h[i, :k + 1].max(1), m.l[i, :k + 1].min(1); rv = lambda z, w: np.sqrt((z.r[q[z.n], t - z.m.debut - w:t - z.m.debut] ** 2).mean(1)) / z.u[q[z.n]]; vr = np.stack([rv(z, 30) for z in M.values() if z.n != n], 1).mean(1); au = [z for z in ("ES", "CL", "GC", "6E")]
            x.append(np.stack([m.lc[i, k] - m.lo[i, k - 4], m.lc[i, k] - m.lo[i, k - 29], c - m.lo[i, 0], m.ec[i], c - m.veille[i], dec(m.seance), dec(m.jour, 3), dec(m.jour, 5), c - vw[i, k], (c - L) / np.maximum(H - L, 1e-9) * u, np.where(np.isnan(m.ec[i]), np.nan, c - np.r_[np.nan, hj[:-1]][i]), np.where(np.isnan(m.ec[i]), np.nan, c - np.r_[np.nan, lj[:-1]][i]), (cv[:, k] / pd.Series(cv[:, k]).rolling(20).mean().shift(1).to_numpy())[i] * u, rv(m, 30) * u, (np.exp((lv.shift(1) - lv.rolling(22).mean().shift(1)).to_numpy()))[i] * u, *[dep["NQ" if z == n else z][:, a] * u for z in au], vr * u], 1) / u[:, None])
            g.append(np.stack([m.lc[i, k + 30] - m.lo[i, k + 1], m.lc[i, -1] - m.lo[i, k + 1]], 1) / u[:, None])
        X.append(np.stack(x, 1)); G.append(np.stack(g, 1)); C.append(m.frais[i] / m.u[i])
    return J, np.stack(X, 1), np.stack(G, 1), np.stack(C, 1)  # [seance, marche, heure, variable], [seance, marche, heure, horizon], [seance, marche]


NOMS = "r5 r30 depuis_ouverture ecart depuis_veille seance_veille r3j r5j ecart_vwap position_fourchette haut_veille bas_veille volume_relatif vol30 vol_veille ES CL GC 6E vol_autres".split()


def seuils(X):
    n = X.shape[0]; d = pd.DataFrame(X.reshape(n, -1)); r = d.rolling(250, min_periods=120); return np.stack([(d < r.quantile(.2).shift(1)).to_numpy(), (d > r.quantile(.8).shift(1)).to_numpy()], -1).reshape(*X.shape, 2)


def tstats(E, G, C):
    """t du gain quotidien net de chaque regle [marche, heure, variable, extreme, horizon, sens]."""
    n = len(E); E = E.astype(float); o = np.empty((*E.shape[1:], 2, 2)); N = E.sum(0)
    for k, sg in enumerate((1, -1)): g = sg * G - C[:, :, None, None]; s1, s2 = np.einsum("nmtve,nmth->mtveh", E, g, optimize=True), np.einsum("nmtve,nmth->mtveh", E, g ** 2, optimize=True); m = s1 / n; o[..., k] = m / np.sqrt(np.maximum(s2 / n - m ** 2, 1e-12) / n)
    o[N < 50] = -99; return o


def jumeaux(a): E, G, C, R = a; return [tstats(np.roll(E, r, 0), G, C).max() for r in R]


def voie_b(plante=0.0):
    J, X, G, C = variables_b(); E = seuils(X); k = (np.arange(len(J)) >= 250) & (J <= F.FIN); e, g, c = E[k], G[k], C[k]; ap = J > F.FIN; t = tstats(e, g, c); R = np.random.default_rng(8).choice(np.arange(25, k.sum() - 25), 200, replace=False)
    with ProcessPoolExecutor(4) as p: z = np.concatenate(list(p.map(jumeaux, [(e, g, c, r) for r in np.array_split(R, 4)])))
    o = np.argsort(-t.ravel())[:10]; l = []; T2 = tstats(E[ap], G[ap], C[ap])
    for i in o: q = np.unravel_index(i, t.shape); l.append(dict(marche=F.M7[q[0]], heure=(10, 11, 12)[q[1]], variable=NOMS[q[2]], extreme=("bas", "haut")[q[3]], horizon=("30 min", "cloture")[q[4]], sens=("achat", "vente")[q[5]], t=t[q], trades=int(e[(slice(None), *q[:4])].sum()), p_famille=(1 + (z >= t[q]).sum()) / 201, t_2023=T2[q]))
    # puissance : effet plante sur 200 regles tirees au hasard, amene a un Sharpe annuel de 1, 2, 3 ; part au-dessus du seuil (approximation normale)
    from scipy.stats import norm
    s = np.quantile(z, .95); n = int(k.sum()); return pd.DataFrame(l), dict(seances=n, regles=int((t > -99).sum()), meilleur_t=float(t.max()), seuil_95=float(s), regles_au_dessus=int((t > s).sum()), sharpe_du_seuil=float(s / np.sqrt(n / 252)), **{f"puissance_sharpe_{h}": float(norm.sf(s - h * np.sqrt(n / 252))) for h in (1, 2, 3)})


def lance(a): return voie_a(a)


if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    with ProcessPoolExecutor(4) as p: q = {k: p.submit(lance, k) for k in (0.0, 1.0, 2.0, -1.0)}; q = {k: v.result() for k, v in q.items()}
    se = {i: x.mean(axis=1).dropna() for i, x in q[1.0].items()}; d = pd.DataFrame([dict(id=f"P8-A{i:02d}", **fiche(x)) for i, x in se.items()]); d["p_holm"] = S.holm(d.p)
    for k, c in ((0.0, "sharpe_sans_frais"), (2.0, "sharpe_frais_doubles"), (-1.0, "sharpe_frais_en_points_de_l_epoque")): d[c] = [fiche(x.mean(axis=1).dropna())["sharpe"] for x in q[k].values()]
    d["niveau"] = np.where(d.p_holm < .05, np.where((d.quarts_positifs >= 3) & (d.t_sans_5 > 1.65) & (d.sharpe_2023 > 0), 3, 2), 1); d.round(4).to_csv(F.R / "phase8_voie_a.csv", index=False); print(d.round(3).to_string())
    l, r = voie_b(); l.round(4).to_csv(F.R / "phase8_voie_b.csv", index=False); pd.DataFrame([r]).round(4).to_csv(F.R / "phase8_voie_b_bilan.csv", index=False); print(l.round(3).to_string()); print(r)
    pd.DataFrame({f"P8-A{i:02d}": x for i, x in se.items()}).sort_index().to_csv(D.CACHE / "series_a.csv")
