"""Controle du challenge simule sur des nombres INVENTES : cas dont la reponse est connue, second calcul ecrit en Python simple a partir du texte, puis comparaison avec le simulateur deja audite."""
import time, numpy as np, epreuve as E, bulenox as B, challenge as Cp
g = np.random.default_rng(21); t0 = time.time(); C = np.arange(4000)
def compte(LO, HI, G, NT, suite, jours, delai, plafond, soir):
    """Le texte de la partie 7, recopie sans regarder bulenox.py."""
    solde, meilleur_soir = 50_000.0, 50_000.0
    for n, d in enumerate(suite):
        if n >= plafond or (delai and jours[n] - jours[0] >= delai): return "hors délai", n, solde - 50_000
        plancher = meilleur_soir - 2_500
        if NT[d]:
            gain = float(G[d])
            for bas, haut in zip(LO[d].astype(float), HI[d].astype(float)):
                if not soir and solde + bas <= plancher: return "échouée", n + 1, solde + bas - 50_000
                if bas <= -1_100: gain = bas; break
                if solde + haut >= 53_050: gain = 53_050 - solde; break
            solde += gain; meilleur_soir = max(meilleur_soir, solde)
            if solde <= meilleur_soir - 2_500: return "échouée", n + 1, solde - 50_000
            if solde >= 53_000: return "réussie", n + 1, solde - 50_000
    return "hors délai" if len(suite) >= plafond else "inachevée", len(suite), solde - 50_000
def jour(points):          # une seance : la valeur suit ces points, minute par minute ; le dernier est le gain du soir
    x = np.repeat(points, int(np.ceil(406 / len(points))))[:406].astype(np.float32); x[-1] = points[-1]; return x, x, float(points[-1]), 1
def seul(L, version="officielle", dates=C): return [(x["issue"], x["seances"], round(x["solde"])) for x in B.reelles(tuple(np.array(v) for v in zip(*[jour(p) for p in L])), dates[:len(L)], version)]
S = "plancher lu le soir seulement"
assert seul([[-900, -900], [-900, -900], [-800, 300]]) == [("échouée", 3, -2600)] and seul([[-900, -900], [-900, -900], [-800, 300]], S) == [("inachevée", 3, -1500)]; print("plancher touche en seance puis remontee : echec ; lu le soir seulement : le compte vit")
assert seul([[2400, 0], [-1000, -1000], [-1000, -1000], [-400, -400]]) == [("inachevée", 4, -2400)]; print("plus haut en seance, pas garde le soir : le plancher ne monte pas")
assert seul([[2000, 2000], [-1000, -1000], [-1000, -1000], [-500, -400]]) == [("échouée", 4, -500)]; print("plus haut du soir a +2 000 $ : plancher a -500 $, touche en seance, echec")
assert seul([[2900, 2900], [-1000, -1000], [-1000, -1000], [-499, -499]]) == [("inachevée", 4, 401)] and seul([[2900, 2900], [-1000, -1000], [-1000, -1000], [-500, -500]]) == [("échouée", 4, 400)]; print("plus haut du soir a +2 900 $ : plancher a +400 $, il ne s'arrete jamais de monter")
assert seul([[-1100, 900], [500, 500]]) == [("inachevée", 2, -600)] and seul([[-1099, 900]]) == [("inachevée", 1, 900)] and seul([[-1300, 900], [500, 500]]) == [("inachevée", 2, -800)]; print("limite du jour touchee : position coupee au pire prix de la minute, le compte continue le lendemain")
assert seul([[-1000, -1000], [-600, -600], [-1000, 0]]) == [("échouée", 3, -2600)] and seul([[-1000, -1000], [-300, -300], [-1250, 0]]) == [("échouée", 3, -2550)]; print("limite du jour et plancher dans la meme minute : c'est l'echec qui est compte")
assert seul([[3050, -500]]) == [("réussie", 1, 3050)] and seul([[3049, 2999], [1, 1]]) == [("réussie", 2, 3000)]; print("objectif : +3 050 $ en seance ou +3 000 $ le soir")
d = np.arange(60); u = seul([[0, 0]] * 60, dates=d); assert [x[1] for x in u] == [30, 30] and u[0][0] == "hors délai" and seul([[0, 0]] * 60, "sans délai", d) == [("inachevée", 60, 0)] and seul([[0, 0]] * 504, "sans délai", np.arange(504)) == [("hors délai", 504, 0)]; print("30 jours civils, activation comprise : la seance du 31e jour n'est pas jouee")
# comptes au hasard : trois calculs differents
n = 900; sd = 650 / 380 ** .5; pas = g.normal(0, sd, (n, 406)); pas[:, :21] = 0; pas[:, 401:] = 0; x = np.cumsum(pas, 1); b = np.abs(g.normal(0, sd, (n, 406))); b[:, :21] = 0; joue = (g.random(n) < .6); LO, HI = np.where(joue[:, None], x - b - 3, 0).astype(np.float32), np.where(joue[:, None], x + b - 3, 0).astype(np.float32); G = np.where(joue, x[:, -1] - 3, 0.0); LO[:, :21] = HI[:, :21] = 0; niv = (LO, HI, G, joue.astype(np.int64)); D = np.cumsum(g.choice([1, 1, 1, 1, 3], n)); vus = {}
for v, (avec, soir) in B.VERSIONS.items():
    p = 0; T = B.reelles(niv, D, v)
    for t in T: q = np.arange(t["debut"], n); r = compte(*niv, q, D[t["debut"]:], 30 if avec else 0, 504, soir); assert t["debut"] == p and r[:2] == (t["issue"], t["seances"]) and abs(r[2] - t["solde"]) < .01, (v, t, r); p += t["seances"]; vus[t["issue"]] = vus.get(t["issue"], 0) + 1
    assert p == n
