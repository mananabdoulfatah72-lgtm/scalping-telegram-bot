"""Quel effet faudrait-il pour qu'un compte 50K soit rentable avec les seules purges du bitcoin ? Vrai calendrier des purges jouables (aucun prix d'apres), gains INVENTES : bruit de 1,45 mouvement habituel par trade (mesure sur 2020-2021, hors du test), queues epaisses, effet choisi par nous."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import calendrier as K, compte as C, compte_seances as N, gains as G, lecture as L, signaux as S
P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parametres.json"))); D = os.environ["DONNEES"] + "/brut"; b = P["bitcoin"]; pos, _ = L.positions(D, b); T = S.horaire(pos, L.bougies(D, "perpetuel", b)); a, _ = S.evenements(S.chocs(S.mesures(T, P), P), P)
s = G.volatilite(G.grille(L.bougies(D, "comptant", b), T.index, ()), P).reindex(a); t = pd.DataFrame(dict(h=a, s=s.to_numpy(), seance=N.seance(a, P))); B = P["periodes"]["bitcoin"]; t = t[t.seance.notna() & t.s.notna() & (t.h >= B[0]) & (t.h <= B[1] + " 23:00")].reset_index(drop=True); J = K.seances_pleines(*B); an = len(J) / 252
print(len(t), "trades,", round(len(t) / an, 1), "par an de 252 seances ; mouvement habituel de 4 h :", round(t.s.median() * 1e4), "pb ; frais", round(C.frais_pb(P), 1), "pb =", round(float((C.frais_pb(P) / (t.s * 1e4)).mean()), 3), "mouvement habituel"); f = float((C.frais_pb(P) / (t.s * 1e4)).mean())
rng = np.random.default_rng(5); REP, BRUIT = 25, 1.45; Z = rng.standard_t(5, (REP, len(t), 48)) / np.sqrt(5 / 3) * BRUIT / np.sqrt(48); lignes = []
for g in [float(x) for x in sys.argv[1].split(",")]:
    c = np.cumsum(Z + g / 48, axis=2); y = c[:, :, -1]; net = y - (C.frais_pb(P) / (t.s.to_numpy() * 1e4)); sharpe = net.mean() / net.std() * np.sqrt(len(t) / an)
    for risque in (150., 300., 600., 900.):
        R = [C.seances_dollars(t.assign(), dict(variation=np.exp(y[k] * t.s.to_numpy()) - 1, pire_achat=np.exp(np.minimum(c[k].min(axis=1), 0) * t.s.to_numpy()) - 1, pire_vente=np.zeros(len(t))), B, risque, P, np.ones(len(t))) for k in range(REP)]; n_, p_ = np.concatenate([r[0] for r in R]), np.concatenate([r[1] for r in R])
        for o in ("Topstep 50K", "Phidias Fundamental 50K", "Bulenox option 2 50K"): x = C.bilan(o, n_, p_, 3000, 77, P); lignes.append(dict(effet_brut=g, sharpe_net=round(float(sharpe), 2), risque=risque, offre=o, par_tentative=round(x["reussite_par_tentative"], 3), tentatives_an=round(x["tentatives_an"], 1), annee_avec_retrait=round(x["annee_avec_retrait"], 3), net_an=round(x["net_an"]), roi=round(x["roi"], 2)))
json.dump(lignes, open(sys.argv[2], "w"), indent=1)
