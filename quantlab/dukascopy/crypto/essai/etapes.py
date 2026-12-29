"""Batterie 1 : les deux etapes. Decouverte : 31 hypotheses, deux sens, jusqu'au 29 decembre 2023 (31 decembre 2024 pour C21, C22 et C27, dont les donnees commencent en 2023). Validation : une seule fois, seulement les hypotheses dont le t net de decouverte atteint 2."""
import numpy as np
import pandas as pd
import compte, donnees, ensemble, mesure as M, signaux as S

RECENTES = ("C21", "C22", "C27")

per = lambda P, h: P["periodes"]["carnet" if h in RECENTES else "general"]


def par_an(D, b, c, n, k, sens): a = pd.DatetimeIndex(D.seances[k]).year; g = (sens * b - c)[k]; m = n[k] > 0; return {int(y): dict(trades=int((m & (a == y)).sum()), net=float(g[m & (a == y)].mean()) if (m & (a == y)).any() else None) for y in np.unique(a)}


def variantes(P):
    V = [(k, v) for k, L in P["voisins"].items() for v in L]; return V


def rang(d, t): return None if d is None else float((d < t).mean())


def etude(D, P, h, sens, k, I, H, V, E):
    """Tout ce qui decrit une hypothese dans un sens sur les seances k."""
    b, c, n, sp = M.gains(D, P, I[h], H); r = M.resume(b, c, n, k, sens, P); r["sans_prix"] = sp
    if r["t"] is None: return r
    r["rang_decalage"] = rang(M.decalages(D, P, I[h], H, k, sens), r["t"]); r["rang_sens"] = rang(M.sens_au_hasard(b, c, n, k, P), r["t"]); r["par_an"] = par_an(D, b, c, n, k, sens); bs, cs, ns, _ = M.gains(D, P, I[h], H, severe=True, sens=sens); r["net_severe"] = float((sens * bs - cs)[k][ns[k] > 0].mean()); r["voisins"] = {}
    for nom, (I2, H2) in V.items():
        x = I2[h]
        if all(np.array_equal(p["position"], q["position"]) and np.array_equal(p["entree"], q["entree"]) for p, q in zip(x, I[h])): continue
        b2, c2, n2, _ = M.gains(D, P, x, H2); m = n2[k] > 0; r["voisins"][nom] = dict(trades=int(m.sum()), net=float((sens * b2 - c2)[k][m].mean()) if m.any() else None)
    if h[0] == "C" and h not in ("C15", "C21", "C22"): b3, c3, n3, _ = M.gains(D, P, E[h], H); m = n3[k] > 0; r["ether"] = dict(trades=int(m.sum()), brut=float((sens * b3)[k][m].mean()) if m.any() else None)
    return r


def calculer(D, P): p = S.parametres(P); I, info = S.toutes(D, P, p); E, _ = S.toutes(D, P, p, "ETH"); return p, I, info, S.heures(D, p), E


def voisinage(D, P): V = {}; [V.__setitem__(f"{k}={v}", (S.toutes(D, P, q)[0], S.heures(D, q))) for k, v in variantes(P) for q in [S.parametres(P, **{k: v})]]; return V


def decouverte(P, source=None):
    R, G, appris = {}, {}, None
    for groupe, coupe in (("general", P["periodes"]["general"]["decouverte"][1]), ("carnet", P["periodes"]["carnet"]["decouverte"][1])):
        D = donnees.Donnees(coupe, **(source or {})); p, I, info, H, E = calculer(D, P); V = voisinage(D, P); appris = appris or info["appris"]; noms = [h for h in I if (h in RECENTES) == (groupe == "carnet")]; k = M.choisir(D, *P["periodes"][groupe]["decouverte"])
        for h in noms:
            for sens, s in ((1, "direct"), (-1, "inverse")): R[f"{h}/{s}"] = etude(D, P, h, sens, k, I, H, V, E)
            b, c, n, _ = M.gains(D, P, I[h], H); G[h] = dict(jours=[str(x.date()) for x in D.seances[k]], brut=b[k].tolist(), cout=c[k].tolist(), joue=n[k].tolist())
    Q = [x for x, r in R.items() if r["t"] is not None and r["t"] >= P["seuils"]["decouverte"]]; g = {h: x for h, x in G.items() if h not in RECENTES}; noms, X = ensemble.matrice(g); t = {x: r["t"] for x, r in R.items() if r["t"] is not None}
    return dict(resultats=R, survivantes=Q, seances=G, appris=appris, ensemble=dict(surapprentissage=ensemble.surapprentissage(X), sharpe_corrige=ensemble.sharpe_corrige(X, noms, P["essais"]["nombre"] + P["essais"]["passes"]), fausses_decouvertes=ensemble.fausses_decouvertes(t)))


def validation(P, avant, source=None):
    if not avant["survivantes"]: return dict(resultats={}, verdicts={}, remarque="aucune survivante : la periode de validation reste fermee")
    D = donnees.Donnees(P["periodes"]["general"]["validation"][1], **(source or {})); p, I, info, H, E = calculer(D, P); V = voisinage(D, P); R, X = {}, {}; z = P["seuils"]
    for x in avant["survivantes"]:
        h, s = x.split("/"); sens = 1 if s == "direct" else -1; d, v = per(P, h)["decouverte"], per(P, h)["validation"]; kd, kv, kt = M.choisir(D, *d), M.choisir(D, *v), M.choisir(D, d[0], v[1]); b, c, n, _ = M.gains(D, P, I[h], H); refait = M.resume(b, c, n, kd, sens, P); assert refait["trades"] == avant["resultats"][x]["trades"] and abs(refait["t"] - avant["resultats"][x]["t"]) < 1e-9, f"{x} : la decouverte refaite avec toutes les donnees n'est pas identique, donc une position lit le futur"
        val, tout = etude(D, P, h, sens, kv, I, H, V, E), etude(D, P, h, sens, kt, I, H, V, E); R[x] = dict(validation=val, ensemble=tout, compte_validation=compte.bilans(D, P, I[h], H, kv, sens), compte_ensemble=compte.bilans(D, P, I[h], H, kt, sens)); X[x] = juger(avant["resultats"][x], val, tout, z)
    return dict(resultats=R, verdicts=X)


def juger(d, v, e, z):
    """Regle ecrite d'avance. Rend le verdict et chaque condition."""
    if v["t"] is None: return dict(verdict="non conclue", raison="moins de 31 trades en validation")
    an = [y["net"] for y in e["par_an"].values() if y["net"] is not None]; vo = [y["net"] for y in e["voisins"].values() if y["net"] is not None]; r = e["rang_decalage"] if e["rang_decalage"] is not None else e["rang_sens"]; C = dict(hasard=r >= z["hasard"], annees=z["annees_positives"][1] * sum(a > 0 for a in an) >= z["annees_positives"][0] * len(an), meilleurs_jours=v["sans_meilleurs"] > 0, voisins=bool(vo) and min(vo) > 0 and np.mean(vo) >= z["voisins_part"] * e["net"], severe=e["net_severe"] > 0)
    C = {k: bool(x) for k, x in C.items()}; proches = v["t"] >= z["validation"]; f = proches and e["t"] >= z["ensemble"]; verdict = "retenue" if f and all(C.values()) else "indice" if proches else "rejetée à la validation" if v["net"] <= 0 else "non conclue"; return dict(verdict=verdict, tres_solide=bool(f and e["t"] >= z["tres_solide"]), t_decouverte=d["t"], t_validation=v["t"], t_ensemble=e["t"], solidite=C)
