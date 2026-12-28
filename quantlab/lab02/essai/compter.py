"""Comptage des episodes, AVANT tout test : aucune ligne de ce programme ne lit un prix posterieur a l'heure de decision."""
import copy, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import lecture as L, signaux as S
D = os.environ["DONNEES"]; P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parametres.json")))
for s in sys.argv[1:]:
    pos, q = L.positions(D, s); per = L.bougies(D, "perpetuel", s); T = S.horaire(pos, per); lig = []
    for k in (1.5, 2.0, 3.0):
        for c in (2.5, 5.0, 10.0):
            Q = copy.deepcopy(P); Q["signal"].update(ecarts_types=k, centile=c); M = S.mesures(T, Q); C = S.chocs(M, Q); a, b = S.evenements(C, Q); lig.append((k, c, int(C["connu"].sum()), int(C["choc"].sum()), len(a), len(b), len(set(a.date)), {int(y): int(n) for y, n in pd.Series(1, a).groupby(a.year).sum().items()}))
    print(s, "| trous", q["trous"], "nulles", q["nulles"], "contredites", q["contredites"], "hors grille", q["hors_grille"], "|", T.index[0].date(), T.index[-1].date(), "heures sans prix", int(T["prix"].isna().sum()), "sans positions", int(T["positions"].isna().sum()), flush=True)
    for x in lig: print("   k", x[0], "centile", x[1], "heures connues", x[2], "chocs", x[3], "purges", x[4], "ordinaires", x[5], "jours de purge", x[6], x[7] if x[:2] == (2.0, 5.0) else "")
