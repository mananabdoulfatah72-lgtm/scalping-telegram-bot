"""Phase 5 : information incrementale de la microstructure. Hypotheses : registre P5-*. Usage : python labo/phase5.py"""
import sys
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import registre as G, stats as S, variables as V
R = Path(__file__).parent / "resultats"; HZ = (1, 5, 15, 30)


@lru_cache(2)
def cadre(noms):
    J, ok, M = V.flux(noms); M = {k: x[ok] for k, x in M.items()}; J = J[ok]; n = len(J); p = pd.DataFrame(M["debut"]).ffill(axis=1).to_numpy(); lp = np.log(p) * 1e4; r = np.diff(lp, axis=1, prepend=lp[:, :1]); r = np.nan_to_num(r)
    ent = np.c_[lp[:, 1:], np.full(n, np.nan)]  # prix de decision : debut de la minute suivante
    fin = np.log(pd.DataFrame(M["fin"]).ffill(axis=1).to_numpy()) * 1e4; rf = np.nan_to_num(np.diff(fin, axis=1, prepend=lp[:, :1])); vol = M["achat"] + M["vente"]; sg = M["achat"] - M["vente"]; sig = np.sqrt(V.recul(rf ** 2, 30) / np.minimum(np.arange(390) + 1, 30)); sig = np.maximum(sig, .5)
    im = lambda w: V.recul(sg, w) / np.maximum(V.recul(vol, w), 1); ofi = M["ofi"] / np.maximum(M["taille"], 1); lv = np.log(sig); veille = np.r_[np.nan, np.log(np.sqrt((rf ** 2).mean(1)))[:-1]][:, None] * np.ones(390)
    B = dict(M0=V.heures(390, n), M1=np.stack([V.recul(rf, w) / sig / np.sqrt(w) for w in HZ], 2), M2=np.stack([lv, np.log(np.maximum(np.sqrt(V.recul(rf ** 2, 5) / 5), .3)), veille], 2), flux=np.stack([im(w) for w in HZ], 2), carnet=np.stack([M["carnet"], M["carnet_fin"], M["ecart"] / np.nanmedian(M["ecart"][:10])], 2),
             ofi=np.stack([np.tanh(V.recul(ofi, w) / np.sqrt(w) / 20) for w in (1, 5)], 2), intensite=np.stack([np.log(np.maximum(V.relatif(M["n"]), .05)), np.log(np.maximum(V.relatif(vol), .05)), np.log(np.maximum(V.relatif(M["n"]), .05)) * np.sign(rf)], 2))
    B["flux_abs"] = np.abs(B["flux"]); return J, B, ent, fin, sig, M


def tache(a):
    noms, quoi, bloc, h, rot = a; J, B, ent, fin, sig, M = cadre(noms); n = len(J); X0 = np.concatenate([B["M0"], B["M1"], B["M2"]], 2); X1 = B[bloc]
    if rot: X1 = np.roll(X1, rot, 0)
    if quoi == "rendement": y = V.avenir(ent, h) / (sig * np.sqrt(h))
    else: r2 = np.diff(fin, axis=1, prepend=fin[:, :1]) ** 2; y = np.full(r2.shape, np.nan); c = V.recul(r2, h); y[:, :-h] = np.log(np.maximum(np.sqrt(c[:, h:] / h), .1))
    k = np.zeros((n, 390), bool); k[10:, 29:390 - h - 1:max(1, h if h < 15 else 5)] = True; k &= ~np.isnan(y) & ~np.isnan(X0).any(2) & ~np.isnan(X1).any(2); s = np.nonzero(k)[0]; y = np.clip(y[k], -8, 8) if quoi == "rendement" else y[k]
    o, f, g, p0, p1 = S.information(y, X0[k], X1[k], s); o["p"] = S.p_signes(f)
    if rot: return o["t"]
    if quoi == "rendement":  # valeur economique hors echantillon, en points, meilleur decile des previsions du modele elargi
        q = ~np.isnan(p1); d = p1[q]; mv = (np.exp(V.avenir(ent, h)[k][q] / 1e4) - 1) * np.exp(ent[k][q] / 1e4); w = np.abs(d) >= np.quantile(np.abs(d), .9); o |= dict(points_decile=float((np.sign(d) * mv)[w].mean()), ecart_moyen=float(np.nanmean(M["ecart"])), frais_points=None)
    return dict(source=noms[0][:2], cible=quoi, bloc=bloc, minutes=h, **o)


NQ, ES = ("NQ_flux_3", "NQ_flux_2", "NQ_flux_1"), ("ES_flux",)
if __name__ == "__main__":
    E = [("rendement", b, h) for b in ("flux", "carnet", "ofi", "intensite") for h in HZ] + [("volatilite", b, 15) for b in ("flux_abs", "carnet", "intensite")]
    with ProcessPoolExecutor(4) as p:
        b = list(p.map(tache, [(NQ, *e, 0) for e in E])); d = pd.DataFrame(b); n = 118; ro = [(e, r) for e in E for r in range(12, 107, 5)]; z = {}
        for (e, _), t in zip(ro, p.map(tache, [(NQ, *e, r) for e, r in ro], chunksize=8)): z.setdefault(e, []).append(t)
        es = pd.DataFrame(p.map(tache, [(ES, *e, 0) for e in E]))
    d["p_holm"] = S.holm(d.p); d["rotations_battues"] = [float(np.mean(np.array(z[e]) < t)) for e, t in zip(E, d.t)]; d["frais_points"] = np.where(d.cible == "rendement", d.ecart_moyen + 1.0, np.nan); d["ES_r2"], d["ES_t"], d["ES_seances"] = es.r2, es.t, es.seances
    d["niveau"] = np.where(d.p_holm < .05, 2, 1); d.round(4).to_csv(R / "phase5_information.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); print(d.round(3).to_string()); print("seances NQ", len(cadre(NQ)[0]), "ES", len(cadre(ES)[0]))
