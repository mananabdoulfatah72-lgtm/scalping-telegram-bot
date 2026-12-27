"""Ce que les donnees permettent de detecter. Calcul pur : aucun prix, aucun rendement de marche.
Seuil unilateral 5 %, corrige pour m hypotheses (Bonferroni) ; puissance 80 % sauf mention. Ecarts-types par seance ou par fenetre : hypotheses declarees dans les fiches."""
import json, math, os
from scipy.stats import norm
z80 = norm.ppf(.8); seuil = lambda m: norm.ppf(1 - .05 / m); AN = 252
sharpe = lambda n, m, z=z80: (seuil(m) + z) * math.sqrt(AN / n)                       # Sharpe annuel minimal detecte avec n seances
seances = lambda s, m: math.ceil(((seuil(m) + z80) / s) ** 2 * AN)                       # seances pour detecter un Sharpe s
effet = lambda n, m, sd: (seuil(m) + z80) * sd / math.sqrt(n)                            # effet moyen minimal par evenement
puis = lambda s, n, m: 1 - norm.cdf(seuil(m) - s * math.sqrt(n / AN))
EMC = .5772156649
maxt = lambda n: (1 - EMC) * norm.ppf(1 - 1 / n) + EMC * norm.ppf(1 - 1 / (n * math.e))   # meilleur t attendu parmi n essais sans aucun avantage
R = dict(
 sharpe_minimal={str(n): [round(sharpe(n, m), 2) for m in (1, 3, 10)] for n in (20, 60, 131, 250, 500, 1000, 2000, 2700, 3917)},
 seances_pour={str(s): [seances(s, m) for m in (1, 3, 10)] for s in (.5, .7, 1, 1.5, 2)},
 puissance_250_500_1000={str(s): [round(puis(s, n, 3), 2) for n in (250, 500, 1000, 2700)] for s in (.5, .7, 1, 1.5, 2)},
 meilleur_t_du_hasard={f"{n:,}".replace(",", " "): round(maxt(n), 2) for n in (20, 100, 1000, 10_000, 1_000_000, 29_500_000, 534_000_000)},
 mois_gagnants={str(s): [round(norm.cdf(s / math.sqrt(52)), 3), round(norm.cdf(s / math.sqrt(12)), 3)] for s in (.5, .7, 1, 1.43, 1.8, 2, 3)},
 sharpe_pour_55pc_semaines=round(norm.ppf(.55) * math.sqrt(52), 2), sharpe_pour_70pc_mois=round(norm.ppf(.70) * math.sqrt(12), 2))
if __name__ == "__main__":
    for k, v in R.items(): print(k, json.dumps(v, ensure_ascii=False))
    print("effet minimal en points de base, 3 hypotheses : (evenements, ecart-type) ->", {f"{n} ev., {sd} pb": round(effet(n, 3, sd), 1) for n, sd in ((349, 65), (514, 65), (2660, 100), (2700, 38), (377, 115), (300, 100), (63, 38), (1150, 38))})
    json.dump(R, open(os.path.dirname(os.path.abspath(__file__)) + "/../puissance.json", "w"), indent=1, ensure_ascii=False)
