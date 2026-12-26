"""Etape 11 : axe 5, risque et challenge pour A et C inverse. Regles : PROTOCOLE.md.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape11.py <dossier prepare par preparer.sh>"""
import json
import numpy as np, pandas as pd
from numba import njit, prange
from etape1 import FINAL, R
from etape5 import EOD, H, REGLES, TRAIL, chemins, phase as phase5, pile_ou_face, resume, tirer
from etape7 import supertrend
from etape10 import prepare
RIEN = 1e12; Z0 = dict(jour=RIEN, part=0.0, pic=0.0, seuil=0.0)
VAR = {"L1": [("400", dict(jour=400)), ("300", dict(jour=300)), ("500", dict(jour=500))], "L2": [("25 %", dict(part=.25)), ("15 %", dict(part=.15)), ("40 %", dict(part=.40))], "P1": [("4", 4), ("3", 3), ("5", 5), ("6", 6)], "P2": [("20", 20), ("10", 10), ("40", 40)], "P3": [("300", 300), ("200", 200), ("400", 400)],
       "P4": [("400", dict(pic=400)), ("300", dict(pic=300)), ("600", dict(pic=600))], "P5": [("1500", dict(seuil=1500)), ("1000", dict(seuil=1000)), ("2000", dict(seuil=2000))]}


@njit(cache=True)
def phase(D, seq, n, regle, sc, objectif, retrait, perte, bloque):
    """Comme etape5.phase (sans consistency), avec en plus pic (P4) et seuil (P5). sc = [jour, part, pic, seuil]."""
    M, P, Q, bord, G, deb = D; solde = haut = 0.0
    for i in range(n):
        d = seq[i]; jour = pj = 0.0; coupe = False; sol = -perte if regle == 0 else min(haut - perte, bloque); lim = sc[0]
        if sc[1] > 0:
            lim = sc[1] * (solde - sol)
            if lim < 150: return 3, i, solde
        if sc[3] > 0 and solde >= sc[3]: lim = min(lim, solde / 2)
        for t in range(deb[d], deb[d + 1]):
            gain = G[t]
            for k in range(bord[t], bord[t + 1]):
                if regle == 3: haut = max(haut, solde + jour + M[k])
                if objectif > 0 and solde + jour + M[k] >= objectif + 50: return 2, i + 1, objectif + 50
                sol = -perte if regle == 0 else min(haut - perte, bloque); coup = -lim - jour; mur = -1e15 if regle == 2 else sol - solde - jour
                if sc[2] > 0 and pj >= sc[2]: coup = max(coup, pj / 2 - jour)
                if P[k] <= max(mur, coup):
                    if mur >= coup: return 1, i + 1, sol
                    gain = min(Q[k], coup) - 2.0; coupe = True; break
                pj = max(pj, jour + M[k])
            jour += gain
            if regle != 2 and solde + jour <= sol: return 1, i + 1, solde + jour
            if coupe: break
        solde += jour; haut = max(haut, solde); sol = -perte if regle == 0 else min(haut - perte, bloque)
        if solde <= sol: return 1, i + 1, solde
        if objectif > 0 and solde >= objectif: return 2, i + 1, solde
        if retrait > 0 and i >= 9 and solde >= retrait: return 2, i + 1, solde
    return 0, n, solde


@njit(parallel=True, cache=True)
def comptes(D, seqs, regle, sc, objectif, retrait, perte, bloque):
    r = np.zeros((len(seqs), 3))
    for i in prange(len(seqs)): r[i, 0], r[i, 1], r[i, 2] = phase(D, seqs[i], seqs.shape[1], regle, sc, objectif, retrait, perte, bloque)
    return r


@njit(cache=True)
def journees(D, sc):
    """Resultat de chaque seance sans compte (plancher tres loin)."""
    n = len(D[5]) - 1; r = np.zeros(n)
    for d in range(n): r[d] = phase(D, np.array([d]), 1, 0, sc, 0.0, 0.0, 1e9, 100.0)[2]
    return r


def pause(jour, g, pris, N):
    """P1 : masque des trades pris ; apres N pertes de suite, rien jusqu'a la fin de la seance suivante."""
    m = pris.copy(); k = 0; fin = -1
    for t in range(len(g)):
        if not pris[t]: continue
        if jour[t] <= fin: m[t] = False; continue
        k = k + 1 if g[t] <= 0 else 0
        if k >= N: fin = jour[t] + 1; k = 0
    return m


def courbe(jour, g, pris, L, n):
    """P2 : seance jouee si le gain cumule de la reference, la veille, est au moins a sa moyenne des L dernieres seances."""
    c = np.bincount(jour[pris], g[pris], n).cumsum(); mo = pd.Series(c).rolling(L).mean().to_numpy(); ok = np.r_[True, np.isnan(mo[:-1]) | (c[:-1] >= mo[:-1])]; return pris & ok[jour]


