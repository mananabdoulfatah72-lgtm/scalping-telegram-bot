"""LAB-02, les deux etapes historiques et le verdict. Memes fonctions pour les prix inventes et pour les vrais prix : seul le dossier de donnees change."""
import copy
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import numpy as np
import pandas as pd
import calendrier as K, compte as C, contexte as X, gains as G, lecture as L, marche as F_, mesures as M
SENS = {"retour": 1., "continuation": -1.}
VOISINS = {"choc de 1,5 ecart-type": dict(signal=dict(ecarts_types=1.5)), "choc de 3 ecarts-types": dict(signal=dict(ecarts_types=3.)), "centile 2,5": dict(signal=dict(centile=2.5)), "centile 10": dict(signal=dict(centile=10.)), "entree 5 minutes apres l'heure": dict(trade=dict(attente_minutes=5)), "entree 20 minutes apres l'heure": dict(trade=dict(attente_minutes=20)),
           "duree 1 heure": dict(trade=dict(duree_heures=1)), "duree 2 heures": dict(trade=dict(duree_heures=2)), "duree 8 heures": dict(trade=dict(duree_heures=8))}


def test_principal(E, N, nom, P):
    """Les purges d'une periode, sur toutes les cryptomonnaies, heure de purge par heure de purge. Le retour et la continuation sont opposes avant frais : une seule mesure, deux lectures."""
    p = F_.periode(E, nom, P); u = p[p["purge"]]; J = F_.jours(P, nom); H = M.calendrier_decale(u, N, P["periodes"][nom], P); k = P["seuils"]["meilleurs_jours_retires"]; an = u["h"].dt.year; heures = pd.DatetimeIndex(sorted(set(u["h"])))
    out = dict(purges=len(u), heures=len(heures), frais_equivalents=float(np.nanmean(C.frais_pb(P) / 1e4 / N.attrs["s_bitcoin"].reindex(heures).to_numpy())))
    for s, e in SENS.items():
        r = M.resume(u["h"], e * u["retour"], J, P); S, n = M.journal(u["h"], e * u["retour"], J); garde = np.argsort(S)[:-k]
        out[s] = dict(r, sans_meilleurs=float(S[garde].sum() / n[garde].sum()), hasard=dict(decalages=len(H), part_au_moins_aussi_bonne=float((1 + (e * H >= r["t_retenu"]).sum()) / (1 + len(H))), t95=float(np.quantile(e * H, P["seuils"]["hasard"]))), controle=M.difference(p, e, J, P), annees={str(a): M.court(u["h"][an == a], e * u["retour"][an == a], J, P) for a in sorted(set(an))})
    return out


def _assembler(F, P):
    """Episodes, mouvements normalises, et volatilite du bitcoin (pour exprimer les frais du micro dans la meme unite)."""
    E, N, manque = F_.tout(F, P); N.attrs["s_bitcoin"] = G.volatilite(F[P["bitcoin"]]["comptant"], P); return E, N, manque


def _lecture_courte(E, nom, P):
    """Gain brut du retour apres les purges d'une periode."""
    p = F_.periode(E, nom, P); u = p[p["purge"]]; r = M.court(u["h"], u["retour"], F_.jours(P, nom), P); return dict(episodes=len(u), heures=r["heures"], retour_brut=r["moyenne"], t=r["t"])


_F = {}          # prix deja charges, partages avec les processus de calcul des variantes


def _variante(a):
    v, change, prix, exclues, nom, P = a; Q = copy.deepcopy(P)
    for bloc, c in change.items(): Q[bloc].update(c)
    E = F_.tout(_F, Q, prix)[0]; return v, _lecture_courte(E[~E["symbole"].isin(exclues)], nom, Q)


def voisins(F, P, nom):
    """Variantes proches, une seule chose changee a la fois. Montrees pour la solidite : aucune ne peut remplacer la regle, meme si elle fait mieux."""
    _F.clear(); _F.update(F); A = [(v, c, "comptant", [], nom, P) for v, c in VOISINS.items()] + [("sans bitcoin ni ether", {}, "comptant", [P["bitcoin"], "ETHUSDT"], nom, P), ("prix du contrat perpetuel", {}, "perpetuel", [], nom, P)]
    with ProcessPoolExecutor(4, mp_context=get_context("fork")) as ex: return dict(ex.map(_variante, A))


