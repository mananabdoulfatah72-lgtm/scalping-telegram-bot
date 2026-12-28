"""Challenge simule : Bulenox 50K Qualification, option 2 (perte suivie le soir, limite du jour), regles relevees le 28 decembre 2026 sur bulenox.com. Ce fichier n'ouvre aucune donnee.
Une « histoire » est une suite de seances. Les tentatives s'y jouent l'une apres l'autre : un compte neuf part a la seance qui suit la fin du precedent. Aucune seance ne sert deux fois dans une histoire.
Quand Bulenox ne tranche pas, la lecture la plus severe est prise : plancher controle en seance, jamais bloque, et pire prix de la minute.
Unites : dollars, comptes depuis le solde de depart (0 = 50 000 $). LO, HI : pire et meilleure valeur du jour a chaque minute, position ouverte et frais compris ; G : gain du soir ; NT : 0 si aucun trade."""
import numpy as np
from numba import njit, prange
import challenge as Cp
OBJECTIF, PERTE, LIMITE, MARGE = 3000.0, 2500.0, 1100.0, 50.0          # $ ; MARGE : la position est fermee en seance a +3 050 $
JOURS, SEANCES_30J, SEANCES_MAX, BLOC = 30, 20, 504, 20          # jours civils (jour d'activation compris) ; leur equivalent quand l'ordre est melange : 20,8 et 20,6 seances jouables en moyenne, 20 pour ne jamais avantager ; plafond sans delai ; taille des blocs
FINI, ECHOUE, REUSSI, DEHORS = 0, 1, 2, 3          # FINI : plus de seances, tentative inachevee ; DEHORS : hors delai
ISSUES = {FINI: "inachevée", ECHOUE: "échouée", REUSSI: "réussie", DEHORS: "hors délai"}
VERSIONS = {"officielle": (True, False), "sans délai": (False, False), "plancher lu le soir seulement": (True, True)}          # nom : (delai de 30 jours, controle du plancher le soir seulement)
INFINI, TENTATIVES_MAX = 1e15, 400          # TENTATIVES_MAX : place reservee par histoire, bien au-dela du besoin (moins de 200 pour 2 674 seances) ; `lire` compte les histoires qui la rempliraient


@njit(cache=True)
def _seance(lo, hi, g, solde, plancher, cible):
    """Une seance avec position, minute par minute. Dans une meme minute, le pire est suppose venir d'abord : plancher, puis limite du jour, puis objectif. Une position coupee sort au pire prix de la minute. Rend (1 si le plancher est touche, gain du jour)."""
    for k in range(len(lo)):
        if solde + lo[k] <= plancher: return 1, float(lo[k])
        if lo[k] <= -LIMITE: return 0, float(lo[k])
        if solde + hi[k] >= cible: return 0, cible - solde
    return 0, g


@njit(cache=True)
def _tentative(LO, HI, G, NT, MN, MX, seq, jours, i, delai, plafond, soir):
    """Un compte neuf part a la position i. Rend (issue, seances utilisees, solde)."""
    solde = sommet = 0.0; n = 0          # sommet : plus haut solde du SOIR ; il ne bouge jamais en seance
    while i + n < len(seq):
        if n >= plafond or (delai > 0 and jours[i + n] - jours[i] >= delai): return DEHORS, n, solde
        d = seq[i + n]; n += 1
        if NT[d] == 0: continue
        seuil = -INFINI if soir else sommet - PERTE; cible = OBJECTIF + MARGE
        if solde + MN[d] > seuil and solde + MX[d] < cible and MN[d] > -LIMITE: x = G[d]
        else:
            e, x = _seance(LO[d], HI[d], G[d], solde, seuil, cible)
            if e == 1: return ECHOUE, n, solde + x
        solde += x; sommet = max(sommet, solde)
        if solde <= sommet - PERTE: return ECHOUE, n, solde
        if solde >= OBJECTIF: return REUSSI, n, solde
    return (DEHORS if n >= plafond else FINI), n, solde


@njit(cache=True, parallel=True)
def _chaines(LO, HI, G, NT, MN, MX, seqs, jours, delai, plafond, soir, kmax):
    r = np.full((len(seqs), kmax, 4), -1.0)
    for i in prange(len(seqs)):
        p = 0
        for k in range(kmax):
            if p >= seqs.shape[1]: break
            u, n, s = _tentative(LO, HI, G, NT, MN, MX, seqs[i], jours, p, delai, plafond, soir); r[i, k, 0] = u; r[i, k, 1] = n; r[i, k, 2] = s; r[i, k, 3] = p; p += n
    return r


