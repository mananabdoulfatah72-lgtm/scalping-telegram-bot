"""Quel candidat pour un challenge futures 50K ? Hypotheses : registre CH-*. Usage : python labo/challenge.py
Compte generique : +3 000 $ avant -2 500 $ ; plancher suivi le soir (EOD) ou sur le plus haut latent (trailing), bloque a +100 $, touche pendant la seance = perdu.
Toute decision est executee a l'ouverture de la minute suivante. 1 MNQ, 3 $ par aller-retour, gains ramenes au prix du 23 decembre 2026. N'envoie aucun ordre."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit, prange
sys.path.insert(0, str(Path(__file__).parent))
import benchmarks as B, donnees as D, phase6 as F, stats as S
VERSION = "1.0"; R = Path(__file__).parent / "resultats"; EOD, TRAIL = 0, 1; H = 504; NB = 10000; RES = {"2011-2022": ("2011", "2022-12-31"), "2023-2026": ("2023", "2026-12-23")}


@njit(cache=True)
def _chemins(O, Hi, Lo, C, s, sens, a, b, dollars, frais, limite, gliss):
    """Valeur du jour, en $, au mieux et au pire de chaque minute (realise + latent), gain du jour, nombre de trades. a : minute d'entree (a l'ouverture) ; b : minute de sortie (a l'ouverture), ou negatif : sortie a la cloture de la minute -b."""
    n, K = O.shape; mi, ma, g, nt = np.zeros((n, K)), np.zeros((n, K)), np.zeros(n), np.zeros(n, np.int64); stop = np.zeros(n, np.bool_); lib = np.zeros(n, np.int64)
    for t in range(len(s)):
        d = s[t]
        if stop[d]: continue
        clot = b[t] < 0; fin = -b[t] if clot else b[t] - 1; e = O[d, a[t]]; q = dollars * sens[t] / e; base = g[d]; coupe = False; nt[d] += 1
        for k in range(lib[d], a[t]): mi[d, k] = ma[d, k] = base
        for k in range(a[t], fin + 1):
            x, y = base + q * (Hi[d, k] - e) - frais, base + q * (Lo[d, k] - e) - frais; ma[d, k], mi[d, k] = max(x, y), min(x, y)
            if mi[d, k] <= -limite: g[d] = min(base + q * (O[d, k] - e) - frais, -limite) - gliss; mi[d, k] = min(mi[d, k], -limite); coupe = True; lib[d] = k + 1; break
        if coupe: stop[d] = True
        else: g[d] = base + q * ((C[d, fin] if clot else O[d, b[t]]) - e) - frais; lib[d] = fin + 1
    for d in range(n):
        for k in range(lib[d], K): mi[d, k] = ma[d, k] = g[d]
    return mi, ma, g, nt


@njit(parallel=True, cache=True)
def comptes(L, M, G, N, seqs, regle, objectif, retrait, perte, bloque, secours, frein, inactif):
    """L, M : [jeu, seance, minute] ; jeu 0 : strategie ; 1 : secours (apres `secours` seances sans trade) ; 2 : taille de frein (marge < frein).
    Issue : 0 pas fini, 1 perdu, 2 reussi, 3 perdu par inactivite ; duree ; solde ; plus longue suite de seances sans trade."""
    r = np.zeros((len(seqs), 4)); K = L.shape[2]
    for i in prange(len(seqs)):
        solde = haut = 0.0; sans = long = 0; issue = 0; j = 0
        for j in range(seqs.shape[1]):
            d = seqs[i, j]
            if d < 0: j -= 1; break
            z = 1 if secours > 0 and sans >= secours else 2 if frein > 0 and solde - min(haut - perte, bloque) < frein else 0
            if N[z, d] > 0:
                for k in range(K):
                    if regle == 1: haut = max(haut, solde + M[z, d, k])
                    if objectif > 0 and solde + M[z, d, k] >= objectif + 50: issue = 2; solde = objectif + 50; break
                    if solde + L[z, d, k] <= min(haut - perte, bloque): issue = 1; solde = min(haut - perte, bloque); break
                if issue: break
                solde += G[z, d]; haut = max(haut, solde); sans = 0
                if solde <= min(haut - perte, bloque): issue = 1; break
                if objectif > 0 and solde >= objectif: issue = 2; break
            else: sans += 1; long = max(long, sans)
            if inactif > 0 and sans >= inactif: issue = 3; break
            if retrait > 0 and j >= 9 and solde >= retrait: issue = 2; break
        r[i, 0], r[i, 1], r[i, 2], r[i, 3] = issue, j + 1, solde, long
    return r


class Monde:
    def __init__(s, ref=B.REF):
        m = B.nq_complet(); u = ~np.isnan(m.c); s.ok = u[:, 0] & u[:, -1] & (u.sum(1) >= 370); s.m, s.J, s.ref = m, m.J, ref; c = pd.DataFrame(m.c).ffill(axis=1).to_numpy(); s.X = tuple(np.ascontiguousarray(np.where(u, x, c)) for x in (m.o, m.h, m.l)) + (np.ascontiguousarray(c),)
        s.X = tuple(np.nan_to_num(x, nan=1.0) for x in s.X); s.pos = {j: i for i, j in enumerate(m.J)}; T = B.supertrend(m); z = [B.zone(m, a, b) for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))]; f = lambda t: s.table(t, 385, 384); g = lambda t: s.table(t.assign(m_in=t.m_in + 1, m_out=np.where(t.m_out == 389, 390, t.m_out + 1)), 390, 389)
        s.T = {"Supertrend A": f(T), "C inverse": f(T[T.c_inverse]), "Zone": g(z[0]), "Zone + C2": g(z[1]), "Zone + Q1": g(z[2]), "Zone + C2 + Q1": g(z[3])}

    def table(s, t, borne, cloture): b = t.m_out.to_numpy(int); return np.array([s.pos[j] for j in t.jour]), t.sens.to_numpy(float), t.m_in.to_numpy(int), np.where(b >= borne, -cloture, b)

    def jeu(s, nom, limite=1e12, n=1, retard=0, frais=3.0, faces=None, X=None, dollars=None, gliss=2.0):
        d, e, a, b = s.T[nom]
        if faces is not None: e = np.where(faces, e, -e)
        if retard: k = a + retard < np.where(b < 0, -b, b + retard); a, b = a + retard, np.where(b < 0, b, b + retard); d, e, a, b = d[k], e[k], a[k], b[k]
        return _chemins(*(X or s.X), d, e, a, b, n * (dollars or 2 * s.ref), n * frais, limite, n * gliss)

    def seances(s, a, z): return np.flatnonzero(s.ok & (s.J >= a) & (s.J <= z))


