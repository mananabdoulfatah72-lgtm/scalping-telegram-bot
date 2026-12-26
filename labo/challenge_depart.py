"""Un challenge 50K EOD lance le 28 septembre 2026 : ou en serait chaque configuration deja testee ? Lectures CH-DEPART-28-SEPT et CH-DEPART-REGLES (frais, suite des comptes), sans verdict. Usage : python labo/challenge_depart.py
Gains en dollars du jour : 2 $ par point et par MNQ, 3 $ par aller-retour, ordre a l'ouverture de la minute suivante. N'envoie aucun ordre."""
import numpy as np, pandas as pd
from numba import njit
from challenge import *
from challenge import _chemins
from challenge_melange import un_contrat, plafond, FREIN
DEPART, FIN, DEPARTS = "2026-09-28", "2026-12-23", ("2026-08-03", "2026-10-30"); SANS, SECOURS = 1e12, dict(secours=2)


class Reel(Monde):
    """Meme monde que le laboratoire, sans ramener les prix a une date commune. frais et gliss par aller-retour et par MNQ, en $ ; retard : minutes de plus avant chaque ordre."""
    frais, gliss, retard = 3.0, 2.0, 0
    def jeu(s, nom, limite=SANS, n=1):
        d, e, a, b = s.T[nom]; r = s.retard
        if r: k = a + r < np.where(b < 0, -b, b + r); a, b = a + r, np.where(b < 0, b, b + r); d, e, a, b = d[k], e[k], a[k], b[k]
        return _chemins(*s.X, d, e * s.X[0][d, a] / s.ref, a, b, n * 2 * s.ref, n * s.frais, limite, n * s.gliss)


def configurations(W, partout=True):
    """nom -> (jeux, regles du compte). partout : limite du jour de 1 000 $ sur l'ensemble du compte pour toutes ; sinon, limites d'origine des rapports."""
    W.T["MU"] = un_contrat(W, "Zone + Q1", "C inverse"); L = 1000 if partout else SANS; tout = plafond if partout else lambda j: j; z, q, c, a = W.jeu("Zone", 1000), W.jeu("Zone + Q1", 1000), W.jeu("C inverse", L), W.jeu("Supertrend A", L); c0, a0 = W.jeu("C inverse"), W.jeu("Supertrend A"); e = lambda x, y: tout(somme(x, y)); s = lambda x, **k: (pile(x), k)
    return {"Zone d'origine": s(z), "Zone + Q1": s(q), "Zone + C2": s(W.jeu("Zone + C2", 1000)), "Zone + C2 + Q1": s(W.jeu("Zone + C2 + Q1", 1000)), "Zone d'origine a 2 MNQ": s(W.jeu("Zone", 1000, 2)), "Zone + Q1 a 2 MNQ": s(W.jeu("Zone + Q1", 1000, 2)), "Zone + Q1 a 4 MNQ": s(W.jeu("Zone + Q1", 1000, 4)), "Zone + Q1 a 6 MNQ": s(W.jeu("Zone + Q1", 1000, 6)),
            "C inverse": s(c), "C inverse a 2 MNQ": s(W.jeu("C inverse", L, 2)), "Supertrend A": s(a), "Supertrend A, limite du jour 400 $": s(W.jeu("Supertrend A", 400)), "Supertrend A a 2 MNQ": s(W.jeu("Supertrend A", L, 2)),
            "Zone + Q1 et C inverse ensemble": s(e(q, c0)), "Zone + Q1 et Supertrend ensemble": s(e(q, a0)), "Zone d'origine et C inverse ensemble": s(e(z, c0)), "Zone d'origine et Supertrend ensemble": s(e(z, a0)), "Un seul contrat : zone + Q1, sinon C inverse": s(W.jeu("MU", L)),
            "Relais C inverse, puis zone + Q1 sous 1 750 $ de marge": (pile(c, c, q), FREIN), "Relais Supertrend, puis zone + Q1 sous 1 750 $ de marge": (pile(a, a, q), FREIN),
            "Zone d'origine, Supertrend en secours": (pile(z, e(z, a0)), SECOURS), "Zone d'origine, C inverse en secours": (pile(z, e(z, c0)), SECOURS), "Zone + Q1, Supertrend en secours": (pile(q, e(q, a0)), SECOURS), "Zone + Q1, C inverse en secours": (pile(q, e(q, c0)), SECOURS)}


