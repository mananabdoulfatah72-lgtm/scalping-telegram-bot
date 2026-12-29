"""Resume des heures reelles de mise en ligne (septembre 2018 - decembre 2021), par passe."""
import os, glob, numpy as np, pandas as pd
D = os.environ["P"] + "/crypto/b5/donnees/"; d = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(D + "heures_[123].csv.gz"))]); d["passe"] = pd.to_datetime(d.passe); d["der"] = pd.to_datetime(d.dernier).dt.tz_localize(None); d["pre"] = pd.to_datetime(d.premier).dt.tz_localize(None); assert not d.duplicated(["passe", "k"]).any()
d["retard"] = (d.der - d.passe) / pd.Timedelta(hours=1); d["h"] = d.passe.dt.hour; d["neuf"] = d.passe >= pd.Timestamp("2020-09-23 12:00"); hm = lambda x: f"{int(x)} h {int(round((x % 1) * 60)) % 60:02d}"
print("fichiers par jour prevu :", d.groupby("neuf").fichiers.agg(["min", "median", "max"]).to_dict("index"))
a = d[d.k <= 12].groupby(["neuf", "h", "passe"]).retard.max().reset_index()
for n in (False, True):
    for h in (0, 6, 12, 18):
        x = a[(a.neuf == n) & (a.h == h)].retard; print("depuis sept. 2020" if n else "avant sept. 2020 ", f"passe de {h:2d} h UTC : {len(x)} passes ; complete a (heures apres la passe) mediane {hm(x.median())}, 90 % {hm(x.quantile(.9))}, 99 % {hm(x.quantile(.99))}, maximum {x.max():.1f} ; en retard de plus d'une heure sur la mediane : {(x > x.median() + 1).sum()}")
print("Heure (UTC) ou chaque jour prevu devient lisible, passe de 0 h, mediane :"); x = d[(d.h == 0) & (d.k <= 12)]; print(x.groupby(["neuf", "k"]).retard.median().unstack(0).map(hm).T.to_string())
x = a[(a.h == 0)].copy(); ny = (x.passe + pd.to_timedelta(x.retard, unit="h")).dt.tz_localize("UTC").dt.tz_convert("America/New_York"); x["ny"] = ny.dt.hour + ny.dt.minute / 60; x["ete"] = [bool(t.dst()) for t in ny]; print("Passe de 0 h, heure de New York :", {("ete" if k else "hiver"): {q: hm(v.quantile(p)) for q, p in (("mediane", .5), ("99 %", .99))} for k, v in x[x.retard < 12].groupby("ete").ny})
r = a[a.retard > 9]; print("passes completes plus de 9 h apres leur debut :", len(r)); print(r.assign(jour=r.passe.dt.date)[["passe", "retard"]].sort_values("passe").to_string(index=False)[:1500])
