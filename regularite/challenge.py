"""Comptes simules minute par minute. Un compte lit, pour chaque niveau de risque, la valeur au pire et au mieux de chaque minute (16 heures de nuit puis 390 minutes) et le gain du soir. Le risque du jour vient d'une table (solde, plus haut) : une seule case pour un risque fixe."""
import numpy as np
from numba import njit, prange
import prix, moteur as M
EN_COURS, PERDU, REUSSI, EXPIRE = 0, 1, 2, 3; GRAND = 1e12
# objectif, perte, plancher (0 soir, 1 en direct), blocage, limite du jour (pause), jours minimums, regularite (part maximale de la meilleure journee), duree maximale en jours civils
REGLES = {"Référence": (3000., 2500., 0, 100., GRAND, 0, GRAND, 0), "Bulenox option 2": (3000., 2500., 0, 100., 1100., 0, GRAND, 30), "Bulenox option 1": (3000., 2500., 1, 100., GRAND, 0, GRAND, 30), "Apex Legacy": (3000., 2500., 1, 3000., GRAND, 7, GRAND, 0),
          "Compte à 2 000 $, régularité 50 %": (3000., 2000., 0, 0., GRAND, 0, .5, 0), "Compte à 2 000 $, régularité 40 %": (3000., 2000., 0, 0., GRAND, 0, .4, 0)}
MASTER = (2500., 0., 1100., 5, 10, 1000., 1500., 2600., .4, .9, 3)      # Bulenox Master : perte, blocage, limite du jour, inactivite, jours entre retraits, retrait minimum, maximum, reserve, regularite, part, dernier retrait


@njit(cache=True, parallel=True)
def _chemins(n, o, h, l, c, d, f, a, no, nh, nl, dq, fq, b, mo, mh, ml, de, fe, stop):
    """n : MNQ par minute ; a, b : MNQ et MES par heure de nuit. Le stop du jour est lu a la cloture d'une minute (ou d'une heure) ; tout est ferme a l'ouverture suivante."""
    S = len(n); LO = np.zeros((S, 406), np.float32); HI = np.zeros((S, 406), np.float32); G = np.zeros(S); NT = np.zeros(S, np.int64)
    for s in prange(S):
        e = 0.0; x = 0.0; y = 0.0; ferme = False; k_ = 0
        for k in range(16):
            u = 0.0 if ferme else a[s, k]; v = 0.0 if ferme else b[s, k]
            if u != x: e -= abs(u - x) * fq; x = u; k_ = 1
            if v != y: e -= abs(v - y) * fe; y = v; k_ = 1
            bas = haut = e; fin = e
            if x != 0:
                r = x * dq[s]; fin += r * (no[s, k + 1] - no[s, k]); bb, hh = (nl[s, k], nh[s, k]) if k < 15 else (min(no[s, k], no[s, k + 1]), max(no[s, k], no[s, k + 1])); p, q = r * (bb - no[s, k]), r * (hh - no[s, k]); bas += min(p, q); haut += max(p, q)
            if y != 0:
                r = y * de[s]; fin += r * (mo[s, k + 1] - mo[s, k]); bb, hh = (ml[s, k], mh[s, k]) if k < 15 else (min(mo[s, k], mo[s, k + 1]), max(mo[s, k], mo[s, k + 1])); p, q = r * (bb - mo[s, k]), r * (hh - mo[s, k]); bas += min(p, q); haut += max(p, q)
            LO[s, k] = bas; HI[s, k] = haut; e = fin
            if e <= -stop: ferme = True
        e -= abs(x) * fq + abs(y) * fe; x = 0.0; LO[s, 15] = min(LO[s, 15], e)
        for m in range(390):
            u = 0.0 if ferme else n[s, m]
            if u != x: e -= abs(u - x) * f; x = u; k_ = 1
            if x != 0:
                r = x * d[s]; p, q = r * (l[s, m] - o[s, m]), r * (h[s, m] - o[s, m]); LO[s, 16 + m] = e + min(p, q); HI[s, 16 + m] = e + max(p, q); z = o[s, m + 1] if m < 389 else c[s, 389]
                if not ferme and e + r * (c[s, m] - o[s, m]) <= -stop: ferme = True
                e += r * (z - o[s, m])
            else: LO[s, 16 + m] = HI[s, 16 + m] = e
        if x != 0: e -= abs(x) * f; LO[s, 405] = min(LO[s, 405], e)
        G[s] = e; NT[s] = k_
    return LO, HI, G, NT


