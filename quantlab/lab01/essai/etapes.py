"""Les deux etapes historiques et le verdict. Memes fonctions pour les prix inventes et pour les vrais prix : seul le dossier de donnees change."""
import copy
import numpy as np
import compte as C, contexte as X_, donnees as D, mesures as M, regle as R


def _panier(T, nom, frais, P, avec_hasard): B = P["paniers"][nom]; X = R.preparer(T, B["marches"], frais, P); return X, M.panier(X, B["cotes"], B["minimum"], P, avec_hasard)


def compter(dossier, etape, P):
    """Seances jouables de chaque panier, avant tout calcul de gain : presence des prix, nettoyage et ecarts-types passes seulement. A comparer aux nombres annonces dans le protocole."""
    B = P["paniers"]; zero = R.frais_fixes({m: 0. for m in P["contrats"]}); n = lambda T, nom: int((R.preparer(T, B[nom]["marches"], zero, P)["ok"].sum(1) >= B[nom]["minimum"]).sum())
    if etape == "decouverte": return dict(cotations=n({m: D.cotations(dossier, m, P) for m in B["decouverte"]["marches"]}, "decouverte"), fonds=n({m: D.fonds(dossier, m, P, "fonds") for m in B["fonds"]["marches"]}, "fonds"))
    N = copy.deepcopy(P); N["nettoyage"]["exclusions_apres_entree"] = False; V = B["validation"]["marches"]; T = {m: D.futures(dossier, m, P) for m in V}; return dict(futures=n(T, "validation"), micros=n(T, "compte"), connu_a_9h=n({m: D.futures(dossier, m, N) for m in V}, "validation"))


VOISINS = {"fin de nuit a 7 h": dict(heures=dict(fin_nuit=7)), "sans pause : fin de nuit a 9 h": dict(heures=dict(fin_nuit=9)), "entree a 10 h": dict(heures=dict(entree=10), nettoyage=dict(barres_jour=5)), "sortie a 14 h": dict(heures=dict(sortie=14), nettoyage=dict(barres_jour=5)), "volatilite sur 20 seances": dict(volatilite=dict(seances=20, minimum=20)),
           "volatilite sur 120 seances": dict(volatilite=dict(seances=120)), "un contre un": dict(panier=dict(cotes=1)), "trois contre trois": dict(panier=dict(cotes=3, minimum=6)), "sans essence ni fioul": dict(panier=dict(marches=["CL", "GC", "SI", "HG", "PL"]))}


def voisins(dossier, P):
    """Neuf variantes proches de la regle, une seule chose changee a la fois. Montrees pour la solidite : aucune ne peut remplacer la regle, meme si elle fait mieux."""
    out = {}
    for nom, change in VOISINS.items():
        Q = copy.deepcopy(P)
        for bloc, v in change.items(): (Q["paniers"]["validation"] if bloc == "panier" else Q[bloc]).update(v)
        T = {m: D.futures(dossier, m, Q) for m in Q["paniers"]["validation"]["marches"]}; r = _panier(T, "validation", R.frais_futures(Q, 1.), Q, False)[1]; out[nom] = dict(seances=r["seances"], brut_retour=r["retour"]["brut"]["moyenne"], t_brut_retour=r["retour"]["brut"]["t_retenu"], net_retour=r["retour"]["net"]["moyenne"], net_continuation=r["continuation"]["net"]["moyenne"])
    return out


def decouverte(dossier, P):
    """2012 - nov. 2023 : cotations d'or, d'argent et de petrole ; contre-epreuve sur quatre fonds de 2016 a mai 2024. Rien n'y est choisi : la regle est deja figee."""
    B = P["paniers"]; T = {m: D.cotations(dossier, m, P) for m in B["decouverte"]["marches"]}; X, r = _panier(T, "decouverte", R.frais_fixes(P["frais_pb_decouverte"]), P, True); s = r.pop("_series")
    vol = [D.volatilite_publiee(dossier, v) for v in ("OVX", "GVZ")]; out = dict(cotations=r, par_marche=M.par_marche(X, P), regimes=X_.par_regime(s, X_.etats(X, T, vol, P), P), comptes={m: T[m].attrs["comptes"] for m in T})
    F = {m: D.fonds(dossier, m, P, "fonds") for m in B["fonds"]["marches"]}; _, f = _panier(F, "fonds", R.frais_fixes({m: 0. for m in F}), P, False); f.pop("_series"); out["fonds"] = f; out["comptes_fonds"] = {m: F[m].attrs["comptes"] for m in F}
    I = {m: D.indices(dossier, m, P, "decouverte") for m in P["indices"]}; out["indices"] = X_.transposition(I, X, B["decouverte"]["minimum"], P); return out


