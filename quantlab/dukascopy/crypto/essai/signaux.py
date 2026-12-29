"""Batterie 1 : les 31 hypotheses. Chaque fonction rend des jambes : quel marche, quand on entre, quand on sort, et la position (+1 achat, -1 vente, 0 rien) dans le SENS DIRECT, ecrit d'avance. Le sens inverse est le meme calcul avec le signe oppose.
Regle d'or : une position decidee a l'instant T ne lit que des cases dont la bougie est finie a T. L'entree se fait `attente` minutes apres T, au premier prix de la case."""
import numpy as np
import pandas as pd
from calcul import ecart, habituel, moyenne, prendre, residu, sens, somme
from donnees import BARRES, utc

JOUR = 288                                                                             # cases de 5 minutes en 24 heures
FICHES = {"C01": ("Flux acheteur du comptant", "flux"), "C02": ("Achats absorbés", "flux"), "C03": ("Comptant contre perpétuel", "flux"), "C04": ("Flux de l'ether", "flux"), "C05": ("Financement très bas", "levier"), "C06": ("Prime du perpétuel", "levier"),
          "C07": ("Positions ouvertes en hausse", "levier"), "C08": ("Gros comptes contre petits", "comptes"), "C09": ("Contre la foule", "comptes"), "C10": ("Prime américaine", "plateformes"), "C11": ("Prime du dollar numérique", "plateformes"),
          "C12": ("Séance américaine puis nuit du bitcoin", "autres marchés"), "C13": ("Décorrélation avec les actions", "autres marchés"), "C14": ("Rattrapage sur le Nasdaq", "autres marchés"), "C15": ("Le bitcoin en avance sur le Nasdaq", "autres marchés"),
          "C16": ("Cassure après une journée étroite", "prix"), "C17": ("Élan d'un jour", "prix"), "C18": ("Mouvement du week-end", "prix"), "C19": ("Les mêmes heures se répètent", "prix"), "C20": ("Choc de volatilité", "prix"), "C21": ("Carnet déséquilibré", "carnet"), "C22": ("Carnet mince", "carnet"),
          "C23": ("Vote de tous les signaux", "ensemble"), "C24": ("Modèle appris", "ensemble"), "C25": ("Nuit contre jour", "prix"), "C26": ("Base des contrats trimestriels", "levier"), "C27": ("Prime de volatilité", "volatilité"), "F01": ("Peur non expliquée", "futures"), "F02": ("Rapport du gaz", "futures"), "F03": ("Grandes annonces", "futures"), "F04": ("Après le règlement", "futures")}
VOTANTS = ("C01", "C02", "C03", "C04", "C05", "C06", "C07", "C08", "C09", "C10", "C11", "C13", "C17", "C20")


def parametres(P, **voisin): p = dict(P["signal"]); p.update(voisin); return p


def heures(D, p):
    """Cases de decision, d'entree et de sortie des quatre fenetres, pour le bitcoin et l'ether."""
    a = p["attente"] // 5; J = D.seances; t18, t930, t12 = D.i(utc(J, "18:00", -1)), D.i(utc(J, "09:30")), D.i(utc(J, "12:00")); s925, s1555 = D.i(utc(J, "09:25")), D.i(utc(J, "15:55")); plus = lambda k: np.where(k >= 0, k + a, -1); borne = lambda k: np.where(k < D.n, k, -1)
    return dict(t18=t18, t930=t930, t12=t12, seance=(borne(plus(t18)), s1555), nuit=(borne(plus(t18)), s925), jour=(borne(plus(t930)), s1555), midi=(borne(plus(t12)), s1555))


def variation(o, e, s): return prendre(o, s) / prendre(o, e) - 1


def jambe(m, fen, e, s, p, usage=None): return dict(marche=m, fenetre=fen, entree=np.asarray(e), sortie=np.asarray(s), position=np.asarray(p, float), usage=usage)


def premier(o, i, manque=3):
    """Premiere ouverture a partir de l'instant i ; si la bougie manque, la suivante, a 15 minutes au plus."""
    r = prendre(o, i)
    for k in range(1, manque + 1): r = np.where(np.isfinite(r), r, prendre(o, np.where((i >= 0) & (i + k < len(o)), i + k, -1)))
    return r