def monde(fin="2026-09-25"):
    J, X, ok, ref, T, B, inv, _ = prepare(fin); s = T[:, 0].astype(int); jours = np.unique(s); jour = np.searchsorted(jours, s); S = len(J); n = len(jours); _, D = chemins(X, T, ref); g = D[4]
    h, l, c = X[1].reshape(S, 78, 5).max(2).ravel(), X[2].reshape(S, 78, 5).min(2).ravel(), X[3][:, 4::5].ravel(); b = s * 78 + T[:, 2].astype(int) // 5 - 1; dist = 2 * ref * np.abs(c - supertrend(h, l, c)[1])[b] / T[:, 4]
    def paquet(m, E=D): k = np.repeat(m, np.diff(E[3])); return E[0][k], E[1][k], E[2][k], np.r_[0, np.diff(E[3])[m].cumsum()], E[4][m], np.searchsorted(jour[m], np.arange(n + 1))
    return J[jours], T, D, g, jour, {"A": np.ones(len(T), bool), "C inverse": inv}, dist, paquet, n


def regle(nom, v, pris, W):
    J, T, D, g, jour, refs, dist, paquet, n = W; m = pause(jour, g, pris, v) if nom == "P1" else courbe(jour, g, pris, v, n) if nom == "P2" else pris & (dist <= v) if nom == "P3" else pris; z = dict(Z0, **(v if isinstance(v, dict) else {})); return paquet(m), np.array([z["jour"], z["part"], z["pic"], z["seuil"]], float), m


