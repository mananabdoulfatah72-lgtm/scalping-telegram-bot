"""Seconde écriture indépendante du modèle (d'après second/SPEC.md seul). Aucun prix réel."""
import os, sys, time
from collections import namedtuple
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("NUMBA_CACHE_DIR", os.path.join(HERE, "cache"))
import numpy as np
from numba import njit, prange

INF = np.inf
EPS = 1e-7          # tolérance d'arrondi sur les comparaisons en dollars
SOIR, STATIQUE, INTRA = 0, 1, 2

Regle = namedtuple("Regle", "D typ arret limite")       # règles d'une séance / du plancher
Trade = namedtuple("Trade", "k q frais_r trades R")
Eval = namedtuple("Eval", "objectif jours_min meilleur_jour delai")
Fin = namedtuple("Fin", "tampon seuil jours gain_jour meilleur_jour part_ret retrait_min "
                        "p1 p2 p3 ps plancher_apres nombre_max part garde")
Prix = namedtuple("Prix", "prix suivant mensuel activation")

@njit(cache=True)
def uniforme(s):
    """splitmix64 : (nouvel état, uniforme dans [0,1))."""
    s = s + np.uint64(0x9E3779B97F4A7C15)
    z = s
    z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    z = z ^ (z >> np.uint64(31))
    return s, (z >> np.uint64(11)) * (1.0 / 9007199254740992.0)

@njit(cache=True)
def seance(s, r, t, solde, plancher, pic, objectif):
    """Section 2. objectif = inf en compte financé. Renvoie (rng, solde, plancher, pic, perdu)."""
    matin = solde
    pas = t.R / 8.0
    haut = 8 * t.k
    frais = t.frais_r * t.R
    for _ in range(t.trades):
        base = solde - frais
        x = 0
        while True:
            v = base + x * pas
            if r.typ == INTRA and v > pic:
                pic = v
                plancher = max(plancher, min(pic - r.D, r.arret))
            if v <= plancher + EPS:
                return s, v, plancher, pic, True
            if v - matin <= -r.limite + EPS:
                return s, matin - r.limite, plancher, pic, False
            if x == -8 or x == haut:
                solde = v
                break
            s, u = uniforme(s)
            x += 1 if u < t.q else -1
        if solde >= objectif - EPS:
            break
    return s, solde, plancher, pic, False

@njit(cache=True)
def evaluation(s, r, t, e, restant):
    """Section 3, au plus `restant` séances. Renvoie (rng, réussie, séances jouées)."""
    solde = 0.0; pic = 0.0; pic_soir = 0.0; plancher = -r.D; meilleur = 0.0
    n = 0
    while n < restant:
        matin = solde
        s, solde, plancher, pic, perdu = seance(s, r, t, solde, plancher, pic, e.objectif)
        n += 1
        if perdu:
            return s, False, n
        meilleur = max(meilleur, solde - matin)
        pic_soir = max(pic_soir, solde)
        if r.typ == SOIR:
            plancher = max(plancher, min(pic_soir - r.D, r.arret))
        regul = e.meilleur_jour == INF or meilleur <= e.meilleur_jour * solde + EPS
        if solde >= e.objectif - EPS and n >= e.jours_min and regul:
            return s, True, n
        if n >= e.delai:
            return s, False, n
    return s, False, n

