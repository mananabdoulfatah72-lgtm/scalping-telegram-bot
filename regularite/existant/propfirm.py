"""Audit : simulateur de propfirm parametrable. Les regles viennent de profils.json ; une regle 'non fournie' arrete le calcul au lieu d'etre devinee.

Phase 1, le challenge ; phase 2, le compte finance, ses retraits et sa fin. Un compte lit les journees d'une strategie : valeur au pire et au mieux de chaque minute, gain du soir, nombre de trades.
Regles gerees : plancher du soir, suiveur (gains latents compris) ou fixe, niveau de blocage, objectif, limite du jour (pause ou elimination), jours minimums, regularite, duree maximale, inactivite, retraits (jours, minimum, maximum, reserve, regularite, part, fin)."""
import copy
import json
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from numba import njit, prange

ICI = Path(__file__).resolve().parent
EN_COURS, PERDU, REUSSI, EXPIRE, INACTIF, RETRAITS = 0, 1, 2, 3, 4, 5
NOMS = {EN_COURS: "en cours", PERDU: "perdu", REUSSI: "reussi", EXPIRE: "expire", INACTIF: "ferme pour inactivite", RETRAITS: "tous les retraits"}
PLANCHERS = {"soir": 0, "latent": 1, "fixe": 2}
SANS = 1e12


class RegleManquante(ValueError):
    pass


@dataclass(frozen=True)
class Challenge:
    objectif: float = 3000.0
    perte_max: float = 2500.0
    plancher: str = "soir"
    blocage: float | None = 100.0
    limite_jour: float | None = None
    limite_jour_elimine: bool = False
    jours_min: int = 0
    regularite: float | None = None
    duree_max_jours: int | None = None
    inactivite_max: int | None = None
    contrats_max_micros: int | None = None
    a_plat_avant: str = "16:59"
    robot_autorise: bool = True
    prix: float = 0.0
    activation: float = 0.0
    marge_objectif: float = 50.0        # la strategie ferme tout quand le compte vaut objectif + 50 $

    def tableau(self, seances_max=0):
        v = lambda x: SANS if x is None else float(x)
        return np.array([self.objectif, self.perte_max, PLANCHERS[self.plancher], v(self.blocage), v(self.limite_jour), float(self.limite_jour_elimine), self.jours_min,
                         v(self.regularite), float(seances_max), 0.0 if self.inactivite_max is None else float(self.inactivite_max), self.marge_objectif])


@dataclass(frozen=True)
class Finance:
    perte_max: float = 2500.0
    plancher: str = "soir"
    blocage: float | None = 0.0
    limite_jour: float | None = None
    limite_jour_elimine: bool = False
    inactivite_max: int | None = None
    retrait_jours: int = 10
    retrait_min: float = 1000.0
    retrait_max: float = 1500.0
    retrait_reserve: float = 2600.0
    retrait_regularite: float | None = 0.40
    retrait_part: float = 0.90
    retraits_fin: int = 3

    def tableau(self):
        v = lambda x: SANS if x is None else float(x)
        return np.array([self.perte_max, PLANCHERS[self.plancher], v(self.blocage), v(self.limite_jour), float(self.limite_jour_elimine), 0.0 if self.inactivite_max is None else float(self.inactivite_max),
                         self.retrait_jours, self.retrait_min, self.retrait_max, self.retrait_reserve, v(self.retrait_regularite), self.retrait_part, self.retraits_fin])


@dataclass
class Profil:
    cle: str
    nom: str
    challenge: Challenge
    finance: Finance | None
    reserves: list = field(default_factory=list)

    def avec(self, challenge=None, finance=None):
        p = copy.copy(self)
        if challenge: p.challenge = replace(self.challenge, **challenge)
        if finance: p.finance = replace(self.finance, **finance)
        return p


def _phase(d, classe, quoi, hypotheses, reserves):
    k = {}
    for nom, r in d.items():
        if r["statut"] == "non fournie":
            if nom not in hypotheses: raise RegleManquante(f"{quoi} : la regle '{nom}' n'est pas fournie. La demander a la firme, ou passer une hypothese explicite.")
            k[nom] = hypotheses[nom]; reserves.append(f"{quoi}, {nom} : hypothese {hypotheses[nom]!r}, regle non fournie"); continue
        if r["statut"] == "contradictoire": reserves.append(f"{quoi}, {nom} : sources contradictoires ({r['source']}) ; valeur utilisee {r['valeur']!r}")
        k[nom] = r["valeur"]
    return classe(**k)


