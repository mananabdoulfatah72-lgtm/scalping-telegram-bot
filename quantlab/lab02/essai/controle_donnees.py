"""Controle des donnees AVANT le test : heure des photos (prix contenu dans la photo contre prix de la bougie), trous, chevauchements. Aucun mouvement posterieur a un episode n'est calcule."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import lecture as L, signaux as S
D = os.environ["DONNEES"]; P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parametres.json"))); out = {}
for s in sys.argv[1:]:
    pos, q = L.positions(D, s); per = L.bougies(D, "perpetuel", s); com = L.bougies(D, "comptant", s); e = {}
    for m in (-5, 0, 5):
        y = per["ouverture"].copy(); y.index = y.index - pd.Timedelta(minutes=m); e[m] = np.log(pos["prix_photo"] / y.reindex(pos.index)).abs() * 1e4          # m = 5 : la photo etiquetee T serait prise a T + 5 minutes
    j = pd.DataFrame(e).groupby(pos.index.floor("D")).median().dropna(); mauvais = j[(j[0] > j[-5]) | (j[0] > j[5])]; T = S.horaire(pos, per); M = S.mesures(T, P); C = S.chocs(M, P); a, b = S.evenements(C, P)
    ecart = np.log(per["cloture"] / com["cloture"].reindex(per.index)); ecart = ecart - ecart.median(); h = pd.Timedelta(minutes=10), pd.Timedelta(hours=4, minutes=10); manque = [int((~(a + x).isin(com.index)).sum()) for x in h]
    r = out[s] = dict(q, jours_controles=len(j), jours_a_l_heure=len(j) - len(mauvais), jours_en_desaccord=[str(x.date()) for x in mauvais.index][:20], ecart_median_pb=round(float(j[0].median()), 2), heures_connues=int(C["connu"].sum()), chocs=int(C["choc"].sum()), purges=len(a), ordinaires=len(b), ecart_perpetuel_comptant_pb=round(float(ecart.abs().quantile(.99)) * 1e4, 1), entrees_sans_prix=manque[0], sorties_sans_prix=manque[1], premiere=str(C.index[C["connu"]][0].date()), derniere=str(C.index[C["connu"]][-1].date()))
    print(s, json.dumps({k: r[k] for k in ("lignes", "gardees", "contredites", "hors_grille", "nulles", "trous", "jours_controles", "jours_a_l_heure", "jours_en_desaccord", "ecart_median_pb", "purges", "ordinaires", "ecart_perpetuel_comptant_pb", "entrees_sans_prix", "sorties_sans_prix", "premiere", "derniere")}, ensure_ascii=False), flush=True)
json.dump(out, open(os.environ["SORTIE"] + f"/controle_{sys.argv[1]}.json", "w"), ensure_ascii=False, indent=1)