def suivre(P, jours, objectif=3000.0, perte=2500.0, bloque=100.0, secours=0, frein=0.0):
    """Second simulateur, ecrit autrement que `comptes` : un compte EOD, seance par seance. Rend l'issue, le nombre de seances, le solde, la plus petite marge vue a la minute et les soldes du soir."""
    L, M, G, N = P; solde = sommet = 0.0; vides = 0; marge = perte; soirs = []
    for n, d in enumerate(jours, 1):
        plancher = min(sommet - perte, bloque); z = 1 if secours and vides >= secours else 2 if frein and solde - plancher < frein else 0; vides = 0 if N[z, d] else vides + 1
        if N[z, d]:
            bas, haut = solde + L[z, d], solde + M[z, d]; mort = np.flatnonzero(bas <= plancher); gagne = np.flatnonzero(haut >= objectif + 50) if objectif else np.array([], int); km, kg = (int(x[0]) if len(x) else 10 ** 6 for x in (mort, gagne))
            if kg <= km and kg < 10 ** 6: return "reussi", n, objectif + 50, min(marge, (bas[:kg + 1] - plancher).min()), soirs + [objectif + 50]
            if km < 10 ** 6: return "perdu", n, plancher, 0.0, soirs + [plancher]
            marge = min(marge, (bas - plancher).min()); solde += G[z, d]
            if objectif and solde >= objectif: return "reussi", n, solde, marge, soirs + [solde]
            sommet = max(sommet, solde)
        soirs.append(solde)
    return "en cours", len(jours), solde, marge, soirs


def libre(P, jours, secours=0, frein=0.0):
    """Meme robot sans objectif ni plancher : gain total, pire baisse le soir et a la minute, seances avec trade. Les regles de secours et de frein restent celles du compte neuf."""
    L, M, G, N = P; s = hs = hm = 0.0; bs = bm = 0.0; vides = nt = 0
    for d in jours:
        z = 1 if secours and vides >= secours else 2 if frein and s - min(hs - 2500, 100) < frein else 0
        if N[z, d]:
            for k in range(L.shape[2]): hm = max(hm, s + M[z, d, k]); bm = min(bm, s + L[z, d, k] - hm)
            s += G[z, d]; nt += 1; vides = 0
        else: vides += 1
        hs = max(hs, s); bs = min(bs, s - hs)
    return s, bs, bm, nt


def enchainer(P, jours, **k):
    """Un challenge recommence des la seance suivante apres chaque perte ; une reussite ouvre un compte finance, garde tant qu'il n'est pas perdu. Rend les comptes ouverts, dans l'ordre : (genre, premiere seance, derniere seance, issue, solde)."""
    i, fin, l = 0, False, []
    while i < len(jours): e, n, s, _, _ = suivre(P, jours[i:], objectif=0.0 if fin else 3000.0, **k); l.append(("finance" if fin else "challenge", jours[i], jours[i + n - 1], e, 50000 + s)); i += n; fin = e == "reussi"
    return l


