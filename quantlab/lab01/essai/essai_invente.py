"""Le test complet, du fichier de prix au verdict, sur un dossier de prix inventes."""
import json, os, sys, time
import etapes
if __name__ == "__main__":
    nom = sys.argv[1]; P = json.load(open("parametres.json")); P["compte"]["sens_au_hasard"] = 60; P["compte"]["annees"] = 4000; P["hasard"]["tirages"] = 500; dossier = os.path.join(os.environ["INVENTES"], nom); t = time.time()          # tirages reduits : c'est un controle de fonctionnement
    d = etapes.decouverte(dossier, P); t1 = time.time() - t; v = etapes.validation(dossier, P); r = etapes.juger(d, v, P); json.dump(dict(decouverte=d, validation=v, verdict=r), open(f"{dossier}/resultat.json", "w"), indent=1, ensure_ascii=False)
    print(f"== {nom} : decouverte {t1:.0f} s, tout {time.time() - t:.0f} s")
    for s in r:
        a, b = d["cotations"][s], v["futures"][s]; print(f"{s:12} -> {r[s]['issue']:22} | cotations {a['net']['seances']} seances, brut {a['brut']['moyenne']:+.4f} t {a['brut']['t_retenu']:+.2f}, net t {a['net']['t_retenu']:+.2f} | futures {b['net']['seances']}, brut {b['brut']['moyenne']:+.4f} t {b['brut']['t_retenu']:+.2f}, net t {b['net']['t_retenu']:+.2f}, hasard {b['hasard']['part_au_moins_aussi_bonne']:.3f} | micros net t {v['micros'][s]['net']['t_retenu']:+.2f}")
        print("      non remplies :", [k for x in ("preuve", "solidite") for k, y in r[s][x].items() if not y], "| rejets :", [k for k, y in r[s]["rejet"].items() if y])
    for k, x in v["indices"].items(): print(f"   {k:45} retour brut t {x['retour']['brut']['t_retenu']:+.2f}")
    print("   voisins (t brut retour) :", {k: round(x["t_brut_retour"], 2) for k, x in v["voisins"].items()}); print("   contributions :", {k: (x["jambes"], round(x["brut_retour_par_jambe"], 3)) for k, x in v["futures"]["contributions"].items()})
    c = v["compte"]["300"]["retour"]; print("   compte 300 $ :", {k: round(c["dollars"][k], 2) for k in ("seances", "moyenne", "ecart_type", "facteur_profit", "gagnantes", "pire_recul")}, {o: {k: round(x[k], 3) for k in ("departs", "reussite_departs", "suite_reussies", "suite_echouees", "reussite_par_tentative", "annee_avec_retrait", "net_an", "roi")} for o, x in c["offres"].items()})
