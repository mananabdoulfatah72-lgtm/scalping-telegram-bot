"""Batterie 1 : gains et statistiques. Unite : le mouvement habituel de la fenetre jouee (racine de la moyenne des carres des 30 dernieres seances). Une seule observation par seance : si une hypothese joue plusieurs jambes le meme jour, leur moyenne compte pour une."""
import numpy as np
import pandas as pd
import signaux as S
from calcul import habituel

FEN = ("seance", "nuit", "jour", "midi")


def prix(D, j):
    """Prix d'entree et de sortie (ouvertures) de chaque seance pour une jambe."""
    n = len(D.seances); e, s = j["entree"], j["sortie"]; ok = (e >= 0) & (s > e)
    if j["marche"] in D.crypto: o = D.crypto[j["marche"]]["o_c"]; a, b = np.where(ok, o[np.maximum(e, 0)], np.nan), np.where(ok, o[np.maximum(s, 0)], np.nan)
    else: o = D.fonds[j["marche"]]["o"]; k = np.arange(n); a, b = np.where(ok, o[k, np.maximum(e, 0)], np.nan), np.where(ok, o[k, np.maximum(s, 0)], np.nan)
    return a, b


def gains(D, P, jambes, H, severe=False, sens=1):
    """Rend, par seance : gain brut du sens DIRECT et cout, en mouvements habituels, et 1 si l'hypothese joue ce jour-la. Le gain net d'un sens est sens x brut - cout. Frais severes : en plus, un ACHAT de cryptomonnaie paie la base du future (le contrat vaut plus que le comptant et y revient) ; une vente n'en recoit rien. `sens` ne sert qu'a cela."""
    n = len(D.seances); brut, cout, k = np.zeros(n), np.zeros(n), np.zeros(n); sans_prix = 0; f = P["frais_severes_pb" if severe else "frais_pb"]
    for j in jambes:
        a, b = prix(D, j); r = b / a - 1; ref = r
        if j["usage"]: ref = S.variation(D.crypto[j["marche"]]["o_c"], *H[j["usage"]])
        elif j["fenetre"] == "fed": pass
        u = habituel(ref, P["mouvement_habituel"]); joue = j["position"] != 0; bon = joue & np.isfinite(r) & np.isfinite(u) & (u > 0); sans_prix += int((joue & ~bon).sum()); q = np.where(bon, u, 1.)
        brut += np.where(bon, j["position"] * np.where(bon, r, 0.) / q, 0.); pb = np.full(n, f[j["marche"]], float)
        if severe and j["marche"] in D.crypto: pb += np.where(sens * j["position"] > 0, P["portage_severe_pb_an"] * (j["sortie"] - j["entree"]) * 5 / 525600, 0.)
        cout += np.where(bon, pb / 1e4 / q, 0.); k += bon
    m = np.maximum(k, 1); return brut / m, cout / m, (k > 0).astype(float), sans_prix


def _var(e, L):
    v0 = v = (e * e).sum(axis=-1)
    for k in range(1, L + 1): v = v + 2 * (1 - k / (L + 1)) * (e[..., k:] * e[..., :-k]).sum(axis=-1)
    return v0, np.maximum(v, 1e-300)


def t_(G, N, L):
    """Moyenne par seance jouee et t : le plus proche de zero du t simple et du t corrige des seances voisines (Newey-West). G et N : une ligne par essai, une colonne par seance."""
    n = N.sum(axis=-1, keepdims=True); m = (G * N).sum(axis=-1, keepdims=True) / n; e = (G - m) * N / n * np.sqrt(n / (n - 1)); v0, v = _var(e, L); m = m[..., 0]; a, b = m / np.sqrt(v0), m / np.sqrt(v); return m, np.where(np.abs(a) < np.abs(b), a, b)


def choisir(D, debut, fin): return np.flatnonzero((D.seances >= pd.Timestamp(debut)) & (D.seances <= pd.Timestamp(fin)))


