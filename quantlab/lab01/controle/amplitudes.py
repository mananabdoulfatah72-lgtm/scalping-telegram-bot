"""Second indice de melange : barre dont l'etendue depasse de tres loin l'habitude alors que le volume est ordinaire. Compte par marche. AUCUN lien nuit -> jour."""
import os
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees", "heure")
for m in ("CL", "RB", "HO", "GC", "SI", "HG", "PL"):
    d = pd.read_csv(f"{D}/{m}.csv.gz", parse_dates=["t"]).set_index("t"); d["s"] = (d.index + pd.Timedelta(hours=6)).normalize()
    a = np.log(d.h / d.l) * 1e4; h = d.index.hour
    # etendue comparee a la mediane des 40 seances passees a la meme heure ; volume pareil
    ra = a.groupby(h, group_keys=False).apply(lambda x: x / x.rolling(40, min_periods=15).median().shift(1)); rv = d.v.groupby(h, group_keys=False).apply(lambda x: x / x.rolling(40, min_periods=15).median().shift(1))
    saut = (np.log(d.o / d.c.shift()) * 1e4).where(d.s == d.s.shift()); amp = a.rolling(460, min_periods=60).median().shift(1).bfill(); f1 = ((saut.abs() / amp) > 1).groupby(d.s).any()
    f2 = ((ra > 4) & (rv < 1.5)).groupby(d.s).sum() >= 2
    seul = f2[f2 & ~f1.reindex(f2.index)].index
    print(f"{m} : signalees par le saut {int(f1.sum())}, par l'etendue sans volume {int(f2.sum())}, par l'etendue seule {len(seul)} :", " ".join(f"{x:%y-%m-%d}" for x in seul[:25]))
