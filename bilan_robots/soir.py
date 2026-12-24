"""Supertrend dans un challenge 50K : l'arret decide a la main le soir, et le delai de 30 jours. Suite de limites.py : meme compte, memes prix.
Usage : uv run --no-project --with numba python bilan_robots/soir.py <minutes NQ 15 ans> <trades 15 ans> <minutes NQ> <trades> [<sortie json>]
Regle du soir : on ne relance plus le robot quand il reste, avant le plancher, moins que la limite du jour plus 200 $.
Le robot ferme tout a 53 050 $ (son reglage Objectif). Prudence : dans chaque minute, le mieux est compte avant le pire."""
import csv, datetime, json, sys
from pathlib import Path
import numpy as np
from numba import njit
from limites import BLOQUE, OBJECTIF, SIX_MOIS, minutes, preparer

DEBUT, GLISS = "2026-09-28", 2.0
REGLAGES = {"Sans limite": (0, 0), "300 $ par jour": (300, 0), "400 $ par jour": (400, 0), "500 $ par jour": (500, 0),
            "300 $ par jour, arret du soir sous 500 $": (300, 500), "400 $ par jour, arret du soir sous 600 $": (400, 600), "500 $ par jour, arret du soir sous 700 $": (500, 700)}


@njit(cache=True)
def compte(D, depart, fin, limite, garde, soir, gliss, perte):
    """Un compte, de la seance depart a la seance fin exclue. Rend (issue, seances, solde) ; issue 0 pas fini, 1 perdu, 2 reussi, 3 arrete un soir."""
    M, P, Q, bord, G, debut = D[:6]; solde = haut = 0.0
    for d in range(depart, fin):
        jour = 0.0; coupe = False
        for t in range(debut[d], debut[d + 1]):
            gain = G[t]
            for k in range(bord[t], bord[t + 1]):
                if not soir: haut = max(haut, solde + jour + M[k])
                if solde + jour + M[k] >= OBJECTIF + 50: return 2, d - depart + 1, OBJECTIF + 50
                sol = min(haut - perte, BLOQUE) - solde - jour; coup = -limite - jour if limite > 0 else -1e12
                if P[k] <= max(sol, coup):
                    if sol >= coup: return 1, d - depart + 1, solde + jour + sol
                    gain = min(Q[k], coup) - gliss; coupe = True; break
            jour += gain
            if solde + jour <= min(haut - perte, BLOQUE): return 1, d - depart + 1, solde + jour
            if coupe: break
        solde += jour; haut = max(haut, solde)
        if garde > 0 and solde - min(haut - perte, BLOQUE) < garde: return 3, d - depart + 1, solde
    return 0, fin - depart, solde


@njit(cache=True)
def tous(D, a, b, fins, limite, garde, soir, gliss, perte):
    r = np.zeros((b - a, 2))
    for d in range(a, b): r[d - a] = compte(D, d, fins[d], limite, garde, soir, gliss, perte)[:2]
    return r


def dans_30_jours(J):
    """Pour chaque depart, la premiere seance qui tombe 30 jours apres : l'acces au challenge est fini."""
    return np.searchsorted(J, [(datetime.date.fromisoformat(j) + datetime.timedelta(30)).isoformat() for j in J])


def parts(r): return [100 * float((r[:, 0] == k).mean()) for k in (2, 1, 3, 0)]


