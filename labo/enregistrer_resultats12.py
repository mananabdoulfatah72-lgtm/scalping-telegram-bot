import pandas as pd
import registre as G
f = lambda x: round(float(x), 4)
for r in pd.read_csv(G.DOSSIER.parent / "resultats/phase12_volatilite.csv").to_dict("records"): G.experience("P12-VOLATILITE", int(r["niveau"]), ("2011-01-03" if r["marche"] in ("NQ", "ES") else "2016-01-04", "2022-12-31"), [r["marche"]], gain_qlike_pc=f(r["gain_pc"]), t=f(r["t"]), p_corrige=f(r["p_holm"]), gain_2023_pc=f(r["gain_2023"]))
