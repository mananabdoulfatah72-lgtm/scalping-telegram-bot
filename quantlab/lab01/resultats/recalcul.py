"""Recalcul des chiffres principaux par un autre chemin : gains du second programme, formules reecrites, dollars reecrits a partir des barres."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.environ["P"] + "/lab01/essai"); import donnees as D, regle as R
B = os.environ["P"] + "/lab01"; P = json.load(open(B + "/essai/parametres.json")); X = {json.loads(l)["etape"]: json.loads(l)["resultat"] for l in open(B + "/coffre/resultats.jsonl")}
def bilan(g):
    n = len(g); c = np.concatenate([[0], np.cumsum(g)]); return dict(moyenne=g.mean(), t=g.mean() / (g.std(ddof=1) / n ** .5), sharpe_an=g.mean() / g.std(ddof=1) * 252 ** .5, gagnantes=(g > 0).mean(), facteur_profit=g[g > 0].sum() / -g[g < 0].sum(), pire_recul=(np.maximum.accumulate(c) - c).max())
ecart = 0; nb = 0
def compare(nom, a, b):
    global ecart, nb
    for k in a: d = abs(a[k] - b[k]); ecart = max(ecart, d / max(1, abs(b[k]))); nb += 1; assert d < 1e-6 * max(1, abs(b[k])), (nom, k, a[k], b[k])
for f, r in (("validation", X["validation"]["futures"]), ("validation_9h", X["validation"]["connu_a_l_entree"]), ("micros", X["validation"]["micros"]), ("decouverte", X["decouverte"]["cotations"]), ("fonds", X["decouverte"]["fonds"])):
    d = pd.read_csv(f"{B}/resultats/second/{f}.csv", parse_dates=["seance"])
    for s, e in (("retour", 1), ("continuation", -1)): compare(f, bilan((e * d.brut_retour).values), r[s]["brut"]); compare(f, bilan((e * d.brut_retour - d.frais).values), r[s]["net"])
    for a, g in d.groupby(d.seance.dt.year): compare(f, dict(moyenne=(g.brut_retour - g.frais).mean(), seances=len(g)), r["retour"]["annees_net"][str(a)])
# dollars de la version compte : nombre de micros, gain et frais, reecrits ici
M = ["CL", "GC", "HG"]; T = {m: D.futures(os.environ["DONNEES"], m, P) for m in M}; w = pd.read_csv(f"{B}/resultats/second/micros.csv", parse_dates=["seance"]).set_index("seance")
for risque in (300., 150.):
    tot = {1: [], -1: []}
    for j, l in w.iterrows():
        g = {1: 0., -1: 0.}
        for m in M:
            if l[m] == 0: continue
            c = P["contrats"][m]; t = T[m]; propres = t.jour[t.propre.astype(bool)]; avant = propres[propres.index < j].iloc[-60:]; e = t.entree[j]; s = avant.std(ddof=1) / 1e4 * e * c["multiplicateur"]; n = max(1, round(risque / s)); frais = n * (2 * c["commission"] + max(2 * c["cran"] * c["multiplicateur"], c["part_ecart"] * s)); mvt = n * e * (np.exp(t.jour[j] / 1e4) - 1) * c["multiplicateur"]
            for k in g: g[k] += k * l[m] * mvt - frais
        for k in g: tot[k].append(g[k])
    for k, s in ((1, "retour"), (-1, "continuation")): v = np.array(tot[k]); z = X["validation"]["compte"][str(int(risque))][s]; compare(f"dollars {risque} {s}", bilan(v), z["dollars"]); compare("pire", dict(p=v.min()), dict(p=z["pire_seance"]))
print(nb, "chiffres recalcules, tous retrouves ; plus grand ecart relatif", f"{ecart:.1e}")
