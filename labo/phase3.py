"""Phase 3 : controle de toutes les donnees et amorce du registre. Usage : python labo/phase3.py"""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import donnees as D, registre as G
R = Path(__file__).parent / "resultats"


def un(n): return D.controler(D.charger(n))


def croise(a):
    """Minutes Databento contre prix de la derniere seconde de chaque minute (transactions, telechargement separe)."""
    f, m = a; d, _ = D.charger_flux(f); x = D.charger(m); d = d[d.t.str[:10] <= x.J[-1]]; d["m"] = d.t.str[:16]
    g = d.groupby("m").agg(c=("prix", "last"), v1=("achat", "sum"), v2=("vente", "sum"), **({"h": ("haut", "max"), "l": ("bas", "min")} if "haut" in d else {}))
    s = pd.Series(np.searchsorted(x.J, g.index.str[:10]), g.index); k = g.index.str[11:13].astype(int) * 60 + g.index.str[14:16].astype(int) - x.debut; ok = (k >= 0) & (k < 390) & (x.J[s] == g.index.str[:10]); g, s, k = g[ok], s[ok].to_numpy(), k[ok]
    o = dict(source=f, minutes=len(g), cloture_a_un_tick=float((np.abs(g.c - x.c[s, k]) <= x.tick + 1e-9).mean()), volume_a_1pc=float((np.abs((g.v1 + g.v2) / x.v[s, k] - 1) <= .01).mean()))
    if "h" in g: o |= dict(haut_a_un_tick=float((np.abs(g.h - x.h[s, k]) <= x.tick + 1e-9).mean()), bas_a_un_tick=float((np.abs(g.l - x.l[s, k]) <= x.tick + 1e-9).mean()))
    bad = np.abs(g.c - x.c[s, k]) > x.tick + 1e-9; o["seances_en_ecart"] = sorted(set(g.index[bad].str[:10]))[:8]; return o


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as p: c = pd.DataFrame(p.map(un, D.MINUTES)); x = pd.DataFrame(p.map(croise, [("NQ_flux_3", "NQ"), ("NQ_flux_2", "NQ"), ("NQ_flux_1", "NQ"), ("ES_flux", "ES")]))
    c.to_csv(R / "phase3_controles.csv", index=False); x.to_csv(R / "phase3_croisement.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); print(c.to_string()); print(x.to_string())
    if not G.lire("periodes"): G.ouvrir(["*"], "1990-01-01", "2026-12-26", "tout l'historique deja vu par le projet", source="audit de phase 1", essais_anterieurs="environ 2 millions de strategies, dont 224 regles autour du Supertrend")
    print("registre :", G.verifier("periodes")[:12])
