"""Modele economique d'un compte d'evaluation futures : de l'achat de l'evaluation au retrait. AUCUN PRIX REEL.

Un trade = marche au hasard par pas de R/M_PAS, qui s'arrete a -1 R (stop) ou a +k R (objectif). Sa chance de gagner est choisie : c'est l'avantage suppose.
Montants en dollars. Soldes comptes a partir de zero (gain depuis l'ouverture du compte). Une seance = N_TRADES trades au plus. Un mois = 21 seances, 30 jours calendaires = 21 seances.
"""
from dataclasses import dataclass, fields
import math
import numpy as np
from numba import njit, prange

SEANCES_MOIS = 21
M_PAS = 8                      # pas par R : le prix intermediaire n'est vu que tous les R/8
INFINI = 1e12
STATIQUE, SOIR, INTRA = 0, 1, 2
EPS = 1e-6                     # dollars : un seuil touche exactement compte comme touche, malgre les arrondis


@dataclass(frozen=True)
class Offre:
    """Regles d'une offre. Une regle absente vaut INFINI (plafond) ou 0 (minimum) : elle est toujours ecrite, jamais supposee."""
    # evaluation
    prix: float                # premier achat, dollars
    prix_suivant: float        # tentative suivante (reset ou nouvel achat)
    mensuel: float             # abonnement repris toutes les 21 seances d'evaluation (0 si paiement unique)
    objectif: float
    perte: float
    type_perte: float          # STATIQUE, SOIR ou INTRA
    arret: float               # niveau ou le plancher cesse de monter
    limite_jour: float
    limite_jour_echec: float   # 1 : echec ; 0 : pause jusqu'au lendemain
    jours_min: float
    meilleur_jour: float       # part maximale du gain total faite en un jour (1 = pas de regle)
    delai: float               # seances maximum
    # compte finance
    activation: float
    mensuel_finance: float
    f_perte: float
    f_type: float
    f_arret: float
    f_limite_jour: float
    f_limite_jour_echec: float
    f_tampon: float            # solde a garder apres retrait (0 : tout le gain est retirable)
    f_seuil: float             # solde minimal pour demander un retrait
    f_jours: float             # jours gagnants exiges depuis le dernier retrait
    f_gain_jour: float         # gain minimal d'un jour gagnant
    f_meilleur_jour: float     # part maximale d'un jour dans le gain depuis le dernier retrait
    f_part_retirable: float    # part du solde retirable par demande
    f_retrait_min: float
    f_plafond_1: float         # plafond du premier retrait
    f_plafond_2: float
    f_plafond_3: float
    f_plafond_suite: float     # a partir du quatrieme
    f_plancher_apres: float    # niveau minimal du plancher apres un retrait (-INFINI si inchange)
    f_nombre_max: float        # retraits possibles avant la fin du compte simule
    part: float                # part versee a la personne
    f_gain_cycle: float        # gain net minimal depuis le dernier retrait (-INFINI : pas de regle)


@dataclass(frozen=True)
class Methode:
    """Ce que fait la personne, et l'avantage suppose."""
    gain_r: float              # objectif en multiple du stop
    chance: float              # chance de toucher l'objectif avant le stop, avant frais
    frais_r: float             # commission et glissement d'un aller-retour, en part de R
    trades: float              # trades par seance
    risque: float              # R en part de la perte maximale (evaluation)
    f_risque: float            # R en part de la perte maximale (compte finance)
    garde: float               # marge laissee au-dessus du plancher apres un retrait, en part de la perte maximale


def pas_montant(gain_r, chance):
    """Probabilite d'un pas vers le haut telle que P(+k avant -1) = chance. Formule exacte de la ruine du joueur, resolue par dichotomie."""
    assert 0 < chance < 1
    bas, haut = int(M_PAS), int(round(M_PAS * gain_r)); assert abs(haut - M_PAS * gain_r) < 1e-9, "k doit tomber sur un pas"
    def p(q):
        lr = math.log((1 - q) / q)                                    # expm1 : garde la precision quand q approche 1/2
        return bas / (bas + haut) if lr == 0 else math.expm1(bas * lr) / math.expm1((bas + haut) * lr)
    a, b = 1e-4, 1 - 1e-4
    for _ in range(200):
        m = (a + b) / 2
        if p(m) < chance: a = m
        else: b = m
    assert abs(p(a) - chance) < 1e-9
    return a


