"""Supertrend : quelle limite de perte evite de perdre un compte 50K ? Regle fixee avant le calcul : LIMITES.md.
Usage : uv run --no-project --with numba python bilan_robots/limites.py <minutes NQ> <trades du moteur> [<minutes ES>]
Chaque trade est ramene au dernier prix connu : 1 MNQ = 2 $ le point, 3 $ de frais ; 1 MES = 5 $ le point, 4,50 $ de frais.
Prudence : dans chaque minute, le mieux est compte avant le pire."""
import csv, datetime, gzip, sys
import numpy as np
from numba import njit

N, PERTE, BLOQUE, OBJECTIF, SIX_MOIS, RIEN = 390, 2500.0, 100.0, 3000.0, 126, 1e12


def minutes(chemin):
    """{jour: tableau 390 x (o, h, l, c)}, vide (NaN) aux minutes absentes ; et la derniere cloture."""
    d, c = {}, 0.0
    with gzip.open(chemin, "rt") as f:
        for r in csv.reader(f):
            if r[0] == "t": continue
            m = int(r[0][11:13]) * 60 + int(r[0][14:16]) - 570
            if 0 <= m < N:
                if r[0][:10] not in d: d[r[0][:10]] = np.full((N, 4), np.nan)
                c = float(r[4]); d[r[0][:10]][m] = float(r[1]), float(r[2]), float(r[3]), c
    return d, c


def preparer(px, trades, ref, point, frais, prix_du_robot=True):
    """Les trades mis bout a bout : pour chaque minute vecue, gain au mieux, au pire et a l'ouverture, en dollars d'aujourd'hui (ref None : vrais dollars du jour)."""
    mieux, pire, ouv, bord, gains, jours = [], [], [], [0], [], []
    for t in trades:
        d = px.get(t["jour"])
        if d is None: continue
        s, a, b, e, x = int(t["sens"]), int(t["m_in"]), int(t["m_out"]), float(t["entree"]), float(t["sortie"])
        if not prix_du_robot:                      # meme signal, prix d'un autre contrat
            e, x = d[a, 0], (d[384, 3] if b >= 385 else d[b, 0])
            if np.isnan(e) or np.isnan(x): continue
        fin = b if b >= 385 or abs(d[b, 0] - x) < 1e-9 else b + 1
        w = d[a:min(fin, N)]; w = w[~np.isnan(w[:, 0])]
        if not len(w): w = np.full((1, 4), e)
        v = lambda p: point * (ref or e) * s * (p - e) / e - frais
        mieux.append(v(w[:, 1] if s > 0 else w[:, 2])); pire.append(v(w[:, 2] if s > 0 else w[:, 1])); ouv.append(v(w[:, 0]))
        bord.append(bord[-1] + len(w)); gains.append(v(x)); jours.append(t["jour"])
    J = sorted(set(jours)); rang = np.searchsorted(J, jours); dates = [datetime.date.fromisoformat(j) for j in J]
    debut = np.searchsorted(rang, np.arange(len(J) + 1))
    semaine = np.array([(d - datetime.timedelta(d.weekday())).toordinal() for d in dates]); mois = np.array([d.year * 12 + d.month for d in dates])
    return J, (np.concatenate(mieux), np.concatenate(pire), np.concatenate(ouv), np.array(bord), np.array(gains), debut, semaine, mois)


@njit(cache=True)
def vivre(D, depart, n, R, gliss, plancher, objectif, soirs):
    """Un compte, seance apres seance. R = limites (jour, trade, semaine, mois, pause : baisse, pause : seances, arret, arret qui suit le plancher).
    Rend (issue, solde, pire baisse a la minute, seances jouees) ; issue 0 en cours, 1 perdu, 2 objectif atteint, 3 robot arrete."""
    M, P, Q, bord, G, debut, semaine, mois = D
    solde = haut = ref = creux = ws = wm = 0.0; cs = cm = -1; reprise = -1; jouees = 0
    for d in range(depart, min(depart + n, len(debut) - 1)):
        if semaine[d] != cs: cs = semaine[d]; ws = 0.0
        if mois[d] != cm: cm = mois[d]; wm = 0.0
        if d >= reprise and reprise >= 0: ref = solde; reprise = -1
        jour = 0.0
        if reprise < 0 and min(R[2] + ws, R[3] + wm) > 0:
            jouees += 1; periode = max(-R[0], -R[2] - ws, -R[3] - wm)
            for t in range(debut[d], debut[d + 1]):
                gain = 0.0; fini = False
                for k in range(bord[t] - 1, bord[t + 1]):              # premier tour : avant d'entrer, une limite est-elle deja atteinte ?
                    if k >= bord[t]: haut = max(haut, solde + jour + M[k]); ref = max(ref, solde + jour + M[k])
                    arret = (min(haut, BLOQUE + PERTE) if R[7] else haut) - R[6] - solde; pause = ref - R[4] - solde
                    tout = max(periode, pause, arret) - jour          # gain du trade ou une limite du compte coupe tout
                    if k < bord[t]:
                        if tout >= 0: fini = True; break
                        gain = G[t]; continue
                    sol = min(haut - PERTE, BLOQUE) - solde - jour; seuil = max(tout, -R[1])
                    if plancher and P[k] <= sol and sol >= seuil: return 1, solde + jour + sol, min(creux, solde + jour + sol - haut), jouees
                    if P[k] <= seuil: gain = min(Q[k], seuil) - gliss; fini = tout >= -R[1]; creux = min(creux, solde + jour + gain - haut); break
                    creux = min(creux, solde + jour + P[k] - haut)
                jour += gain
                if plancher and solde + jour <= min(haut - PERTE, BLOQUE): return 1, solde + jour, creux, jouees
                if solde + jour >= objectif: return 2, solde + jour, creux, jouees
                if fini:
                    if arret >= max(periode, pause): soirs[d - depart:] = solde + jour; return 3, solde + jour, creux, jouees
                    if pause >= periode: reprise = d + 1 + int(R[5])
                    break
        solde += jour; ws += jour; wm += jour; haut = max(haut, solde); ref = max(ref, solde)
        if len(soirs): soirs[d - depart] = solde
    return 0, solde, creux, jouees