def chemins(D, dt, i, stop=GRAND, frais=1.0):
    """dt : contrats entiers rendus par Candidate.marche_avant(detail=True) ; i : seances gardees."""
    q, e = D.NQ, D.ES; f = lambda m, A: np.where(m.nuit[i][:, None], A[i], 0.0); w = lambda m: np.where(m.nuit[i], prix.NOTIONNEL[m.nom] / np.where(m.nuit[i], m.no[i, 0], 1.0), 0.0); vide = np.zeros((len(i), 16), np.float32); a = dt["nuit"][i] if dt.get("nuit") is not None else vide; b = dt["nuit_es"][i] if dt.get("nuit_es") is not None else vide
    return _chemins(dt["jour"][i], q.o[i], q.h[i], q.l[i], q.c[i], M.dollars(q)[i], M.FRAIS["NQ"] * frais, np.where(q.nuit[i][:, None], a, 0).astype(np.float32), f(q, q.no), f(q, q.nh), f(q, q.nl), w(q), M.FRAIS_NUIT["NQ"] * frais, np.where(e.nuit[i][:, None], b, 0).astype(np.float32), f(e, e.no), f(e, e.nh), f(e, e.nl), w(e), M.FRAIS_NUIT["ES"] * frais, stop)


@njit(cache=True)
def _seance(lo, hi, g, solde, sommet, perte, genre, blocage, limite, cible):
    """0 rien, 1 plancher touche, 2 cible atteinte. Dans une meme minute : la limite du jour quand elle coupe avant le plancher, puis le plancher, puis la cible."""
    haut = sommet
    for k in range(len(lo)):
        if genre == 1: haut = max(haut, min(solde + hi[k], cible))          # plancher suivi en direct : le plus haut de la minute est suppose venir avant son plus bas
        pl = min(haut - perte, blocage)
        if lo[k] <= -limite and solde - limite > pl: return 0, -limite - 2.0, haut
        if solde + lo[k] <= pl: return 1, pl - solde, haut
        if solde + hi[k] >= cible: return 2, cible - solde, haut
    return 0, g, haut


@njit(cache=True)
def _compte(LO, HI, G, NT, MN, MX, seq, dates, R, pol):
    obj, perte, genre, bloc, limite, jmin, reg, duree = R; solde = sommet = meilleur = 0.0; jours = 0; n = 0; nh, nb = pol.shape
    for n in range(len(seq)):
        d = seq[n]
        if d < 0: return EN_COURS, n, solde
        if duree > 0 and dates[d] - dates[seq[0]] > duree: return EXPIRE, n, solde
        r = pol[0, 0] if nh == 1 else pol[min(nh - 1, int(np.round(max(sommet, 0.0) / 50.0))), max(0, min(nb - 1, int(np.round((solde + perte) / 50.0))))]
        if NT[r, d] == 0: continue
        jours += 1; cible = obj + 50.0
        if reg < 1e11:
            cible = max(obj, meilleur / reg) + 50.0
            if cible - solde > reg * cible: cible = 1e15
        if genre == 0 and solde + MN[r, d] > min(sommet - perte, bloc) and solde + MX[r, d] < cible and MN[r, d] > -limite: x = G[r, d]
        else:
            e, x, sommet = _seance(LO[r, d], HI[r, d], G[r, d], solde, sommet, perte, genre, bloc, limite, cible)
            if e == 1: return PERDU, n + 1, solde + x
        solde += x; meilleur = max(meilleur, x); sommet = max(sommet, solde)
        if solde <= min(sommet - perte, bloc): return PERDU, n + 1, solde
        if solde >= obj and (reg > 1e11 or meilleur <= reg * solde): return REUSSI, n + 1 + max(0, int(jmin) - jours), solde          # objectif atteint avant le minimum de jours : les jours manquants sont ajoutes, sans risque
    return EN_COURS, len(seq), solde