def charger(cle, fichier=ICI / "profils.json", hypotheses_challenge=None, hypotheses_finance=None, finance=True):
    d = json.loads(Path(fichier).read_text())[cle]; res = []
    c = _phase(d["challenge"], Challenge, "challenge", hypotheses_challenge or {}, res)
    f = _phase(d["finance"], Finance, "compte finance", hypotheses_finance or {}, res) if finance else None
    return Profil(cle, d["nom"], c, f, res)


def verifier(profil, micros, derniere_sortie="16:00", robot=True):
    """Controles qui ne dependent pas des prix. Rend la liste des regles enfreintes."""
    c, l = profil.challenge, []
    if c.contrats_max_micros is not None and micros > c.contrats_max_micros: l.append(f"taille : {micros} micros, maximum {c.contrats_max_micros}")
    if derniere_sortie > c.a_plat_avant: l.append(f"position ouverte apres {c.a_plat_avant}")
    if robot and not c.robot_autorise: l.append("robot interdit : ordres a passer a la main")
    return l


# ---------------------------------------------------------------- noyau
@njit(cache=True)
def _seance(lo, hi, g, dmin, dmax, solde, sommet, perte, genre, blocage, dll, dll_elimine, cible, marge_vue):
    """Une seance avec trades. Rend (evenement, gain du jour, sommet, plus petite marge). evenement : 0 rien, 1 plancher touche, 2 cible atteinte, 3 limite du jour eliminatoire."""
    haut = sommet
    if genre == 2: plancher = -perte
    else: plancher = min(haut - perte, blocage)
    pire = solde + dmin
    if genre == 1: seuil = min(max(haut, solde + dmax) - perte, blocage)
    else: seuil = plancher
    if pire > seuil and solde + dmax < cible and dmin > -dll and (genre != 1 or pire - seuil >= marge_vue):      # rien ne peut arriver ; sinon, minute par minute
        return 0, g, (max(haut, solde + dmax) if genre == 1 else haut), pire - seuil
    marge = 1e18
    for k in range(len(lo)):
        if genre == 1:
            haut = max(haut, solde + hi[k]); plancher = min(haut - perte, blocage)
        if solde + hi[k] >= cible: return 2, cible - solde, haut, min(marge, solde + lo[k] - plancher)
        if solde + lo[k] <= plancher: return 1, plancher - solde, haut, 0.0
        if lo[k] <= -dll:
            if dll_elimine: return 3, lo[k], haut, 0.0
            return 0, -dll - 2.0, haut, min(marge, solde - dll - 2.0 - plancher)
        marge = min(marge, solde + lo[k] - plancher)
    return 0, g, haut, marge


