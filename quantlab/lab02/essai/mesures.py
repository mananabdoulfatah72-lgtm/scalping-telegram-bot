"""LAB-02, statistiques. Unite de compte : une HEURE DE PURGE. Si plusieurs cryptomonnaies sont purgees a la meme heure, leur moyenne compte pour une seule observation. L'incertitude est mesuree par JOUR (tous les gains d'un jour ensemble).
Pourquoi pas la moyenne de chaque jour : le nombre de purges d'un jour depend de ce que fait le prix apres la premiere ; cette moyenne penche alors vers le retour meme sans aucun effet (controle/biais_moyenne.py). Ici le poids de chaque heure est connu a cette heure : sans effet, le total des gains bruts vaut zero en moyenne."""
import numpy as np
import pandas as pd


def journal(h, y, jours, jour=None):
    """Par jour de `jours` (meme sans purge) : somme des gains des heures de purge, et nombre d'heures de purge. `jour` : date a laquelle ranger chaque gain (par defaut, le jour UTC de h)."""
    h = pd.DatetimeIndex(h); y = np.asarray(y, float); d = h.floor("D") if jour is None else pd.DatetimeIndex(jour); assert np.isfinite(y).all() and d.isin(jours).all(), "gain absent, ou jour hors de la periode"
    x = pd.DataFrame(dict(h=h, d=d, y=y)).groupby("h").agg(d=("d", "first"), y=("y", "mean")); g = x.groupby("d")["y"]; return g.sum().reindex(jours, fill_value=0.).to_numpy(), g.size().reindex(jours, fill_value=0).to_numpy(float)


def _variance(e, retards):
    """Variance de la somme des e : simple, puis avec l'influence des jours voisins (Newey-West, poids de Bartlett)."""
    v0 = v = (e * e).sum(axis=-1)
    for k in range(1, retards + 1): v = v + 2 * (1 - k / (retards + 1)) * (e[..., k:] * e[..., :-k]).sum(axis=-1)
    return v0, np.maximum(v, 1e-300)


def estimer(S, N, P):
    """Gain moyen par heure de purge, et ses deux t. Le t retenu est le plus proche de zero des deux."""
    G = (N > 0).sum(axis=-1, keepdims=True); n = N.sum(axis=-1, keepdims=True); m = S.sum(axis=-1, keepdims=True) / n; e = (S - m * N) / n * np.sqrt(G / (G - 1)); v0, v = _variance(e, P["intervalle"]["retards_nw"]); m = m[..., 0]; a, b = m / np.sqrt(v0), m / np.sqrt(v); return m, a, b, np.where(np.abs(a) < np.abs(b), a, b)


def intervalle(S, N, P):
    """Intervalle de confiance du gain moyen : tirage de blocs de jours consecutifs (circulaire), gains et nombres d'heures ensemble."""
    I = P["intervalle"]; rng = np.random.default_rng(I["graine"]); n, L = len(S), I["bloc"]; nb = -(-n // L); d = rng.integers(0, n, (I["tirages"], nb)); reste = n - (nb - 1) * L
    def tire(x): c = np.concatenate([[0.], np.cumsum(np.concatenate([x, x[:L]]))]); return (c[d[:, :-1] + L] - c[d[:, :-1]]).sum(axis=1) + c[d[:, -1] + reste] - c[d[:, -1]]
    b = tire(N); assert (b > 0).all(); m = tire(S) / b; q = (1 - P["seuils"]["confiance"]) / 2; return float(np.quantile(m, q)), float(np.quantile(m, 1 - q))


def resume(h, y, jours, P, jour=None):
    S, N = journal(h, y, jours, jour); assert (N > 0).sum() > 30, "trop peu de jours"; m, a, b, t = estimer(S, N, P); bas, haut = intervalle(S, N, P); x = pd.Series(np.asarray(y, float)).groupby(pd.DatetimeIndex(h)).mean()
    return dict(heures=len(x), jours=int((N > 0).sum()), moyenne=float(m), ecart_type=float(x.std(ddof=1)), t=float(a), t_nw=float(b), t_retenu=float(t), bas=bas, haut=haut, positives=float((x > 0).mean()), mediane=float(x.median()))


def court(h, y, jours, P, jour=None):
    """Version courte, pour les lectures descriptives. Pas de t en dessous de 31 jours."""
    if len(h) == 0: return dict(heures=0, jours=0, moyenne=None, t=None)
    S, N = journal(h, y, jours, jour); n = int((N > 0).sum()); m, _, _, t = estimer(S, N, P) if n > 1 else (S.sum() / N.sum(), 0, 0, 0); return dict(heures=int(N.sum()), jours=n, moyenne=float(m), t=float(t) if n > 30 else None)


def difference(E, e, jours, P):
    """Purges moins chocs ordinaires (e = +1 : retour, -1 : continuation). Les deux moyennes partagent les memes jours : leur influence est additionnee jour par jour avant de mesurer l'incertitude."""
    f, m, k = 0., [], []
    for signe, x in ((1, E[E["purge"]]), (-1, E[~E["purge"]])): S, N = journal(x["h"], e * x["retour"], jours); q = S.sum() / N.sum(); f = f + signe * (S - q * N) / N.sum(); m.append(float(q)); k.append(int(N.sum()))
    v0, v = _variance(f, P["intervalle"]["retards_nw"]); d = m[0] - m[1]; return dict(purges=m[0], ordinaires=m[1], heures_purges=k[0], heures_ordinaires=k[1], difference=d, t_retenu=float(np.sign(d) * min(abs(d) / np.sqrt(v0), abs(d) / np.sqrt(v))))


def calendrier_decale(E, G, periode, P):
    """Reference au hasard : le meme calendrier de purges, memes sens et memes cryptomonnaies, deplace de k jours (tous les k possibles, en boucle dans la periode). Rend le t de chaque decalage pour le retour ; la continuation est son oppose."""
    h = pd.date_range(periode[0], periode[1] + " 23:00", freq="h"); g = G.reindex(h).to_numpy(); n = len(h); J = n // 24; i = h.get_indexer(E["h"]); c = G.columns.get_indexer(E["symbole"]); e = -E["sens"].to_numpy(); assert (i >= 0).all() and (c >= 0).all(); u, rang = np.unique(i, return_inverse=True); mini = P["hasard"]["decalage_minimum_jours"]; S, N = [], []
    for k in range(mini, J - mini + 1):
        y = e * g[(i + 24 * k) % n, c]; ok = np.isfinite(y); b = np.bincount(rang[ok], minlength=len(u)); x = np.bincount(rang[ok], weights=y[ok], minlength=len(u)) / np.maximum(b, 1); d = ((u + 24 * k) % n) // 24; S.append(np.bincount(d, weights=x, minlength=J)); N.append(np.bincount(d, weights=(b > 0).astype(float), minlength=J))
    return estimer(np.array(S), np.array(N), P)[3]
