"""La premiere ouverture de la soiree (18 h) chez Yahoo est-elle la bonne ? Comparaison ES et NQ avec les heures des vrais contrats, heure par heure, sur les seances ou les deux fichiers suivent la meme echeance. AUCUN lien nuit -> jour."""
import os
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees")
for m in ("ES", "NQ"):
    y = pd.read_csv(f"{D}/heure/{m}.csv.gz", parse_dates=["t"]).set_index("t"); u = pd.read_csv(f"{D}/indices/{m}_1h.csv.gz", parse_dates=["t"]).set_index("t")
    x = y.join(u, rsuffix="_u", how="inner"); x["s"] = (x.index + pd.Timedelta(hours=6)).normalize()
    un = x.groupby("s").contrat.nunique() == 1; x = x[x.s.map(un)]
    eo, ec = (x.o / x.o_u - 1) * 1e4, (x.c / x.c_u - 1) * 1e4
    med = ec.groupby(x.s).median(); meme = med.abs() < 3; bon = x.s.map(meme)
    print(f"\n=== {m} : {int(meme.sum())} seances sur la meme echeance (sur {len(meme)} a contrat unique)")
    T = pd.DataFrame({"n": eo[bon].groupby(x.index[bon].hour).size(), "ouv_med": eo[bon].abs().groupby(x.index[bon].hour).median(), "ouv_99": eo[bon].abs().groupby(x.index[bon].hour).quantile(.99), "ouv_>5pb": (eo[bon].abs() > 5).groupby(x.index[bon].hour).mean(), "clo_med": ec[bon].abs().groupby(x.index[bon].hour).median(), "clo_99": ec[bon].abs().groupby(x.index[bon].hour).quantile(.99), "clo_>5pb": (ec[bon].abs() > 5).groupby(x.index[bon].hour).mean()})
    print(T.reindex([*range(18, 24), *range(0, 17)]).round(3).to_string())
    k = eo[bon & (x.index.hour == 18)]; k = k[k.abs() > 5]; j = k.index.day_name(); print("   18 h, ecart > 5 pb, par jour :", pd.Series(j).value_counts().to_dict(), "| exemples :", ", ".join(f"{t:%y-%m-%d} {v:+.0f}" for t, v in k.items())[:700])
    # l'ouverture de 18 h chez Yahoo est-elle la cloture de 16 h 59 ?
    c17 = y.c.shift(); r = pd.DataFrame({"o": y.o, "c": c17})[y.index.hour == 18]; print("   ouverture 18 h egale a la cloture precedente :", f"{(r.o == r.c).mean():.1%}")