@njit(cache=True)
def _un_compte(LO, HI, G, NT, MN, MX, seq, dates, ch, fi, secours, finance, z_finance, avance):
    """Une trajectoire : challenge puis, si demande, compte finance. Rend 16 nombres."""
    r = np.zeros(16)
    obj, perte, genre, bloc, dll, dllx, jmin, regul, smax, inact, mobj = ch
    solde = sommet = 0.0; vides = 0; jours = 0; meilleur = 0.0; marge = perte; issue = EN_COURS; N = len(seq); n = 0; longue = 0; dmax_ = 0.0
    while n < N:
        d = seq[n]
        if d < 0: break
        if smax > 0 and ((dates[d] - dates[seq[0]] > smax) if avance else (n >= smax)):
            issue = EXPIRE; break
        z = 1 if secours > 0 and vides >= secours else 0; n += 1
        if NT[z, d] > 0:
            jours += 1; vides = 0
            possible = jours >= jmin; cible = obj + mobj
            if regul < 1e11:                                     # regularite : la meilleure journee ne doit pas depasser une part du gain total
                cible = max(obj, meilleur / regul) + mobj
                if cible - solde > regul * cible: cible = 1e15   # impossible aujourd'hui : la journee va a son terme
            e, x, sommet, m = _seance(LO[z, d], HI[z, d], G[z, d], MN[z, d], MX[z, d], solde, sommet, perte, int(genre), bloc, dll, dllx, cible, marge)
            marge = min(marge, m)
            if e == 1 or e == 3: issue = PERDU; solde += x; break
            solde += x; meilleur = max(meilleur, x)
            if genre == 0 and solde > sommet: sommet = solde
            pl = -perte if genre == 2 else min(sommet - perte, bloc)
            if solde <= pl: issue = PERDU; break
            dmax_ = max(dmax_, sommet - solde)
            if solde >= obj and (regul > 1e11 or meilleur <= regul * solde):
                if possible: issue = REUSSI; break
                r[14] = 1; n += int(jmin) - jours                 # objectif atteint avant le nombre de jours : on attend, sans risque compte
                if n > N: n = N; break
                issue = REUSSI; break
        else:
            vides += 1; longue = max(longue, vides)
            if inact > 0 and vides >= inact: issue = INACTIF; break
    r[0], r[1], r[2], r[3], r[4], r[5], r[6] = issue, n, solde, marge, jours, longue, dmax_
    if not finance or issue != REUSSI: return r
    # --- compte finance
    perte, genre, bloc, dll, dllx, inact, rj, rmin, rmax, reserve, rreg, part, rfin = fi
    solde = sommet = base = 0.0; vides = 0; jours = 0; meilleur = 0.0; issue = EN_COURS; debut = n; touche = 0.0; nret = 0; premier = 0
    while n < N:
        d = seq[n]
        if d < 0: break
        z = z_finance + (1 if secours > 0 and vides >= secours else 0); n += 1
        if NT[z, d] > 0:
            jours += 1; vides = 0
            e, x, sommet, m = _seance(LO[z, d], HI[z, d], G[z, d], MN[z, d], MX[z, d], solde, sommet, perte, int(genre), bloc, dll, dllx, 1e15, 0.0)
            if e == 1 or e == 3: issue = PERDU; break
            solde += x; meilleur = max(meilleur, x)
            if genre == 0 and solde > sommet: sommet = solde
            pl = -perte if genre == 2 else min(sommet - perte, bloc)
            if solde <= pl: issue = PERDU; break
        else:
            vides += 1
            if inact > 0 and vides >= inact: issue = INACTIF; break
        dispo = min(solde - reserve, rmax)
        if jours >= rj and dispo >= rmin and (rreg > 1e11 or meilleur <= rreg * (solde - base)):
            solde -= dispo; base = solde; meilleur = 0.0; jours = 0; nret += 1; touche += part * dispo
            if nret == 1: premier = n - debut
            if nret >= rfin: issue = RETRAITS; break
    r[7], r[8], r[9], r[10], r[11], r[12] = 1, issue, n - debut, nret, premier, touche
    r[13] = solde
    return r


@njit(cache=True, parallel=True)
def _comptes(LO, HI, G, NT, MN, MX, seqs, dates, ch, fi, secours, finance, z_finance, avance):
    r = np.zeros((len(seqs), 16))
    for i in prange(len(seqs)): r[i] = _un_compte(LO, HI, G, NT, MN, MX, seqs[i], dates, ch, fi, secours, finance, z_finance, avance)
    return r


class Jeu:
    """Une ou plusieurs series de journees d'une strategie. 0 : jour normal ; 1 : jour de secours ; 2 et 3 : les memes a la taille du compte finance, si elle differe."""
    def __init__(self, *series, secours=0):
        s = list(series)
        if len(s) == 1: s = [s[0], s[0]]
        self.LO, self.HI, self.G, self.NT = (np.ascontiguousarray(np.stack([x[i] for x in s])) for i in range(4))
        self.NT = self.NT.astype(np.int64); self.MN, self.MX = self.LO.min(2), self.HI.max(2); self.secours = secours

    def finance_a_part(self, autre):
        j = copy.copy(self)
        for n in ("LO", "HI", "G", "NT", "MN", "MX"): setattr(j, n, np.ascontiguousarray(np.concatenate([getattr(self, n)[:2], getattr(autre, n)[:2]])))
        return j