def jouer(niv, seqs, jours, delai, plafond, soir, kmax):
    """niv = (LO, HI, G, NT). Rend, par histoire et par tentative : issue (-1 : aucune), seances, solde, position de depart."""
    LO, HI, G, NT = niv; return _chaines(LO, HI, G, NT, LO.min(1), HI.max(1), seqs, jours, delai, plafond, soir, kmax)


def reelles(niv, dates, version):
    """L'histoire vraie, dans l'ordre vrai, de la premiere a la derniere seance. dates : jours civils (entiers)."""
    avec, soir = VERSIONS[version]; n = len(dates); r = jouer(niv, np.arange(n)[None], dates, JOURS if avec else 0, SEANCES_MAX, soir, n)[0]
    return [dict(debut=int(p), fin=int(p + k - 1), seances=int(k), issue=ISSUES[int(u)], solde=float(s)) for u, k, s, p in r if u >= 0]


def ordres(n, nombre, rng):
    """`nombre` ordres possibles de la meme periode : blocs de 20 seances consecutives, melanges. Chaque seance y sert une fois, et une seule."""
    r = np.empty((nombre, n), np.int64); a = np.arange(n)
    for i in range(nombre): L = np.split(a, np.arange(rng.integers(1, BLOC + 1), n, BLOC)); r[i] = np.concatenate([L[j] for j in rng.permutation(len(L))])
    return r


APRES = (1, 2, 3, 5, 10)
def lire(r, n, plafond):
    """r : sortie de jouer ; n : seances par histoire. On ne compte que les tentatives parties assez tot pour aller au bout (`plafond` seances devant elles) : la fin des donnees ne choisit donc pas lesquelles comptent.
    taux : reussites / tentatives comptees, toutes histoires confondues. apres[k] : part des histoires avec au moins une reussite dans les k premieres tentatives. Une histoire trop courte pour k tentatives, sans reussite, compte comme un echec ; None si plus de 5 % sont trop courtes."""
    u, p = r[:, :, 0], r[:, :, 3]; T = (p >= 0) & (p <= n - plafond); assert (u[T] > 0).all(); ok = (u == REUSSI) & T; d = dict(tentatives=int(T.sum()), taux=float(ok.sum() / T.sum()), echouees=float(((u == ECHOUE) & T).sum() / T.sum()), hors_delai=float(((u == DEHORS) & T).sum() / T.sum()), par_histoire=float(T.sum(1).mean()), seances_pour_reussir=float(np.median(r[:, :, 1][ok])) if ok.any() else None, histoires_coupees=int((u[:, -1] >= 0).sum()) if u.shape[1] < n else 0); d["apres"] = {}
    for k in APRES: v = ok[:, :k].any(1); assez = v | (T[:, :k].sum(1) == k); d["apres"][str(k)] = float(v.mean()) if u.shape[1] >= k and assez.mean() >= .95 else None
    return d


def _regles(version, n): avec, soir = VERSIONS[version]; m = SEANCES_30J if avec else SEANCES_MAX; assert n >= m, "periode trop courte"; return m, soir, min(n, TENTATIVES_MAX)
def melangees(niv, version, S):
    """Les memes seances dans d'autres ordres (S : sortie de `ordres`). None si la periode est plus courte qu'une tentative."""
    n = S.shape[1]
    if not VERSIONS[version][0] and n < SEANCES_MAX: return None
    m, soir, kmax = _regles(version, n); return lire(jouer(niv, S, np.arange(n), 0, m, soir, kmax), n, m)


def fourchette(niv, version, histoires, graine):
    """Incertitude du taux par tentative : histoires refaites en tirant des blocs AVEC remise (ce n'est pas un compte de tentatives). Centiles 5 et 95."""
    n = len(niv[2]); m, soir, kmax = _regles(version, n); r = jouer(niv, Cp.blocs(graine, histoires, n, n, float(BLOC)), np.arange(n), 0, m, soir, kmax); T = (r[:, :, 3] >= 0) & (r[:, :, 3] <= n - m); return [float(v) for v in np.quantile(((r[:, :, 0] == REUSSI) & T).sum(1) / T.sum(1), (.05, .95))]
