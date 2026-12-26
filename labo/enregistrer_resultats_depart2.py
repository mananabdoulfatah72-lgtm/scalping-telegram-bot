"""Complement de enregistrer_resultats_depart.py : la case C2, cochee d'office dans le Bot 3 en 1, a 2 MNQ. Ajoute apres les autres lignes, sans verdict."""
import pandas as pd
import registre as G
x = pd.read_csv(G.DOSSIER.parent / "resultats/challenge_depart_long.csv"); n = "Zone + C2 + Q1 a 2 MNQ"; x = x[x.configuration == n].set_index("periode")
G.experience("CH-DEPART-LONG", 1, ("2011-01-03", "2026-12-23"), ["NQ"], configuration=n, **{f"{c}_{p.replace(' ', '_').replace('-', '_')}": round(float(x.loc[p, c]), 4) for c in ("reussi", "jours_reussite") for p in x.index}, critere="aucun : lecture descriptive", note="ajoutee, non prevue dans l'enonce")