@njit(cache=True)
def departs(D, a, b, R, gliss, objectif):
    """Un compte ouvert a chaque seance de a a b, suivi six mois : issue de chacun."""
    r = np.zeros(max(b - a, 0), np.int64); vide = np.zeros(0)
    for i in range(a, b): r[i - a] = vivre(D, i, SIX_MOIS, R, gliss, True, objectif, vide)[0]
    return r


def R(jour=RIEN, trade=RIEN, semaine=RIEN, mois=RIEN, baisse=RIEN, pause=0, arret=RIEN, suit=0): return np.array([jour, trade, semaine, mois, baisse, pause, arret, suit], float)


CHOIX = {"Sans limite": R(), **{f"Jour {x}": R(jour=x) for x in (200, 300, 400, 500, 600, 800, 1000)}, **{f"Trade {x}": R(trade=x) for x in (150, 200, 250, 300, 400, 500)},
         **{f"Semaine {x}": R(semaine=x) for x in (500, 750, 1000, 1500)}, **{f"Mois {x}": R(mois=x) for x in (1000, 1500, 2000)},
         **{f"Pause {n} seances apres -1000": R(baisse=1000, pause=n) for n in (5, 10, 20)},
         "Trade 250 + jour 500": R(jour=500, trade=250), "Jour 300 + semaine 750": R(jour=300, semaine=750), "Jour 400 + semaine 1000": R(jour=400, semaine=1000), "Jour 300 + mois 1500": R(jour=300, mois=1500)}
ARRETS = {f"Arret definitif a -{x}{f', jour {j}' if j < RIEN else ''}": R(jour=j, arret=x) for j in (RIEN, 300, 400) for x in (1000, 1500, 2000)}
# Ajoute apres les premiers resultats : l'arret suit le plancher, donc il se bloque aussi (50 600 $ quand il reste 500 $ de marge).
ARRETS |= {f"Arret a 500 du plancher{f', jour {j}' if j < RIEN else ''}": R(jour=j, arret=2000, suit=1) for j in (RIEN, 300, 400)}


def le_soir(D): return (np.full(len(D[0]), -RIEN), *D[1:])      # plancher qui ne suit que le solde du soir, et pas les gains en cours


def pile_ou_face(D, alea, frais):
    """Les memes trades aux memes minutes, le sens de chacun tire au sort."""
    M, P, Q, bord, G = D[:5]; garde = alea.random(len(G)) < .5; k = np.repeat(garde, np.diff(bord)); x = 2 * frais
    return np.where(k, M, -P - x), np.where(k, P, -M - x), np.where(k, Q, -Q - x), bord, np.where(garde, G, -G - x), *D[5:]


def mesurer(J, D, regles, gliss, periodes):
    out = {}
    for nom, r in regles.items():
        out[nom] = {}
        for a, b in periodes:
            i, j = np.searchsorted(J, a), np.searchsorted(J, b, "right"); soirs = np.zeros(j - i)
            _, total, minute, jouees = vivre(D, i, j - i, r, gliss, False, RIEN, soirs)
            haut = np.maximum(np.maximum.accumulate(soirs), 0); f = max(j - SIX_MOIS, i)
            q = departs(D, i, f, r, gliss, RIEN); c = departs(D, i, f, r, gliss, OBJECTIF); an = np.array([x[:4] for x in J[i:f]])
            out[nom][a, b] = dict(total=total, par_an=total / (j - i) * 252, minute=minute, soir=(soirs - haut).min(), jouees=jouees / (j - i), perdu=(q == 1).mean() if len(q) else np.nan,
                                  arrete=(q == 3).mean() if len(q) else np.nan, reussi=(c == 2).mean() if len(c) else np.nan, rate=(c == 1).mean() if len(c) else np.nan,
                                  annees={y: (q[an == y] == 1).mean() for y in sorted(set(an))})
    return out