@njit(cache=True, parallel=True)
def _comptes(LO, HI, G, NT, MN, MX, seqs, dates, R, pol):
    r = np.zeros((len(seqs), 3))
    for i in prange(len(seqs)):
        u, v, w = _compte(LO, HI, G, NT, MN, MX, seqs[i], dates, R, pol); r[i, 0] = u; r[i, 1] = v; r[i, 2] = w
    return r


@njit(cache=True)
def _finance(LO, HI, G, NT, seq, F):
    """Compte finance seul, risque fixe : (issue, seances, retraits, argent recu). Issue 4 : ferme pour inactivite ; 5 : dernier retrait fait."""
    perte, bloc, limite, inact, rj, rmin, rmax, reserve, reg, part, fin = F; solde = sommet = base = meilleur = recu = 0.0; vides = jours = nr = 0
    for n in range(len(seq)):
        d = seq[n]
        if d < 0: return EN_COURS, n, nr, recu
        if NT[d] > 0:
            jours += 1; vides = 0; e, x, _ = _seance(LO[d], HI[d], G[d], solde, sommet, perte, 0, bloc, limite, 1e15)
            if e == 1: return PERDU, n + 1, nr, recu
            solde += x; meilleur = max(meilleur, x); sommet = max(sommet, solde)
            if solde <= min(sommet - perte, bloc): return PERDU, n + 1, nr, recu
        else:
            vides += 1
            if inact > 0 and vides >= inact: return 4, n + 1, nr, recu
        dispo = min(solde - reserve, rmax)
        if jours >= rj and dispo >= rmin and meilleur <= reg * (solde - base):
            solde -= dispo; base = solde; meilleur = 0.0; jours = 0; nr += 1; recu += part * dispo
            if nr >= fin: return 5, n + 1, nr, recu
    return EN_COURS, len(seq), nr, recu


@njit(cache=True, parallel=True)
def _finances(LO, HI, G, NT, seqs, F):
    r = np.zeros((len(seqs), 4))
    for i in prange(len(seqs)):
        u, v, w, x = _finance(LO, HI, G, NT, seqs[i], F); r[i, 0] = u; r[i, 1] = v; r[i, 2] = w; r[i, 3] = x
    return r


@njit(cache=True)
def blocs(graine, n, longueur, taille, moyenne):
    """Blocs de seances consecutives, `moyenne` en moyenne, dans l'ordre reel (bootstrap stationnaire)."""
    np.random.seed(graine); r = np.empty((n, longueur), np.int64)
    for i in range(n):
        x = np.random.randint(0, taille)
        for j in range(longueur): r[i, j] = x; x = np.random.randint(0, taille) if np.random.random() < 1.0 / moyenne else (x + 1) % taille
    return r


class Jeu:
    """Chemins d'une strategie pour une liste de niveaux de risque."""
    def __init__(s, L): s.LO, s.HI, s.G, s.NT = (np.ascontiguousarray(np.stack([x[k] for x in L])) for k in range(4)); s.MN, s.MX = s.LO.min(2), s.HI.max(2)
    def simuler(s, seqs, regle, pol, dates): return _comptes(s.LO, s.HI, s.G, s.NT, s.MN, s.MX, seqs, dates, tuple(float(v) for v in REGLES[regle]), pol)
    def finance(s, seqs, niveau=0): return _finances(s.LO[niveau], s.HI[niveau], s.G[niveau], s.NT[niveau], seqs, tuple(float(v) for v in MASTER))


def resume(r, delais=(63, 126, 252)): ok = r[:, 0] == REUSSI; return dict({f"reussi_{d}": float((ok & (r[:, 1] <= d)).mean()) for d in delais}, reussi=float(ok.mean()), perdu=float((r[:, 0] == PERDU).mean()), expire=float((r[:, 0] == EXPIRE).mean()), en_cours=float((r[:, 0] == EN_COURS).mean()), delai_median=float(np.median(r[ok, 1])) if ok.any() else np.nan, perdu_63=float(((r[:, 0] == PERDU) & (r[:, 1] <= 63)).mean()))
