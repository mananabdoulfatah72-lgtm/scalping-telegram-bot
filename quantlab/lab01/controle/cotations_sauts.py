"""Cotations 5 minutes : sauts internes, ecarts avec les vrais contrats (or, petrole) et heure exacte. AUCUN lien nuit -> jour."""
import glob, os
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees")
def lire(m):
    d = pd.concat([pd.read_csv(f, parse_dates=["t"]) for f in sorted(glob.glob(f"{D}/cotations/{m}_*.csv.gz"))], ignore_index=True)
    d.index = d.t.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None); d["s"] = (d.index + pd.Timedelta(hours=6)).normalize(); return d
for m, f in (("xauusd", "GC"), ("lightcmdusd", "CL"), ("xagusd", None)):
    d = lire(m); d = d[~d.index.duplicated()]
    saut = np.log(d.o / d.c.shift()) * 1e4; meme = d.s == d.s.shift(); dt = d.index.to_series().diff().dt.total_seconds() / 60
    x = saut[meme & (dt <= 10)]; print(f"\n=== {m} : sauts internes, 99,9e centile {x.abs().quantile(.999):.1f} pb ; plus de 50 pb : {(x.abs() > 50).sum()}", "|", ", ".join(f"{t:%y-%m-%d %Hh%M} {v:+.0f}" for t, v in x[x.abs() > 50].items())[:600])
    y = saut[~meme].dropna(); print(f"   entre seances : mediane {y.abs().median():.1f} pb ; plus de 100 pb {(y.abs() > 100).sum()}")
    trou = dt[meme & (dt > 30)]; print("   trous de plus de 30 minutes dans une seance :", len(trou), "| par annee", trou.groupby(trou.index.year).size().to_dict())
    if f:
        u = pd.read_csv(f"{D}/minute/{f}.csv.gz", parse_dates=["t"]).set_index("t"); u = u[(u.index.minute % 5) == 0]
        a, b = np.log(d.o), np.log(u.o); j = pd.DataFrame({"a": a, "b": b}).dropna(); s = j.index.normalize(); ra, rb = j.a.groupby(s).diff() * 1e4, j.b.groupby(s).diff() * 1e4
        for k in (-12, -1, 0, 1, 12):
            print(f"   correlation des mouvements de 5 minutes avec les vrais {f}, decalage {k * 5} min : {ra.corr(rb.shift(k)):.3f}", end=" ;")
        c = pd.DataFrame({"a": ra, "b": rb}).dropna(); print("\n   par annee :", {int(k): round(float(v.a.corr(v.b)), 3) for k, v in c.groupby(c.index.year)})
