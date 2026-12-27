"""Les trois profils et les controles a risque fixe, pour une candidate : `python profils.py K5`. Challenge selon chaque regle, compte finance (Bulenox Master). Ecrit resultats/challenge_<candidate>.json."""
import json, sys, time
import numpy as np
import gele, challenge as Cp, taille as Ta
NIV = (100, 150, 200, 250, 300, 400, 500); POOLS = {"2014-2026": 2014, "2019-2026": 2019, "2023-2026": 2023}; N = 10_000; LONG = 504; UN = np.zeros((1, 1), np.int16)
AUTRES = [r for r in Cp.REGLES if r != "Référence"]


def suites(n, graine=1, combien=N, longueur=LONG): return Cp.blocs(graine, combien, longueur, n, 20.0)
def reels(n, longueur=LONG): r = np.arange(n)[:, None] + np.arange(longueur); return np.where(r < n, r, -1)


def table_risque(profil, regle):
    """Politique du profil pour cette regle, ramenee aux niveaux NIV."""
    p = Ta.PROFILS[profil]; o, perte, _, bloc = Cp.REGLES[regle][:4]; t = Ta.politique(profil, perte, bloc if bloc < o else 100.0, o); return np.array([NIV.index(r) for r in p["risques"]], np.int16)[t] if t.size > 1 else np.full((1, 1), NIV.index(p["risques"][0]), np.int16)


def simuler_profil(J, niv, regle, pol, dates, i, an, pools=POOLS, reel=True):
    R = {}
    for p, a in pools.items():
        k = np.flatnonzero(an[i] >= a); s = suites(len(k)); R[p] = Cp.resume(J.simuler(k[s], regle, pol, dates))
        if reel: q = reels(len(k)); x = J.simuler(np.where(q >= 0, k[np.maximum(q, 0)], -1), regle, pol, dates); u = x[:, 0] != Cp.EN_COURS; R[p]["reels"] = {**Cp.resume(x), "departs": len(k), "finis": int(u.sum())}
    return R


if __name__ == "__main__":
    nom = sys.argv[1]; t0 = time.time(); D, X, Y, an, P, GS, K, z = gele.charger(controle=False); K = K[nom]; i = np.flatnonzero(X.ok & (an >= 2014)); dates = np.array([np.datetime64(j).astype("datetime64[D]").astype(int) for j in D.J[i]]); dt = {r: K.marche_avant(r, detail=True)[1] for r in NIV}; S = dict(profils={}, fixes={}, firmes={}, finance={}, gains={})
    for p, d in Ta.PROFILS.items():
        J = Cp.Jeu([Cp.chemins(D, dt[r], i, d["stop"]) for r in NIV]); S["profils"][p] = simuler_profil(J, NIV, "Référence", table_risque(p, "Référence"), dates, i, an); S["firmes"][p] = {}
        for g in AUTRES:          # duree en jours civils : seulement les vrais departs ; en blocs, 30 jours civils = 21 seances
            R = Cp.REGLES[g]; pol = table_risque(p, g); S["firmes"][p][g] = {}
            for q, a in POOLS.items():
                k = np.flatnonzero(an[i] >= a); s = k[suites(len(k), longueur=21 if R[7] else LONG)]; dd = np.zeros_like(dates) if R[7] else dates; S["firmes"][p][g][q] = Cp.resume(J.simuler(s, g, pol, dd))
        risque = d["risques"][0] if len(d["risques"]) == 1 else (200 if p == "Équilibré" else 300); m = NIV.index(risque); S["finance"][p] = dict(risque=risque)
        for q, a in POOLS.items():
            k = np.flatnonzero(an[i] >= a); s = k[suites(len(k), 2)]; f = J.finance(s, m); g = Cp._finances(J.LO[m], J.HI[m], J.G[m], J.NT[m], s, tuple(float(v) for v in Cp.MASTER[:3] + (0,) + Cp.MASTER[4:])); S["finance"][p][q] = {**{f"perdu_{h}": float(((g[:, 0] == Cp.PERDU) & (g[:, 1] <= h)).mean()) for h in (63, 126, 252)}, "ferme_inactif_63": float(((f[:, 0] == 4) & (f[:, 1] <= 63)).mean()), "trois_retraits": float((g[:, 0] == 5).mean()), "au_moins_un_retrait": float((g[:, 2] >= 1).mean()), "recu_moyen": float(g[:, 3].mean())}
    J = Cp.Jeu([Cp.chemins(D, dt[r], i, 1000.0) for r in NIV])
    for r in NIV: S["fixes"][r] = simuler_profil(J, NIV, "Référence", np.full((1, 1), NIV.index(r), np.int16), dates, i, an, reel=False)
    json.dump(S, open(f"resultats/challenge_{nom}.json", "w"), ensure_ascii=False, indent=1); a = S["profils"]; print(nom, round(time.time() - t0), "s")
    for p in a:
        for q in POOLS: v = a[p][q]; print(f"  {p:10s} {q}: 3 mois {v['reussi_63']:.1%}  6 mois {v['reussi_126']:.1%}  1 an {v['reussi_252']:.1%}  fin {v['reussi']:.1%}  perdu {v['perdu']:.1%} | vrais departs 3 mois {v['reels']['reussi_63']:.1%} perdu {v['reels']['perdu']:.1%} | finance perdu 1 an {S['finance'][p][q]['perdu_252']:.1%}")