def sharpe(m: Methode):
    """Sharpe annuel net du trade theorique (252 seances)."""
    moy = m.chance * m.gain_r - (1 - m.chance) - m.frais_r
    var = m.chance * m.gain_r ** 2 + (1 - m.chance) - (m.chance * m.gain_r - (1 - m.chance)) ** 2
    return moy / math.sqrt(var) * math.sqrt(252 * m.trades)


def chance_neutre(gain_r): return 1 / (1 + gain_r)


@njit(cache=True)
def seance(solde, plancher, pic, R, frais, haut, q, chance, trades, perte, genre, arret, limite, limite_echec, cible):
    """Joue une seance. Rend (solde du soir, plancher, pic du jour en cours, issue) ; issue : 0 en vie, 1 compte perdu. S'arrete si `cible` est atteinte a la fin d'un trade."""
    pas = R / M_PAS; depart = solde
    for _ in range(trades):
        base = solde - frais; x = 0                                  # frais payes des l'entree (prudent)
        # raccourci exact : si le stop ne touche ni le plancher ni la limite du jour, seul le resultat du trade compte (le chemin ne sert a rien)
        if base - R > plancher + EPS and base - R - depart > -limite + EPS and (genre != INTRA or plancher >= arret - EPS):
            solde = base + haut * pas if np.random.random() < chance else base - R
            if solde >= cible - EPS: break
            continue
        while True:
            valeur = base + x * pas
            if genre == INTRA and valeur > pic:
                pic = valeur; plancher = max(plancher, min(pic - perte, arret))
            if valeur <= plancher + EPS: return plancher, plancher, pic, 1
            if valeur - depart <= -limite + EPS:
                if limite_echec: return valeur, plancher, pic, 1
                return depart - limite, plancher, pic, 0
            if x <= -M_PAS or x >= haut: break
            x += 1 if np.random.random() < q else -1
        solde = valeur
        if solde >= cible - EPS: break
    return solde, plancher, pic, 0


@njit(cache=True)
def evaluation(o, R, frais, haut, q, chance, trades):
    """Une tentative. Rend (reussie, seances, mois factures en plus du premier)."""
    solde = 0.; pic = 0.; plancher = -o[4]; pic_soir = 0.; meilleur = 0.; j = 0
    while True:
        j += 1; avant = solde
        solde, plancher, pic, issue = seance(solde, plancher, pic, R, frais, haut, q, chance, trades, o[4], o[5], o[6], o[7], o[8], o[3])
        if issue: return False, j
        meilleur = max(meilleur, solde - avant); pic_soir = max(pic_soir, solde)
        if o[5] == SOIR: plancher = max(plancher, min(pic_soir - o[4], o[6]))
        if solde >= o[3] - EPS and j >= o[9] and (o[10] >= INFINI or meilleur <= o[10] * solde + EPS): return True, j
        if j >= o[11]: return False, j