@njit(cache=True)
def finance(s, r, t, f, F, jour):
    """Section 4 à partir de la séance `jour` de l'année (0 = première).
    Renvoie (rng, jour suivant, nb retraits, versé, séance (1..252) du 1er retrait ou 0)."""
    solde = 0.0; pic = 0.0; pic_soir = 0.0; plancher = -F
    base = 0.0; meilleur = 0.0; gagnants = 0
    nret = 0; verse = 0.0; premier = 0
    while jour < 252:
        matin = solde
        s, solde, plancher, pic, perdu = seance(s, r, t, solde, plancher, pic, INF)
        jour += 1
        if perdu:
            break
        gain = solde - matin
        meilleur = max(meilleur, gain)
        if gain > EPS and gain >= f.gain_jour - EPS:
            gagnants += 1
        pic_soir = max(pic_soir, solde)
        if r.typ == SOIR:
            plancher = max(plancher, min(pic_soir - r.D, r.arret))
        regul = f.meilleur_jour == INF or meilleur <= f.meilleur_jour * (solde - base) + EPS
        if gagnants >= f.jours and solde >= f.seuil - EPS and regul:
            plafond = f.p1 if nret == 0 else (f.p2 if nret == 1 else (f.p3 if nret == 2 else f.ps))
            nouveau = max(plancher, f.plancher_apres)
            m = min(plafond, f.part_ret * solde, solde - f.tampon, solde - nouveau - f.garde * F)
            if m >= f.retrait_min - EPS and m > EPS:
                solde -= m
                plancher = nouveau
                verse += f.part * m
                nret += 1
                if premier == 0:
                    premier = jour
                base = solde; gagnants = 0; meilleur = 0.0
                pic = max(pic, solde)
                if nret >= f.nombre_max:
                    break
    return s, jour, nret, verse, premier