if __name__ == "__main__":
    W_ = monde(); J, T, D, g, jour, refs, dist, paquet, n = W_; tout = np.arange(n); RES = {"2011-2018": tout[J <= "2018-12-31"], "2019-2022": tout[(J >= "2019") & (J <= "2022-12-31")], "2011-2022": tout[J <= "2022-12-31"], "2023-2026 (consommee)": tout[J >= "2023"]}; nul = np.array([RIEN, 0, 0, 0.0]); alea = np.random.default_rng(7)
    SQ = {k: tirer(p, 10000, 2 * H, 5, alea) for k, p in RES.items()}; assert all(phase5(D, SQ["2011-2022"][i], 0, H, q, np.array([400., .0, 0.]), 3000., False, 0., 2., 2500., 100.)[:3] == phase(D, SQ["2011-2022"][i], H, q, np.array([400., 0, 0, 0]), 3000., 0., 2500., 100.) for i in range(300) for q in range(4))
    # 1. les deux references
    b = []; faces = {rn: [paquet(m, pile_ou_face(D, alea)) for _ in range(20)] for rn, m in refs.items()}
    for rn, m in refs.items():
        E = paquet(m)
        for p in RES:
            for q, k in REGLES.items():
                r = comptes(E, SQ[p][:, :H], k, nul, 3000., 0., 2500., 100.); w = resume(comptes(E, SQ[p][:, H:], k, nul, 0., 3600., 2500., 100.)); pf = np.mean([resume(comptes(f, SQ[p][i * 500:(i + 1) * 500, :H], k, nul, 3000., 0., 2500., 100.))["reussi"] for i, f in enumerate(faces[rn])]); x = resume(r)
                b.append(dict(reference=rn, reservoir=p, plancher=q, **x, pile_ou_face=pf, en_21_seances=float(((r[:, 0] == 2) & (r[:, 1] <= 21)).mean()), premier_retrait=w["reussi"], valide_et_retire=x["reussi"] * w["reussi"]))
    A = pd.DataFrame(b); A.round(4).to_csv(R / "etape11_references.csv", index=False)
    # 2. protections
    CA = [(p, q) for p in ("2011-2018", "2019-2022") for q in (EOD, TRAIL)]; ch = lambda E, sc, p, q: resume(comptes(E, SQ[p][:, :H], q, sc, 3000., 0., 2500., 100.)); lignes = []; PQ = {}
    for rn, pris in refs.items():
        for nom, v in [("reference", None)] + [((k, a), x) for k, l in VAR.items() for a, x in l]:
            E, sc, m = regle(nom[0], v, pris, W_) if v is not None else (paquet(pris), nul, pris); PQ[rn, nom] = (E, sc); o = dict(reference=rn, regle="reference" if v is None else nom[0], valeur="" if v is None else nom[1], trades_gardes=m[J[jour] <= "2022-12-31"].sum() / pris[J[jour] <= "2022-12-31"].sum())
            for p, q in CA: x = ch(E, sc, p, q); nq = "EOD" if q == EOD else "trailing"; o |= {f"reussi_{nq}_{p}": x["reussi"], f"perdu_{nq}_{p}": x["perdu"], f"arrete_{nq}_{p}": x["arrete"], f"jours_{nq}_{p}": x["jours_reussite"]}
            if v is None or nom[0] not in ("L2", "P5"):
                y = journees(E, sc)
                for p in ("2011-2018", "2019-2022"): z = y[RES[p]]; c = np.r_[0, z.cumsum()]; o |= {f"net_{p}": z.sum(), f"baisse_soir_{p}": (c - np.maximum.accumulate(c)).min(), f"pire_jour_{p}": z.min()}
            lignes.append(o)
    L = pd.DataFrame(lignes); cols = [f"reussi_{q}_{p}" for p in ("2011-2018", "2019-2022") for q in ("EOD", "trailing")]; L["moyenne"] = L[cols].mean(axis=1); L["ecart"] = L.moyenne - L.reference.map(L[L.regle == "reference"].set_index("reference").moyenne)
    # histoires refaites
    pool = RES["2011-2022"]; dif = {}; HB = 200
    for i in range(HB):
        sq = tirer(tirer(pool, 1, len(pool), 60, alea)[0], 600, H, 5, alea)
        for rn in refs:
            f = lambda c: np.mean([(comptes(*[PQ[rn, c][0], sq, q, PQ[rn, c][1]], 3000., 0., 2500., 100.)[:, 0] == 2).mean() for q in (EOD, TRAIL)]); a0 = f("reference")
            for k in VAR: dif.setdefault((rn, k), []).append(f((k, VAR[k][0][0])) - a0)
    b = []
    for (rn, k), d in dif.items():
        z = L[(L.reference == rn) & (L.regle == k)]; o = z.iloc[0]; r0 = L[(L.reference == rn) & (L.regle == "reference")].iloc[0]; e = [o[c] - r0[c] for c in cols]; c2 = True if k in ("L2", "P5") else bool(all(o[f"net_{p}"] >= .8 * r0[f"net_{p}"] for p in ("2011-2018", "2019-2022")))
        b.append(dict(reference=rn, regle=k, valeur=o.valeur, ecart_moyen=np.mean(e), pire_case=min(e), c1=bool(np.mean(e) >= .05 and min(e) >= 0), c2=c2, c3=bool((z.ecart.iloc[1:] > 0).mean() >= 2 / 3), ecart_5=np.quantile(d, .05), ecart_95=np.quantile(d, .95), p_seul=(1 + (np.array(d) <= 0).sum()) / (HB + 1)))
    C = pd.DataFrame(b).sort_values("p_seul", kind="stable").reset_index(drop=True); C["p_holm"] = np.minimum(1, np.maximum.accumulate([(len(C) - i) * p for i, p in enumerate(C.p_seul)])); C["verdict"] = ["echec" if not (r.c1 and r.c2 and r.c3) else "retenue" if r.p_holm < .05 else "prometteuse" if r.p_seul < .05 else "echec" for r in C.itertuples()]
    L.round(4).to_csv(R / "etape11_protections.csv", index=False); C.round(4).to_csv(R / "etape11_conditions.csv", index=False)
    # 3. tailles fictives
    b = []
    for rn, m in refs.items():
        E = paquet(m)
        for t in (1.0, .5, .25):
            F = (E[0] * t, E[1] * t, E[2] * t, E[3], E[4] * t, E[5])
            for p in ("2011-2022", "2023-2026 (consommee)"):
                for q, k in (("EOD", EOD), ("trailing", TRAIL)): b.append(dict(reference=rn, taille=t, reservoir=p, plancher=q, **resume(comptes(F, SQ[p][:, :H], k, nul, 3000., 0., 2500., 100.))))
    F_ = pd.DataFrame(b); F_.round(4).to_csv(R / "etape11_tailles.csv", index=False); oui = {}
    for rn in refs: z = A[(A.reference == rn) & A.plancher.isin(["EOD", "trailing"]) & A.reservoir.isin(["2011-2022", "2023-2026 (consommee)"])]; oui[rn] = bool(((z.reussi >= .6) & (z.perdu <= .3) & (z.reussi - z.pile_ou_face >= .1)).all())
    O = dict(seuil_de_reussite_atteint=oui, retenues=C[C.verdict == "retenue"][["reference", "regle"]].values.tolist(), prometteuses=C[C.verdict == "prometteuse"][["reference", "regle"]].values.tolist()); (R / "etape11_bilan.json").write_text(json.dumps(O, indent=1)); pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60)
    print(A.round(3).to_string()); print(L[["reference", "regle", "valeur", "trades_gardes", *cols, "moyenne", "ecart", "net_2011-2018", "net_2019-2022", "baisse_soir_2011-2018", "baisse_soir_2019-2022", "pire_jour_2019-2022"]].round(3).to_string()); print(C.round(3).to_string()); print(F_.round(3).to_string()); print(O)
