"""Comptage de tous les episodes, avant le sceau. Aucun gain."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import marche as M, signaux as S, compte_seances as K
P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parametres.json"))); F = M.charger(os.environ["DONNEES"] + "/brut", P); n = M.compter(F, P); print(json.dumps(n))
tous = {s: S.evenements(S.chocs(S.mesures(f["T"], P), P), P) for s, f in F.items()}; a = tous[P["bitcoin"]][0]; d = pd.DataFrame(dict(h=a, seance=K.seance(a, P))); d = d[d.seance.notna() & (d.h >= P["periodes"]["bitcoin"][0]) & (d.h <= P["periodes"]["bitcoin"][1] + " 23:00")]; v = d.h >= P["periodes"]["validation"][0]
n["bitcoin"] = dict(purges=len(a), jouables=len(d), seances=int(d.seance.nunique()), avant=int((~v).sum()), apres=int(v.sum()), par_an=d.groupby(d.h.dt.year).size().to_dict()); l = K.new_york(a); n["indices_fonds"] = int(((l.hour >= 10) & (l.hour <= 14) & (l.day_of_week < 5)).sum()); print(n["bitcoin"], n["indices_fonds"])
for nom in ("decouverte", "validation"):
    x = pd.concat([pd.DataFrame(dict(h=u[0], s=s)) for s, u in tous.items()]); x = x[(x.h >= P["periodes"][nom][0]) & (x.h <= P["periodes"][nom][1] + " 23:00")]; t = x.groupby("h").size(); j = t.groupby(t.index.floor("D")).size(); print(nom, "| cryptomonnaies par heure de purge : mediane", t.median(), "moyenne", round(t.mean(), 2), "part des heures a 1 seule", round((t == 1).mean(), 2), "a 5 ou plus", round((t >= 5).mean(), 2), "| heures de purge par jour actif", round(j.mean(), 2), "| 10 jours les plus charges", round(j.nlargest(10).sum() / j.sum(), 3))
json.dump(n, open(os.environ["P"] + "/lab02/controle/comptage.json", "w"), indent=1, default=int)