def decouverte(dossier, P):
    """Fevrier 2022 - juin 2024, trente cryptomonnaies. Rien n'y est choisi : la regle est deja figee. Les prix d'apres cette periode ne sont pas gardes en memoire."""
    F = F_.charger(dossier + "/brut", P, pd.Timestamp(P["periodes"]["decouverte"][1] + " 23:55") + pd.Timedelta(hours=9)); E, N, manque = _assembler(F, P); p = F_.periode(E, "decouverte", P); u = p[p["purge"]]
    return dict(principal=test_principal(E, N, "decouverte", P), sans_prix=manque, sans_luna=M.court(u["h"][u["symbole"] != "LUNAUSDT"], u["retour"][u["symbole"] != "LUNAUSDT"], F_.jours(P, "decouverte"), P), regimes=X.par_regime(u, X.etats(F, P), F_.jours(P, "decouverte"), P), lecture={s: F[s]["controle"] for s in F})


def micro(T, P):
    """Les purges jouables du bitcoin, apres les frais du micro. Une seance du CME = un jour."""
    V, J = P["periodes"], K.seances_pleines(*P["periodes"]["bitcoin"]); avant = (T["h"] < V["validation"][0]).to_numpy(); sev = C.frais_pb(P, True) / (T["s"] * 1e4); an = T["h"].dt.year.to_numpy(); out = dict(trades=len(T), seances=int(T["seance"].nunique()), frais_moyens=float(T["frais"].mean()), mouvement_habituel_pb=float(T["s"].median() * 1e4))
    for s, e in SENS.items():
        n = T[f"net_{s}"].to_numpy(); b = e * T["retour"].to_numpy(); pb = -e * (T["sens"] * T["mouvement"]).to_numpy() * 1e4 - C.frais_pb(P); f = lambda y, w=slice(None): M.court(T["h"][w], y[w], J, P, T["seance"][w])
        out[s] = dict(brut=M.resume(T["h"], b, J, P, T["seance"]), net=M.resume(T["h"], n, J, P, T["seance"]), net_pb=M.resume(T["h"], pb, J, P, T["seance"]), facteur_profit=float(n[n > 0].sum() / -n[n < 0].sum()), decouverte=f(n, avant), validation=f(n, ~avant), net_severe=f((b - sev).to_numpy()), annees={int(a): f(n, an == a) for a in sorted(set(an))})
    return out


def compte(T, W, P):
    """Challenge, compte finance et retraits simules, avec les vrais jours dans l'ordre puis des annees fabriquees par blocs, contre les memes trades au sens tire au hasard."""
    B, J = P["periodes"]["bitcoin"], K.seances_pleines(*P["periodes"]["bitcoin"]); out = {}; cle = ("reussite_departs", "reussite_par_tentative", "annee_avec_retrait", "net_an", "roi"); nb = T.groupby("seance").size().reindex(J, fill_value=0).to_numpy(float)
    for risque in P["compte"]["risques"]:
        ici = out[str(int(risque))] = {}; H = C.au_hasard(T, W, B, risque, P); taille = np.maximum(1, np.rint(risque / (T["s"] * P["contrat"]["valeur_dollars"])))
        for s, e in SENS.items():
            net, bas = C.seances_dollars(T, W, B, risque, P, -e * T["sens"].to_numpy()); m, _, _, t = M.estimer(net, nb, P); b0, b1 = M.intervalle(net, nb, P); ici[s] = dict(contrats_moyens=float(taille.mean()), dollars_par_trade=float(m), t=float(t), bas=b0, haut=b1, dollars_par_an=float(net.mean() * 252), pire_seance=float(net.min()), pire_niveau=float(bas.min()), offres={})
            for o in P["compte"]["offres"]:
                b = C.bilan(o, net, bas, P["compte"]["annees"], P["compte"]["graine"], P); b["hasard"] = {}
                for c in cle: z = [x[c] for x in H[o] if x[c] is not None]; b["hasard"][c] = dict(tirages=len(z), moyenne=float(np.mean(z)), p95=float(np.quantile(z, P["seuils"]["hasard"])), part_au_moins_aussi_bonne=float(np.mean([x >= b[c] for x in z]))) if z and b[c] is not None else None
                ici[s]["offres"][o] = b
    return out


