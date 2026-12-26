"""Inscrit au registre les resultats des phases 5 a 7, lus dans les fichiers de resultats."""
import pandas as pd
import registre as G
R = G.DOSSIER.parent / "resultats"
f = lambda x: None if pd.isna(x) else round(float(x), 4)
for r in pd.read_csv(R / "phase5_information.csv").to_dict("records"): G.experience("P5-RENDEMENT" if r["cible"] == "rendement" else "P5-VOLATILITE", int(r["niveau"]), ("2026-04-01", "2026-10-01"), ["NQ"], essai=f"{r['bloc']} {r['minutes']} min", r2=f(r["r2"]), t=f(r["t"]), p_corrige=f(r["p_holm"]))
N = {"rendement": "P6-RENDEMENT", "volatilite": "P6-VOLATILITE", "volatilite du jour": "P6-VOL-JOUR", "taux": "P6-TAUX", "heure": "P7-HEURE", "ecart, rendement": "P7-ECART-RENDEMENT", "ecart, volatilite": "P7-ECART-VOLATILITE", "Fed, volatilite": "P7-FED-VOLATILITE", "Fed, suite": "P7-FED-SUITE"}
for k in "67":
    for r in pd.read_csv(R / f"phase{k}_information.csv").to_dict("records"): G.experience(N[r["essai"]], int(r["niveau"]), ("2011-01-03" if r["marche"] in ("NQ", "ES") and k == "7" else "2016-01-04", "2022-12-31"), [r["marche"]], essai=f"{r['essai']} {f(r.get('minutes')) or ''}".strip(), r2=f(r.get("r2")), t=f(r["t"]), p_corrige=f(r["p_holm"]))
