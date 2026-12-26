"""Resultats des vagues 3 et 4 de la question challenge 50K (melanges), inscrits apres controle : seconde execution identique, second simulateur sans difference sur 3 300 comptes."""
import pandas as pd
import registre as G
R = G.DOSSIER.parent / "resultats"; f = lambda x: round(float(x), 4); TOUT = ("2011-01-03", "2026-12-23")
for r in pd.read_csv(R / "challenge_melange_test.csv").to_dict("records"):
    m = r["melange"]; G.experience("CH-RELAIS-A" if m[:2] == "MA" else "CH-MELANGE", 1, TOUT, ["NQ"], melange=m, contre="C inverse seule", ecart_2011_2022=f(r["moyenne_2011_2022"]), ecart_2023_2026=f(r["moyenne_2023_2026"]), jours_2011_2022=f(r["jours_2011_2022"]), jours_2023_2026=f(r["jours_2023_2026"]), p=f(r["p"]), p_holm=f(r["p_holm"]), critere=r["verdict"])
t = pd.read_csv(R / "challenge_melange_autour.csv")
for n, x in t[t.plancher == "EOD"].groupby("lecture", sort=False):
    x = x.set_index("periode"); G.experience("CH-MELANGE-LECTURE", 1, TOUT, ["NQ"], lecture=n, **{("total_puis_zone_" if n[0] == "e" else "reussi_EOD_") + k.replace(" ", "_").replace("-", "_"): f(x.loc[k, "total_puis_zone" if n[0] == "e" else "reussi"]) for k in x.index}, critere="aucun : lecture descriptive")
