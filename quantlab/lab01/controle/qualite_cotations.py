"""Qualite des cotations 5 minutes (HistData, heures UTC dans le fichier) : couverture par heure de New York. AUCUN lien nuit -> jour."""
import glob, os
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees", "cotations")
for m in ("xauusd", "xagusd", "lightcmdusd", "bcousd"):
    d = pd.concat([pd.read_csv(f, parse_dates=["t"]) for f in sorted(glob.glob(f"{D}/{m}_*.csv.gz"))], ignore_index=True)
    assert d.t.is_unique and d.t.is_monotonic_increasing, m
    ny = d.t.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    s = (ny + pd.Timedelta(hours=6)).dt.normalize(); d["ny"] = ny; d["s"] = s
    fige = (d.h == d.l).mean()
    print(f"\n=== {m} : {len(d)} barres, {ny.iloc[0]} -> {ny.iloc[-1]} (New York), figees {fige:.1%}")
    sem = d[d.s.dt.dayofweek < 5]; nb = sem.groupby(sem.s.dt.year).s.nunique()
    def part(hh, mm):
        x = sem[(sem.ny.dt.hour == hh) & (sem.ny.dt.minute == mm)]; return (x.groupby(x.s.dt.year).s.nunique() / nb).fillna(0)
    T = pd.DataFrame({"seances": nb, "18h00": part(18, 0), "18h05": part(18, 5), "19h00": part(19, 0), "20h00": part(20, 0), "7h55": part(7, 55), "9h00": part(9, 0), "14h55": part(14, 55), "15h00": part(15, 0), "17h00": part(17, 0)})
    print(T.round(3).to_string())
    print("  premiere heure de la seance (New York), la plus frequente par annee :", sem.groupby("s").ny.min().dt.strftime("%H:%M").groupby(sem.groupby("s").ny.min().index.year).agg(lambda x: x.value_counts().index[0]).to_dict())
