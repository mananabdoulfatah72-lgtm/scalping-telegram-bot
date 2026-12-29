"""Batterie 1 : ce que donnerait une hypothese dans un compte de 50 000 $. Contrats entiers, taille d'aujourd'hui, plus mauvais niveau atteint pendant le trade, regles des offres et tirages du laboratoire (memes programmes que LAB-02). Tout est SIMULE."""
import importlib.util, os, sys
import numpy as np
from calcul import habituel
import mesure as M, signaux as S

P_ = os.environ["P"]; os.environ.setdefault("ROI", P_ + "/labo/roi")
def _module(nom, f): s = importlib.util.spec_from_file_location(nom, f); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
_garde = list(sys.path); _avant = {k: sys.modules.pop(k, None) for k in ("calendrier", "compte_seances", "lecture", "offres", "moteur")}; sys.path[:0] = [P_ + "/lab02/essai", P_ + "/labo/roi"]; L2 = _module("compte_lab02", P_ + "/lab02/essai/compte.py"); sys.path[:] = _garde
for k, v in _avant.items():
    if v is not None: sys.modules[k] = v
    elif k in ("lecture",): sys.modules.pop(k, None)
VALEUR = {"BTC": 8500., "QQQ": 60067., "SPY": 38986., "GLD": 41460., "SLV": 57860., "USO": 9755., "UNG": 2776., "TLT": 105812.}


def seances_dollars(D, P, jambes, H, k, sens, risque):
    """Gain net et plus mauvais niveau de chaque seance, en dollars. Le risque vise est partage entre les jambes jouees le meme jour ; au moins un contrat par jambe."""
    n = len(D.seances); T = []
    for q, j in enumerate(jambes):
        a, b = M.prix(D, j); r = b / a - 1; ref = S.variation(D.crypto[j["marche"]]["o_c"], *H[j["usage"]]) if j["usage"] else r; u = habituel(ref, P["mouvement_habituel"]); bon = (j["position"] != 0) & np.isfinite(r) & np.isfinite(u) & (u > 0)
        for x in np.flatnonzero(bon):
            e, s, p = j["entree"][x], j["sortie"][x], sens * j["position"][x]
            if j["marche"] in D.crypto: hh, bb = D.crypto[j["marche"]]["h_c"][e:s], D.crypto[j["marche"]]["b_c"][e:s]
            else: hh, bb = D.fonds[j["marche"]]["h"][x, e:s], D.fonds[j["marche"]]["l"][x, e:s]
            pire = min(0., np.nanmin(bb) / a[x] - 1) if p > 0 else min(0., 1 - np.nanmax(hh) / a[x]); ordre = e if j["marche"] in D.crypto else D.i(S.utc(D.seances[[x]], S.BARRES[e]))[0]; T.append((x, ordre, q, j["marche"], p * r[x], pire, u[x], ordre + s - e))
    G, B, nb = np.zeros(n), np.zeros(n), np.zeros(n); jeu = {}
    for t in T: jeu.setdefault(t[0], []).append(t)
    for x, L in jeu.items():
        fin = -1; base = bas = 0.                                             # jambes ouvertes en meme temps : leurs plus mauvais niveaux s'additionnent (prudent) ; a la suite : le gain deja fait est acquis
        for _, ordre, _, m, g, pire, u, sortie in sorted(L):
            V = VALEUR[m]; c = max(1, round(risque / len(L) / (u * V))); f = c * P["frais_pb"][m] / 1e4 * V
            if ordre >= fin: base, bas = G[x], 0.
            bas += c * V * pire - f; fin = max(fin, sortie); B[x] = min(B[x], base + bas); G[x] += c * V * g - f; B[x] = min(B[x], G[x]); nb[x] += c
    return G[k], B[k], nb[k]


def bilans(D, P, jambes, H, k, sens):
    """Les trois offres, aux deux niveaux de risque, avec la reference : memes jours et memes tailles, sens tire au hasard."""
    C = P["compte"]; R = {}; Q = dict(compte=C); rng = np.random.default_rng(C["graine_hasard"])
    for risque in C["risques"]:
        G, B, nb = seances_dollars(D, P, jambes, H, k, sens, risque); c = np.cumsum(G); r = dict(total=float(G.sum()), par_trade=float(G[nb > 0].mean()) if (nb > 0).any() else None, baisse_max=float((np.maximum.accumulate(np.concatenate([[0.], c]))[1:] - c).max()), contrats=float(nb[nb > 0].mean()) if (nb > 0).any() else None, pire_seance=float(G.min()), offres=[])
        if (nb > 0).sum() >= 30:
            G2, B2, _ = seances_dollars(D, P, jambes, H, k, -sens, risque); r["offres"] = [L2.bilan(o, G, B, C["annees"], C["graine"], Q) for o in C["offres"]]; h = {o: [] for o in C["offres"]}
            for i in range(C["sens_au_hasard"] // 5):
                u = rng.random(len(G)) < .5
                for o in h: h[o].append(L2.bilan(o, np.where(u, G, G2), np.where(u, B, B2), C["annees_hasard"], C["graine"] + 10_000_000 + i * C["annees_hasard"], Q)["reussite_par_tentative"])
            r["hasard"] = {o: float(np.mean(v)) for o, v in h.items()}
        R[f"{risque:.0f}"] = r
    return R