if __name__ == "__main__":
    px, ref = minutes(sys.argv[1]); J, D = preparer(px, list(csv.DictReader(open(sys.argv[2]))), ref, 2, 3); lignes = []
    six_mois = np.minimum(np.arange(len(J)) + SIX_MOIS, len(J)); periodes = (("2011-2022", "2011-01-01", "2022-12-31"), ("2023-2026", "2023-01-01", J[-1]), ("2011-2026", "2011-01-01", J[-1]))
    print(f"1. {len(J)} seances du {J[0]} au {J[-1]}, montants ramenes au prix du {J[-1]} ; un depart par seance")
    for duree, fins, perte in (("30 jours", dans_30_jours(J), 2500.0), ("six mois", six_mois, 2500.0), ("30 jours, 2 250 $ de perte permise", dans_30_jours(J), 2250.0), ("30 jours, 2 000 $ de perte permise", dans_30_jours(J), 2000.0)):
        for soir in (True, False):
            print(f"\n{duree}, plancher suivi {'le soir' if soir else 'a la minute'}")
            for nom, (limite, garde) in REGLAGES.items():
                s = ""
                for p, a, b in periodes:
                    i, f = np.searchsorted(J, a), np.searchsorted(J, b, "right") - SIX_MOIS      # comme limites.py
                    r = tous(D, i, f, fins, float(limite), float(garde), soir, GLISS, perte); q = parts(r)
                    s += f" | {p} : reussi {q[0]:4.1f} % perdu {q[1]:4.1f} % arrete {q[2]:4.1f} % pas fini {q[3]:4.1f} %"
                    lignes.append(dict(duree=duree, plancher="soir" if soir else "minute", reglage=nom, periode=p, departs=int(f - i), reussi=round(q[0], 1), perdu=round(q[1], 1), arrete=round(q[2], 1), pas_fini=round(q[3], 1)))
                print(f"  {nom:42s}{s}")
    print("\n2. Glissement plus fort quand la limite du jour coupe (2, 20 et 60 $), six mois")
    for nom in ("300 $ par jour, arret du soir sous 500 $", "500 $ par jour, arret du soir sous 700 $"):
        for soir in (True, False):
            r = [parts(tous(D, 0, len(J) - SIX_MOIS, six_mois, *map(float, REGLAGES[nom]), soir, g, 2500.0)) for g in (2.0, 20.0, 60.0)]
            print(f"  {nom} plancher {'le soir' if soir else 'a la minute'} : reussi {' / '.join(f'{q[0]:.0f} %' for q in r)}, perdu {' / '.join(f'{q[1]:.2f} %' for q in r)}")
    # les seances recentes, en vrais dollars
    px, _ = minutes(sys.argv[3]); J, D = preparer(px, [t for t in csv.DictReader(open(sys.argv[4])) if t["jour"] >= DEBUT], None, 2, 3); jours = sorted(j for j in px if j >= DEBUT)
    f30, ici = dans_30_jours(J), len(J)
    print(f"\n3. Depuis le {DEBUT}, en vrais dollars : {ici} seances avec un trade, jusqu'au {J[-1]}")
    for soir in (True, False):
        for nom, (limite, garde) in REGLAGES.items():
            x = float(limite), float(garde), soir, GLISS, 2500.0; a, b = compte(D, 0, f30[0], *x), compte(D, 0, ici, *x); complets = int(np.searchsorted(f30, ici))
            q = tous(D, 0, complets, f30, *x)[:, 0]
            print(f"  plancher {'le soir    ' if soir else 'a la minute'} {nom:42s} depart du {DEBUT} : apres 30 jours {('pas fini', 'perdu', 'reussi', 'arrete')[a[0]]} a {50000 + a[2]:.0f} $ ; sans delai {('pas fini', 'perdu', 'reussi', 'arrete')[b[0]]} a la seance {b[1]} ({J[b[1] - 1]}), {50000 + b[2]:.0f} $"
                  f" ; les {complets} departs suivis 30 jours : {int((q == 2).sum())} reussis, {int((q == 1).sum())} perdus, {int((q == 3).sum())} arretes, {int((q == 0).sum())} pas finis")
    if len(sys.argv) > 5: json.dump(dict(rows=lignes, meta=[dict(label="soir.py", value=Path(__file__).read_text(), type="code", lang="python"), dict(label="Prix", value=f"Minutes du NQ, du 3 janvier 2011 au {J[-1]}")]), open(sys.argv[5], "w"), ensure_ascii=False)