def resume(brut, cout, joue, k, sens, P, annees=None):
    """Tous les chiffres d'un sens sur les seances k. sens : +1 direct, -1 inverse."""
    B, C, N = sens * brut[k], cout[k], joue[k]; Z = P["statistique"]; n = int(N.sum())
    if n < 31: return dict(trades=n, t=None)
    g = B - C; m, t = t_(g, N, Z["retards_nw"]); mb, tb = t_(B, N, Z["retards_nw"]); x = g[N > 0]; jour = g * N; c = np.cumsum(jour); bas = c - np.maximum.accumulate(np.concatenate([[0.], c]))[1:]
    rng = np.random.default_rng(Z["graine"]); L = Z["bloc"]; T = len(k); nb = -(-T // L); d = rng.integers(0, T, (Z["tirages"], nb)); idx = ((d[:, :, None] + np.arange(L)) % T).reshape(Z["tirages"], -1)[:, :T]; sN = N[idx].sum(1); mm = jour[idx].sum(1) / np.where(sN > 0, sN, np.nan)
    neg = jour[jour < 0]; return dict(trades=n, seances=T, brut=float(mb), t_brut=float(tb), net=float(m), t=float(t), bas=float(np.nanquantile(mm, .025)), haut=float(np.nanquantile(mm, .975)), gagnants=float((x > 0).mean()), facteur_profit=float(x[x > 0].sum() / -x[x < 0].sum()) if (x < 0).any() else None, sharpe=float(jour.mean() / jour.std(ddof=1) * np.sqrt(252)), sortino=float(jour.mean() / np.sqrt((np.minimum(jour, 0) ** 2).mean()) * np.sqrt(252)), baisse_max=float(-bas.min()), total=float(jour.sum()), cout_moyen=float(C[N > 0].mean()), sans_meilleurs=float((x.sum() - np.sort(x)[-P["seuils"]["meilleurs_jours"]:].sum()) / n))


def decalages(D, P, jambes, H, k, sens):
    """Reference au hasard : la meme suite de positions, deplacee de d seances a l'interieur de la periode, pour tous les d possibles. Rend les t obtenus. Impossible pour une cassure (l'heure d'entree depend du jour) ou une position qui ne change jamais."""
    if any(j["usage"] for j in jambes) or all(len(np.unique(j["position"][k])) == 1 for j in jambes): return None
    k = k[np.flatnonzero(np.any([j["position"][k] != 0 for j in jambes], axis=0))[0]:]          # seulement depuis la premiere seance jouee : avant, la mesure n'existe pas
    T = len(k); d0 = P["statistique"]["decalage_minimum"]; dec = np.arange(d0, T - d0 + 1); ix = (np.arange(T) - dec[:, None]) % T; G, N, C = np.zeros((len(dec), T)), np.zeros((len(dec), T)), np.zeros((len(dec), T))
    for j in jambes:
        a, b = prix(D, j); r = b / a - 1; u = habituel(r, P["mouvement_habituel"]); bon = np.isfinite(r) & np.isfinite(u) & (u > 0); x, c = np.where(bon, r / np.where(bon, u, 1.), 0.)[k], np.where(bon, P["frais_pb"][j["marche"]] / 1e4 / np.where(bon, u, 1.), 0.)[k]; p = sens * j["position"][k][ix] * bon[k]; G += p * x; C += np.abs(p) * c; N += p != 0
    m = np.maximum(N, 1); return t_(G / m - C / m, (N > 0).astype(float), P["statistique"]["retards_nw"])[1]


def sens_au_hasard(brut, cout, joue, k, P):
    """Deuxieme reference : memes jours, memes heures, memes frais, sens tire a pile ou face."""
    Z = P["statistique"]; rng = np.random.default_rng(Z["graine"] + 1); u = rng.choice([-1., 1.], (Z["sens_au_hasard"], len(k))); N = np.broadcast_to(joue[k], u.shape); return t_(u * brut[k] - cout[k], N, Z["retards_nw"])[1]
