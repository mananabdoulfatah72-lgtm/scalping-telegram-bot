"""Batterie 1, lecture d'ensemble de la decouverte : probabilite de surapprentissage (CSCV), Sharpe corrige du nombre d'essais, fausses decouvertes. Decrit, ne decide pas."""
import itertools
import numpy as np
from scipy.stats import kurtosis, norm, skew


def matrice(seances):
    """Gain net par seance de chaque hypothese dans chaque sens (0 les jours sans trade)."""
    noms, L = [], []
    for h, x in seances.items():
        b, c, n = (np.array(x[k]) for k in ("brut", "cout", "joue")); L += [(b - c) * n, (-b - c) * n]; noms += [h + "/direct", h + "/inverse"]
    return noms, np.column_stack(L)


def surapprentissage(G, blocs=16):
    """Part des decoupages ou la meilleure hypothese d'une moitie des dates passe sous la mediane dans l'autre moitie."""
    B = np.array_split(np.arange(len(G)), blocs); s = np.array([G[b].sum(0) for b in B]); q = np.array([(G[b] ** 2).sum(0) for b in B]); n = np.array([len(b) for b in B]); T, S2, N = s.sum(0), q.sum(0), n.sum(); w = []; perte = []
    for c in itertools.combinations(range(blocs), blocs // 2):
        c = list(c); a, d, m = s[c].sum(0), q[c].sum(0), n[c].sum(); sh = lambda a, d, m: (a / m) / np.sqrt(np.maximum(d / m - (a / m) ** 2, 1e-18)); x, y = sh(a, d, m), sh(T - a, S2 - d, N - m); k = x.argmax(); r = (y < y[k]).sum() + 1; o = r / (len(y) + 1); w.append(np.log(o / (1 - o))); perte.append(y[k] < 0)
    w = np.array(w); return dict(part_sous_mediane=float((w <= 0).mean()), part_perdante=float(np.mean(perte)), decoupages=len(w))


def sharpe_corrige(G, noms, essais):
    sr = G.mean(0) / G.std(0, ddof=1); k = int(sr.argmax()); g = G[:, k]; e = np.euler_gamma; v = sr.std(ddof=1); sr0 = v * ((1 - e) * norm.ppf(1 - 1 / essais) + e * norm.ppf(1 - 1 / (essais * np.e))); x = g[np.isfinite(g)]; d = np.sqrt(1 - skew(x) * sr[k] + (kurtosis(x, fisher=False) - 1) / 4 * sr[k] ** 2); return dict(meilleure=noms[k], sharpe_annuel=float(sr[k] * np.sqrt(252)), sharpe_attendu_du_hasard=float(sr0 * np.sqrt(252)), probabilite=float(norm.cdf((sr[k] - sr0) * np.sqrt(len(x) - 1) / d)), essais=essais)


def fausses_decouvertes(t, part=.10):
    """Benjamini-Hochberg sur les t nets, un seul cote par essai."""
    n = sorted(t, key=lambda x: -t[x]); p = norm.sf([t[x] for x in n]); ok = np.flatnonzero(p <= part * np.arange(1, len(p) + 1) / len(p)); return n[: ok[-1] + 1] if len(ok) else []
