"""Poids du bitcoin dans la mesure principale, et sort des seances limites du calendrier. Signal seul : aucun prix d'apres l'heure de decision n'est lu."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.environ["P"] + "/lab02/essai"); import marche as F, signaux as S, compte_seances as N
P = json.load(open(os.environ["P"] + "/lab02/essai/parametres.json")); X = F.charger(os.environ["P"] + "/lab02/donnees/brut", P); L = []
for s, f in X.items(): a, b = S.evenements(S.chocs(S.mesures(f["T"], P), P), P); L.append(pd.DataFrame(dict(symbole=s, h=a)))
E = pd.concat(L); out = {}
for nom in ("decouverte", "validation"):
    a, b = P["periodes"][nom]; e = E[(E["h"] >= a) & (E["h"] <= pd.Timestamp(b + " 23:00"))]; n = e.groupby("h")["symbole"].transform("size"); m = e["symbole"] == P["bitcoin"]; H = e["h"].nunique(); out[nom] = dict(heures=H, heures_bitcoin=int(m.sum()), part_des_heures=round(float(m.sum() / H), 3), poids_bitcoin=round(float((m / n).sum() / H), 4))
b = E[E["symbole"] == P["bitcoin"]]["h"]; j = pd.DatetimeIndex(b); l = N.new_york(j); r = [str(x) for x, y in zip(j, l) if "2021-12-30 18" <= str(y)[:13] <= "2021-12-31 17"]; out["purges du bitcoin pendant la seance du 31 decembre 2021"] = r; out["purges du bitcoin le 30 novembre 2020 apres 23 h UTC"] = [str(x) for x in j if "2020-11-30 22" <= str(x)[:13] <= "2020-11-30 23"]
json.dump(out, open(os.environ["P"] + "/lab02/controle/poids_bitcoin.json", "w"), indent=1); print(json.dumps(out, indent=1))
