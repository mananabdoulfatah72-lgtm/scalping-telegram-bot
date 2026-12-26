import pandas as pd
import registre as G
R = G.DOSSIER.parent / "resultats"; f = lambda x: round(float(x), 4)
d = pd.read_csv(R / "phase10_ponderations.csv").iloc[1:]
for r in d.to_dict("records"): G.experience("P10-PONDERATION", 1, ("2017-07-10", "2022-12-31"), ["7 marches"], essai=r["methode"], ecart_sharpe=f(r["ecart_sharpe"]), p=f(r["p"]), p_corrige=f(r["p_holm"]))
G.hypothese("P12-VOLATILITE", "Un modele simple (memoire de la volatilite, ecart d'ouverture, jour de Fed, volatilite de la veille des autres marches) prevoit mieux la volatilite de la seance que la moyenne des 20 dernieres seances.", "Memoire de la volatilite et incertitude datee ; effets deja vus separement en phases 6 et 7.", "sans objet : sert a regler la taille", ["HAR 1/5/22", "taille de l'ecart", "jour de Fed (indices)", "volatilite moyenne des autres marches la veille"], "log de la volatilite de seance", "1 seance", ["NQ", "ES", "YM", "RTY", "GC", "CL", "6E"], "perte QLIKE plus basse, Newey-West par seance, Holm sur 7 < 5 % jusqu'a fin 2022, et meme signe en 2023-2026", 7, famille="P12")