def tableau(res, periodes, noms=None):
    print(f"{'':34s}" + "".join(f" | {a[:7]} -> {b[:7]} : perdus, $/an, pire baisse le soir / a la minute, challenge reussi / perdu" for a, b in periodes))
    for nom in noms or res:
        print(f"{nom:34s}" + "".join(f" | {v['perdu']:4.0%} {v['par_an']:+7.0f} {v['soir']:+7.0f} / {v['minute']:+7.0f}  {v['reussi']:4.0%} / {v['rate']:4.0%}{'' if v['arrete'] != v['arrete'] or not v['arrete'] else f' arrete {v['arrete']:.0%}'}" for v in (res[nom][p] for p in periodes)))


if __name__ == "__main__":
    px, ref = minutes(sys.argv[1]); trades = list(csv.DictReader(open(sys.argv[2]))); J, D = preparer(px, trades, ref, 2, 3)
    A, B, C = ("2011-01-01", "2022-12-31"), ("2023-01-01", J[-1]), ("2025-10-01", J[-1])
    print(f"NQ : {len(J)} seances, {len(D[4])} trades, du {J[0]} au {J[-1]}, ramenes a {ref} points ; gain moyen {D[4].sum() / len(J):+.1f} $ par seance")
    res = mesurer(J, D, CHOIX, 2.0, (A, B, C)); base = res["Sans limite"]
    print("\n1. Choix sur 2011-2022, verification sur 2023-2026"); tableau(res, (A, B))
    permis = [n for n in res if n != "Sans limite" and res[n][A]["par_an"] >= base[A]["par_an"] / 2]; choisie = min(permis, key=lambda n: res[n][A]["perdu"]); v = res[choisie][B]
    print(f"\nCHOISIE sur 2011-2022 : {choisie} ; VERIFICATION 2023-2026 : perdus {v['perdu']:.1%} contre {base[B]['perdu']:.1%}, gain {v['par_an']:+.0f} $/an -> {'ACCEPTEE' if v['perdu'] < base[B]['perdu'] and v['par_an'] > 0 else 'REFUSEE'}")
    print("\n2. Arret definitif"); tableau(mesurer(J, D, ARRETS, 2.0, (A, B)), (A, B))
    print("\n3. Les 15 derniers mois (deja vus)")
    for n in res: print(f"{n:34s} | {res[n][C]['total']:+7.0f} $, pire baisse le soir {res[n][C]['soir']:+7.0f}, a la minute {res[n][C]['minute']:+7.0f}, jours joues {res[n][C]['jouees']:.0%}")
    print("\n4. Comptes perdus par annee de depart"); noms = ["Sans limite", "Jour 300", "Jour 400", choisie]
    print(f"{'':34s} " + " ".join(y[2:] for p in (A, B) for y in base[p]["annees"]))
    for n in dict.fromkeys(noms): print(f"{n:34s} " + " ".join(f"{100 * x:2.0f}" for p in (A, B) for x in res[n][p]["annees"].values()))
    print("\n5. Plancher suivi le soir seulement (Bulenox), et le meme robot a pile ou face (30 tirages)")
    alea = np.random.default_rng(7); hasard = [pile_ou_face(D, alea, 3) for _ in range(30)]
    for n, r in (("Sans limite", CHOIX["Sans limite"]), ("Jour 300", CHOIX["Jour 300"]), ("Jour 400", CHOIX["Jour 400"]), ("Arret a 500 du plancher, jour 300", ARRETS["Arret a 500 du plancher, jour 300"])):
        for a, b in (A, B):
            i, f = np.searchsorted(J, a), np.searchsorted(J, b, "right") - SIX_MOIS; part = lambda d, but, issue: (departs(d, i, f, r, 2.0, but) == issue).mean()
            print(f"{n:34s} {a[:4]}-{b[:4]} : suivi a la minute, perdus {part(D, RIEN, 1):4.0%}, +3 000 $ atteints {part(D, OBJECTIF, 2):4.0%} (pile ou face {np.mean([part(h, OBJECTIF, 2) for h in hasard]):4.0%}) ; suivi le soir, perdus {part(le_soir(D), RIEN, 1):4.0%}, +3 000 $ atteints {part(le_soir(D), OBJECTIF, 2):4.0%}")
    if len(sys.argv) > 3:
        ps, rs = minutes(sys.argv[3]); fin = max(ps); E = ("2023-01-01", fin); communs = [t for t in trades if t["jour"] in ps]
        Jm, Dm = preparer(ps, communs, rs, 5, 4.5, False); Jn, Dn = preparer(px, communs, px[fin][389, 3], 2, 3)
        quelques = {n: r for n, r in CHOIX.items() if n in ("Sans limite", "Jour 200", "Jour 300", "Jour 400", "Jour 500")}
        print(f"\n6. 1 MES a la place de 1 MNQ, memes signaux, prix du {fin} ({rs} et {px[fin][389, 3]} points)")
        print("1 MES"); tableau(mesurer(Jm, Dm, quelques, 5.0, (A, E)), (A, E)); print("1 MNQ"); tableau(mesurer(Jn, Dn, quelques, 2.0, (A, E)), (A, E))
