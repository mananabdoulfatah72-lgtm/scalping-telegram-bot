"""Puissance de chaque piste AVANT tout test : effet publie, effet prudent (moitie), frais, bruit, nombre d'observations. Aucun rendement mesure ici.
Bruit et frais : couts.json (ecarts-types et niveaux de prix). Effets : etudes citees. t attendu = (effet - frais) / bruit * racine(n)."""
import json, math, os
from statistics import NormalDist
P = os.environ["P"]; N = NormalDist(); C = {r["marche"]: r for r in json.load(open(f"{P}/quantlab/couts/couts.json"))["marches"]}
def puissance(t_attendu, seuil): return 1 - N.cdf(seuil - t_attendu)
def ligne(nom, effet, cout, bruit, n_an, annees, seuil=3.0):
    n = n_an * annees; r = {"piste": nom, "observations": round(n), "frais_pb": round(cout, 2), "bruit_pb": round(bruit, 1), "plus_petit_effet_net_visible_pb": round((seuil + .84) * bruit / math.sqrt(n), 2)}
    r["plus_petit_sharpe_visible"] = round((seuil + .84) / math.sqrt(annees), 2)
    if effet is not None:
        for q, e in (("publie", effet), ("moitie", effet / 2)):
            net = e - cout; t = net / bruit * math.sqrt(n); r[q] = {"effet_brut_pb": round(e, 2), "effet_net_pb": round(net, 2), "sharpe_net": round(net / bruit * math.sqrt(n_an), 2), "t_attendu": round(t, 2), "chance_de_le_voir": round(puissance(t, seuil), 2), "t_brut": round(e / bruit * math.sqrt(n), 2)}
    return r
def c(m): return C[m]["cout_pb"]
MP = ["CL", "RB", "NG", "GC", "SI", "HG", "PL", "ZC", "ZS", "ZW"]; moy = sum(c(m) for m in MP) / len(MP); peu = ["CL", "RB", "GC", "SI", "HG", "PL"]; moy_peu = sum(c(m) for m in peu) / len(peu)
bruit_ls = 28.4 / 3.541 * math.sqrt(252)            # bruit quotidien du portefeuille achat-vente deduit de l'etude (28,4 pb par jour, Sharpe 3,541)
zn_j, zb_j = C["ZN"]["bruit_jour_pb"], C["ZB"]["bruit_jour_pb"]
def un_tick(m, tick, com): return (2 * com + tick) / C[m]["valeur"] * 1e4   # taux : l'ecart vaut un tick, paye une fois par aller-retour
L = [ligne("LAB-01 vrais futures, 6 marchés peu chers, 595 séances", 28.4, 2 * moy_peu, bruit_ls, 252, 595 / 252),
     ligne("LAB-01 vrais futures, 10 marchés, 595 séances", 28.4, 2 * moy, bruit_ls, 252, 595 / 252),
     ligne("LAB-01 fonds liquides 2016-2026 (bruit supposé identique)", 28.4, 2 * moy_peu, bruit_ls, 252, 2715 / 252),
     ligne("LAB-02/03 bitcoin, une position par séance, 2020-09 à 2026-12", None, c("BTC"), C["BTC"]["bruit_seance_pb"], 252, 6.3),
     ligne("LAB-03 bitcoin, une position par séance, 2017-08 à 2026-12", None, c("BTC"), C["BTC"]["bruit_seance_pb"], 252, 9.4),
     ligne("LAB-04 gaz et météo, une position par séance, 2017 à 2026", None, 9.0, C["NG"]["bruit_seance_pb"], 252, 9.8),
     ligne("LAB-06 fin de mois ZN, 2016-2026", 1.19 * 6, un_tick("ZN", 15.625, 2.5), zn_j, 12, 10.75), ligne("LAB-06 fin de mois ZB, 2016-2026", 1.19 * 15.5, un_tick("ZB", 31.25, 2.5), zb_j, 12, 10.75),
     ligne("LAB-06 fin de mois ZB, 2003-2026", 1.19 * 15.5, un_tick("ZB", 31.25, 2.5), zb_j, 12, 23.8),
     ligne("LAB-05 actions -> indice, Sharpe publié 0,98 (une position par séance équivalente)", 0.98 / math.sqrt(252) * C["ES"]["bruit_seance_pb"], 0, C["ES"]["bruit_seance_pb"], 252, 10.75)]
json.dump(L, open(f"{P}/quantlab/hypotheses/puissance.json", "w"), ensure_ascii=False, indent=1)
print("cout moyen 10 marches", round(moy, 2), "pb ; 6 marches peu chers", round(moy_peu, 2), "; bruit quotidien achat-vente", round(bruit_ls, 1), "; ZN jour", zn_j, "ZB jour", zb_j)
for r in L: print(r["piste"], "| n", r["observations"], "| frais", r["frais_pb"], "| Sharpe min visible", r["plus_petit_sharpe_visible"], "|", {q: (r[q]["effet_net_pb"], r[q]["sharpe_net"], r[q]["t_attendu"], r[q]["chance_de_le_voir"], r[q]["t_brut"]) for q in ("publie", "moitie") if q in r})
