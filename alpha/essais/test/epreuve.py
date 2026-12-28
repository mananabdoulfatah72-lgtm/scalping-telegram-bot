"""Moteur commun des deux pistes (60/40, nouvelles) : trajets en dollars, mesures, hasard, challenge, verdict. Ce fichier n'ouvre aucune donnee.
Unites : dollars pour 1 micro-contrat ; les variations passees sont ramenees en % au niveau actuel du contrat (prix.NOTIONNEL). Une ligne = une seance. sens : -1 vente, 0 rien, +1 achat."""
import math, os, sys, numpy as np
sys.path.insert(0, os.environ["REG"]); import prix, challenge as Cp, bulenox as B
TICK = {"NQ": .50, "ES": 1.25}; COMMISSION = 1.0          # $ par tick et par micro ; $ par ordre
BLOC, HASARD, HASARD_CHALLENGE, ORDRES, ORDRES_HASARD, HISTOIRES = 20.0, 5_000, 1_000, 5_000, 100, 1_000          # seances par bloc ; strategies au hasard ; celles qui passent le challenge ; ordres melanges de la piste ; de chaque strategie au hasard ; histoires de la fourchette
SEUIL_1, SEUIL_2, SHARPE_UTILE = 2.2414, 3.6962, .7


def frais(marche, nuit, multiple, ticks):
    """$ par aller-retour. Base : 1 $ de commission et 1 tick de glissement par ordre, 2 ticks pour une entree a 18 h. `multiple` multiplie tout ; `ticks` ajoute du glissement a chaque ordre."""
    return multiple * (2 * COMMISSION + TICK[marche] * (3 if nuit else 2)) + 2 * ticks * TICK[marche]


def trajet(marche, o, h, l, i0, i1, nuit):
    """Un ACHAT, en $ et sans frais : pire et meilleure valeur pendant 16 heures de nuit puis 390 minutes, gain final. Entree au premier prix de la minute i0, ou a 18 h si nuit = (no, nh, nl). Sortie au premier prix de la minute i1."""
    S = len(o); N = prix.NOTIONNEL[marche]; bas, haut, e = np.zeros((S, 406)), np.zeros((S, 406)), np.zeros(S); avant = 16 + i0
    if nuit is not None:
        no, nh, nl = nuit; r = N / no[:, 0]; avant = i0 = 0
        for k in range(16):
            b, t = (nl[:, k], nh[:, k]) if k < 15 else (np.minimum(no[:, 15], no[:, 16]), np.maximum(no[:, 15], no[:, 16])); bas[:, k], haut[:, k] = r * (b - no[:, 0]), r * (t - no[:, 0])
        e = r * (no[:, 16] - no[:, 0])
    r = (N / o[:, i0])[:, None]; bas[:, 16 + i0:16 + i1] = e[:, None] + r * (l[:, i0:i1] - o[:, [i0]]); haut[:, 16 + i0:16 + i1] = e[:, None] + r * (h[:, i0:i1] - o[:, [i0]])
    fin = e + r[:, 0] * (o[:, i1] - o[:, i0]); bas[:, 16 + i1:] = haut[:, 16 + i1:] = fin[:, None]; assert np.isfinite(bas).all() and np.isfinite(haut).all() and np.isfinite(fin).all(); return bas, haut, fin, avant


def net(sens, fin, cout): return np.where(sens != 0, sens * fin - cout, 0.0)
def t_moyen(g): return float(g.mean() / (g.std(ddof=1) / math.sqrt(len(g))))
def sharpe(g): return float(g.mean() / g.std(ddof=1) * math.sqrt(252))          # g : toutes les seances, celles sans trade valent 0


