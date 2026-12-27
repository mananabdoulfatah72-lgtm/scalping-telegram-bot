"""Le meme challenge, joue sans aucun avantage : chaque seance garde ses mouvements et sa taille, mais son sens est tire a pile ou face (le gain devient une perte, ou l'inverse). L'arret du jour a 1 000 $ est applique apres le tirage. Regle de reference, 2014-2026.
`python lectures/hasard_challenge.py candidates` puis `... existant`. Lecture seulement : aucun critere n'en depend."""
import chemins
import json, os, sys
import numpy as np
from numba import njit, prange
R, N, LONG, STOP = 60, 1000, 504, 1000.0; REG = os.environ["REG"]; SORTIE = REG + "/resultats/hasard_challenge.json"


@njit(cache=True, parallel=True)
def _retourner(LO, HI, G, LO0, HI0, G0, sens, stop, gliss):
    """Seances retournees selon `sens`, puis arretees au premier passage sous -stop. LO0, HI0, G0 : les memes sans frais. Seul le mouvement change de signe ; les frais restent payes."""
    S, K = LO.shape; lo = np.empty_like(LO); hi = np.empty_like(HI); g = np.empty(S)
    for s in prange(S):
        x = G[s] if sens[s] > 0 else G[s] - 2 * G0[s]; coupe = False
        for k in range(K):
            if coupe: lo[s, k] = hi[s, k] = x; continue
            a, b = (LO[s, k], HI[s, k]) if sens[s] > 0 else (HI[s, k] - 2 * HI0[s, k], LO[s, k] - 2 * LO0[s, k])
            if a <= -stop: x = -stop - gliss; a = -stop; coupe = True
            lo[s, k] = a; hi[s, k] = b
        g[s] = x
    return lo, hi, g


def mesurer(L, simuler, k, reussi, perdu, blocs):
    """L : niveaux (LO, HI, G, NT, puis LO, HI, G sans frais) sans arret du jour. simuler(niveaux, tirages) rend les issues. Le meme sens sert a tous les niveaux."""
    f = lambda x: [float(((x[:, 0] == reussi) & (x[:, 1] <= 63)).mean()), float((x[:, 0] == reussi).mean()), float((x[:, 0] == perdu).mean())]; g = np.random.default_rng(77); S = len(L[0][2]); T = lambda sens: [(*_retourner(a, b, c, a0, b0, c0, sens, STOP, 2.0), n) for a, b, c, n, a0, b0, c0 in L]
    vrai = f(simuler(T(np.ones(S, np.int64)), k[blocs(1, 10_000, LONG, len(k), 20.0)])); H = np.array([f(simuler(T(np.where(g.random(S) < .5, 1, -1)), k[blocs(700 + r, N, LONG, len(k), 20.0)])) for r in range(R)])
    return dict(vrai=dict(zip(("reussi_63", "reussi", "perdu"), vrai)), hasard=dict(zip(("reussi_63", "reussi", "perdu"), H.mean(0).tolist())), hasard_haut=dict(zip(("reussi_63", "reussi", "perdu"), np.quantile(H, .975, axis=0).tolist())))


def ecrire(O): x = json.load(open(SORTIE)) if os.path.exists(SORTIE) else {}; x |= O; json.dump(x, open(SORTIE, "w"), ensure_ascii=False, indent=1); [print(f"{n:42s} vrai " + " / ".join(f"{v:.1%}" for v in d["vrai"].values()) + "   hasard " + " / ".join(f"{v:.1%}" for v in d["hasard"].values()), flush=True) for n, d in O.items()]


f32 = lambda x: np.ascontiguousarray(x, np.float32)
if sys.argv[1] == "candidates":
    os.chdir(REG); sys.path.insert(0, REG)
    import gele, challenge as Cp, profils as Pf
    D, X, Y, an, P, GS, K, z = gele.charger(controle=False); i = np.flatnonzero(X.ok & (an >= 2014)); dates = np.zeros(len(i), np.int64); pa = Pf.table_risque("Agressif", "Référence"); fixe = np.full((1, 1), 0, np.int16)
    for n in K:
        C = {r: [Cp.chemins(D, d, i, frais=f) for f in (1.0, 0.0)] for r in Pf.NIV for d in [K[n].marche_avant(r, detail=True)[1]]}; C = {r: (f32(v[0]), f32(v[1]), v[2], v[3], f32(w[0]), f32(w[1]), w[2]) for r, (v, w) in C.items()}
        ecrire({f"{n}, Agressif": mesurer([C[r] for r in Pf.NIV], lambda L, s: Cp.Jeu(L).simuler(s, "Référence", pa, dates), np.arange(len(i)), Cp.REUSSI, Cp.PERDU, Cp.blocs), f"{n}, 400 $ fixe": mesurer([C[400]], lambda L, s: Cp.Jeu(L).simuler(s, "Référence", fixe, dates), np.arange(len(i)), Cp.REUSSI, Cp.PERDU, Cp.blocs)})
else:
    sys.path.insert(0, os.environ["AUD"]); os.chdir(os.environ["AUD"])
    from base import *
    sys.modules.pop("prix", None); sys.path.insert(0, REG); import challenge as Cp, prix as PR, familles as Fa
    D = PR.lire(); assert (D.J == J).all(); X = Fa.contexte(D.NQ, D.court); an = np.array([int(j[:4]) for j in J]); i = np.flatnonzero(X.ok & (an >= 2014)); t, inv = A.supertrend(S); q, z2 = A.zone(S, q1=True), A.zone(S, q1=True, c2=True); s1 = t; ci = t[inv]
    for nom, series, sec, n in (("Zone + Q1, Supertrend en secours, 1 MNQ", ((q,), (q, s1)), 2, 1), ("Zone + Q1, Supertrend en secours, 2 MNQ", ((q,), (q, s1)), 2, 2), ("Zone + Q1, C inverse en secours, 1 MNQ", ((q,), (q, ci)), 2, 1), ("Zone + C2 + Q1, 1 MNQ", ((z2,),), 0, 1), ("Zone + C2 + Q1, 2 MNQ", ((z2,),), 0, 2), ("Supertrend 10-3, 1 MNQ", ((s1,),), 0, 1), ("C inverse, 1 MNQ", ((ci,),), 0, 1)):
        L = [(*A.journees(S, *x, n=n, limite=1e12)[:4], *A.journees(S, *x, n=n, limite=1e12, frais=0.0)[:3]) for x in series]; ecrire({nom: mesurer(L, lambda L, s, sec=sec: F.simuler(F.Jeu(*L, secours=sec), s, G), i, F.REUSSI, F.PERDU, Cp.blocs)})
