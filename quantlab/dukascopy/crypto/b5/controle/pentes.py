"""Les pentes retrouvent-elles ce qui a ete cache ? Monde 1 : reaction seulement (avant E0). Monde 2 : derive seulement (apres E0). Monde 3 : rien. usage : pentes.py graine"""
import sys, numpy as np, monde as K, nuit as X, bilan as B
P = dict(K.P); P["statistique"] = dict(P["statistique"], tirages_pentes=200)
for nom, e, s in (("reaction 0,5", 0., .5), ("derive 0,3", .3, 0.), ("rien", 0., 0.)):
    rng = np.random.default_rng(int(sys.argv[1])); m = K.meteo(rng); c = K.cours(rng, m, effet=e, saut=s); D = X.charger(P, "decouverte", meteo=lambda z: m, cours=lambda z: c); N = X.Nuit(D, P); k = B.periode(D, *P["periodes"]["decouverte"]); r = B.reste(N, "0h", k, P); f = B.profil(N, "0h", k, P); h = r["habituels"]
    print(nom, "| fenetres", r["fenetres"], "| pentes", np.round(h["pente"], 3).tolist(), "| bas", np.round(h["bas"], 3).tolist(), "| haut", np.round(h["haut"], 3).tolist(), "| pb seance", round(r["points_de_base"]["pente"][-1], 1), "frais", {c: round(x, 1) for c, x in r["frais_pb"].items()}, "z moyen", round(r["z_moyen"], 2)); print("   profil :", {f["minutes"][i]: round(f["pente"][i], 3) for i in range(0, len(f["minutes"]), 12)}, "lisible", f["lisible"])