def simuler(jeu, seqs, profil, finance=False, dates=None, seances_max=0):
    """seqs : [trajectoire, rang] numeros de seances, -1 = fin. dates : numero de jour civil par seance, pour la duree maximale en jours civils ; sinon seances_max."""
    avance = dates is not None and profil.challenge.duree_max_jours is not None
    ch = profil.challenge.tableau(profil.challenge.duree_max_jours if avance else seances_max)
    if finance and profil.finance is None: raise RegleManquante("compte finance : regles non fournies")
    fi = profil.finance.tableau() if finance else np.zeros(13)
    return _comptes(jeu.LO, jeu.HI, jeu.G, jeu.NT, jeu.MN, jeu.MX, np.ascontiguousarray(seqs), np.zeros(jeu.G.shape[1], np.int64) if dates is None else dates.astype(np.int64), ch, fi, jeu.secours, finance, 2 if len(jeu.G) == 4 else 0, avance)


# ---------------------------------------------------------------- trajectoires
@njit(cache=True)
def _blocs(graine, n, longueur, taille, moyenne):
    """Bootstrap stationnaire (Politis et Romano) : blocs de longueur aleatoire, `moyenne` seances en moyenne, dans l'ordre reel, histoire bouclee."""
    np.random.seed(graine); r = np.empty((n, longueur), np.int64)
    for i in range(n):
        x = np.random.randint(0, taille)
        for j in range(longueur):
            r[i, j] = x
            x = np.random.randint(0, taille) if np.random.random() < 1.0 / moyenne else (x + 1) % taille
    return r


def tirages(pool, n, longueur, moyenne=20, graine=1): return np.asarray(pool)[_blocs(graine, n, longueur, len(pool), float(moyenne))]


def departs_reels(pool, premiers, longueur):
    """Un challenge a chaque seance, dans l'ordre reel. premiers : rangs de depart dans le pool."""
    pool = np.asarray(pool); r = np.full((len(premiers), longueur), -1, np.int64)
    for i, p in enumerate(premiers): x = pool[p:p + longueur]; r[i, :len(x)] = x
    return r


def distincts(r, premiers=None):
    """Challenges qui ne se chevauchent pas : le suivant commence quand le precedent est fini. r : resultats des departs reels a chaque seance. Rend (finis, reussis), moyenne sur les 20 premiers points de depart."""
    fini, reussi = [], []
    for o in range(min(20, len(r))):
        i, a, b = o, 0, 0
        while i < len(r):
            if r[i, 0] == EN_COURS: break
            a += 1; b += r[i, 0] == REUSSI; i += max(1, int(r[i, 1]))
        fini.append(a); reussi.append(b)
    return float(np.mean(fini)), float(np.mean(reussi))


@njit(cache=True, parallel=True)
def _taux_histoires(LO, HI, G, NT, MN, MX, base, B, moyenne, graine, dates, ch, secours, horizon, pas):
    """Intervalle : B histoires refaites par blocs, meme longueur ; dans chacune, un challenge tous les `pas` departs. Rend le taux de reussite et de perte de chaque histoire."""
    n = len(base); out = np.zeros((B, 3)); fi = np.zeros(13)
    for b in prange(B):
        h = base[_blocs(graine + b, 1, n, n, moyenne)[0]]; ok = 0; ko = 0; m = 0; seq = np.empty(horizon, np.int64); dur = 0.0
        for i in range(0, n, pas):
            for j in range(horizon): seq[j] = h[(i + j) % n]
            r = _un_compte(LO, HI, G, NT, MN, MX, seq, dates, ch, fi, secours, False, 0, False); m += 1; ok += r[0] == REUSSI; ko += r[0] == PERDU; dur += r[1]
        out[b, 0], out[b, 1], out[b, 2] = ok / m, ko / m, dur / m
    return out


def intervalle(jeu, pool, profil, B=1000, moyenne=20, graine=10_000, horizon=504, pas=5, seances_max=0):
    ch = profil.challenge.tableau(seances_max)
    return _taux_histoires(jeu.LO, jeu.HI, jeu.G, jeu.NT, jeu.MN, jeu.MX, np.asarray(pool, np.int64), B, float(moyenne), graine, np.zeros(jeu.G.shape[1], np.int64), ch, jeu.secours, horizon, pas)
