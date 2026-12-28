"""Qualite des donnees seulement : combien de seances propres gardent un saut, entre deux barres d'une meme seance, trop petit pour etre detecte ? Un aller-retour (saut puis saut contraire de meme taille) est la signature d'un melange d'echeances. Aucun lien nuit/jour calcule."""
import json, os, numpy as np, pandas as pd, donnees as D
P = json.load(open("parametres.json")); d0 = os.environ["P"] + "/lab01/donnees"; tot = 0
for m in P["paniers"]["validation"]["marches"]:
    T = D.futures(d0, m, P); d = pd.read_csv(f"{d0}/heure/{m}.csv.gz", parse_dates=["t"]).set_index("t"); d["seance"] = (d.index + pd.Timedelta(hours=6)).normalize()
    a = D.pb(d.h, d.l).rolling(460, min_periods=60).median().shift(1); s = (D.pb(d.o, d.c.shift(1)) / a).where(d.seance == d.seance.shift(1)); s = s[(d.index.hour >= 18) | (d.index.hour < 15)]; se = d.seance.reindex(s.index)
    propre = T.index[T.propre]; g = pd.DataFrame(dict(haut=s.groupby(se).max(), bas=s.groupby(se).min())).reindex(propre); paire = np.minimum(g.haut, -g.bas); L = [int((paire > x).sum()) for x in (.3, .5, .7)]; tot += L[1]
    print(f"{m}: {len(propre)} seances propres ; amplitude mediane {a.median():.0f} pb ; aller-retour de plus de 0,3 / 0,5 / 0,7 amplitude : {L} ; plus grand saut seul > 0,5 : {int((np.maximum(g.haut, -g.bas) > .5).sum())}")
print("total des aller-retours de plus de 0,5 amplitude :", tot)
