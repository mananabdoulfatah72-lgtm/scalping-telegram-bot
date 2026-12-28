"""LAB-02, assemblage : de chaque fichier fige a la liste des episodes. Memes fonctions pour les prix inventes et pour les vrais prix : seul le dossier change."""
import os
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
import gains as G, lecture as L, signaux as S
ATTENTES = (5, 10, 20, 30)


def _charger(a):
    dossier, s, fin = a; pos, controle = L.positions(dossier, s); per = L.bougies(dossier, "perpetuel", s); com = L.bougies(dossier, "comptant", s)
    if fin is not None: pos, per, com = pos.loc[:fin], per.loc[:fin], com.loc[:fin]          # une etape ne voit jamais les prix de la suivante
    T = S.horaire(pos, per); return s, dict(T=T, comptant=G.grille(com, T.index, ATTENTES), perpetuel=G.grille(per, T.index, ATTENTES), controle=controle)


def charger(dossier, P, fin=None):
    """Toutes les cryptomonnaies de la liste. `fin` : rien n'est garde apres cette heure."""
    with ProcessPoolExecutor(4) as ex: return dict(ex.map(_charger, [(dossier, s, fin) for s in P["univers"]]))


def tout(F, P, prix="comptant"):
    """Episodes de chaque cryptomonnaie, et mouvements normalises de toutes les heures (pour le calendrier decale). Rend (episodes, mouvements, episodes ecartes faute de prix)."""
    E, N, manque = [], {}, {}
    for s, f in F.items():
        M = S.mesures(f["T"], P); a, b = S.evenements(S.chocs(M, P), P); g = G.mouvement(f[prix], P); v = G.volatilite(f[prix], P); e, manque[s] = G.episodes(s, M["r"], a, b, g, v); E.append(e); N[s] = g / v
    return pd.concat(E, ignore_index=True), pd.DataFrame(N), manque


def jours(P, *noms): return pd.date_range(P["periodes"][noms[0]][0], P["periodes"][noms[-1]][1], freq="D")


def periode(E, nom, P): a, b = P["periodes"][nom]; return E[(E["h"] >= a) & (E["h"] <= pd.Timestamp(b + " 23:00"))]


def compter(F, P):
    """Nombre d'episodes, d'heures et de jours par periode, sans lire un seul prix d'apres : a comparer aux nombres annonces avant le moindre gain."""
    out = {}; tous = {s: S.evenements(S.chocs(S.mesures(f["T"], P), P), P) for s, f in F.items()}
    for nom in ("decouverte", "validation"):
        a, b = pd.Timestamp(P["periodes"][nom][0]), pd.Timestamp(P["periodes"][nom][1] + " 23:00"); out[nom] = {}
        for k, i in (("purges", 0), ("ordinaires", 1)): h = np.concatenate([e[i][(e[i] >= a) & (e[i] <= b)].to_numpy() for e in tous.values()]); u = pd.DatetimeIndex(np.unique(h)); out[nom][k] = dict(episodes=len(h), heures=len(u), jours=u.floor("D").nunique())
    return out