def dernier(c, i, manque=3):
    """Derniere cloture avant l'instant i ; si la bougie manque, la precedente, a 15 minutes au plus."""
    r = prendre(c, np.where(i >= 1, i - 1, -1))
    for k in range(1, manque + 1): r = np.where(np.isfinite(r), r, prendre(c, np.where(i >= 1 + k, i - 1 - k, -1)))
    return r


def fonds_debut(D, s, heure, manque=3):
    """Meme regle pour un fonds : premiere ouverture a partir de `heure`."""
    k = BARRES.index(heure); o = D.fonds[s]["o"]; r = o[:, k]
    for q in range(1, manque + 1): r = np.where(np.isfinite(r), r, o[:, k + q])
    return r


def fonds_fin(D, s, heure, manque=3):
    """Meme regle pour un fonds : derniere cloture avant `heure`."""
    k = BARRES.index(plus_tard(heure, -5)); c = D.fonds[s]["c"]; r = c[:, k]
    for q in range(1, manque + 1): r = np.where(np.isfinite(r), r, c[:, k - q])
    return r


def plus_tard(barre, attente): h, m = map(int, barre.split(":")); t = h * 60 + m + attente; return f"{t // 60:02d}:{t % 60:02d}"


def matin(D, s): return fonds_fin(D, s, "12:00") / fonds_debut(D, s, "09:30") - 1


