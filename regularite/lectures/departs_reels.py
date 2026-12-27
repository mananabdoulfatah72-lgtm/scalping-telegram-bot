"""Un challenge commence a chaque seance de l'histoire, dans l'ordre reel : candidates a 400 $ de risque fixe, regle de reference, 2014-2026 et 2023-2026. Les strategies existantes ont deja ce calcul (existant_challenge.py). Lecture seulement."""
import chemins
import json, os, sys
import numpy as np
os.chdir(chemins.REG); sys.path.insert(0, str(chemins.REG)); import gele, challenge as Cp, profils as Pf
D, X, Y, an, P, GS, K, z = gele.charger(controle=False); i = np.flatnonzero(X.ok & (an >= 2014)); un = np.zeros((1, 1), np.int16); zero = np.zeros(len(i), np.int64); O = {}
for n in K:
    J = Cp.Jeu([Cp.chemins(D, K[n].marche_avant(400, detail=True)[1], i, 1000.0)]); O[n] = {}
    for p, a in (("2014-2026", 2014), ("2023-2026", 2023)): k = np.flatnonzero(an[i] >= a); q = Pf.reels(len(k)); O[n][p] = dict(Cp.resume(J.simuler(np.where(q >= 0, k[np.maximum(q, 0)], -1), "Référence", un, zero)), departs=len(k)); v = O[n][p]; print(f"{n}, 400 $ {p}: {v['departs']} departs, 3 mois {v['reussi_63']:.1%}  total {v['reussi']:.1%}  perdu {v['perdu']:.1%}  en cours {v['en_cours']:.1%}", flush=True)
json.dump(O, open("resultats/departs_reels.json", "w"), ensure_ascii=False, indent=1)
