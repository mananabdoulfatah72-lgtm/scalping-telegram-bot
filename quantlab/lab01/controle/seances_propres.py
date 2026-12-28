"""Combien de seances restent apres nettoyage, par marche et par panier ? Comptes seulement. AUCUN lien nuit -> jour."""
import os
import numpy as np, pandas as pd
import calendrier as K
from detecteur import yahoo, signaux
A, B = "2024-05-30", "2026-10-21"; ouv = K.jours_ouvres("2024-04-01", "2026-12-31"); ferm = K.feries(A, B).union(K.courtes(A, B)); base = K.jours_ouvres(A, B).difference(ferm)
print("jours ouvres pleins :", len(base)); P = {}
for m in ("CL", "RB", "HO", "GC", "SI", "HG", "PL"):
    d = yahoo(m); h = d.index.hour; cles = {k: set(d.s[h == k]) for k in (18, 7, 9, 14)}
    nuit = d[(h >= 18) | (h < 8)].groupby("s").size().reindex(base).fillna(0); jour = d[(h >= 9) & (h < 15)].groupby("s").size().reindex(base).fillna(0)
    present = pd.Series([all(x in cles[k] for k in cles) for x in base], index=base) & (nuit >= 12) & (jour == 6)
    w = pd.Series(base.isin(K.fenetre(K.echeances(m, A, B, ouv), ouv, 3, 1)), index=base)
    f = (signaux(d, 1.0).reindex(base).fillna(0) > 0); f = f | f.shift(1, fill_value=False) | f.shift(-1, fill_value=False)
    P[m] = present & ~w & ~f
    print(f"{m} : barres cles absentes {int((~present).sum())}, fenetre de changement {int(w.sum())}, melange detecte (avec voisines) {int(f.sum())}, dont hors fenetre {int((f & ~w).sum())} -> propres {int(P[m].sum())} ; avec 60 seances d'attente {int(P[m].sum()) - 60}")
T = pd.DataFrame(P); n = T.sum(axis=1); print("\nmarches propres par seance :", n.value_counts().sort_index(ascending=False).to_dict())
for k in (4, 5, 6, 7): print(f"  seances avec au moins {k} marches : {int((n >= k).sum())}")
micro = T[["CL", "GC", "HG"]]; print("petrole, or et cuivre tous propres :", int(micro.all(axis=1).sum()), "| avec l'argent :", int(T[["CL", "GC", "SI", "HG"]].all(axis=1).sum()), "| au moins 2 des 3 :", int((micro.sum(axis=1) >= 2).sum()))
print("par annee, au moins 5 marches :", n[n >= 5].groupby(n[n >= 5].index.year).size().to_dict())
T.to_pickle(os.path.join(os.environ["P"], "lab01", "controle", "propres.pkl"))