def mesures(sens, fin, cout):
    g = net(sens, fin, cout); x = g[sens != 0]; solde = np.r_[0.0, np.cumsum(g)]; k = math.ceil(.01 * len(x)); suite = pire = 0
    for v in x: suite = suite + 1 if v <= 0 else 0; pire = max(pire, suite)
    return dict(seances=len(g), trades=len(x), achats=int((sens > 0).sum()), net=float(x.sum()), facteur=float(x[x > 0].sum() / -x[x < 0].sum()), esperance=float(x.mean()), gagnants=float((x > 0).mean()), t=t_moyen(x), sharpe=sharpe(g), sharpe_haut=sharpe(g) + 1.645 * math.sqrt(252 / len(g)),
                pire_baisse=float((np.maximum.accumulate(solde) - solde).max()), pertes_de_suite=pire, sans_meilleures=float(np.sort(x)[:-k].sum()), meilleures_retirees=k)


def intervalle_esperance(sens, fin, cout, graine):
    """Intervalle a 95 % du gain moyen par trade : tirages de blocs de seances."""
    g = net(sens, fin, cout); q = Cp.blocs(graine, 5_000, len(g), len(g), BLOC); return [float(v) for v in np.quantile(g[q].sum(1) / (sens != 0)[q].sum(1), (.025, .975))]


def redistribuer(v, groupes, rng, n):
    """n copies de v, melangees seulement entre seances du meme groupe."""
    base = np.argsort(groupes, kind="stable"); out = np.empty((n, len(v)), np.int8)
    for i in range(n): out[i, base] = v[np.lexsort((rng.random(len(v)), groupes))]
    return out


def sens_au_sort(sens, rng, n):
    """Memes seances jouees ; sens tire au sort avec la meme part d'achats."""
    joue = sens != 0; p = (sens > 0).sum() / joue.sum(); return np.where(joue, np.where(rng.random((n, len(sens))) < p, 1, -1), 0).astype(np.int8)


def totaux(S, fin, cout): return S @ fin - cout * np.abs(S).sum(1)
def rang(vrai, lot): return float((lot < vrai).mean() + .5 * (lot == vrai).mean())


def niveau(sens, bas, haut, fin, avant, cout):
    """Entree du challenge simule. Les frais complets sont retires des l'entree (prudent)."""
    s = sens[:, None]; lo = np.where(s > 0, bas, -haut) - cout; hi = np.where(s > 0, haut, -bas) - cout; lo[:, :avant] = hi[:, :avant] = 0; lo[sens == 0] = hi[sens == 0] = 0; return lo.astype(np.float32), hi.astype(np.float32), net(sens, fin, cout), (sens != 0).astype(np.int64)


def civils(J): return np.array(J, "datetime64[D]").astype(np.int64)
def challenge(niv, J, O):
    """Les trois versions, avec l'histoire vraie dans l'ordre vrai, puis les memes seances dans d'autres ordres (O : sortie de bulenox.ordres)."""
    return {v: dict(reelles=B.reelles(niv, civils(J), v), melangees=B.melangees(niv, v, O)) for v in B.VERSIONS}


def pire_baisse(niv):
    """Plus forte chute depuis le plus haut solde du soir, lue minute par minute, position ouverte et frais compris. Numeros de seance du plus haut (-1 : le depart), du creux et du retour au plus haut (None : jamais)."""
    b = np.r_[0.0, np.cumsum(niv[2])]; h = np.maximum.accumulate(b)[:-1]; c = h - (b[:-1] + np.minimum(niv[0].min(1), niv[2])); k = int(np.argmax(c)); r = np.flatnonzero(b[k + 1:] >= h[k]); return dict(montant=float(c[k]), sommet=int(np.flatnonzero(b[:k + 1] == h[k])[-1]) - 1, creux=k, retour=k + int(r[0]) if len(r) else None)


JOURS = {4: "lundi", 5: "mardi", 6: "mercredi", 0: "jeudi", 1: "vendredi"}; VOLATILITE = ("VIX sous 15", "VIX de 15 a 20", "VIX au-dessus de 20")


def groupe(sens, fin, cout):
    """Une ligne de tableau. Une case sans assez de trades reste vide."""
    x = net(sens, fin, cout)[sens != 0]; p = float(-x[x < 0].sum()); n = len(x); return dict(seances=len(sens), trades=n, net=float(x.sum()), esperance=float(x.mean()) if n else None, facteur=float(x[x > 0].sum()) / p if p > 0 else None, gagnants=float((x > 0).mean()) if n else None, t=t_moyen(x) if n > 2 else None)