@njit(cache=True)
def valeurs(X, T, limite):
    """Valeur du jour au pire et au mieux de chaque minute, gain du jour, nombre de trades. T : [seance, sens, entree, sortie, prix d'entree, prix de sortie, genre, supplement de frais]. genre 0 : sortie a l'ouverture de la minute (ou a la cloture de celle d'avant) ; 2 : stop touche pendant la minute ; 3 : objectif touche pendant la minute."""
    O, H, L, _ = X; S, K = O.shape; mi, ma, g, nt = np.zeros((S, K)), np.zeros((S, K)), np.zeros(S), np.zeros(S, np.int64); stop = np.zeros(S, np.bool_); lib = np.zeros(S, np.int64)
    for t in range(len(T)):
        d = int(T[t, 0]); q = 2 * T[t, 1]; a, b = int(T[t, 2]), int(T[t, 3]); e, x = T[t, 4], T[t, 5]; genre = int(T[t, 6]); f = 3.0 + T[t, 7]
        if stop[d]: continue
        base = g[d]; nt[d] += 1; fin = base + q * (x - e) - f; coupe = False
        for k in range(lib[d], a): mi[d, k] = ma[d, k] = base
        for k in range(a, b + (genre > 0)):
            u, v = base + q * (H[d, k] - e) - 3, base + q * (L[d, k] - e) - 3; ma[d, k], mi[d, k] = max(u, v), min(u, v)
            if k == b: ma[d, k] = fin; mi[d, k] = fin if genre == 2 else min(mi[d, k], fin)
            if mi[d, k] <= -limite: g[d] = min(base + q * (O[d, k] - e) - 3, -limite) - 2; coupe = True; lib[d] = k + 1; break
        if coupe: stop[d] = True
        else: g[d] = fin; lib[d] = b + (genre > 0)
    for d in range(S):
        for k in range(lib[d], K): mi[d, k] = ma[d, k] = g[d]
    return mi, ma, g, nt


def jambes(T, genre=0, frais=0.0): n = len(T); return np.c_[T[:, :6], np.broadcast_to(genre, n), np.broadcast_to(frais, n)].astype(float)


def depuis_aout(J, X, ok, T, limite=1000.0):
    """Valeurs a la minute des seances depuis le 1er aout 2026 : (dates, seances completes, valeurs)."""
    s0 = int(np.searchsorted(J, "2026-08-01")); T = T[T[:, 0] >= s0].copy(); T[:, 0] -= s0; return J[s0:], ok[s0:], valeurs(tuple(np.ascontiguousarray(z[s0:]) for z in X), T, limite)


def juger(j, o, v, depart=DEPART, **k):
    """Le challenge lance a la date depart, sa suite, et les 64 departs d'aout a octobre. Les deux simulateurs doivent dire la meme chose."""
    P = v if len(v[0].shape) == 3 else pile(v); S = lambda a, z: np.flatnonzero(o & (j >= a) & (j <= z)); t = S(depart, FIN); F = S("2026-08-03", FIN)
    i, n, s, m, _ = suivre(P, t, **k); y = jouer(P, t[None], EOD, **k)[0]; assert ("en cours", "perdu", "reussi")[int(y[0])] == i and abs(y[2] - s) < 1e-6; r = dict(issue=i, date=j[t[n - 1]], solde=50000 + s, marge_la_plus_basse=m)
    if i == "reussi" and n < len(t): i2, n2, s2, m2, _ = suivre(P, t[n:], objectif=0.0, **k); r |= dict(finance=i2, finance_date=j[t[n:][n2 - 1]], finance_solde=50000 + s2, finance_marge=m2)
    r["sans_regles"] = 50000 + libre(P, t, **k)[0]; r["trades"] = int(P[3][0][t].sum()); D_ = S(*DEPARTS); y = jouer(P, np.array([np.r_[F[F >= d], np.full(len(F) - (F >= d).sum(), -1)] for d in D_]), EOD, **k)[:, 0]; return r | dict(departs_reussis=(y == 2).mean(), departs_perdus=(y == 1).mean())


def couts(W):
    """Les memes challenges avec d'autres frais : resultat, date et plus petite marge."""
    T = W.seances(DEPART, FIN); b = []
    for nom, f, g, r in (("1,50 $", 1.5, 1.0, 0), ("3 $", 3.0, 2.0, 0), ("7 $ et une minute de retard", 7.0, 6.0, 1)):
        W.frais, W.gliss, W.retard = f, g, r
        for n, (P, k) in configurations(W).items(): i, j, s, m, _ = suivre(P, T, **k); b.append(dict(configuration=n, frais=nom, issue=i, date=W.J[T[j - 1]], solde=50000 + s, marge_la_plus_basse=m, sans_regles=50000 + libre(P, T, **k)[0]))
    W.frais, W.gliss, W.retard = Reel.frais, Reel.gliss, Reel.retard; return pd.DataFrame(b)