@njit(cache=True)
def annee(s, re, te, e, rf, tf, f, F, p):
    """Section 5 : une année. Renvoie les 8 compteurs."""
    out = np.zeros(8)   # tentatives, réussites, payés, retraits, versé, coût, >=1 retrait, 1re séance
    jour = 0
    premier_an = 0
    while jour < 252:
        out[5] += p.prix if out[0] == 0 else p.suivant
        out[0] += 1
        s, ok, n = evaluation(s, re, te, e, 252 - jour)
        jour += n
        out[5] += p.mensuel * ((n - 1) // 21)
        if ok:
            out[1] += 1
            if jour < 252:
                out[5] += p.activation
                s, jour, nret, verse, premier = finance(s, rf, tf, f, F, jour)
                if nret > 0:
                    out[2] += 1
                    out[3] += nret
                    out[4] += verse
                    if premier_an == 0:
                        premier_an = premier
    out[6] = 1.0 if premier_an > 0 else 0.0
    out[7] = premier_an
    return out

@njit(parallel=True, cache=True)
def simule(n, graine, re, te, e, rf, tf, f, F, p):
    res = np.empty((n, 8))
    for i in prange(n):
        s, _ = uniforme(np.uint64(graine) * np.uint64(1000003) + np.uint64(i))
        s, u = uniforme(s)          # état de départ dispersé par année
        s = np.uint64(u * 9007199254740992.0) * np.uint64(0xD1342543DE82EF95)
        res[i] = annee(s, re, te, e, rf, tf, f, F, p)
    return res

@njit(parallel=True, cache=True)
def controle(n, graine, r, t, e):
    ok = np.zeros(n)
    for i in prange(n):
        s, u = uniforme(np.uint64(graine) * np.uint64(1000003) + np.uint64(i))
        s = np.uint64(u * 9007199254740992.0) * np.uint64(0xD1342543DE82EF95)
        s, reussie, _ = evaluation(s, r, t, e, 10**9)
        ok[i] = reussie
    return ok

def proba_pas(k, chance):
    """q tel que P(+8k avant -8) = chance (bissection sur la ruine du joueur)."""
    if abs(chance - 1.0 / (1 + k)) < 1e-12:
        return 0.5
    def p(q):
        r = (1 - q) / q
        return (1 - r**8) / (1 - r**(8 + 8 * k))
    a, b = 0.2, 0.8
    for _ in range(100):
        m = 0.5 * (a + b)
        if abs(m - 0.5) < 1e-13:
            m += 1e-9
        a, b = (m, b) if p(m) < chance else (a, m)
    return 0.5 * (a + b)

# ---- section 6 ----
def offre(prix, ev, F, ftyp, farret, fin, caps, apres, part):
    obj, D, typ, arret, lim, jmin, mj, delai, activ = ev
    return dict(prix=Prix(*map(float, prix), float(activ)),
                re=Regle(float(D), typ, float(arret), float(lim)),
                e=Eval(float(obj), float(jmin), float(mj), float(delai)),
                F=float(F), rf=Regle(float(F), ftyp, float(farret), INF),
                fin=tuple(map(float, fin)), caps=tuple(map(float, caps)),
                apres=float(apres), part=float(part))

# fin = tampon, seuil, jours, gain_jour, meilleur_jour, part_retirable, retrait_min
OFFRES = {
 "O1": offre((49,49,49), (3000,2000,SOIR,0,INF,2,0.55,INF,149), 2000, SOIR, 0,
             (0,0,5,150,INF,0.5,125), (2000,)*4, 0, 0.90),
 "O2": offre((127,80,0), (3000,2000,SOIR,100,INF,0,0.40,INF,0), 2000, SOIR, 100,
             (0,0,5,150,INF,0.5,0), (2000,)*4, -INF, 0.90),
 "O3": offre((209,209,0), (3000,2000,SOIR,INF,INF,2,0.50,INF,0), 2000, INTRA, 100,
             (2100,2600,0,0,INF,1,500), (INF,)*4, -INF, 0.90),
 "O4": offre((175,78,0), (3000,2500,SOIR,100,1100,0,1,21,148), 2500, SOIR, 100,
             (2600,3600,10,0,0.40,1,1000), (1500,1500,1500,INF), -INF, 0.90),
 "O5": offre((280,280,0), (2000,1000,STATIQUE,INF,INF,0,1,INF,0), 1000, STATIQUE, INF,
             (0,250,0,0,INF,1,250), (INF,)*4, -INF, 0.80),
}
#           k, chance, frais_r, trades, risque, f_risque
METHODES = {"M1": (1,0.50,0.02,1,0.10,0.10), "M2": (1,0.55,0.02,1,0.15,0.10),
            "M3": (2,0.38,0.02,2,0.20,0.15)}

def main(n=40000):
    t0 = time.time()
    lignes_c = []
    for chance, graine in ((0.50, 901), (0.55, 902)):
        r = Regle(2000.0, STATIQUE, INF, INF)
        t = Trade(1, proba_pas(1, chance), 0.0, 1, 100.0)
        e = Eval(3000.0, 0.0, INF, INF)
        m = 200000
        obs = controle(m, graine, r, t, e).mean()
        rr = (1 - chance) / chance
        exact = 0.4 if chance == 0.5 else (1 - rr**20) / (1 - rr**50)
        se = np.sqrt(exact * (1 - exact) / m)
        lignes_c.append(f"controle p={chance}: exact={exact:.5f} obs={obs:.5f} "
                        f"ecart={(obs-exact)/se:+.2f} erreurs-types (n={m})")
        print(lignes_c[-1], flush=True)
        assert abs(obs - exact) < 3 * se, "contrôle échoué"
    out = ["offre,methode,n,tentatives,reussites,comptes_payes,retraits,verse,cout,p_un_retrait,seances"]
    graine = 0
    for on, o in OFFRES.items():
        for mn, (k, chance, frais, trades, risque, frisque) in METHODES.items():
            graine += 1
            q = proba_pas(k, chance)
            te = Trade(k, q, frais, trades, risque * o["re"].D)
            tf = Trade(k, q, frais, trades, frisque * o["F"])
            f = Fin(*o["fin"], *o["caps"], o["apres"], INF, o["part"], 0.5)
            res = simule(n, graine, o["re"], te, o["e"], o["rf"], tf, f, o["F"], o["prix"])
            moy = res[:, :7].mean(axis=0)
            avec = res[:, 6] > 0
            seances = res[avec, 7].mean() if avec.any() else float("nan")
            out.append(f"{on},{mn},{n}," + ",".join(f"{v:.5f}" for v in moy) + f",{seances:.3f}")
            print(out[-1], f"[{time.time()-t0:.0f} s]", flush=True)
    with open(os.path.join(HERE, "resultats.csv"), "w") as fh:
        fh.write("\n".join(out) + "\n")
    print(f"duree totale {time.time()-t0:.1f} s")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 40000)
