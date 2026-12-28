"""Ecart achat-vente estime sur les barres (Ardia, Guidotti, Kroencke, Journal of Financial Economics 2024), de 9 h a 15 h. Mesure de FRAIS seulement : aucun lien nuit -> jour."""
import os, sys
import numpy as np, pandas as pd
P = os.environ["P"]; sys.path.insert(0, f"{P}/lab01/paquets"); from bidask import edge
import calendrier as K
SPEC = {"CL": (1000, .01), "MCL": (100, .01), "RB": (42000, .0001), "HO": (42000, .0001), "GC": (100, .1), "MGC": (10, .1), "SI": (5000, .005), "HG": (25000, .0005), "PL": (50, .1), "ES": (50, .25), "MES": (5, .25), "NQ": (20, .25), "MNQ": (2, .25)}
ouv = K.jours_ouvres("2024-04-01", "2026-12-31"); rng = np.random.default_rng(20261228)
def par_jour(d):
    """Estimation signee par jour, puis moyenne des carres signes : une seule journee est trop bruitee."""
    out = []
    for j, x in d.groupby(d.index.normalize()):
        if len(x) < 30: continue
        s = edge(x.o.values, x.h.values, x.l.values, x.c.values, sign=True); out.append(np.sign(s) * s * s if s == s else np.nan)
    return np.array([v for v in out if v == v])
def bilan(nom, d, tick, prix):
    q = par_jour(d); f = lambda a: np.sign(a.mean()) * np.sqrt(abs(a.mean())) * 1e4; b = [f(rng.choice(q, len(q))) for _ in range(1000)]; pb = f(q); lo, hi = np.percentile(b, [2.5, 97.5]); t = tick / prix * 1e4
    print(f"{nom:4} {len(q):4} jours | ecart estime {pb:5.2f} pb [{lo:5.2f} ; {hi:5.2f}] = {pb / t:4.1f} crans [{lo / t:4.1f} ; {hi / t:4.1f}] | un cran = {t:4.2f} pb")
print("--- barres de 5 minutes, 12 aout au 21 octobre 2026")
for m, (mult, tick) in SPEC.items():
    d = pd.read_csv(f"{P}/lab01/donnees/cinq/{m}.csv.gz", parse_dates=["t"]).set_index("t"); d = d[(d.index.hour >= 9) & (d.index.hour < 15) & (d.v > 0)]
    base = {"MCL": "CL", "MGC": "GC"}.get(m, m)
    if base in ("CL", "RB", "HO", "GC", "SI", "HG", "PL"): w = K.fenetre(K.echeances(base, "2026-07-01", "2026-11-30", ouv), ouv, 3, 1); d = d[~d.index.normalize().isin(w)]
    bilan(m, d, tick, d.c.median())
print("--- minutes des vrais futures (or, petrole), par periode")
for m in ("GC", "CL"):
    u = pd.read_csv(f"{P}/lab01/donnees/minute/{m}.csv.gz", parse_dates=["t"]).set_index("t")
    for a, b in (("2016", "2019"), ("2020", "2023"), ("2024-06", "2025-06"), ("2025-07", "2026-09")): x = u.loc[a:b]; print(f"{a}..{b}", end=" "); bilan(m, x, SPEC[m][1], x.c.median())
