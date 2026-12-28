"""Controle du classeur : chaque feuille calculee est comparee aux sorties du simulateur, pour plusieurs choix d'entree. Travaille sur des copies."""
import json, os, subprocess, sys, tempfile, shutil
from openpyxl import load_workbook
from statistics import NormalDist
P = os.environ["P"]; X = f"{P}/quantlab/livrable/laboratoire-fluxes.xlsx"; O = os.environ["OUTIL_EXCEL"]
G = {(r["offre"], r["lecture"], r["avantage"]): r for r in map(json.loads, open(f"{P}/quantlab/roi/final.jsonl"))}; LEC = {"Règles lues": "lues", "Lecture sévère": "severe"}; AV = {"Hasard": "hasard", "Sharpe 0": 0., "Sharpe 0,5": .5, "Sharpe 1": 1., "Sharpe 1,5": 1.5, "Sharpe 2": 2., "Sharpe 3": 3.}
CAS = [("Lucid Flex 50K", "Sharpe 0", "Lecture sévère", 1., 0), ("Topstep 50K", "Sharpe 1", "Règles lues", .5, 300), ("MFFU Signature 5K", "Sharpe 3", "Règles lues", .8, 0), ("Bulenox option 2 50K avec données et logiciel", "Hasard", "Lecture sévère", 0., 1200)]
def pres(a, b, t=.02): assert a is not None and abs(a - b) <= t * max(1, abs(b)) * .01 + .01, (a, b)
n = 0
for k, (o, a, l, part, autres) in enumerate(CAS):
    d = tempfile.mkdtemp(dir=f"{P}/quantlab/controles"); f = f"{d}/essai.xlsx"; w = load_workbook(X); s = w["ROI"]; s["B5"], s["B6"], s["B7"], s["B8"], s["B9"] = o, a, l, part, autres
    if k == 1:
        j = w["Suivi réel"]
        for i, (t, m, c) in enumerate([("Achat d'évaluation", 130, "oui"), ("Nouvelle tentative", 80, "oui"), ("Payout demandé", 900, "oui"), ("Payout encaissé", 500, "oui"), ("Payout encaissé", 9999, "non")], 19): j.cell(i, 4, t); j.cell(i, 5, m); j.cell(i, 6, c)
        w["Hypothèses"]["V5"], w["Hypothèses"]["V6"], w["Hypothèses"]["V9"] = 2.6, 2.5, 4.
    w.save(f); q = json.loads(subprocess.run([sys.executable, "scripts/recalc.py", f, "120"], cwd=O, capture_output=True, text=True).stdout); assert q["status"] == "success" and not q["total_errors"], q
    w = load_workbook(f, data_only=True); s = w["ROI"]; r = G[o, LEC[l], AV[a]]; cout = r["cout"] + autres; verse = r["verse"] * part
    for c, v in (("B12", r["premier_achat"]), ("B13", r["nouvelles_tentatives"]), ("B14", r["activations"]), ("B15", r["abonnements"]), ("B17", cout), ("B20", r["verse"]), ("B21", verse), ("B22", verse - cout), ("B23", verse / cout - 1), ("B27", r["tentatives"]), ("B28", r["reussites"]), ("B29", r["comptes_payes"]), ("B30", r["retraits"]), ("B35", r["un_retrait"]), ("B36", r["annee_gagnante"]), ("B37", r["net_median"]), ("G13", r["risque_eval"]), ("G16", r["chance"])): pres(s[c].value, v); n += 1
    for i, x in enumerate(AV.values(), 5): r2 = G[o, LEC[l], x]; pres(s[f"G{i}"].value, r2["verse"] * part - r2["cout"] - autres); pres(s[f"H{i}"].value, r2["verse"] * part / (r2["cout"] + autres) - 1); n += 2
    pres(s["G17"].value, r["reussites"] / r["tentatives"]); n += 1; s = w["Classement"]; rang = {}
    for i in range(5, 43):
        c = s[f"A{i}"].value; r1, r2 = G[c, "lues", AV[a]], G[c, "severe", AV[a]]; pres(s[f"G{i}"].value, r1["verse"] * part - r1["cout"] - autres); pres(s[f"J{i}"].value, r2["verse"] * part - r2["cout"] - autres); pres(s[f"K{i}"].value, r2["verse"] * part / (r2["cout"] + autres) - 1); pres(s[f"M{i}"].value, r1["un_retrait"]); pres(s[f"P{i}"].value, r1["reussites"] / r1["tentatives"]); n += 1; rang[c] = (s[f"I{i}"].value, r1["verse"] * part - r1["cout"]); n += 4
    V = sorted(rang.values()); assert V[0][0] == 1 and all(x[1] >= y[1] - .02 for x, y in zip(V, V[1:])), "rang"
    if k == 1:
        s = w["Suivi réel"]; assert (s["B5"].value, s["B6"].value, s["B10"].value, s["B11"].value, s["B12"].value, s["B13"].value) == (130, 80, 500, 900, 210, 290), [s[f"B{i}"].value for i in range(5, 16)]; pres(s["B14"].value, 290 / 210); assert s["B15"].value == 400; assert w["ROI"]["B32"].value == 500
        s = w["Hypothèses"]; assert [s[f"W{i}"].value for i in (5, 6, 7, 9)] == ["à suivre sans argent", "rejetée", "pas encore testée", "à suivre en priorité"], [s[f"W{i}"].value for i in range(5, 17)]; n += 11
    if k == 0:
        s = w["Budget d'erreur"]; N = NormalDist()
        for i in range(5, 45): e = i - 4; pres(s[f"C{i}"].value, max(2.5, -N.inv_cdf(.05 / (e * (e + 1))))); n += 1
        assert s["D44"].value < .05; s = w["Puissance"]; pres(s["B8"].value, 2.4 ** .5); pres(s["B9"].value, 1 - N.cdf(2.5 - 2.4 ** .5)); pres(s["B10"].value, (2.5 + N.inv_cdf(.8)) ** 2); pres(s["F7"].value, 1 - N.cdf(2.5 - 6.3 ** .5)); pres(s["B17"].value, .025 / (.025 + .95 * (1 - N.cdf(2.5)))); n += 5
        s = w["Familles"]; assert [s.cell(27, j).value for j in (3, 4)] == [177, 453] and [s.cell(27, j).value for j in range(5, 10)] == [101, 31, 30, 8, 7], [s.cell(27, j).value for j in range(3, 10)]; n += 7
        s = w["Cartographie"]; assert sum(s[f"J{i}"].value is not None for i in range(5, 182)) == 42; n += 1; s = w["Offres"]; assert sum(s[f"AG{i}"].value for i in range(5, 43) if "avec données" not in s[f"A{i}"].value) == 187; n += 1
        s = w["Scénarios"]; print("scénarios :", [[s.cell(i, j).value for j in range(2, 7)] for i in range(18, 24)])
    shutil.rmtree(d)
print(n, "valeurs comparées, toutes identiques")