def pile(*j): j = list(j) + [j[0]] * (3 - len(j)); return tuple(np.ascontiguousarray(np.stack([x[i] for x in j])) for i in range(4))


def tirer(pool, nb, n, bloc, r): k = -(-n // bloc); return pool[((r.integers(0, len(pool), (nb, k))[:, :, None] + np.arange(bloc)) % len(pool)).reshape(nb, -1)[:, :n]]


def jouer(P, seqs, regle, objectif=3000.0, retrait=0.0, perte=2500.0, secours=0, frein=0.0, inactif=0): return comptes(*P, seqs, regle, objectif, retrait, perte, 100.0, secours, frein, inactif)


def resume(r): z = r[:, 0]; g = r[z == 2, 1]; return dict(reussi=(z == 2).mean(), perdu=(z == 1).mean(), pas_fini=(z == 0).mean(), jours_median=np.median(g) if len(g) else np.nan, en_22_seances=((z == 2) & (r[:, 1] <= 22)).mean(), en_66_seances=((z == 2) & (r[:, 1] <= 66)).mean(), perdu_en_22=((z == 1) & (r[:, 1] <= 22)).mean(), cinq_seances_vides=(r[:, 3] >= 5).mean())


def somme(a, b): return tuple(x + y for x, y in zip(a, b))


def mes(W, limite=1000.0):
    """Zone decidee sur le NQ, executee sur le MES (5 $ par point, 4,50 $ par aller-retour). Rend le jeu et les seances ou l'ES existe."""
    E = D.charger("ES"); p = {j: i for i, j in enumerate(E.J)}; k = np.array([p.get(j, -1) for j in W.J]); f = lambda x: np.where(k[:, None] >= 0, x[k], np.nan); c = pd.DataFrame(f(E.c)).ffill(axis=1).to_numpy(); u = ~np.isnan(f(E.c))
    X = tuple(np.ascontiguousarray(np.nan_to_num(np.where(u, f(x), c), nan=1.0)) for x in (E.o, E.h, E.l)) + (np.ascontiguousarray(np.nan_to_num(c, nan=1.0)),); return W.jeu("Zone", limite, X=X, dollars=5 * float(E.c[E.valide][-1, -1]), frais=4.5), (k >= 0) & u[:, 0]


CASES = [(p, q) for p in RES for q in (EOD, TRAIL)]; NOM = {EOD: "EOD", TRAIL: "trailing"}


def taux(P, SQ, **k): return {f"{NOM[q]} {p}": float((jouer(P, SQ[p][:, :H], q, **k)[:, 0] == 2).mean()) for p, q in CASES}


if __name__ == "__main__":
    W = Monde(); r = np.random.default_rng(7); POOL = {p: W.seances(*v) for p, v in RES.items()}; SQ = {p: tirer(v, NB, 2 * H, 5, r) for p, v in POOL.items()}; Z = W.jeu("Zone", 1000); A, C = W.jeu("Supertrend A"), W.jeu("C inverse"); MES, avec_es = mes(W)
    J = {"Zone": (pile(Z), {}), "C inverse": (pile(C), {}), "Supertrend A": (pile(A), {}), "Supertrend, limite 400 $": (pile(W.jeu("Supertrend A", 400)), {}), "S1 zone + Supertrend A en secours": (pile(Z, somme(Z, A)), dict(secours=2)), "S2 zone + C inverse en secours": (pile(Z, somme(Z, C)), dict(secours=2)),
         "F zone, frein MES": (pile(Z, Z, MES), dict(frein=1750.0)), "C2 zone": (pile(W.jeu("Zone + C2", 1000)), {}), "Q1 zone": (pile(W.jeu("Zone + Q1", 1000)), {}), "Zone + C2 + Q1 (choisie apres coup)": (pile(W.jeu("Zone + C2 + Q1", 1000)), {})}
    PES = {p: v[avec_es[v]] for p, v in POOL.items()}; SES = {p: tirer(v, NB, 2 * H, 5, np.random.default_rng(8)) for p, v in PES.items()}
    # 1. taux de reussite, duree, pile ou face, retrait
    b = []
    for n, (P, k) in J.items():
        for p, q in CASES:
            S0 = SES if n[0] == "F" else SQ; x = jouer(P, S0[p][:, :H], q, **k); y = jouer(P, S0[p][:, H:], q, objectif=0.0, retrait=3600.0, **k); b.append(dict(candidat=n, periode=p, plancher=NOM[q], **resume(x), premier_retrait=(y[:, 0] == 2).mean(), reussi_et_retire=(x[:, 0] == 2).mean() * (y[:, 0] == 2).mean(), perte_2000=(jouer(P, S0[p][:, :H], q, perte=2000.0, **k)[:, 0] == 2).mean()))
    T = pd.DataFrame(b); base = T[T.candidat == "Zone"].set_index(["periode", "plancher"]).reussi
    f = {}; noms = {"Zone": ("Zone", 1000), "C inverse": ("C inverse", 1e12), "Supertrend A": ("Supertrend A", 1e12)}
    for n, (t, lim) in noms.items():
        for i in range(20):
            g = pile(W.jeu(t, lim, faces=np.random.default_rng(100 + i).random(len(W.T[t][0])) < .5))
            for p, q in CASES: f.setdefault((n, p, NOM[q]), []).append((jouer(g, SQ[p][i * 500:(i + 1) * 500, :H], q)[:, 0] == 2).mean())
    T["pile_ou_face"] = [np.mean(f[k]) if (k := (x.candidat, x.periode, x.plancher)) in f else np.nan for x in T.itertuples()]
    g = {n: pile(W.jeu(t, lim, retard=1, frais=7.0, gliss=6.0)) for n, (t, lim) in noms.items()}; T["couts_severes"] = [(jouer(g[x.candidat], SQ[x.periode][:, :H], EOD if x.plancher == "EOD" else TRAIL)[:, 0] == 2).mean() if x.candidat in g else np.nan for x in T.itertuples()]
    # 2. les deux hypotheses inscrites
    HB = 300; moy = lambda P, k, sq: np.mean([(jouer(P, sq, q, **k)[:, 0] == 2).mean() for q in (EOD, TRAIL)]); d = {}
    for i in range(HB):
        q_ = np.random.default_rng(1000 + i); sq = tirer(tirer(POOL["2011-2022"], 1, len(POOL["2011-2022"]), 60, q_)[0], 600, H, 5, q_); z = moy(*J["Zone"], sq)
        for n in ("C inverse", "Supertrend A"): d.setdefault(n, []).append(z - moy(*J[n], sq))
        for n in [n for n in J if n[:2] in ("S1", "S2", "C2", "Q1")]: d.setdefault(n, []).append(moy(*J[n], sq) - z)
        q_ = np.random.default_rng(5000 + i); sq = tirer(tirer(PES["2011-2022"], 1, len(PES["2011-2022"]), 60, q_)[0], 600, H, 5, q_); n = "F zone, frein MES"; d.setdefault(n, []).append(moy(*J[n], sq) - moy(*J["Zone"], sq))
    zes = {(p, NOM[q]): (jouer(J["Zone"][0], SES[p][:, :H], q)[:, 0] == 2).mean() for p, q in CASES}; b = []
    for n, x in d.items():
        t = T[T.candidat == n].set_index(["periode", "plancher"]).reussi; z = pd.Series(zes) if n[0] == "F" else base; e = (z - t if n in noms else t - z).reindex(base.index); m = e.groupby(level=0).mean(); ok = m["2011-2022"] >= .05 and (m["2023-2026"] > 0 if n in noms else m["2023-2026"] >= .05 and (e >= 0).all())
        b.append(dict(hypothese="CH-CANDIDAT : zone moins" if n in noms else "CH-AJOUT", comparaison=n, **{f"ecart {a} {c}": v for (a, c), v in e.items()}, moyenne_2011_2022=m["2011-2022"], moyenne_2023_2026=m["2023-2026"], borne_5=np.quantile(x, .05), borne_95=np.quantile(x, .95), p=(1 + (np.array(x) <= 0).sum()) / (HB + 1), tailles_ok=bool(ok)))
    Hy = pd.DataFrame(b); Hy["p_holm"] = Hy.groupby("hypothese").p.transform(lambda x: S.holm(x.to_numpy())); Hy["verdict"] = np.where(Hy.tailles_ok & (Hy.p_holm < .05), "critere rempli", "non")
    # 3. histoire reelle : un depart a chaque seance
    tout = W.seances("2011", "2026-12-23"); b = []
    for n in ("Zone", "Supertrend A", "Supertrend, limite 400 $", "C inverse", "Zone + C2 + Q1 (choisie apres coup)", "S1 zone + Supertrend A en secours", "S2 zone + C inverse en secours"):
        for nom, a, z in (("2011-2022", "2011-02", "2022-12-31"), ("2023-2026", "2023", "2026-11-20"), ("oct. 2025 - nov. 2026", "2025-10-01", "2026-11-20")):
            i = np.flatnonzero((W.J[tout] >= a) & (W.J[tout] <= z)); s = np.array([np.r_[tout[k:k + H], np.full(max(0, H - len(tout[k:k + H])), -1)] for k in i])
            for q in (EOD, TRAIL): x = jouer(J[n][0], s, q, **J[n][1]); b.append(dict(candidat=n, departs=nom, plancher=NOM[q], nombre=len(i), **resume(x)))
    V = pd.DataFrame(b)
    # 4. gains bruts, sans compte
    b = []
    for n, x in (("Zone", Z), ("C inverse", C), ("Supertrend A", A)):
        for p, v in POOL.items(): y = x[2][v]; c = np.r_[0, y.cumsum()]; b.append(dict(candidat=n, periode=p, gain_par_an=252 * y.mean(), sharpe=y.mean() / y.std() * 252 ** .5, t=S.t_hac(y), seances_avec_trade=(x[3][v] > 0).mean(), pire_baisse_du_soir=(c - np.maximum.accumulate(c)).min(), pire_jour=y.min(), ecart_type_jour=y.std()))
    B_ = pd.DataFrame(b)
    for n, x in (("taux", T), ("hypotheses", Hy), ("histoire", V), ("gains", B_)): x.round(4).to_csv(R / f"challenge_{n}.csv", index=False)
    pd.set_option("display.width", 330); pd.set_option("display.max_columns", 60); [print(x.round(3).to_string(), "\n") for x in (T, Hy, V, B_)]
