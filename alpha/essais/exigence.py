"""Ce qu'il faudrait pour le challenge, selon la vraie force d'une piste. Calcul theorique : seances tirees au hasard, sans lien avec aucun signal.
Seule mesure prise sur les prix : la taille habituelle d'une seance (ecart-type), sans signal et sans sens. Ecrit exigence.json."""
import json, math, os, sys, numpy as np
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ICI + "/test"); import epreuve as E
z = np.load(os.environ["REGULARITE_CACHE"] + "/donnees.npz", allow_pickle=True); J = z["J"].astype(str); R = {}
ec = lambda m, i0, i1, a, b: float(np.std((lambda q: z[m + "_o"][q, i1] / z[m + "_o"][q, i0] - 1)((J >= a) & (J <= b) & z[m + "_complete"].astype(bool))))
cas = {"60/40": ("ES", ec("ES", 5, 385, "2012-06-01", "2023-03-17"), json.load(open(ICI + "/seuils.json"))["60/40"]["seances"]), "nouvelles": ("NQ", json.load(open(ICI + "/../volatilites.json"))["NQ 11h05-15h55 depuis 2016-01-04"]["ecart_type_pb"] / 1e4, json.load(open(ICI + "/seuils.json"))["nouvelles"]["seances"])}
for nom, (m, sd, n) in cas.items():
    g = np.random.default_rng(99); S, i0 = 8000, 5 if m == "ES" else 95; K = 385 - i0; N = E.prix.NOTIONNEL[m]; cout = E.frais(m, False, 1, 0); joue = g.random(S) < .5; pas = g.normal(0, sd / math.sqrt(K), (S, K)); x = np.cumsum(pas, 1) - 0; x -= x[:, -1:].mean(); br = np.abs(g.normal(0, sd / math.sqrt(K) / 2, (S, K))); R[nom] = dict(marche=m, taille_seance=round(sd * N), seances=n, lignes={})
    for s in (0, .5, 1, 1.5, 2, 3):
        mu = s / math.sqrt(252) * sd * N * math.sqrt(.5) / .5 + cout          # gain moyen par trade AVANT frais qui donne ce Sharpe apres frais, une seance sur deux jouee
        y = N * x + mu * np.arange(1, K + 1) / K; bas, haut = np.zeros((S, 406)), np.zeros((S, 406)); bas[:, 16 + i0:401], haut[:, 16 + i0:401] = y - N * br, y + N * br; fin = y[:, -1]; bas[:, 401:] = haut[:, 401:] = fin[:, None]; niv = E.niveau(joue.astype(int), bas, haut, fin, 16 + i0, cout); c = E.challenge(niv, "Référence", np.arange(S), 10_000, 3)
        G = np.where(g.random((4000, sum(n))) < .5, g.normal(mu - cout, sd * N, (4000, sum(n))), 0); u = np.cumsum(G, 1); d = (np.maximum.accumulate(np.maximum(u, 0), 1) - u).max(1); R[nom]["lignes"][str(s)] = dict(gain_par_trade=round(mu - cout), reussite=round(c["reussi"], 3), reussite_126=round(c["reussi_126"], 3), reussite_252=round(c["reussi_252"], 3), baisse_sous_2500=round(float((d < 2500).mean()), 3), baisse_mediane=round(float(np.median(d))), an=round((mu - cout) * 126))
    l = R[nom]["lignes"]; f = [float(k) for k in l]; y = [l[k]["reussite"] for k in l]; R[nom]["force_pour_70"] = round(float(np.interp(.70, y, f)), 1)
    print(nom, m, "seance type", R[nom]["taille_seance"], "$ | force pour 70 % :", R[nom]["force_pour_70"]); [print("  Sharpe", k, v) for k, v in R[nom]["lignes"].items()]
json.dump(R, open(ICI + "/exigence.json", "w"), indent=1)