def validation(dossier, P):
    """30 mai 2024 - 21 oct. 2026 : les sept vrais futures, puis la version qui tient dans un compte de 50 000 $ (trois micros)."""
    B = P["paniers"]; V = B["validation"]["marches"]; T = {m: D.futures(dossier, m, P) for m in V}; X, r = _panier(T, "validation", R.frais_futures(P, 1.), P, True); s = r.pop("_series"); W = s["W"]
    _, d = _panier(T, "validation", R.frais_futures(P, P["seuils"]["frais_double"]), P, False); d.pop("_series"); veille = X["z"].copy(); veille[1:] = X["z"][:-1]; veille[0] = np.nan; Y = dict(X, ok=X["ok"] & np.isfinite(veille)); k, b, f = R.gains(R.positions(np.where(Y["ok"], veille, np.nan), B["validation"]["cotes"], B["validation"]["minimum"]), Y, True)
    vol = [D.volatilite_publiee(dossier, v) for v in ("OVX", "GVZ")]; out = dict(futures=r, ecart_double={e: d[e]["net"] for e in R.SENS}, signal_de_la_veille=dict(seances=len(k), brut_retour=M.resume(b, P)), par_marche=M.par_marche(X, P), regimes=X_.par_regime(s, X_.etats(X, T, vol, P), P), comptes={m: T[m].attrs["comptes"] for m in T})
    out["voisins"] = voisins(dossier, P); N = copy.deepcopy(P); N["nettoyage"]["exclusions_apres_entree"] = False; _, c = _panier({m: D.futures(dossier, m, N) for m in V}, "validation", R.frais_futures(P, 1.), P, False); c.pop("_series"); out["connu_a_l_entree"] = c
    F = {m: D.fonds(dossier, m, P, "fonds_recent") for m in B["fonds"]["marches"]}; _, g = _panier(F, "fonds", R.frais_fixes({m: 0. for m in F}), P, False); g.pop("_series"); out["fonds_recent"] = g
    I = {m: D.indices(dossier, m, P, "validation") for m in P["indices"]}; out["indices"] = X_.transposition(I, X, B["validation"]["minimum"], P)
    K = B["compte"]; Z, q = _panier(T, "compte", R.frais_futures(P, 1.), P, True); w = q.pop("_series")["W"]; out["micros"] = q; out["compte"] = {}
    for risque in P["compte"]["risques_jambe"]:
        ici = out["compte"][str(int(risque))] = {}; H = C.au_hasard(T, Z, K["cotes"], K["minimum"], risque, P)
        for sens, e in R.SENS.items():
            net, bas = C.seances_dollars(T, Z, e * w, risque, P); jouees = bas != 0; ici[sens] = dict(dollars=M.resume(net[jouees], P), pire_seance=float(net.min()), pire_niveau=float(bas.min()), offres={})
            for o in P["compte"]["offres"]:
                b = C.bilan(o, net, bas, P["compte"]["annees"], P["compte"]["graine"], P); h = H[o]; cle = ("reussite_departs", "reussite_par_tentative", "annee_avec_retrait", "net_an", "roi")
                b["hasard"] = {c: dict(moyenne=float(np.mean([x[c] for x in h])), p95=float(np.quantile([x[c] for x in h], P["seuils"]["hasard"])), part_au_moins_aussi_bonne=float(np.mean([x[c] >= b[c] for x in h]))) for c in cle}; ici[sens]["offres"][o] = b
    return out


def juger(d, v, P):
    """Verdict de chaque sens, applique mecaniquement. Trois issues : rejetee, a suivre sans argent, non tranchee."""
    S = P["seuils"]; out = {}
    for sens in R.SENS:
        a, b, q, m = d["cotations"][sens], v["futures"][sens], v["ecart_double"][sens], v["micros"][sens]; frais = d["cotations"]["frais_moyens_risque"]; seule = b["net"]["t_retenu"] >= S["t_net"]; n = lambda x: f"{x:g}".replace(".", ",")
        rejet = {f"validation : t brut inferieur a {n(S['t_brut_arret'])}": b["brut"]["t_retenu"] < S["t_brut_arret"], "decouverte : meme la borne haute du gain brut ne paie pas les frais, et pas de preuve sur la validation seule": a["brut"]["haut"] < frais and not seule}
        preuve = {f"validation seule : t net d'au moins {n(S['t_net'])}": seule, f"decouverte a {n(S['t_net'])} puis confirmation a {n(S['t_net_confirmation'])}": a["net"]["t_retenu"] >= S["t_net"] and b["net"]["t_retenu"] >= S["t_net_confirmation"]}
        solidite = {"mieux que 95 % des tirages au hasard": b["hasard"]["part_au_moins_aussi_bonne"] <= 1 - S["hasard"], "gain net positif chaque annee (2024, 2025, 2026)": all(x["moyenne"] > 0 for x in b["annees_net"].values()), "gain brut positif sur les cotations de 2012 a 2023": a["brut"]["moyenne"] > 0,
                    "gain brut positif sur les fonds de 2016 a mai 2024": d["fonds"][sens]["brut"]["moyenne"] > 0, "gain net positif avec les trois micros": m["net"]["moyenne"] > 0, "gain net positif avec ecart et glissement doubles": q["moyenne"] > 0, "gain net positif sans les 5 meilleures seances": b["sans_meilleures"] > 0, "gain net positif avec les seules exclusions connues a 9 h": v["connu_a_l_entree"][sens]["net"]["moyenne"] > 0}
        issue = "rejetee" if any(rejet.values()) else "a suivre sans argent" if any(preuve.values()) and all(solidite.values()) else "non tranchee"; out[sens] = dict(issue=issue, rejet=rejet, preuve=preuve, solidite=solidite)
    return out
