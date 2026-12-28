"""Deux programmes ecrits separement a partir du meme texte : memes offres fictives, memes methodes, memes resultats ?"""
import csv, os
import numpy as np
from moteur import *
P = os.environ["P"]; I = INFINI
def o(prix, suiv, mens, obj, perte, typ, arret, lj, jmin, mj, delai, act, F, ft, fa, tampon, seuil, fj, fg, fmj, fpart, fmin, p1, p2, p3, ps, apres, nmax, part):
    return Offre(prix, suiv, mens, obj, perte, typ, arret, lj, 0, jmin, mj, delai, act, 0, F, ft, fa, I, 0, tampon, seuil, fj, fg, fmj, fpart, fmin, p1, p2, p3, ps, apres, nmax, part, -INFINI)
O = {"O1": o(49, 49, 49, 3000, 2000, SOIR, 0, I, 2, .55, I, 149, 2000, SOIR, 0, 0, 0, 5, 150, I, .5, 125, 2000, 2000, 2000, 2000, 0, I, .9),
     "O2": o(127, 80, 0, 3000, 2000, SOIR, 100, I, 0, .40, I, 0, 2000, SOIR, 100, 0, 0, 5, 150, I, .5, 0, 2000, 2000, 2000, 2000, -I, I, .9),
     "O3": o(209, 209, 0, 3000, 2000, SOIR, I, I, 2, .50, I, 0, 2000, INTRA, 100, 2100, 2600, 0, 0, I, 1, 500, I, I, I, I, -I, I, .9),
     "O4": o(175, 78, 0, 3000, 2500, SOIR, 100, 1100, 0, 1, 21, 148, 2500, SOIR, 100, 2600, 3600, 10, 0, .40, 1, 1000, 1500, 1500, 1500, I, -I, I, .9),
     "O5": o(280, 280, 0, 2000, 1000, STATIQUE, I, I, 0, 1, I, 0, 1000, STATIQUE, I, 0, 250, 0, 0, I, 1, 250, I, I, I, I, -I, I, .8)}
M = {"M1": Methode(1, .50, .02, 1, .10, .10, .5), "M2": Methode(1, .55, .02, 1, .15, .10, .5), "M3": Methode(2, .38, .02, 2, .20, .15, .5)}
N = 40000; pire = 0; print("offre methode | tentatives | reussites | comptes payes | retraits | verse | cout | p(un retrait) | seance ; ecart en erreurs-types")
for r in csv.DictReader(open(f"{P}/quantlab/rendus/D1/resultats.csv")):
    a = simuler(O[r["offre"]], M[r["methode"]], 252, N, 77); prem = a[:, 6] >= 0
    moi = [a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 4], a[:, 5], prem.astype(float), a[prem, 6]]
    lui = [float(r[k]) for k in ("tentatives", "reussites", "comptes_payes", "retraits", "verse", "cout", "p_un_retrait", "seances")]; s = []
    for x, y in zip(moi, lui):
        se = x.std() * (1 / len(x) + 1 / float(r["n"])) ** .5; z = (x.mean() - y) / se; pire = max(pire, abs(z)); s.append(f"{x.mean():.4g}/{y:.4g} ({z:+.1f})")
    print(r["offre"], r["methode"], "|", " | ".join(s))
print(f"plus grand ecart : {pire:.1f} erreurs-types sur 120 comparaisons")
