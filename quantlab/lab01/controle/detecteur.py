"""Le detecteur de melange attrape-t-il toutes les seances ou l'echeance change en cours de route ?
Verite : ecart Yahoo / vrai contrat, heure par heure, a l'interieur de la seance (or et petrole : 9 h a 13 h ; ES et NQ : 18 h a 15 h). AUCUN lien nuit -> jour."""
import os
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees")
def yahoo(m):
    d = pd.read_csv(f"{D}/heure/{m}.csv.gz", parse_dates=["t"]).set_index("t"); d["s"] = (d.index + pd.Timedelta(hours=6)).normalize(); return d
def signaux(d, k):
    amp = (np.log(d.h / d.l) * 1e4); amps = amp.rolling(460, min_periods=60).median().shift(1).bfill()
    saut = (np.log(d.o / d.c.shift()) * 1e4).where(d.s == d.s.shift()); g = (saut.abs() / amps) > k
    return g.groupby(d.s).sum()
def verite(m):
    y = yahoo(m)
    if m in ("GC", "CL"):
        u = pd.read_csv(f"{D}/minute/{m}.csv.gz", parse_dates=["t"]).set_index("t"); u = u[u.index.minute == 0].o; heures = range(9, 14)
    else:
        u = pd.read_csv(f"{D}/indices/{m}_1h.csv.gz", parse_dates=["t"]).set_index("t").o; heures = [*range(18, 24), *range(0, 15)]
    e = ((y.o / u.reindex(y.index)) - 1) * 1e4; e = e[y.index.hour.isin(list(heures))].dropna(); s = y.s.reindex(e.index)
    g = e.groupby(s).agg(["min", "max", "median", "size"]); g["etendue"] = g["max"] - g["min"]; return g
for m in ("GC", "CL", "ES", "NQ"):
    v = verite(m); d = yahoo(m); seuil = 15
    change = v.index[v.etendue > seuil]; autre = v.index[(v["median"].abs() > seuil) & (v.etendue <= seuil)]
    print(f"\n=== {m} : {len(v)} seances verifiables ; echeance qui change en cours de seance (ecart qui bouge de plus de {seuil} pb) : {len(change)} ; seance entiere sur une autre echeance : {len(autre)}")
    for k in (0.5, 0.75, 1.0, 1.5):
        f = signaux(d, k).reindex(v.index).fillna(0) > 0; large = f | f.shift(1, fill_value=False) | f.shift(-1, fill_value=False)
        print(f"   detecteur k={k} : signale {int(f.sum())} seances, en attrape {int(f.reindex(change).sum())} sur {len(change)} ; avec la veille et le lendemain {int(large.sum())} signalees, {int(large.reindex(change).sum())} attrapees")
    f = signaux(d, 1.0).reindex(v.index).fillna(0) > 0; rates = [x for x in change if not f[x]]
    print("   manquees par k=1 :", " ".join(f"{x:%y-%m-%d}({v.etendue[x]:.0f})" for x in rates))
