"""Deroule complet sur des donnees inventees : les deux etapes et le verdict."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import etapes as E
P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parametres.json"))); dossier = sys.argv[1]; P["compte"].update(annees=2000, sens_au_hasard=60)          # moins de tirages : on verifie le chemin, pas la precision
t = time.time(); d = E.decouverte(dossier, P); t1 = time.time(); v = E.validation(dossier, P); print("duree", round(t1 - t), "+", round(time.time() - t1), "s"); V = E.juger(d, v, P); json.dump(dict(decouverte=d, validation=v, verdict=V), open(sys.argv[2], "w"), ensure_ascii=False, indent=1, default=float)
f = lambda r: f"{r['moyenne']:+.3f} (t {r['t_retenu']:+.2f}) [{r['bas']:+.3f} ; {r['haut']:+.3f}]"
for n, x in (("decouverte", d), ("validation", v)):
    q = x["principal"]; print(n, "| purges", q["purges"], "heures", q["heures"], "| frais equivalents", round(q["frais_equivalents"], 3))
    for s in E.SENS: r = q[s]; print("   ", s, f(r), "| contre ordinaires", round(r["controle"]["difference"], 3), "t", round(r["controle"]["t_retenu"], 2), "| hasard aussi bon", round(r["hasard"]["part_au_moins_aussi_bonne"], 3))
m = v["micro"]; print("micro : trades", m["trades"], *[f"| {s} brut {f(m[s]['brut'])} net {f(m[s]['net'])}" for s in E.SENS]); print("vrai futures", v["vrai_futures"]["futures"]["n"], v["vrai_futures"]["futures"]["retour_brut"], v["vrai_futures"]["comptant_memes_heures"]["retour_brut"]); print("indices", {k: (x["fonds"]["n"], x["futures"]["n"]) for k, x in v["indices"].items()})
for k, x in v["voisins"].items(): print("   ", k, x["episodes"], x["heures"], round(x["retour_brut"], 3), round(x["t"], 2))
for s, x in V.items(): print(s, "->", x["issue"], "| manque :", [k for b in ("preuve", "solidite", "contrat") for k, y in x[b].items() if not y])
for r, x in v["compte"].items(): print("compte", r, {s: {o: (round(z["reussite_par_tentative"], 3), round(z["roi"], 2)) for o, z in y["offres"].items()} for s, y in x.items()})
