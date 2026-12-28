"""Moteur commun des deux pistes (60/40, nouvelles) : trajets en dollars, mesures, hasard, challenge, verdict. Ce fichier n'ouvre aucune donnee.
Unites : dollars pour 1 micro-contrat ; les variations passees sont ramenees en % au niveau actuel du contrat (prix.NOTIONNEL). Une ligne = une seance. sens : -1 vente, 0 rien, +1 achat."""
import math, os, sys, numpy as np
sys.path.insert(0, os.environ["REG"]); import prix, challenge as Cp
TICK = {"NQ": .50, "ES": 1.25}; COMMISSION = 1.0          # $ par tick et par micro ; $ par ordre
LONG, MOIS, BLOC, TIRAGES, HASARD, HASARD_CHALLENGE, HISTOIRES = 504, 21, 20.0, 10_000, 5_000, 1_000, 1_000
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
    """Entree de challenge.Jeu. Les frais complets sont retires des l'entree (prudent)."""
    s = sens[:, None]; lo = np.where(s > 0, bas, -haut) - cout; hi = np.where(s > 0, haut, -bas) - cout; lo[:, :avant] = hi[:, :avant] = 0; lo[sens == 0] = hi[sens == 0] = 0; return lo.astype(np.float32), hi.astype(np.float32), net(sens, fin, cout), (sens != 0).astype(np.int64)


POL = np.zeros((1, 1), np.int64)
def challenge(niv, regle, dates, tirages, graine):
    """Regle avec delai de 30 jours civils : suites de 21 seances et dates neutres, car des blocs melanges n'ont pas de calendrier ; un compte encore ouvert a la fin est hors delai. Sinon 504 seances."""
    court = Cp.REGLES[regle][7] > 0; return Cp.resume(Cp.Jeu([niv]).simuler(Cp.blocs(graine, tirages, MOIS if court else LONG, len(niv[2]), BLOC), regle, POL, np.zeros_like(dates) if court else dates), (63, 126, 252, 504))


def borne_basse(niv, regle, dates, graine):
    """Reussite a 504 seances dans 1 000 histoires refaites par blocs ; un depart toutes les 5 seances. Rend les centiles 5 et 95."""
    n = len(niv[2]); j = Cp.Jeu([niv]); a = (np.arange(0, n, 5)[:, None] + np.arange(LONG)) % n; r = []
    for b in range(HISTOIRES): x = j.simuler(Cp.blocs(graine + b, 1, n, n, BLOC)[0][a], regle, POL, dates); r.append(float((x[:, 0] == Cp.REUSSI).mean()))
    return [float(v) for v in np.quantile(r, (.05, .95))]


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


FIRMES = ("Bulenox option 2", "Bulenox option 1", "Apex Legacy")          # en complement ; le verdict ne lit que la regle de reference


def bilan(marche, nuit, sens, t, J, famille_1, adversaires, graine):
    """Validation et final reunis, memes calculs pour toutes les pistes : mesures, hasard (deux familles), frais, adversaires, challenge. famille_1(rng, n) rend n strategies aux signaux redistribues."""
    f, c = t[2], frais(marche, nuit, 1, 0); m = mesures(sens, f, c); m["intervalle"] = intervalle_esperance(sens, f, c, 11); rng = np.random.default_rng(graine); L = (famille_1(rng, HASARD), sens_au_sort(sens, rng, HASARD)); rangs = [rang(m["net"], totaux(x, f, c)) for x in L]
    grille = [dict(multiple=k, ticks=u, net=float(net(sens, f, frais(marche, nuit, k, u)).sum())) for k, u in FRAIS]; dates = np.array(J, "datetime64[D]").astype(np.int64); niv = niveau(sens, *t, c); ch = challenge(niv, "Référence", dates, TIRAGES, 1); ch["bas"], ch["haut"] = borne_basse(niv, "Référence", dates, 10_000)
    h = [np.array([challenge(niveau(x.astype(int), *t, c), "Référence", dates, 500, 700 + i)["reussi"] for i, x in enumerate(l[:HASARD_CHALLENGE])]) for l in L]
    return dict(mesures=m, rangs=rangs, frais=grille, frais_qui_annulent=float((sens * f).sum() / (sens != 0).sum()), adversaires={k: mesures(a, f, c) for k, a in adversaires.items()}, challenge=ch, challenge_rangs=[rang(ch["reussi"], x) for x in h], challenge_hasard=[[float(q) for q in np.quantile(x, (.5, .95))] for x in h], firmes={r: challenge(niv, r, dates, TIRAGES, 1) for r in FIRMES})


def juger(val, fin_, q):
    """Verdict a partir des mesures de chaque periode et du bilan reuni."""
    return verdict(val, fin_, q["mesures"], q["rangs"], next(x["net"] for x in q["frais"] if (x["multiple"], x["ticks"]) == (2, 0)), [a["net"] for a in q["adversaires"].values()], q["challenge"], q["challenge_rangs"])


def verdict(val, fin_, tout, rangs, double, adversaires, chal=None, chal_rangs=None):
    """Applique les conditions scellees. val, fin_, tout : mesures ; fin_ vaut None si le final n'est pas ouvert. Rend (verdict, conditions)."""
    if fin_ is None: return ("rejetee" if val["sharpe_haut"] < SHARPE_UTILE else "non conclue"), {"validation positive": val["net"] > 0}
    c = {"1 positif deux fois": val["net"] > 0 and fin_["net"] > 0, "2 t": tout["t"] >= SEUIL_1, "3 hasard": min(rangs) > .95, "4 frais doubles": double > 0, "5 adversaires": tout["net"] > max(adversaires), "6 sans les meilleures": tout["sans_meilleures"] > 0}
    if not all(c.values()): return ("rejetee" if tout["sharpe_haut"] < SHARPE_UTILE else "non conclue"), c
    c |= {"7 t des 453": tout["t"] >= SEUIL_2, "8 challenge": chal["reussi"] >= .70 and chal["bas"] > .60, "9 challenge et hasard": min(chal_rangs) > .95}; return ("candidate" if all(c.values()) else "indice a confirmer"), c
