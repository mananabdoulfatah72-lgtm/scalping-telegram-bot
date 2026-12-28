"""Seances ou Yahoo melange deux echeances : sauts d'ouverture anormaux a l'interieur d'une seance. On ne regarde que des sauts entre barres voisines. AUCUN lien nuit -> jour."""
import os
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees", "heure")
tout = {}
for m in ("CL", "RB", "HO", "GC", "SI", "HG", "PL", "ES", "NQ"):
    d = pd.read_csv(f"{D}/{m}.csv.gz", parse_dates=["t"]).set_index("t"); d["s"] = (d.index + pd.Timedelta(hours=6)).normalize()
    amp = (np.log(d.h / d.l) * 1e4); amps = amp.rolling(460, min_periods=60).median().shift(1).bfill()     # amplitude horaire habituelle, passe seulement
    saut = np.log(d.o / d.c.shift()) * 1e4; dedans = d.s == d.s.shift(); r = (saut.abs() / amps).where(dedans)
    x = pd.DataFrame({"s": d.s, "saut": saut, "r": r}); g = x[x.r > 1.0].groupby("s").agg(n=("r", "size"), mx=("saut", lambda v: v.abs().max()), somme=("saut", "sum"))
    tout[m] = g; k = (g.index.to_series().diff().dt.days > 6).cumsum()
    print(f"\n=== {m} : {len(g)} seances avec au moins un saut interne plus grand qu'une barre habituelle, {(g.n >= 2).sum()} avec deux ou plus")
    for _, b in g.groupby(k):
        if b.n.sum() >= 2: print(f"   {b.index[0]:%Y-%m-%d} -> {b.index[-1]:%Y-%m-%d} : {len(b)} seances, {b.n.sum()} sauts, le plus grand {b.mx.max():.0f} pb")
    seuls = [f"{i:%y-%m-%d}({v.mx:.0f})" for _, b in g.groupby(k) if b.n.sum() < 2 for i, v in b.iterrows()]; print("   isoles :", " ".join(seuls))
