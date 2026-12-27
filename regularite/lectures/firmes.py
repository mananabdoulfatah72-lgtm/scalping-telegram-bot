"""Les regles des firmes a la taille rapide : candidates a 400 $ de risque fixe, strategies existantes a 1 et 2 MNQ. Memes seances et memes tirages que profils.py ; 30 jours civils = 21 seances.
`python lectures/firmes.py candidates` puis `... existant`. Lecture seulement : aucun critere n'en depend. Les regles des firmes viennent des notes du projet."""
import chemins
import json, os, sys
import numpy as np
REG = os.environ["REG"]; SORTIE = REG + "/resultats/firmes_rapide.json"; N, LONG = 10_000, 504
def ecrire(O): x = json.load(open(SORTIE)) if os.path.exists(SORTIE) else {}; x |= O; json.dump(x, open(SORTIE, "w"), ensure_ascii=False, indent=1); [print(f"{n:42s} {g:36s} 3 mois {v['reussi_63']:.1%}  total {v['reussi']:.1%}  perdu {v['perdu']:.1%}  delai {v['delai_median']:.0f}", flush=True) for n, d in O.items() for g, v in d.items()]
def suites(Cp, k, duree): return k[Cp.blocs(1, N, 21 if duree else LONG, len(k), 20.0)]


if sys.argv[1] == "candidates":
    os.chdir(REG); sys.path.insert(0, REG)
    import gele, challenge as Cp
    D, X, Y, an, P, GS, K, z = gele.charger(controle=False); i = np.flatnonzero(X.ok & (an >= 2014)); zero = np.zeros(len(i), np.int64); un = np.zeros((1, 1), np.int16)
    for n in K: J = Cp.Jeu([Cp.chemins(D, K[n].marche_avant(400, detail=True)[1], i, 1000.0)]); ecrire({f"{n}, 400 $ fixe": {g: Cp.resume(J.simuler(suites(Cp, np.arange(len(i)), r[7]), g, un, zero)) for g, r in Cp.REGLES.items()}})
else:
    sys.path.insert(0, os.environ["AUD"]); os.chdir(os.environ["AUD"])
    from base import *
    sys.modules.pop("prix", None); sys.path.insert(0, REG); import challenge as Cp, prix as PR, familles as Fa
    D = PR.lire(); assert (D.J == J).all(); X = Fa.contexte(D.NQ, D.court); an = np.array([int(j[:4]) for j in J]); i = np.flatnonzero(X.ok & (an >= 2014)); t, inv = A.supertrend(S); w = lambda v: None if v > 1e11 else v
    regle = lambda r: G.avec(challenge=dict(objectif=r[0], perte_max=r[1], plancher="latent" if r[2] else "soir", blocage=r[3], limite_jour=w(r[4]), jours_min=int(r[5]), regularite=w(r[6]))); L = {}
    for m in (1, 2): L |= {f"Zone + Q1, Supertrend en secours, {m} MNQ": jeu("Zone + Q1, Supertrend en secours", n=m), f"Zone + C2 + Q1, {m} MNQ": jeu("Zone + C2 + Q1", n=m)}
    L |= {"Zone + Q1, C inverse en secours, 1 MNQ": jeu("Zone + Q1, C inverse en secours"), "Supertrend 10-3, 1 MNQ": F.Jeu(A.journees(S, t, limite=1000.0)), "C inverse, 1 MNQ": F.Jeu(A.journees(S, t[inv], limite=1000.0))}
    for n, j in L.items(): ecrire({n: {g: {k: v for k, v in Cp.resume(np.where(np.arange(16) == 0, r_[:, :1], r_)).items()} for g, r in Cp.REGLES.items() for r_ in [F.simuler(j, suites(Cp, i, r[7]), regle(r), seances_max=21 if r[7] else 0)]}})
