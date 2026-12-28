"""Volumes par seance (9 h - 15 h) et sauts entre deux barres d'une MEME seance : trouver les changements de contrat et les barres douteuses. AUCUN lien nuit -> jour."""
import os
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees", "heure")
for m in ("CL", "RB", "HO", "GC", "SI", "HG", "PL"):
    d = pd.read_csv(f"{D}/{m}.csv.gz", parse_dates=["t"]).set_index("t"); d["s"] = (d.index + pd.Timedelta(hours=6)).normalize()
    v = d[(d.index.hour >= 9) & (d.index.hour < 15)].groupby("s").v.sum(); med = v.rolling(41, center=True, min_periods=10).median(); f = v / med
    print(f"\n=== {m} : volume 9 h - 15 h, mediane {v.median():.0f}, seances sous 30 % de la mediane locale : {(f < .3).sum()}, sous 10 % : {(f < .1).sum()}")
    bas = f[f < .3]; g = (bas.index.to_series().diff().dt.days > 5).cumsum(); print("   groupes de seances creuses :", " | ".join(f"{b.index[0]:%y-%m-%d}..{b.index[-1]:%m-%d} ({len(b)})" for _, b in bas.groupby(g)))
    # saut entre la cloture d'une barre et l'ouverture de la suivante, dans la meme seance, en pb, compare a l'ampleur habituelle des barres d'une heure
    x = d[d.s == d.s.shift()].copy(); saut = (np.log(d.o / d.c.shift()) * 1e4)[x.index]; amp = (np.log(d.h / d.l) * 1e4).rolling(500, min_periods=100).median()
    r = (saut.abs() / amp.reindex(saut.index)).dropna(); gros = r[r > 1.5].sort_values(ascending=False)
    print(f"   sauts internes : mediane {saut.abs().median():.2f} pb, 99e centile {saut.abs().quantile(.99):.1f} pb ; plus de 1,5 fois une barre habituelle : {len(gros)} :", ", ".join(f"{t:%y-%m-%d %Hh} {saut[t]:+.0f}" for t in gros.index[:14]))
    ent = d.groupby("s").agg(o=("o", "first"), c=("c", "last")); e = np.log(ent.o / ent.c.shift()) * 1e4; e = e.dropna(); s = e.abs().rolling(41, center=True, min_periods=10).median(); q = e[(e.abs() > 60)]
    print(f"   sauts ENTRE seances (17 h -> 18 h) : mediane {e.abs().median():.1f} pb ; plus de 60 pb : {len(q)} :", ", ".join(f"{t:%y-%m-%d} {v:+.0f}" for t, v in q.items())[:900])