print("second calcul identique, tentatives bout a bout sans trou ni recouvrement :", vus)
Cp.REGLES["essai"] = (3000., 2500., 0, 1e15, 1100., 0, Cp.GRAND, 29); P0 = np.zeros((1, 1), np.int64); nb = 0; coupe = LO.min(1) <= -1100
for i in range(0, n - 60):
    z = B.jouer(niv, np.arange(i, i + 60)[None], D[i:i + 60], 30, 504, False, 1)[0, 0]
    if coupe[i:i + int(z[1])].any(): continue          # la limite du jour est lue ici plus severement que dans l'ancien simulateur : ces comptes-la sont verifies par le second calcul
    a = Cp.Jeu([niv]).simuler(np.arange(i, i + 60)[None], "essai", P0, D)[0]; assert int(a[0]) == int(z[0]) and a[1] == z[1] and (abs(a[2] - z[2]) < 1e-3 or int(z[0]) == 1), (i, a, z); nb += 1
assert nb > 150; print("simulateur deja audite : meme issue, meme duree, meme solde sur", nb, "comptes ou la limite du jour ne joue pas")
O = B.ordres(n, 400, g); assert (np.sort(O, 1) == np.arange(n)).all() and (np.diff(O, axis=1) == 1).mean() > .94 and len({tuple(o) for o in O}) == 400; print("ordres melanges : chaque seance y sert une fois et une seule, par blocs de 20")
r = np.full((100, 3, 4), -1.0); r[:, 0] = (1, 20, -2500, 0); r[:98, 1] = (3, 20, 0, 20); r[:50, 1, 0] = 2; w = B.lire(r, 60, 20)["apres"]; assert w["1"] == 0 and w["2"] == .5 and w["3"] is None and B.lire(r[np.r_[0:90, 98:100]], 60, 20)["apres"]["2"] == 50 / 92; print("ordre trop court pour k tentatives : compte comme un echec, jamais retire")
for v, m in (("officielle", 20), ("sans délai", 504)):
    r = B.jouer(niv, O, np.arange(n), 0, m, False, 60); T = (r[:, :, 3] >= 0) & (r[:, :, 3] <= n - m); w = B.lire(r, n, m); assert abs(w["taux"] - (r[:, :, 0] == 2)[T].mean()) < 1e-12 and abs(w["taux"] + w["echouees"] + w["hors_delai"] - 1) < 1e-12; print(v, ": taux par tentative %.3f ; au moins une reussite apres 1, 2, 3, 5, 10 :" % w["taux"], [None if q is None else round(q, 3) for q in w["apres"].values()], "; formule 1-(1-p)^k :", [round(1 - (1 - w["taux"]) ** k, 3) for k in B.APRES])
for v, (avec, soir) in B.VERSIONS.items():          # le pourcentage entier, refait en Python simple : toutes les tentatives parties assez tot, sans plafond cache
    m = 20 if avec else 504; X = []
    for o in O[:4]:
        p = 0
        while p < n:
            r = compte(*niv, o[p:], np.zeros(n), 0, m, soir); p += r[1]
            if p - r[1] <= n - m: X.append(r[0])
    w = B.melangees(niv, v, O[:4]); assert w["tentatives"] == len(X) and abs(w["taux"] - X.count("réussie") / len(X)) < 1e-12 and abs(w["echouees"] - X.count("échouée") / len(X)) < 1e-12 and w["histoires_coupees"] == 0, (v, w, len(X))
    print(v, ": pourcentage refait a la main, identique sur", len(X), "tentatives")
print("duree", round(time.time() - t0, 1), "s")