def mesures(D, P, p, principal, H):
    """Toutes les mesures brutes prises a 18 h la veille, une par seance."""
    a, b = D.crypto[principal], D.crypto["ETH" if principal == "BTC" else "BTC"]; T, R = H["t18"], p["remplissage"]; D0 = np.where(T >= JOUR, T - JOUR, -1); M = {}
    flux = lambda x, k: somme(2 * x["a" + k] - x["v" + k], D0, T, R)[0] / somme(x["v" + k], D0, T, R)[0]
    M["flux"], M["flux_autre"], M["flux_perp"] = flux(a, "_c"), flux(b, "_c"), flux(a, "_p"); M["ecart_flux"] = M["flux"] - M["flux_perp"]
    fin = np.where(T >= 1, T - 1, -1); avant = lambda n: np.where(T > n, T - 1 - n, -1); lc = np.log(a["c_c"])
    M["r1"] = prendre(lc, fin) - prendre(lc, avant(JOUR))
    for n, j in (("r5", 5), ("r20", 20)): M[n] = dernier(a["c_c"], T) / premier(a["o_c"], np.where(T >= j * JOUR, T - j * JOUR, -1)) - 1
    f = a["financement"]; q = np.flatnonzero(np.isfinite(f)); v = f[q]; r = np.searchsorted(q, np.maximum(T, 0)); ok = (T >= 0) & (r >= 3); r = np.maximum(r, 3); recents = ok & (T - q[np.minimum(r - 1, len(q) - 1)] <= JOUR // 3 + 1) if len(q) >= 3 else np.zeros(len(T), bool); M["financement"] = np.where(recents, (v[r - 1] + v[r - 2] + v[r - 3]) / 3, np.nan) if len(q) >= 3 else np.full(len(T), np.nan)
    M["prime"] = moyenne(a["prime"], D0, T, R)
    for n, c in (("positions", "oi"), ("top", "top_positions"), ("foule", "foule")): x = np.log(a[c]); M[n] = prendre(x, fin) - prendre(x, avant(JOUR))
    M["gros_petits"] = M["top"] - M["foule"]; M["americaine"] = moyenne(np.log(a["coinbase"]) + np.log(D.dollar) - np.log(a["c_c"]), D0, T, R); M["dollar"] = -moyenne(np.log(D.dollar), D0, T, R)
    r2 = np.concatenate([[np.nan], np.diff(lc)]) ** 2; n30 = p["volatilite_jours"]; D30 = np.where(T >= n30 * JOUR, T - n30 * JOUR, -1); M["choc"] = .5 * np.log(moyenne(r2, D0, T, R) / moyenne(r2, D30, T, R))
    tot = D.carnet["achat_2"] + D.carnet["vente_2"]; M["desequilibre"] = moyenne((D.carnet["achat_2"] - D.carnet["vente_2"]) / tot, D0, T, R); M["epaisseur"] = np.log(moyenne(tot, D0, T, R)); M["base"] = moyenne(a["base"], D0, T, R); M["prime_volatilite"] = np.log(moyenne(a["implicite"], D0, T, R)) - .5 * np.log(moyenne(r2, D30, T, R) * JOUR * 365 * 1e4); return M


def seance_actions(D, H, a):
    """Seance des actions du jour ou l'on decide (la veille civile de la seance) : rendement du fonds S&P 500, et correlation de ses variations de 5 minutes avec la cryptomonnaie. Absentes si ce jour n'est pas une seance complete."""
    n = len(D.seances); veille = D.seances.get_indexer(D.seances - pd.Timedelta(days=1)); S = D.fonds["SPY"]; r = np.where(veille >= 0, (fonds_fin(D, "SPY", "16:00") / fonds_debut(D, "SPY", "09:30") - 1)[np.maximum(veille, 0)], np.nan)
    d = H["t930"]; ok = (d >= 0) & (d + len(BARRES) <= D.n); g = np.where(ok, d, 0)[:, None] + np.arange(len(BARRES)); x = np.diff(np.log(a["c_c"])[g], axis=1); y = np.diff(np.log(S["c"]), axis=1); bon = np.isfinite(x) & np.isfinite(y) & ok[:, None]; k = bon.sum(1); X, Y = np.where(bon, x, 0.), np.where(bon, y, 0.); K = np.maximum(k, 1); mx, my = X.sum(1) / K, Y.sum(1) / K; vx, vy = (X * X).sum(1) / K - mx ** 2, (Y * Y).sum(1) / K - my ** 2
    c = np.where((k >= 60) & (vx > 0) & (vy > 0), ((X * Y).sum(1) / K - mx * my) / np.sqrt(np.where(vx * vy > 0, vx * vy, 1.)), np.nan); return r, np.where(veille >= 0, c[np.maximum(veille, 0)], np.nan)


def cassure(D, a, H, p):
    """Seances du mardi au vendredi (le lundi, les 24 heures precedentes sont un week-end, toujours plus calme). Les 24 heures finies a T sont plus etroites que celles des `etroite` - 1 seances precedentes du mardi au vendredi : suivre la premiere cloture de 5 minutes hors de leur etendue, de 18 h 05 a 14 h."""
    n = len(H["t18"]); T = H["t18"]; e, pos, w = np.full(n, -1), np.zeros(n), p["etroite"]; fin = D.i(utc(D.seances, "14:00")); attente = p["attente"] // 5; haut, bas = np.full(n, np.nan), np.full(n, np.nan); S = np.flatnonzero(np.asarray(D.seances.day_of_week) != 0)
    for k in S:
        if T[k] < JOUR or np.isfinite(a["h_c"][T[k] - JOUR:T[k]]).mean() < p["remplissage"]: continue
        haut[k], bas[k] = np.nanmax(a["h_c"][T[k] - JOUR:T[k]]), np.nanmin(a["b_c"][T[k] - JOUR:T[k]])
    ampleur = np.log(haut / bas)
    for i in range(w - 1, len(S)):
        k = S[i]; avant = ampleur[S[i - w + 1:i]]
        if fin[k] < 0 or not np.isfinite(ampleur[k]) or not np.isfinite(avant).all() or not ampleur[k] < avant.min(): continue
        c = a["c_c"][T[k]:fin[k]]; dehors = np.flatnonzero((c > haut[k]) | (c < bas[k]))
        if len(dehors): j = dehors[0]; e[k] = T[k] + j + 1 + attente; pos[k] = 1. if c[j] > haut[k] else -1.
    return e, pos


def appris(D, P, X, y, cout):
    """Regression a penalite, reapprise au debut de chaque mois sur les seances finies seulement. Pas de constante : la hausse moyenne du bitcoin n'est pas un signal. La penalite est choisie dans l'apprentissage, par blocs de dates."""
    M = P["modele"]; J = D.seances; X = np.clip(np.where(np.isfinite(X), X, 0.), -M["borne"], M["borne"]); prevu = np.full(len(J), np.nan); mois = J.to_period("M"); choix = []
    for m in mois.unique():
        ici = np.flatnonzero(mois == m); k0 = ici[0]
        if J[ici[-1]] < pd.Timestamp(M["premier_trade"]): continue
        app = np.flatnonzero((J >= pd.Timestamp(M["debut_apprentissage"])) & (np.arange(len(J)) < k0) & np.isfinite(y)); A, Y = X[app], np.clip(y[app], -M["borne"], M["borne"]); bl = np.array_split(np.arange(len(app)), M["blocs"]); err = []
        def ajuste(A, Y, l): return np.linalg.solve(A.T @ A + l * np.eye(A.shape[1]), A.T @ (Y - Y.mean()))
        for l in M["penalites"]: err.append(sum(((Y[b] - Y[np.setdiff1d(np.arange(len(app)), b)].mean() - A[b] @ ajuste(np.delete(A, b, 0), np.delete(Y, b), l)) ** 2).sum() for b in bl))
        l = [q for q, z in zip(M["penalites"], err) if z <= min(err) * (1 + 1e-12)][-1]; prevu[ici] = X[ici] @ ajuste(A, Y, l); choix.append((str(m), l, len(app)))
    return prevu, np.where(np.isfinite(prevu) & (np.abs(prevu) > cout), np.sign(prevu), 0.), choix


def dates_annonces(D, P):
    """Jours de decision de la Fed (liste officielle recopiee) et jours du rapport sur l'emploi (regle officielle : troisieme vendredi apres la semaine qui contient le 12 ; du 1er au 3 janvier -> vendredi suivant ; 3 ou 4 juillet -> la veille)."""
    import os
    e = []
    with open(os.path.join(os.environ["P"], "crypto/donnees/fomc.txt")) as g: f = pd.DatetimeIndex([l.strip() for l in g if l.strip()[:2] == "20"])
    for a in range(2015, 2027):
        for m in range(1, 13): d = pd.Timestamp(a, m, 12); v = d + pd.Timedelta(days=(5 - d.weekday()) % 7 + 20); v = v + pd.Timedelta(days=7) if v.month == 1 and v.day <= 3 else v - pd.Timedelta(days=1) if (v.month, v.day) in ((7, 3), (7, 4)) else v; e.append(v)
    x = [pd.Timestamp(t) for t in P["annonces"]["emploi_exclu"]]; e = pd.DatetimeIndex([v for v in e if not x[0] <= v <= x[1]]); return f, e


def toutes(D, P, p, principal="BTC", quoi=None):
    """Rend {hypothese: [jambes]} et le journal du modele appris."""
    H = heures(D, p); a = D.crypto[principal]; M = mesures(D, P, p, principal, H); n, s, r = p["memoire"], p["seuil"], p["part_minimale"]; z = lambda x, m=n: ecart(x, m, r); q = lambda x: sens(z(x), s); J = D.seances; F, I = {}, {}; w = lambda f, pos, m=principal: jambe(m, f, *H[f], pos)
    o = a["o_c"]; R = {f: variation(o, *H[f]) for f in ("seance", "nuit", "jour")}; U = {f: habituel(R[f], P["mouvement_habituel"]) for f in R}
    F["C01"] = q(M["flux"]); F["C02"] = -sens(residu(M["flux"], M["r1"], n, r), s); F["C03"] = q(M["ecart_flux"]); F["C04"] = q(M["flux_autre"])
    fb = pd.Series(M["financement"]); m5 = p["financement_memoire"]; bas = fb.shift(1).rolling(m5, min_periods=int(np.ceil(r * m5))).quantile(p["financement_part"]).to_numpy(); F["C05"] = np.where(np.isfinite(bas) & (M["financement"] <= bas), 1., 0.); F["C06"] = -q(M["prime"])
    F["C07"] = np.where(np.isfinite(M["r1"]) & (np.nan_to_num(z(M["positions"]), nan=-9) >= s), np.sign(M["r1"]), 0.); F["C08"] = q(M["gros_petits"]); F["C09"] = -q(M["foule"]); F["C10"] = q(M["americaine"]); F["C11"] = q(M["dollar"])
    rs, co = seance_actions(D, H, a); base = pd.Series(co).shift(1).rolling(20, min_periods=int(np.ceil(r * 20))).mean().to_numpy(); F["C13"] = -q(co - base); F["C17"] = q(M["r1"]); F["C20"] = np.where(np.nan_to_num(z(M["choc"]), nan=-9) >= s, -1., 0.)
    F["C21"] = sens(ecart(M["desequilibre"], p["memoire_carnet"], r), s); F["C22"] = np.where(np.isfinite(M["r1"]) & (np.nan_to_num(ecart(M["epaisseur"], p["memoire_carnet"], r), nan=9) <= -s), -np.sign(M["r1"]), 0.); F["C26"] = -q(M["base"]); F["C27"] = sens(ecart(M["prime_volatilite"], p["memoire_volatilite"], r), s)
    voix = sum(F[k] for k in VOTANTS); F["C23"] = np.where(np.abs(voix) >= p["voix"], np.sign(voix), 0.)
    for k, v in F.items(): I[k] = [w("seance", v)]
    I["C12"] = [w("nuit", q(rs))]
    b = dernier(a["c_c"], H["t12"]) / premier(o, H["t930"]) - 1; d = residu(b, matin(D, "QQQ"), n, r); g = sens(d, s); I["C14"] = [w("midi", -g)]; e12 = plus_tard("12:00", p["attente"]); f_ = lambda m, e, pos: jambe(m, f"{e}-15:55", np.full(len(J), BARRES.index(e)), np.full(len(J), len(BARRES) - 1), pos); I["C15"] = [f_("QQQ", e12, g)]
    ce, cp = cassure(D, a, H, p); I["C16"] = [jambe(principal, "cassure", ce, H["seance"][1], cp, usage="seance")]
    lundi = np.asarray(J.day_of_week == 0); ven = D.i(utc(J, "16:00", -3)); x = np.where(lundi, np.log(dernier(a["c_c"], H["t18"]) / dernier(a["c_c"], ven)), np.nan); zz = np.full(len(J), np.nan); zz[lundi] = ecart(x[lundi], p["week_ends"], r); I["C18"] = [w("seance", -sens(zz, p["seuil_week_end"]))]
    I["C19"] = []
    for f in ("nuit", "jour"): m = pd.Series(R[f] / U[f]).shift(1).rolling(p["repetition"], min_periods=int(np.ceil(r * p["repetition"]))).mean().to_numpy() * np.sqrt(p["repetition"]); I["C19"].append(w(f, sens(m, s)))
    T_ = np.column_stack([z(M[k]) for k in ("flux", "flux_autre", "ecart_flux", "r1", "r5", "r20", "choc", "americaine", "dollar", "prime", "financement", "positions", "foule")] + [z(rs)] + [(pd.Series(R[f] / U[f]).shift(1).rolling(20, min_periods=int(np.ceil(r * 20))).mean() * np.sqrt(20)).to_numpy() for f in ("nuit", "jour")])
    prevu, pos, choix = appris(D, P, T_, R["seance"] / U["seance"], P["frais_pb"][principal] / 1e4 / U["seance"]); I["C24"] = [w("seance", pos)]; I["C25"] = [w("nuit", np.ones(len(J))), w("jour", -np.ones(len(J)))]
    if principal == "BTC":
        v = sens(residu(matin(D, "VXX"), matin(D, "SPY"), n, r), s); I["F01"] = [f_("SPY", e12, -v), f_("QQQ", e12, -v)]
        plein = set(J); jeudi = np.array([t.weekday() == 3 and all(t - pd.Timedelta(days=i) in plein for i in (1, 2, 3)) for t in J]); I["F02"] = [f_("UNG", plus_tard("09:30", p["attente"]), np.where(jeudi, -1., 0.))]
        fed, emploi = (np.asarray(J.isin(t)) for t in dates_annonces(D, P)); I["F03"] = []; i14, i1430 = D.i(utc(J, "14:00")), D.i(utc(J, "14:30")); i825 = D.i(utc(J, "08:25")); e14 = np.where(i1430 >= 0, i1430 + p["attente"] // 5, -1)
        for m in P["annonces"]["fonds"]: I["F03"] += [f_(m, plus_tard("14:30", p["attente"]), np.where(fed, np.nan_to_num(np.sign(fonds_fin(D, m, "14:30") / fonds_debut(D, m, "14:00") - 1)), 0.)), f_(m, plus_tard("09:30", p["attente"]), np.where(emploi, np.nan_to_num(np.sign(fonds_debut(D, m, "09:30", 0) / D.fonds[m]["veille"][:, 0] - 1)), 0.))]
        I["F03"] += [jambe("BTC", "fed", e14, H["seance"][1], np.where(fed, np.nan_to_num(np.sign(dernier(a["c_c"], i1430) / premier(o, i14) - 1)), 0.)), w("jour", np.where(emploi, np.nan_to_num(np.sign(dernier(a["c_c"], H["t930"]) / premier(o, i825) - 1)), 0.))]
        I["F04"] = []
        for m, h in P["reglement"].items(): x = fonds_fin(D, m, h) / fonds_debut(D, m, plus_tard(h, -30)) - 1; I["F04"].append(f_(m, plus_tard(h, p["attente"]), -q(x)))
    return I if quoi is None else {k: I[k] for k in quoi if k in I}, dict(appris=choix, prevu=prevu, seance_usuelle=U["seance"])
