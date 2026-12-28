"""Statistiques. Toutes les graines viennent de parametres.json. Chaque serie est une liste de gains par seance jouee."""
import numpy as np
import pandas as pd
import regle as R


def t_simple(x): return x.mean(axis=-1) / (x.std(axis=-1, ddof=1) / np.sqrt(x.shape[-1]))


def t_newey_west(x, retards):
    """t avec erreur type de Newey-West (poids de Bartlett)."""
    n = x.shape[-1]; e = x - x.mean(axis=-1, keepdims=True); v = (e * e).sum(axis=-1)
    for k in range(1, retards + 1): v = v + 2 * (1 - k / (retards + 1)) * (e[..., k:] * e[..., :-k]).sum(axis=-1)
    return x.mean(axis=-1) / (np.sqrt(np.maximum(v, 1e-300)) / n)


def t_prudent(x, P):
    """Le plus proche de zero des deux t."""
    a, b = t_simple(x), t_newey_west(x, P["intervalle"]["retards_nw"]); return np.where(np.abs(a) < np.abs(b), a, b)


def intervalle(x, P):
    """Intervalle de confiance de la moyenne : tirage de blocs de seances consecutives (circulaire)."""
    I = P["intervalle"]; rng = np.random.default_rng(I["graine"]); n = len(x); nb = -(-n // I["bloc"]); c = np.concatenate([x, x[:I["bloc"]]]); s = np.concatenate([[0.], np.cumsum(c)]); d = rng.integers(0, n, (I["tirages"], nb)); reste = n - (nb - 1) * I["bloc"]
    m = ((s[d[:, :-1] + I["bloc"]] - s[d[:, :-1]]).sum(axis=1) + s[d[:, -1] + reste] - s[d[:, -1]]) / n; q = (1 - P["seuils"]["confiance"]) / 2; return float(np.quantile(m, q)), float(np.quantile(m, 1 - q))


def resume(x, P): bas, haut = intervalle(x, P); return dict(seances=len(x), moyenne=float(x.mean()), ecart_type=float(x.std(ddof=1)), t=float(t_simple(x)), t_nw=float(t_newey_west(x, P["intervalle"]["retards_nw"])), t_retenu=float(t_prudent(x, P)), bas=bas, haut=haut, sharpe_an=float(x.mean() / x.std(ddof=1) * np.sqrt(252)), gagnantes=float((x > 0).mean()), facteur_profit=float(x[x > 0].sum() / -x[x < 0].sum()), pire_recul=float((np.maximum.accumulate(np.concatenate([[0.], np.cumsum(x)])) - np.concatenate([[0.], np.cumsum(x)])).max()))


def hasard(X, cotes, minimum, observe, P):
    """Reference au hasard : dans chaque seance, les mouvements de nuit sont redistribues au hasard entre les marches utilisables. Part des tirages dont le t net fait au moins aussi bien que `observe` (un par sens)."""
    H = P["hasard"]; rng = np.random.default_rng(H["graine"]); T = {s: np.empty(H["tirages"]) for s in R.SENS}; joue = X["ok"].sum(axis=1) >= minimum; Y = {k: X[k][joue] for k in ("jour", "s", "frais", "ok")}
    for i in range(H["tirages"]):
        z = np.where(Y["ok"], rng.random(Y["ok"].shape), np.nan); _, b, f = R.gains(R.positions(z, cotes, minimum), Y, True)
        for s, e in R.SENS.items(): T[s][i] = t_prudent(e * b - f, P)
    return {s: dict(part_au_moins_aussi_bonne=float((1 + (T[s] >= observe[s]).sum()) / (1 + H["tirages"])), t95=float(np.quantile(T[s], P["seuils"]["hasard"]))) for s in R.SENS}


def par_annee(k, x, index): return {int(a): dict(seances=int(len(v)), moyenne=float(v.mean())) for a, v in pd.Series(x, index=index[k]).groupby(index[k].year)}


def panier(X, cotes, minimum, P, avec_hasard):
    """Le test complet d'un panier : les deux sens, brut, net, frais doubles, sans les meilleures seances, par annee, montants egaux, ponderation de l'etude, hasard."""
    W = R.positions(X["z"], cotes, minimum); k, b, f = R.gains(W, X, True); kb, bb, fb = R.gains(W, X, False); assert (k == kb).all(); out = dict(seances=len(k), debut=str(X["index"][k[0]].date()), fin=str(X["index"][k[-1]].date()), frais_moyens_risque=float(f.mean()), frais_moyens_pb=float(fb.mean()))
    for s, e in R.SENS.items():
        net = e * b - f; tri = np.sort(net); r = P["seuils"]["meilleures_retirees"]
        out[s] = dict(brut=resume(e * b, P), net=resume(net, P), brut_pb=resume(e * bb, P), net_pb=resume(e * bb - fb, P), sans_meilleures=float(tri[:-r].mean()), annees_net=par_annee(k, net, X["index"]))
    out["contributions"] = {m: dict(jambes=int((W[k, j] != 0).sum()), brut_retour_par_jambe=float((W[k, j] * X["jour"][k, j] / X["s"][k, j])[W[k, j] != 0].mean())) for j, m in enumerate(X["marches"])}
    e = R.poids_etude(X, minimum); ke, be, fe = R.gains(e, X, False); out["etude"] = dict(retour_brut_pb=resume(be * 2, P))          # x 2 : un dollar achete et un dollar vendu, comme dans l'etude
    if avec_hasard:
        h = hasard(X, cotes, minimum, {s: out[s]["net"]["t_retenu"] for s in R.SENS}, P)
        for s in R.SENS: out[s]["hasard"] = h[s]
    out["_series"] = dict(k=k, brut=b, frais=f, brut_pb=bb, frais_pb=fb, W=W); return out


def par_marche(X, P):
    """Effet sur chaque matiere premiere seule : lien entre sa nuit et son jour, tous deux en ecarts-types. Negatif = retour, positif = continuation. Descriptif."""
    out = {}
    for j, m in enumerate(X["marches"]): v = X["ok"][:, j]; a, b = X["z"][v, j], X["jour"][v, j] / X["s"][v, j]; p = a * b; out[m] = dict(seances=int(v.sum()), correlation=float(np.corrcoef(a, b)[0, 1]), t=float(t_prudent(p - 0., P)))
    return out
