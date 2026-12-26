"""Resultats des deux vagues de la question challenge 50K, inscrits apres controle (seconde execution identique, second simulateur sans difference)."""
import pandas as pd
import registre as G
R = G.DOSSIER.parent / "resultats"; f = lambda x: round(float(x), 4); TOUT = ("2011-01-03", "2026-12-23")
for r in pd.read_csv(R / "challenge_hypotheses.csv").to_dict("records"):
    if r["hypothese"][:11] == "CH-CANDIDAT": G.experience("CH-CANDIDAT", 2 if r["verdict"] == "critere rempli" else 1, TOUT, ["NQ"], zone_moins=r["comparaison"], ecart_2011_2022=f(r["moyenne_2011_2022"]), ecart_2023_2026=f(r["moyenne_2023_2026"]), p=f(r["p"]), p_holm=f(r["p_holm"]), critere=r["verdict"])
for r in pd.read_csv(R / "challenge_reglages.csv").to_dict("records"):
    G.experience(r["hypothese"], 2 if r["verdict"] == "critere rempli" else 1, TOUT if r["hypothese"] == "CH-AJOUT" else ("2011-01-03", "2026-10-21"), ["NQ"], ajout=r["comparaison"], ecart_2011_2022=f(r["moyenne_2011_2022"]), ecart_2023_2026=f(r["moyenne_2023_2026"]), p=f(r["p"]), p_holm_9=f(r["p_holm_9"]), critere=r["verdict"], choisi_sur_cet_historique=r["comparaison"][:2] in ("C2", "Q1", "V ", "BQ", "BF"))
h = pd.read_csv(R / "challenge_q1_hasard.csv").set_index("periode"); h = h[h.mesure == "t par seance"]
for p, r in h.iterrows(): G.experience("CH-Q1-HASARD", 2 if p == "2011-2026" else 1, (p[:4] + "-01-03", "2022-12-31" if p == "2011-2022" else "2026-12-23"), ["NQ"], t_q1=f(r.q1), t_hasard_95=f(r.hasard_95), p=round(float(r.p), 6), p_fois_170=f(r.p_fois_170), critere="critere rempli, de justesse" if p == "2011-2026" else "lecture par periode")
d = pd.read_csv(R / "challenge_depuis_publication.csv").set_index("candidat")
for n, r in d.iterrows(): G.experience("CH-LECTURE", 1, ("2024-06-01", "2026-12-23"), ["NQ"], candidat=n, reussi_EOD=f(r.reussi_EOD), reussi_trailing=f(r.reussi_trailing), t=f(r.t), critere="aucun : lecture descriptive")
