"""Puissance corrigee apres la refutation du statisticien (version 2). Aucun rendement de strategie mesure : ecarts-types, frais, et effets lus dans les etudes.
t attendu = (effet - frais) / bruit * racine(n). Seuil du k-ieme essai : p unilateral <= 0,05 / (k (k + 1)), et t d'au moins 2,5."""
import json, math, os
from statistics import NormalDist
P = os.environ["P"]; N = NormalDist(); C = {r["marche"]: r for r in json.load(open(f"{P}/quantlab/couts/couts.json"))["marches"]}; B = json.load(open(f"{P}/quantlab/couts/bruit_panier.json"))["paniers"]
def seuil(k): return max(2.5, N.inv_cdf(1 - .05 / (k * (k + 1))))
assert abs(sum(.05 / (k * (k + 1)) for k in range(1, 100001)) - .05) < 1e-6                # la somme des risques reste sous 5 % pour toujours
def ligne(id, k, nom, n, bruit, frais, effet, source_effet, par_an):
    s = seuil(k); r = dict(id=id, essai=k, seuil_t=round(s, 2), mesure=nom, observations=n, bruit_pb=round(bruit, 1), frais_pb=round(frais, 2), plus_petit_effet_brut_visible_pb=round((s + .8416) * bruit / math.sqrt(n) + frais, 1), source_effet=source_effet)
    for q, e in (("publie", effet), ("moitie", None if effet is None else effet / 2)):
        if e is None: r[q] = None; continue
        net = (e - frais) / bruit; r[q] = dict(effet_brut_pb=round(e, 2), effet_net_pb=round(e - frais, 2), sharpe_net=round(net * math.sqrt(par_an), 2), t_net=round(net * math.sqrt(n), 2), t_brut=round(e / bruit * math.sqrt(n), 2), chance_de_passer=round(1 - N.cdf(s - net * math.sqrt(n)), 2))
    return r
b7, b4 = B["7 marches, sans le gaz"], B["4 micros : petrole, or, argent, cuivre"]; ES, ZB, ZN = C["ES"], C["ZB"], C["ZN"]
nq = C["NQ"]["bruit_seance_pb"] / math.sqrt(13)                                              # bruit d'une demi-heure : seance de 13 demi-heures
L = [ligne("LAB-01", 1, "panier de 7 marchés, vrais futures", 596, b7["bruit_pb"], b7["frais_pb"], 28.4, "Della Corte, Kosowski, Wang : 0,284 % par jour avant frais", 252),
     ligne("LAB-01", 1, "même règle sur 4 micros (version jouable)", 596, b4["bruit_pb"], b4["frais_pb"], 28.4, "même étude, effet supposé identique", 252),
     ligne("LAB-02", 3, "position de 4 h sur le bitcoin, 300 épisodes", 300, C["BTC"]["bruit_seance_pb"] * math.sqrt(4 / 6.5), C["BTC"]["cout_pb"], None, "aucun chiffre fiable", 48),
     ligne("LAB-04", 4, "gaz, séances où la prévision change beaucoup (1 sur 3)", 780, C["NG"]["bruit_seance_pb"] * math.sqrt(5 / 6.5), 9.0, None, "aucun chiffre publié", 80),
     ligne("LAB-06", 6, "ZB, dernier jour du mois 2016-2026, durée 11,5 ans", 129, ZB["bruit_seance_pb"], ZB["cout_pb"], 1.19 * 11.5, "Soebhag, Verwijmeren, Martinetti : 1,19 pb par année de durée", 12),
     ligne("LAB-06", 6, "ZN, même règle, durée 6 ans", 129, ZN["bruit_seance_pb"], ZN["cout_pb"], 1.19 * 6, "même étude", 12)]
# LAB-05, etape 0 : ce n'est pas un gain mais une correlation entre prevision et suite du marche. t = correlation * racine(n)
n5 = 12 * 2450      # 12 demi-heures prevues par seance, 2 701 seances moins la premiere annee d'apprentissage
brut = 1.5 / math.sqrt(12 * 252); L.append(dict(id="LAB-05", essai=2, seuil_t=round(seuil(2), 2), mesure="étape 0 : corrélation hors échantillon entre prévision et demi-heure suivante", observations=n5, bruit_pb=round(nq, 1), frais_pb=C["NQ"]["cout_pb"], plus_petite_correlation_visible=round((seuil(2) + .8416) / math.sqrt(n5), 4),
     correlation_utile=round(C["NQ"]["cout_pb"] / (nq * math.sqrt(2 / math.pi)), 4), source_effet="Sharpe publié 0,98 après frais ; 1,5 avant frais supposé, soit une corrélation de " + f"{brut:.3f}".replace(".", ","), publie=dict(correlation=round(brut, 4), t_brut=round(brut * math.sqrt(n5), 2), chance_de_passer=round(1 - N.cdf(seuil(2) - brut * math.sqrt(n5)), 2)), moitie=dict(correlation=round(brut / 2, 4), t_brut=round(brut / 2 * math.sqrt(n5), 2), chance_de_passer=round(1 - N.cdf(seuil(2) - brut / 2 * math.sqrt(n5)), 2))))
def annees(sharpe, s=3.0, puiss=.8416): return ((s + puiss) / sharpe) ** 2
def vrai(prior, puissance, s): fa = 1 - N.cdf(s); return prior * puissance / (prior * puissance + (1 - prior) * fa)
T = dict(seuils={k: round(seuil(k), 2) for k in range(1, 13)}, annees_pour_80={str(s): round(annees(s), 1) for s in (.5, 1., 1.5, 2., 3.)}, chance_de_voir={str(s): {str(a): round(1 - N.cdf(3 - s * math.sqrt(a)), 2) for a in (2.4, 6.3, 10.75, 16)} for s in (.5, 1., 1.5, 2., 3.)},
     vrai_si_positif={f"{int(p * 100)} %": {str(s): round(vrai(p, .5, s), 2) for s in (1.65, 2., 2.5, 3., 3.7)} for p in (.01, .02, .05, .08)})
json.dump(dict(lignes=L, tables=T), open(f"{P}/quantlab/hypotheses/puissance.json", "w"), ensure_ascii=False, indent=1)
for r in L: print(json.dumps(r, ensure_ascii=False))
print(json.dumps(T, ensure_ascii=False))
