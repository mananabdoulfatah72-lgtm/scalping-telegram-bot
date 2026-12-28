"""Resultats definitifs du modele economique. Gains THEORIQUES, aucun prix reel.
Une seule methode par offre, fixee d'avance : la meilleure trouvee pour un Sharpe net de 1 parmi les methodes qui risquent au plus PLAFOND de la perte maximale par trade (ou un contrat). Elle sert ensuite pour tous les avantages.
Deux lectures des regles : « lues » (regle inconnue = absente, donc favorable) et « severe » (un seul retrait par compte finance, ce qui borne l'effet des regles inconnues).
Hasard = 50 % (ou 33,3 %) de trades gagnants, frais payes."""
import dataclasses, json, os
from grille import *
P = os.environ["P"]; L = [json.loads(l) for l in open(f"{P}/quantlab/roi/recherche_s1.jsonl")]; assert {r["offre"] for r in L} == set(OFFRES)
N, PLAFOND = 40000, .15; R = []
def part(r, q): o = OFFRES[r["offre"]]["regles"]; return r["contrats_" + q] * STOP / (o.perte if q == "eval" else o.f_perte)
def permis(r): return all(part(r, q) <= PLAFOND + 1e-9 or r["contrats_" + q] == 1 for q in ("eval", "finance"))
for cle, d in OFFRES.items():
    b = max((r for r in L if r["offre"] == cle and r["sharpe"] == 1. and permis(r)), key=lambda r: r["net"]); k, ne, nf = b["k"], b["contrats_eval"], b["contrats_finance"]
    for lecture in ("lues", "severe"):
        o = d["regles"] if lecture == "lues" else dataclasses.replace(d["regles"], f_nombre_max=1.)
        for i, s in enumerate(("hasard",) + AVANTAGES):
            m = Methode(k, chance_neutre(k) if s == "hasard" else chance_pour(s, k), FRAIS, 1, ne * STOP / o.perte, nf * STOP / o.f_perte, GARDE)
            t = bilan(simuler(o, m, HORIZON, N, 8_000_000 + 100_000 * i), N); c = dict(premier_achat=o.prix, nouvelles_tentatives=o.prix_suivant * (t["tentatives"] - 1), activations=o.activation * t["reussites"])
            c["abonnements"] = t["cout"] - sum(c.values()); assert c["abonnements"] > -1e-6 * t["cout"], (cle, c)
            if o.mensuel == 0 and o.mensuel_finance == 0: assert abs(c["abonnements"]) < 1e-6 * t["cout"], (cle, c)
            R.append(dict(offre=cle, lecture=lecture, avantage=s, sharpe_net=round(sharpe(m), 3), chance=round(m.chance, 4), k=k, risque_eval=ne * STOP, risque_finance=nf * STOP, **c, **t))
with open(f"{P}/quantlab/roi/final.jsonl", "w") as h:
    for r in R: h.write(json.dumps(r) + "\n")
g = {(r["offre"], r["lecture"], r["avantage"]): r for r in R}
def nul(c, l):
    """Sharpe net ou le gain net moyen passe par zero (interpolation) ; None si deja positif au hasard"""
    X = [(g[c, l, a]["sharpe_net"], g[c, l, a]["net"]) for a in ("hasard",) + AVANTAGES]
    if X[0][1] >= 0: return None
    for (a, y), (b, z) in zip(X, X[1:]):
        if y < 0 <= z: return a + (b - a) * -y / (z - y)
    return 9.
for l in ("lues", "severe"):
    print("\nregles", l); print(f"{'offre':44}{'risque':>9} k{'hasard':>8}" + "".join(f"{'S' + str(s):>8}" for s in AVANTAGES) + f"{'zero a':>8} | S1 : cout, retrait>=1, annee +, mediane, p10, p90, 1er retrait ; hasard : retrait>=1, annee +")
    for c in sorted(OFFRES, key=lambda c: -g[c, "lues", 1.]["net"]):
        r, h = g[c, l, 1.], g[c, l, "hasard"]; z = nul(c, l)
        print(f"{c:44}{r['risque_eval']:>4.0f}/{r['risque_finance']:<4.0f} {r['k']}{h['net']:>+8.0f}" + "".join(f"{g[c, l, s]['net']:>+8.0f}" for s in AVANTAGES) + f"{'hasard' if z is None else f'{z:.2f}':>8} | {r['cout']:5.0f} {r['un_retrait']:4.0%} {r['annee_gagnante']:4.0%} {r['net_median']:+6.0f} {r['net_p10']:+6.0f} {r['net_p90']:+6.0f} {r['premier_retrait'] or 0:4.0f} ; {h['un_retrait']:4.0%} {h['annee_gagnante']:4.0%}")
