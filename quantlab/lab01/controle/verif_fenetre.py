"""Fenetre de changement de contrat + detecteur : que reste-t-il de melange sur l'or et le petrole ?"""
import os
import numpy as np, pandas as pd
import calendrier as K
from detecteur import signaux, verite, yahoo
ouv = K.jours_ouvres("2024-04-01", "2026-12-31")
for m in ("GC", "CL"):
    v = verite(m); d = yahoo(m); e = K.echeances(m, "2024-05-01", "2026-11-30", ouv); f1 = signaux(d, 1.0).reindex(v.index).fillna(0) > 0
    ferm = K.feries("2024-05-01", "2026-11-30").union(K.courtes("2024-05-01", "2026-11-30")); mauvais = v.index[(v.etendue > 10) | (v["median"].abs() > 10)]; mauvais = mauvais.difference(ferm)
    for av, ap in ((2, 1), (3, 1), (4, 1), (5, 1), (6, 1), (5, 2)):
        w = K.fenetre(e, ouv, av, ap); hors = pd.DatetimeIndex([x for x in mauvais if x not in w]); reste = pd.DatetimeIndex([x for x in hors if not f1[x]])
        print(f"{m} fenetre -{av}/+{ap} : {len(v.index.intersection(w))} seances retirees ; douteuses hors fenetre {len(hors)} sur {len(mauvais)} ; apres detecteur {len(reste)} :", " ".join(f"{x:%y-%m-%d}({v.etendue[x]:.0f};{v['median'][x]:+.0f})" for x in reste))
