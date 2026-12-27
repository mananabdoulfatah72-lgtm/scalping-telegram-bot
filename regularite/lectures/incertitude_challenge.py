"""Marge d'incertitude des taux de reussite (regle de reference, 2014-2026). `python lectures/incertitude_challenge.py candidates` puis `... existant`.
Double tirage : on retire une histoire entiere par blocs de 20 seances, puis 1 000 challenges dans cette histoire ; 400 histoires. Le bruit des 1 000 challenges est retire de l'ecart. Lecture seulement : aucun critere n'en depend."""
import chemins
import json, os, sys
import numpy as np
B, N, LONG = 400, 1000, 504; REG = os.environ["REG"]; SORTIE = REG + "/resultats/incertitude_challenge.json"


def marges(simuler, k, reussi, perdu, blocs):
    R = np.zeros((B, 4)); n = len(k)
    for b in range(B):
        h = k[blocs(5000 + b, 1, n, n, 20.0)[0]]; r = simuler(h[blocs(90_000 + b, N, LONG, n, 20.0)]); ok = r[:, 0] == reussi; R[b] = (ok & (r[:, 1] <= 63)).mean(), (ok & (r[:, 1] <= 126)).mean(), ok.mean(), (r[:, 0] == perdu).mean()
    m = R.mean(0); e = np.sqrt(np.maximum(R.var(0) - m * (1 - m) / N, 0)) / R.std(0); Z = m + (R - m) * e; return {c: dict(moyenne=float(m[j]), bas=float(np.quantile(Z[:, j], .025)), haut=float(np.quantile(Z[:, j], .975))) for j, c in enumerate(("reussi_63", "reussi_126", "reussi", "perdu"))}


def ecrire(O): x = json.load(open(SORTIE)) if os.path.exists(SORTIE) else {}; x |= O; json.dump(x, open(SORTIE, "w"), ensure_ascii=False, indent=1); [print(f"{n:42s} " + "  ".join(f"{c} {v['moyenne']:.1%} [{v['bas']:.1%} ; {v['haut']:.1%}]" for c, v in d.items()), flush=True) for n, d in O.items()]


if sys.argv[1] == "candidates":
    os.chdir(REG); sys.path.insert(0, REG)
    import gele, challenge as Cp, taille as Ta, profils as Pf
    D, X, Y, an, P, GS, K, z = gele.charger(controle=False); i = np.flatnonzero(X.ok & (an >= 2014)); dates = np.zeros(len(i), np.int64); d = Ta.PROFILS["Agressif"]; pol = Pf.table_risque("Agressif", "Référence")
    for n in K:
        c = {r: K[n].marche_avant(r, detail=True)[1] for r in Pf.NIV}; J = Cp.Jeu([Cp.chemins(D, c[r], i, d["stop"]) for r in Pf.NIV])
        for nom, p in ((f"{n}, Agressif", pol), (f"{n}, 400 $ fixe", np.full((1, 1), Pf.NIV.index(400), np.int16))):
            if len(sys.argv) < 3 or nom.endswith(sys.argv[2]): ecrire({nom: marges(lambda s: J.simuler(s, "Référence", p, dates), np.arange(len(i)), Cp.REUSSI, Cp.PERDU, Cp.blocs)})
else:
    sys.path.insert(0, os.environ["AUD"]); os.chdir(os.environ["AUD"])
    from base import *
    sys.modules.pop("prix", None); sys.path.insert(0, REG); import challenge as Cp, prix as PR, familles as Fa
    D = PR.lire(); assert (D.J == J).all(); X = Fa.contexte(D.NQ, D.court); an = np.array([int(j[:4]) for j in J]); i = np.flatnonzero(X.ok & (an >= 2014)); t, inv = A.supertrend(S)
    for n, j in (("Zone + Q1, Supertrend en secours, 1 MNQ", lambda: jeu("Zone + Q1, Supertrend en secours")), ("Zone + C2 + Q1, 1 MNQ", lambda: jeu("Zone + C2 + Q1")), ("Zone + Q1, C inverse en secours, 1 MNQ", lambda: jeu("Zone + Q1, C inverse en secours")), ("Supertrend 10-3, 1 MNQ", lambda: F.Jeu(A.journees(S, t, limite=1000.0))), ("C inverse, 1 MNQ", lambda: F.Jeu(A.journees(S, t[inv], limite=1000.0)))): q = j(); ecrire({n: marges(lambda s: F.simuler(q, s, G), i, F.REUSSI, F.PERDU, Cp.blocs)})