def details(d, cout):
    """Decoupages du rapport : jour de semaine, mois, annee, volatilite, tendance, Fed, sens ; puis regularite des semaines et des mois. Ne sert a aucune decision."""
    J, s, f = np.array(d["J"], "datetime64[D]"), d["sens"], d["t"][2]; j = J.astype(int); m = np.array([str(x)[:7] for x in J]); assert set(j % 7) <= set(JOURS) and np.isfinite(d["hausse"]).all(); C = {"annee": [x[:4] for x in m], "mois": [x[5:] for x in m], "jour de semaine": [JOURS[x] for x in j % 7], "volatilite": [VOLATILITE[x] for x in d["classe"]], "tendance": np.where(d["hausse"] > 0, "au-dessus de 200 jours", "au-dessous de 200 jours"), "fed": np.where(d["fed"], "jour de Fed", "autre jour"), "sens": np.where(s > 0, "achats", np.where(s < 0, "ventes", "sans trade"))}
    O = {k: {str(v): groupe(s[q], f[q], cout) for v in sorted(set(np.asarray(c))) for q in [np.asarray(c) == v]} for k, c in C.items()}; g = net(s, f, cout)
    for nom, cle in (("semaines", (j + 3) // 7), ("mois civils", m)):
        u, i = np.unique(cle, return_inverse=True); a = np.bincount(i[s != 0], minlength=len(u)) > 0; x = np.bincount(i, weights=g)[a]; O["regularite " + nom] = dict(actifs=int(a.sum()), gagnants=float((x > 0).mean()), mediane=float(np.median(x)), pire=float(x.min()), meilleur=float(x.max()))
    b = np.r_[0.0, np.cumsum(g)]; h = np.maximum.accumulate(b); k = np.flatnonzero(b >= h); O["plus_longue_attente_d_un_sommet"] = int(np.diff(np.r_[k, len(b)]).max()); return O


FRAIS = [(1, 0), (1.5, 0), (2, 0), (3, 0), (1, 1), (1, 2), (1, 4)]          # (multiple, ticks de plus par ordre)


def dater(r, J):
    """Ajoute les dates aux numeros de seance. Ces resultats dates restent dans le coffre prive."""
    p = r["pire"]; p["dates"] = ["départ" if p["sommet"] < 0 else str(J[p["sommet"]]), str(J[p["creux"]]), None if p["retour"] is None else str(J[p["retour"]])]
    for v in r["challenge"].values():
        for x in v["reelles"]: x["du"], x["au"] = str(J[x["debut"]]), str(J[x["fin"]])
    return r


def periode(marche, nuit, sens, t, J, graine):
    """Une periode seule, sans hasard : mesures, pire baisse, challenge."""
    c = frais(marche, nuit, 1, 0); niv = niveau(sens, *t, c); m = mesures(sens, t[2], c); m["intervalle"] = intervalle_esperance(sens, t[2], c, 11); return dater(dict(mesures=m, pire=pire_baisse(niv), challenge=challenge(niv, J, B.ordres(len(J), ORDRES, np.random.default_rng(graine)))), J)


def bilan(marche, nuit, sens, t, J, famille_1, adversaires, graine):
    """Validation et final reunis, memes calculs pour toutes les pistes : mesures, hasard (deux familles), frais, adversaires, challenge. famille_1(rng, n) rend n strategies aux signaux redistribues."""
    f, c = t[2], frais(marche, nuit, 1, 0); m = mesures(sens, f, c); m["intervalle"] = intervalle_esperance(sens, f, c, 11); rng = np.random.default_rng(graine); L = (famille_1(rng, HASARD), sens_au_sort(sens, rng, HASARD)); T = [totaux(x, f, c) for x in L]; rangs = [rang(m["net"], x) for x in T]; nets = [[float(v) for v in np.quantile(x, (.05, .5, .95))] for x in T]
    O = B.ordres(len(J), ORDRES, rng); o = O[:ORDRES_HASARD]; niv = niveau(sens, *t, c); ch = challenge(niv, J, O); lu = lambda x, v: B.melangees(x, v, o)
    for v in ("officielle", "sans délai"): ch[v]["fourchette"] = B.fourchette(niv, v, HISTOIRES, 10_000)
    grille = [dict(multiple=k, ticks=u, cout=q, officielle=lu(x, "officielle")["taux"], sans_delai=lu(x, "sans délai")["taux"], **{a: b for a, b in mesures(sens, f, q).items() if a in ("net", "esperance", "facteur", "t")}) for k, u in FRAIS for q in [frais(marche, nuit, k, u)] for x in [niveau(sens, *t, q)]]
    for v in ("officielle", "sans délai"): ch[v]["hasard"] = []
    for l in L:
        lots = {v: [] for v in ("officielle", "sans délai")}
        for x in l[:HASARD_CHALLENGE]:
            y = niveau(x.astype(int), *t, c); [lots[v].append(lu(y, v)) for v in lots]
        for v, T in lots.items(): p = np.array([z["taux"] for z in T]); ch[v]["hasard"].append(dict(rang=rang(lu(niv, v)["taux"], p), quantiles=[float(q) for q in np.quantile(p, (.05, .5, .95))], apres={k: float(np.mean([z["apres"][k] for z in T if z["apres"][k] is not None])) if any(z["apres"][k] is not None for z in T) else None for k in T[0]["apres"]}))
    return dater(dict(mesures=m, pire=pire_baisse(niv), rangs=rangs, hasard=nets, frais=grille, frais_qui_annulent=float((sens * f).sum() / (sens != 0).sum()), adversaires={k: mesures(a, f, c) for k, a in adversaires.items()}, challenge=ch), J)


def juger(val, fin_, q, joue=None):
    """Verdict a partir des mesures de chaque periode et du bilan reuni. joue : bilan dont on lit le challenge (1 MNQ pour le 60/40) ; sinon le meme.
    Condition 8 (70 %) : version sans delai, comme dans le protocole approuve ; avec 30 jours et 1 MNQ, 70 % est hors de portee (exigence.json). Condition 9 (mieux que 95 % du hasard) : regle officielle ET sans delai."""
    ch = (joue or q)["challenge"]; s, o = ch["sans délai"], ch["officielle"]; return verdict(val, fin_, q["mesures"], q["rangs"], next(x["net"] for x in q["frais"] if (x["multiple"], x["ticks"]) == (2, 0)), [a["net"] for a in q["adversaires"].values()], dict(reussi=s["melangees"]["taux"], bas=s["fourchette"][0]), [h["rang"] for v in (o, s) for h in v["hasard"]])


def verdict(val, fin_, tout, rangs, double, adversaires, chal=None, chal_rangs=None):
    """Applique les conditions scellees. val, fin_, tout : mesures ; fin_ vaut None si le final n'est pas ouvert. Rend (verdict, conditions)."""
    if fin_ is None: return ("rejetee" if val["sharpe_haut"] < SHARPE_UTILE else "non conclue"), {"validation positive": val["net"] > 0}
    c = {"1 positif deux fois": val["net"] > 0 and fin_["net"] > 0, "2 t": tout["t"] >= SEUIL_1, "3 hasard": min(rangs) > .95, "4 frais doubles": double > 0, "5 adversaires": tout["net"] > max(adversaires), "6 sans les meilleures": tout["sans_meilleures"] > 0}
    if not all(c.values()): return ("rejetee" if tout["sharpe_haut"] < SHARPE_UTILE else "non conclue"), c
    c |= {"7 t des 453": tout["t"] >= SEUIL_2, "8 challenge": chal["reussi"] >= .70 and chal["bas"] > .60, "9 challenge et hasard": min(chal_rangs) > .95}; return ("candidate" if all(c.values()) else "indice a confirmer"), c
