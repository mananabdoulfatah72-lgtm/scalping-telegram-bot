"""Qualite des barres d'une heure (Yahoo) : horaires, trous, doublons, volumes. AUCUN lien nuit -> jour calcule ici."""
import os, sys
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees", "heure")
M = sys.argv[1].split(",")
for m in M:
    d = pd.read_csv(f"{D}/{m}.csv.gz", parse_dates=["t"])
    assert d.t.is_unique and d.t.is_monotonic_increasing, m
    assert d[["o", "h", "l", "c"]].notna().all().all(), m
    hors = ((d.h < d[["o", "c", "l"]].max(axis=1) - 1e-9) | (d.l > d[["o", "c", "h"]].min(axis=1) + 1e-9)).sum()
    h = d.t.dt.hour; j = d.t.dt.dayofweek
    minutes = sorted(d.t.dt.minute.unique())
    # seance = la journee de trading : tout ce qui est a partir de 18 h compte pour le lendemain
    s = (d.t + pd.Timedelta(hours=6)).dt.normalize(); d["s"] = s
    bars = d.groupby("s").size()
    par_heure = d.groupby(h).size().reindex(range(24), fill_value=0)
    zero = (d.v == 0); fige = (d.h == d.l)
    print(f"\n=== {m} : {len(d)} barres, {d.t.iloc[0]} -> {d.t.iloc[-1]}, minutes {minutes}, barres incoherentes {hors}")
    print("  barres par heure :", " ".join(f"{k}h:{v}" for k, v in par_heure.items()))
    print("  volume nul par heure :", " ".join(f"{k}h:{int(v)}" for k, v in zero.groupby(h).sum().items() if v))
    print("  barres figees par heure :", " ".join(f"{k}h:{int(v)}" for k, v in fige.groupby(h).sum().items() if v))
    print("  jours de semaine des seances :", bars.groupby(bars.index.dayofweek).size().to_dict(), "| barres par seance :", bars.describe()[["min", "25%", "50%", "75%", "max"]].round(0).to_dict())
    vm = d[~zero].groupby(h).v.median().reindex(range(24)).fillna(0).astype(int)
    print("  volume median par heure :", " ".join(f"{k}h:{v}" for k, v in vm.items()))
