"""Minutes GC et CL (vrais futures) : heures couvertes et dates de changement de contrat. AUCUN lien nuit -> jour."""
import os
import pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees")
for m in ("GC", "CL"):
    d = pd.read_csv(f"{D}/minute/{m}.csv.gz", parse_dates=["t"])
    h = d.t.dt.strftime("%H:%M"); j = d.t.dt.normalize()
    print(f"\n=== {m} : {len(d)} barres, {j.nunique()} jours, premiere heure {h.min()}, derniere {h.max()}")
    print("  heures couvertes :", d.groupby(d.t.dt.hour).size().to_dict())
    c = d.groupby(j).contrat.agg(["nunique", "last"]); print("  jours a deux contrats :", int((c["nunique"] > 1).sum()))
    r = c["last"].ne(c["last"].shift()); dates = c.index[r][1:]
    print("  changements :", len(dates), "| 2024-2026 :", " ".join(x.strftime("%Y-%m-%d") for x in dates if x.year >= 2024))
for m in ("NQ_1h", "ES_1h"):
    d = pd.read_csv(f"{D}/indices/{m}.csv.gz", parse_dates=["t"]); print(f"\n=== {m} : {len(d)} barres ; barres par heure :", d.groupby(d.t.dt.hour).size().to_dict())
    c = d.groupby((d.t + pd.Timedelta(hours=6)).dt.normalize()).contrat.last(); r = c.index[c.ne(c.shift())][1:]
    print("  changements 2024-2026 :", " ".join(x.strftime("%Y-%m-%d") for x in r if x.year >= 2024))