def validation(dossier, P):
    """Juillet 2024 - decembre 2026 pour les trente cryptomonnaies ; puis, sur toute l'histoire, le controle par les chocs ordinaires, le micro bitcoin, les indices et le compte."""
    F = F_.charger(dossier + "/brut", P); E, N, manque = _assembler(F, P); r = test_principal(E, N, "validation", P); p = F_.periode(E, "validation", P); etat = X.etats(F, P); J = F_.jours(P, "decouverte", "validation"); ens = pd.concat([F_.periode(E, "decouverte", P), p]); u = ens[ens["purge"]]
    out = dict(principal=r, sans_prix=manque, regimes=X.par_regime(p[p["purge"]], etat, F_.jours(P, "validation"), P), voisins=voisins(F, P, "validation"))
    out["ensemble"] = {s: dict(M.resume(u["h"], e * u["retour"], J, P), controle=M.difference(ens, e, J, P), **{k: M.court(u["h"][w], e * u["retour"][w], J, P) for k, w in (("purges a la baisse", u["sens"] < 0), ("purges a la hausse", u["sens"] > 0))}) for s, e in SENS.items()}; out["ensemble"]["regimes"] = X.par_regime(u, etat, J, P)
    T = C.trades(E, P["periodes"]["bitcoin"], P); out["micro"] = micro(T, P); out["indices"] = X.indices(dossier, E, P); out["vrai_futures"] = X.vrai_futures(dossier, E, F, P); out["compte"] = compte(T, C.chemins(T, L.bougies(dossier + "/brut", "comptant", P["bitcoin"]), P), P); return out


def juger(d, v, P):
    """Verdict de chaque sens, applique mecaniquement. Quatre issues : rejetee, non tranchee, reelle, pas prouvee exploitable, a suivre sans argent."""
    S = P["seuils"]; out = {}; n = lambda x: f"{x:g}".replace(".", ",")
    for s, e in SENS.items():
        a, b, c, m = d["principal"][s], v["principal"][s], v["ensemble"][s], v["micro"][s]; seule = b["t_retenu"] >= S["t_preuve"]
        rejet = {f"validation : t inferieur a {n(S['t_arret'])}": b["t_retenu"] < S["t_arret"], "decouverte : meme la borne haute du gain ne paie pas les frais du micro, et pas de preuve sur la validation seule": a["haut"] < d["principal"]["frais_equivalents"] and not seule}
        preuve = {f"validation seule : t d'au moins {n(S['t_preuve'])}": seule, f"decouverte a {n(S['t_preuve'])} puis confirmation a {n(S['t_confirmation'])}": a["t_retenu"] >= S["t_preuve"] and b["t_retenu"] >= S["t_confirmation"]}
        solidite = {f"purges contre chocs ordinaires : t d'au moins {n(S['t_controle'])}": c["controle"]["t_retenu"] >= S["t_controle"], "mieux que 95 % des calendriers decales": b["hasard"]["part_au_moins_aussi_bonne"] <= 1 - S["hasard"], "gain brut positif en decouverte": a["moyenne"] > 0, "gain brut positif chaque annee de la validation": all(x["moyenne"] > 0 for x in b["annees"].values()),
                    f"gain brut positif sans les {S['meilleurs_jours_retires']} meilleurs jours": b["sans_meilleurs"] > 0, "gain brut positif apres les purges a la baisse et apres les purges a la hausse": all(c[k]["moyenne"] > 0 for k in ("purges a la baisse", "purges a la hausse")), "gain brut positif en entrant 20 minutes apres l'heure": e * v["voisins"]["entree 20 minutes apres l'heure"]["retour_brut"] > 0}
        contrat = {f"micro bitcoin, 2020-2026 : t net d'au moins {n(S['t_net_contrat'])}": m["net"]["t_retenu"] >= S["t_net_contrat"], "gain net positif avant et apres le 1er juillet 2024": m["decouverte"]["moyenne"] > 0 and m["validation"]["moyenne"] > 0, "gain net positif avec un ecart et un glissement tres defavorables": m["net_severe"]["moyenne"] > 0,
                   f"compte simule a {P['compte']['risques'][0]:.0f} $ par trade : ROI positif et meilleur que 95 % des sens au hasard, chez au moins une offre sans date limite": any((lambda o: o["roi"] > 0 and o["hasard"]["roi"]["part_au_moins_aussi_bonne"] <= 1 - S["hasard"])(v["compte"][str(int(P["compte"]["risques"][0]))][s]["offres"][k]) for k in P["compte"]["offres_sans_limite"])}
        issue = "rejetee" if any(rejet.values()) else "non tranchee" if not (any(preuve.values()) and all(solidite.values())) else "a suivre sans argent" if all(contrat.values()) else "reelle, pas prouvee exploitable"; out[s] = dict(issue=issue, rejet=rejet, preuve=preuve, solidite=solidite, contrat=contrat)
    return out