def suites(W):
    T = W.seances(DEPART, FIN); b = []
    for n, (P, k) in configurations(W).items():
        l = enchainer(P, T, **k); c = [x for x in l if x[0] == "challenge"]; f = [x for x in l if x[0] == "finance"]; z = l[-1]
        b.append(dict(configuration=n, challenges_ouverts=len(c), challenges_reussis=sum(x[3] == "reussi" for x in c), challenges_perdus=sum(x[3] == "perdu" for x in c), comptes_finances_perdus=sum(x[3] == "perdu" for x in f), dernier_compte=z[0], ouvert_le=W.J[z[1]], etat=z[3], solde=z[4], suite=" ; ".join(f"{x[0]} {W.J[x[1]][5:]} -> {W.J[x[2]][5:]} {x[3]} {x[4]:.0f}" for x in l)))
    return pd.DataFrame(b)


def lecture(W, partout=True):
    T = W.seances(DEPART, FIN); D_ = [i for i in W.seances(*DEPARTS)]; F = W.seances("2026-08-03", FIN); b = []
    for n, (P, k) in configurations(W, partout).items():
        i, j, s, m, _ = suivre(P, T, **k); r = dict(configuration=n, issue=i, date=W.J[T[j - 1]], seances=j, solde=50000 + s, marge_la_plus_basse=m); x = jouer(P, T[None], EOD, **k)[0]; assert ("en cours", "perdu", "reussi")[int(x[0])] == i and x[1] == j and abs(x[2] - s) < 1e-6, n      # les deux simulateurs disent la meme chose
        if i == "reussi" and j < len(T): i2, j2, s2, m2, _ = suivre(P, T[j:], objectif=0.0, **k); r |= dict(finance="perdu" if i2 == "perdu" else "ouvert", finance_date=W.J[T[j:][j2 - 1]], finance_solde=50000 + s2, finance_marge=m2)
        g, bs, bm, nt = libre(P, T, **k); r |= dict(sans_regles=50000 + g, baisse_soir=bs, baisse_minute=bm, seances_avec_trade=nt); z = [suivre(P, F[F >= d], **k) for d in D_]; sq = np.array([np.r_[F[F >= d], np.full(len(F) - (F >= d).sum(), -1)] for d in D_]); y = jouer(P, sq, EOD, **k)
        assert [("en cours", "perdu", "reussi")[int(v)] for v in y[:, 0]] == [v[0] for v in z] and np.allclose(y[:, 2], [v[2] for v in z]), n
        r |= dict(departs=len(D_), departs_reussis=np.mean([v[0] == "reussi" for v in z]), departs_perdus=np.mean([v[0] == "perdu" for v in z]), departs_en_cours=np.mean([v[0] == "en cours" for v in z])); b.append(r)
    return pd.DataFrame(b)


if __name__ == "__main__":
    pd.set_option("display.width", 330); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 99); W = Reel(); T = W.seances(DEPART, FIN); print(len(T), "seances completes du", W.J[T[0]], "au", W.J[T[-1]]); t = []
    for nom, partout in (("1 000 $ pour toutes", True), ("celles des rapports", False)): t.append(lecture(W, partout).assign(limite_du_jour=nom)); print(nom); print(t[-1].drop(columns="limite_du_jour").round(2).to_string())
    pd.concat(t, ignore_index=True).round(4).to_csv(R / "challenge_depart_28_sept.csv", index=False); C, E = couts(W), suites(W); C.round(2).to_csv(R / "challenge_depart_frais.csv", index=False); E.round(2).to_csv(R / "challenge_depart_suites.csv", index=False)
    print(C.assign(r=C.issue + " " + C.date.str[5:] + " m" + C.marge_la_plus_basse.round().astype(int).astype(str) + " s" + C.sans_regles.round().astype(int).astype(str)).pivot(index="configuration", columns="frais", values="r").reindex(C.configuration.unique()).to_string()); print(E.to_string())
