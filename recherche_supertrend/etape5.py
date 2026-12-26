"""Etape 5 : le Supertrend 10-3 d'origine, 1 MNQ, dans un challenge 50K. Regles : PROTOCOLE.md.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape5.py <dossier prepare par preparer.sh>"""
import csv, json
import numpy as np, pandas as pd
from numba import njit, prange
from etape1 import R, W, charger, trades
FIXE, EOD, SOIR, TRAIL = 0, 1, 2, 3; REGLES = {"intraday fixe": FIXE, "EOD": EOD, "EOD verifie le soir": SOIR, "trailing": TRAIL}
RIEN = 1e12; H = 504; NB = 10000
S = lambda limite=RIEN, part=0.0, pertes=0: np.array([limite, part, pertes], float)                       # limite du jour en $, part de la marge, pertes de suite
SCENARIOS = {"A originale": S(), "B risque restreint": S(part=.25), "C limite et arret": S(400, 0, 2)}
SENSIBILITE = {"B 15 %": S(part=.15), "B 40 %": S(part=.40), "C 300 $, 2 pertes": S(300, 0, 2), "C 500 $, 2 pertes": S(500, 0, 2), "C 400 $, 3 pertes": S(400, 0, 3), "400 $ seule": S(400), "2 pertes seules": S(RIEN, 0, 2)}


def chemins(X, T, ref, frais=3.0):
    """Tous les trades bout a bout. Par minute vecue : gain au mieux, au pire, a l'ouverture ; puis bornes et gain final."""
    O, Hi, Lo, _ = X; M, P, Q, bord, G = [], [], [], [0], []
    for s, sens, a, b, e, x in T.tolist():
        s, a, b = int(s), int(a), int(b); q = 2 * ref / e * sens; h, l = q * (Hi[s, a:b] - e) - frais, q * (Lo[s, a:b] - e) - frais
        M.append(np.maximum(h, l)); P.append(np.minimum(h, l)); Q.append(q * (O[s, a:b] - e) - frais); bord.append(bord[-1] + b - a); G.append(q * (x - e) - frais)
    s = T[:, 0].astype(int); jours = np.unique(s); return jours, (np.concatenate(M), np.concatenate(P), np.concatenate(Q), np.array(bord), np.array(G), np.r_[np.searchsorted(s, jours), len(s)])


def pile_ou_face(D, alea, frais=3.0):
    M, P, Q, bord, G, deb = D; g = alea.random(len(G)) < .5; k = np.repeat(g, np.diff(bord)); f = 2 * frais
    return np.where(k, M, -P - f), np.where(k, P, -M - f), np.where(k, Q, -Q - f), bord, np.where(g, G, -G - f), deb


@njit(cache=True)
def phase(D, seq, a, n, regle, sc, objectif, moitie, retrait, gliss, perte, bloque):
    """Un compte sur les journees seq[a:a+n]. Rend (issue, journees, solde, plus grosse part du meilleur jour).
    issue : 0 pas fini, 1 perdu, 2 objectif ou retrait, 3 arrete par le scenario. objectif = 0 : aucun. retrait > 0 : compte finance."""
    M, P, Q, bord, G, deb = D; solde = haut = best = 0.0
    for i in range(n):
        d = seq[a + i]; jour = 0.0; suite = 0; coupe = False
        sol = -perte if regle == 0 else min(haut - perte, bloque); lim = sc[0]
        if sc[1] > 0:
            lim = sc[1] * (solde - sol)
            if lim < 150: return 3, i, solde, best
        for t in range(deb[d], deb[d + 1]):
            gain = G[t]
            for k in range(bord[t], bord[t + 1]):
                if regle == 3: haut = max(haut, solde + jour + M[k])
                if objectif > 0:
                    z = max(objectif + 50, 2 * best) if moitie else objectif + 50
                    if solde + jour + M[k] >= z and (not moitie or z <= 2 * solde): return 2, i + 1, z, max(best, z - solde)
                sol = -perte if regle == 0 else min(haut - perte, bloque); coup = -lim - jour; mur = -1e15 if regle == 2 else sol - solde - jour
                if P[k] <= max(mur, coup):
                    if mur >= coup: return 1, i + 1, sol, best
                    gain = min(Q[k], coup) - gliss; coupe = True; break
            jour += gain
            if regle != 2 and solde + jour <= sol: return 1, i + 1, solde + jour, best
            suite = suite + 1 if gain <= 0 else 0
            if coupe or (sc[2] > 0 and suite >= sc[2]): break
        solde += jour; best = max(best, jour); haut = max(haut, solde); sol = -perte if regle == 0 else min(haut - perte, bloque)
        if solde <= sol: return 1, i + 1, solde, best
        if objectif > 0 and solde >= objectif and (not moitie or best <= solde / 2): return 2, i + 1, solde, best
        if retrait > 0 and i >= 9 and solde >= retrait and (not moitie or best <= solde / 2): return 2, i + 1, solde, best
    return 0, n, solde, best