@njit(cache=True)
def finance(o, R, frais, haut, q, chance, trades, garde, seances_max):
    """Un compte finance. Rend (verse a la personne, nombre de retraits, seances, seance du premier retrait ou -1, compte perdu)."""
    solde = 0.; pic = 0.; plancher = -o[14]; pic_soir = 0.; n = 0; verse = 0.; j = 0; premier = -1
    base = 0.; jours = 0; meilleur = 0.                              # depuis le dernier retrait
    while j < seances_max:
        j += 1; avant = solde
        solde, plancher, pic, issue = seance(solde, plancher, pic, R, frais, haut, q, chance, trades, o[14], o[15], o[16], o[17], o[18], INFINI)
        if issue: return verse, n, j, premier, True
        gain = solde - avant; meilleur = max(meilleur, gain); jours += gain >= o[22] - EPS and gain > EPS; pic_soir = max(pic_soir, solde)
        if o[15] == SOIR: plancher = max(plancher, min(pic_soir - o[14], o[16]))
        if jours >= o[21] and solde >= o[20] - EPS and solde - base >= o[33] - EPS and (o[23] >= INFINI or meilleur <= o[23] * (solde - base) + EPS):
            plafond = o[26] if n == 0 else o[27] if n == 1 else o[28] if n == 2 else o[29]
            nouveau = max(plancher, o[30])                           # plancher releve par le retrait
            m = min(plafond, o[24] * solde, solde - o[19], solde - nouveau - garde * o[14])
            if m >= o[25] - EPS and m > EPS:
                solde -= m; plancher = nouveau; verse += o[32] * m; n += 1; base = solde; jours = 0; meilleur = 0.; pic = max(pic, solde)
                if premier < 0: premier = j
                if n >= o[31]: return verse, n, j, premier, False
    return verse, n, j, premier, False


@njit(cache=True, parallel=True)
def annees(o, R, Rf, frais_r, haut, q, chance, trades, garde, horizon, n, graine):
    """`n` annees independantes : tentatives a la suite, puis compte finance, puis on recommence. Un seul compte a la fois."""
    out = np.zeros((n, 9))
    for i in prange(n):
        np.random.seed(graine + i); j = 0; cout = 0.; verse = 0.; ess = 0; ok = 0; pay = 0; nb = 0; prem = -1.; prem_cout = 0.; attente = 0
        while j < horizon:
            cout += o[0] if ess == 0 else o[1]; ess += 1
            r, s = evaluation(o, R, frais_r * R, haut, q, chance, trades)
            s_ = min(s, horizon - j); cout += o[2] * ((s_ - 1) // SEANCES_MOIS); j += s
            if j >= horizon: break
            if not r: continue
            ok += 1; cout += o[12]
            v, k, s, p, perdu = finance(o, Rf, frais_r * Rf, haut, q, chance, trades, garde, horizon - j)
            cout += o[13] * ((s - 1) // SEANCES_MOIS + 1); verse += v; nb += k; pay += k > 0
            if p >= 0 and prem < 0: prem = j + p
            j += s
        out[i, 0] = ess; out[i, 1] = ok; out[i, 2] = pay; out[i, 3] = nb; out[i, 4] = verse; out[i, 5] = cout; out[i, 6] = prem; out[i, 7] = j
    return out


def vecteur(o: Offre): return np.array([float(getattr(o, f.name)) for f in fields(o)])


def simuler(o: Offre, m: Methode, horizon, n, graine):
    haut = int(round(M_PAS * m.gain_r)); q = pas_montant(m.gain_r, m.chance)
    return annees(vecteur(o), m.risque * o.perte, m.f_risque * o.f_perte, m.frais_r, haut, q, m.chance, int(m.trades), m.garde, int(horizon), int(n), int(graine))


@njit(cache=True, parallel=True)
def reussites(o, R, frais, haut, q, chance, trades, n, graine):
    ok = np.zeros(n); s = np.zeros(n)
    for i in prange(n):
        np.random.seed(graine + i); a, b = evaluation(o, R, frais, haut, q, chance, trades); ok[i] = a; s[i] = b
    return ok, s


@njit(cache=True, parallel=True)
def comptes(o, R, frais, haut, q, chance, trades, garde, seances_max, n, graine):
    out = np.zeros((n, 5))
    for i in prange(n):
        np.random.seed(graine + i); v, k, s, p, perdu = finance(o, R, frais, haut, q, chance, trades, garde, seances_max)
        out[i, 0] = v; out[i, 1] = k; out[i, 2] = s; out[i, 3] = p; out[i, 4] = perdu
    return out
