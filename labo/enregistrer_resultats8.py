import pandas as pd
import registre as G
R = G.DOSSIER.parent / "resultats"; f = lambda x: round(float(x), 4)
G.ajouter("experiences", dict(id="AMENDEMENT-FRAIS", niveau="note", marches=["*"], note="Frais des phases 6 a 8 passes des points de l'epoque a la proportion du prix actuel, apres un premier calcul. Plus favorable aux strategies. Verdicts identiques. Les deux versions sont publiees."))
G.ajouter("experiences", dict(id="AMENDEMENT-E3", niveau="note", marches=["*"], note="E3 exige en plus un R2 positif avant et apres 2022, regle durcie apres lecture des phases 6 et 7."))
for r in pd.read_csv(R / "phase8_voie_a.csv").to_dict("records"): G.experience(r["id"], int(r["niveau"]), (r["debut"], "2022-12-31"), ["voir hypothese"], sharpe=f(r["sharpe"]), t=f(r["t"]), p=f(r["p"]), p_corrige=f(r["p_holm"]), sharpe_2023=f(r["sharpe_2023"]))
b = pd.read_csv(R / "phase8_voie_b_bilan.csv").iloc[0]; G.experience("P8-B", 1, ("2017-07-10", "2022-12-31"), ["7 marches"], **{k: f(v) for k, v in b.items()})
