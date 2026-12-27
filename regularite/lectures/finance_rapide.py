"""Le compte finance a la taille rapide : candidates a 400 $ de risque fixe, strategies existantes a 1 et 2 MNQ. Contrat Bulenox Master sans la fermeture pour inactivite, comme dans profils.py ; un an = 252 seances.
`python lectures/finance_rapide.py candidates` puis `... existant`. Lecture seulement : aucun critere n'en depend."""
import chemins
import json, os, sys
import numpy as np
from numba import njit, prange
REG = os.environ["REG"]; SORTIE = REG + "/resultats/finance_rapide.json"; N, LONG = 10_000, 504
sys.path.insert(0, REG); import challenge as Cp
F_ = tuple(float(v) for v in Cp.MASTER[:3] + (0,) + Cp.MASTER[4:])


@njit(cache=True, parallel=True)
def _finances(LO, HI, G, NT, seqs, F, secours):
    """Comme challenge._finance, mais la seconde serie joue apres `secours` seances sans trade."""
    perte, bloc, limite, inact, rj, rmin, rmax, reserve, reg, part, fin = F; r = np.zeros((len(seqs), 4))
    for i in prange(len(seqs)):
        seq = seqs[i]; solde = sommet = base = meilleur = recu = 0.0; vides = jours = nr = 0; r[i] = 0, len(seq), 0, 0
        for n in range(len(seq)):
            d = seq[n]; z = 1 if secours > 0 and vides >= secours else 0; fini = -1
            if NT[z, d] > 0:
                jours += 1; vides = 0; e, x, _ = Cp._seance(LO[z, d], HI[z, d], G[z, d], solde, sommet, perte, 0, bloc, limite, 1e15)
                if e == 1: fini = 1
                else:
                    solde += x; meilleur = max(meilleur, x); sommet = max(sommet, solde)
                    if solde <= min(sommet - perte, bloc): fini = 1
            else: vides += 1
            if fini < 0:
                dispo = min(solde - reserve, rmax)
                if jours >= rj and dispo >= rmin and meilleur <= reg * (solde - base):
                    solde -= dispo; base = solde; meilleur = 0.0; jours = 0; nr += 1; recu += part * dispo
                    if nr >= fin: fini = 5
            if fini >= 0: r[i, 0] = fini; r[i, 1] = n + 1; break
        r[i, 2] = nr; r[i, 3] = recu
    return r


def bilan(g): return {**{f"perdu_{h}": float(((g[:, 0] == 1) & (g[:, 1] <= h)).mean()) for h in (63, 126, 252)}, "trois_retraits": float((g[:, 0] == 5).mean()), "au_moins_un_retrait": float((g[:, 2] >= 1).mean()), "recu_moyen": float(g[:, 3].mean())}
def ecrire(O): x = json.load(open(SORTIE)) if os.path.exists(SORTIE) else {}; x |= O; json.dump(x, open(SORTIE, "w"), ensure_ascii=False, indent=1); [print(f"{n:42s} perdu 3 mois {v['perdu_63']:.1%}  6 mois {v['perdu_126']:.1%}  1 an {v['perdu_252']:.1%} | un retrait {v['au_moins_un_retrait']:.1%}  trois {v['trois_retraits']:.1%}  recu {v['recu_moyen']:.0f} $", flush=True) for n, v in O.items()]
f32 = lambda x: np.ascontiguousarray(x, np.float32)


if sys.argv[1] == "candidates":
    os.chdir(REG); import gele
    D, X, Y, an, P, GS, K, z = gele.charger(controle=False); i = np.flatnonzero(X.ok & (an >= 2014)); s = np.arange(len(i))[Cp.blocs(2, N, LONG, len(i), 20.0)]
    for n in K:
        J = Cp.Jeu([Cp.chemins(D, K[n].marche_avant(400, detail=True)[1], i, 1000.0)]); r = _finances(J.LO, J.HI, J.G, J.NT, s, F_, 0); u = Cp._finances(J.LO[0], J.HI[0], J.G[0], J.NT[0], s, F_); assert np.allclose(r, u), "les deux calculs du compte finance different"; ecrire({f"{n}, 400 $ fixe": bilan(r)})
else:
    sys.modules.pop("prix", None); sys.path.insert(0, os.environ["AUD"]); os.chdir(os.environ["AUD"])          # le moteur de l'audit a son propre prix.py
    from base import *
    sys.modules.pop("prix", None); sys.path.insert(0, REG); import prix as PR, familles as Fa
    D = PR.lire(); assert (D.J == J).all(); X = Fa.contexte(D.NQ, D.court); an = np.array([int(j[:4]) for j in J]); i = np.flatnonzero(X.ok & (an >= 2014)); s = i[Cp.blocs(2, N, LONG, len(i), 20.0)]; t, inv = A.supertrend(S); L = {}
    for m in (1, 2): L |= {f"Zone + Q1, Supertrend en secours, {m} MNQ": jeu("Zone + Q1, Supertrend en secours", n=m), f"Zone + C2 + Q1, {m} MNQ": jeu("Zone + C2 + Q1", n=m)}
    L |= {"Zone + Q1, C inverse en secours, 1 MNQ": jeu("Zone + Q1, C inverse en secours"), "Supertrend 10-3, 1 MNQ": F.Jeu(A.journees(S, t, limite=1000.0)), "C inverse, 1 MNQ": F.Jeu(A.journees(S, t[inv], limite=1000.0))}
    for n, j in L.items(): ecrire({n: bilan(_finances(f32(j.LO), f32(j.HI), j.G, j.NT, s, F_, j.secours))})