@njit(parallel=True, cache=True)
def comptes(D, seqs, n, regle, sc, objectif, moitie, retrait, gliss, perte, bloque):
    r = np.zeros((len(seqs), 4))
    for i in prange(len(seqs)): r[i, 0], r[i, 1], r[i, 2], r[i, 3] = phase(D, seqs[i], 0, n, regle, sc, objectif, moitie, retrait, gliss, perte, bloque)
    return r


@njit(parallel=True, cache=True)
def histoire(D, a, b, n, regle, sc, objectif, moitie, gliss, perte, bloque):
    r = np.zeros((b - a, 4)); seq = np.arange(len(D[5]) - 1)
    for i in prange(b - a): r[i, 0], r[i, 1], r[i, 2], r[i, 3] = phase(D, seq, a + i, min(n[i], len(seq) - a - i), regle, sc, objectif, moitie, 0.0, gliss, perte, bloque)
    return r


def tirer(pool, nb, n, bloc, alea):
    """nb suites de n journees, par blocs, dans la liste pool."""
    k = -(-n // bloc); x = alea.integers(0, len(pool), (nb, k))[:, :, None] + np.arange(bloc); return pool[(x % len(pool)).reshape(nb, -1)[:, :n]]


def resume(r):
    f = lambda k: float((r[:, 0] == k).mean()); m = lambda k, g: float(g(r[r[:, 0] == k, 1])) if (r[:, 0] == k).any() else None
    return dict(reussi=f(2), perdu=f(1), arrete=f(3), pas_fini=f(0), jours_reussite=m(2, np.mean), jours_reussite_mediane=m(2, np.median), jours_perte=m(1, np.mean), jours_perte_mediane=m(1, np.median))


if __name__ == "__main__":
    J, X, ok, ref = charger(); T = trades(X, ok, 10, 3.0, 5); vrai = [(r["jour"], *(float(r[k]) for k in ("sens", "m_in", "m_out", "entree", "sortie"))) for r in csv.DictReader(open(W / "st15.csv"))]
    assert [(J[int(t[0])], *t[1:]) for t in T] == vrai; jours, D = chemins(X, T, ref); _, D7 = chemins(X, T, ref, 7.0); dates = J[jours]; N = len(jours); tout = np.arange(N); print(f"{len(T)} trades identiques au moteur C#, {N} seances")
    POOLS = {"2011-2026": tout, "2019-2026": tout[dates >= "2019-05-06"], "2023-2026": tout[dates >= "2023-01-01"], "61 dernieres": tout[dates >= "2026-09-28"]}; hist, mc, ruine, retr, bandes, annees = [], [], [], [], [], []
    calendaire = np.searchsorted(dates, [str(np.datetime64(d) + np.timedelta64(30, 'D')) for d in dates]) - tout
    # 1. Histoire, dans l'ordre reel
    for sn, sc in {**SCENARIOS, **SENSIBILITE}.items():
        for rn, regle in REGLES.items():
            for hn, n in (("30 jours", calendaire), ("126 seances", np.full(N, 126)), ("504 seances", np.full(N, H))):
                fin = N - (H if hn[0] == "5" else 126)
                for moitie in (False, True):
                    r = histoire(D, 0, fin, n, regle, sc, 3000.0, moitie, 2.0, 2500.0, 100.0)
                    for p, a in (("2011-2026", "2011"), ("2019-2026", "2019-05-06"), ("2023-2026", "2023")): q = dates[:fin] >= a; hist.append(dict(scenario=sn, plancher=rn, duree=hn, consistency=moitie, periode=p, departs=int(q.sum()), **resume(r[q])))
                    if hn[0] == "5" and sn in SCENARIOS and not moitie and regle in (EOD, TRAIL):
                        for y in sorted({d[:4] for d in dates[:fin]}): annees.append(dict(scenario=sn, plancher=rn, annee=y, **resume(r[np.char.startswith(dates[:fin].astype(str), y)])))
    # 2. Monte Carlo
    alea = np.random.default_rng(7)
    faces = [pile_ou_face(D, alea) for _ in range(20)]
    for pn, pool in POOLS.items():
        for bloc in (5, 1, 20) if pn == "2011-2026" else (5,):
            seqs = tirer(pool, NB, 2 * H, bloc, alea)
            for sn, sc in {**SCENARIOS, **(SENSIBILITE if bloc == 5 else {})}.items():
                for rn, regle in REGLES.items():
                    for moitie in (False, True):
                        r = comptes(D, seqs, H, regle, sc, 3000.0, moitie, 0.0, 2.0, 2500.0, 100.0); x = dict(reservoir=pn, bloc=bloc, scenario=sn, plancher=rn, consistency=moitie, **resume(r), en_30_jours=float(((r[:, 0] == 2) & (r[:, 1] <= 21)).mean()))
                        if bloc == 5 and not moitie:
                            x["reussi_couts_severes"] = resume(comptes(D7, seqs, H, regle, sc, 3000.0, False, 0.0, 6.0, 2500.0, 100.0))["reussi"]; x["reussi_perte_2000"] = resume(comptes(D, seqs, H, regle, sc, 3000.0, False, 0.0, 2.0, 2000.0, 100.0))["reussi"]
                            x["pile_ou_face"] = float(np.mean([resume(comptes(f, seqs[k * 500:(k + 1) * 500], H, regle, sc, 3000.0, False, 0.0, 2.0, 2500.0, 100.0))["reussi"] for k, f in enumerate(faces)]))
                        mc.append(x)
                        if bloc == 5 and sn in SCENARIOS:            # compte finance, journees suivantes independantes
                            w = comptes(D, seqs[:, H:], H, regle, sc, 0.0, moitie, 3600.0, 2.0, 2500.0, 100.0); y = resume(w); retr.append(dict(reservoir=pn, scenario=sn, plancher=rn, consistency=moitie, valide=x["reussi"], premier_retrait=y["reussi"], perdu_avant=y["perdu"], arrete=y["arrete"], jours_retrait=y["jours_reussite"], valide_et_retrait=x["reussi"] * y["reussi"]))
                    if bloc == 5 and sn in SCENARIOS:
                        for n in (126, 252): z = comptes(D, seqs, n, regle, sc, 0.0, False, 0.0, 2.0, 2500.0, 100.0); q = z[:, 0]; ruine.append(dict(reservoir=pn, scenario=sn, plancher=rn, seances=n, touche_plancher=float((q == 1).mean()), arrete=float((q == 3).mean()), solde_moyen=float(z[:, 2].mean()), solde_median=float(np.median(z[:, 2]))))
    # 3. Incertitude sur l'histoire elle-meme
    for pn in ("2011-2026", "2023-2026"):
        c = {}
        for _ in range(100):
            seqs = tirer(tirer(POOLS[pn], 1, len(POOLS[pn]), 60, alea)[0], 1000, H, 5, alea)
            for sn, sc in SCENARIOS.items():
                for rn, regle in REGLES.items(): c.setdefault((sn, rn), []).append(resume(comptes(D, seqs, H, regle, sc, 3000.0, False, 0.0, 2.0, 2500.0, 100.0))["reussi"])
        bandes += [dict(reservoir=pn, scenario=a, plancher=b, reussi_5=float(np.quantile(v, .05)), reussi_95=float(np.quantile(v, .95))) for (a, b), v in c.items()]
    # gain par an sans plancher, pour les compromis
    gain = []
    for sn, sc in SCENARIOS.items():
        for p, pool in list(POOLS.items())[:3]:
            v = np.array([phase(D, np.array([d]), 0, 1, 0, S(400 if sn[0] == "C" else RIEN, 0, sc[2]), 0.0, False, 0.0, 2.0, 1e9, 100.0)[2] for d in pool]) if sn[0] != "B" else None
            if v is not None: cum = np.r_[0, v.cumsum()]; gain.append(dict(scenario=sn, periode=p, par_an=v.mean() * 252, pire_baisse_soir=(cum - np.maximum.accumulate(cum)).min(), pire_jour=v.min()))
    out = {"histoire": hist, "annees": annees, "monte_carlo": mc, "ruine": ruine, "retraits": retr, "incertitude": bandes, "gain_sans_compte": gain}
    for k, v in out.items(): pd.DataFrame(v).round(4).to_csv(R / f"etape5_{k}.csv", index=False)
