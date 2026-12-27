"""Toute la chaine, du prix aux gains des candidates. La meme fonction sert aux vrais prix et aux jumeaux de bruit."""
import numpy as np
import prix, familles as Fa, moteur as M, modele as Mo, modele2 as M2, mesures as Me, candidates as Po
AVENANT = {"K5": ("M2",)}; NOMS = {**Po.CANDIDATES, **AVENANT}; PERIODES = {"2014-2018": (2014, 2018), "2019-2022": (2019, 2022), "2023-2026": (2023, 2026)}


def sources(D, fin):
    """Contextes, positions et variantes de chaque source, sans rien calculer apres l'annee `fin` pour les modeles."""
    X, Y = Fa.contexte(D.NQ, D.court), Fa.contexte(D.ES, D.court); an = np.array([int(j[:4]) for j in D.J]); P, G = {}, {}
    for c in Fa.NOMS:
        if c != "M": P[c], G[c] = M.famille(c, D, X, Y)
    P["M"] = Mo.positions(X, Mo.previsions(D, X, Y, fin)); Z = M2.previsions(an, X, Y, M2.mesures(D, X, P), M2.mesures(D, Y), fin); P["M2"] = M2.positions(X, Z); P, GS = Po.preparer(D, X, P); return X, Y, an, P, G, GS, Z


def candidates(D, X, Y, P, GS, fin, noms=NOMS): return {n: Po.Candidate(n, D, X, Y, P, GS, fin, sources=NOMS[n]) for n in noms}


def lignes(g, J, an, i, periodes=PERIODES):
    """Resume par periode, sans jamais sortir de la periode demandee."""
    return {p: Me.resume(g[i & (an >= a) & (an <= b)], J[i & (an >= a) & (an <= b)]) for p, (a, b) in periodes.items()}
