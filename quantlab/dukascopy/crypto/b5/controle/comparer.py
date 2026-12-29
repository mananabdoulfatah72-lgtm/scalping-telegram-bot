"""Compare les deux programmes, variante par variante et seance par seance. usage : comparer.py <dossier des cours> <dossier des sorties du second programme>"""
import os, sys, json
import numpy as np, pandas as pd
P_ = os.environ["P"]; sys.path.insert(0, P_ + "/crypto/b5/essai")
import nuit as X, bilan as B, cours as C, mesure as M
with open(P_ + "/crypto/b5/essai/parametres.json") as f: P = json.load(f)
dossier, sortie = sys.argv[1:]; D = X.charger(P, "decouverte", cours=lambda z: C.lire(dossier, z)); N, V, k = X.Nuit(D, P), X.variantes(P), B.periode(D, *P["periodes"]["decouverte"]); J = [N.jouer(v) for v in V]; j = D["jours"]
nom = dict(zip((v["numero"] for v in V), V)); a = pd.read_csv(sortie + "/variantes.csv"); assert sorted(a.numero) == sorted(nom), "numeros differents"
print("variantes : famille, signal, delai et sortie identiques :", all(str(nom[r.numero]["signal"]).replace(" ", "") == str(r.signal).replace(" ", "") and nom[r.numero]["delai"] == r.delai for r in a.itertuples()))
L = []
for v, g in zip(V, J):
    q = k[g["joue"][k] > 0]; L.append(pd.DataFrame(dict(numero=v["numero"], seance=j[q].strftime("%Y-%m-%d"), position=g["position"][q], entree=g["entree"][q] + D["cours"].t0, sortie=g["sortie"][q] + D["cours"].t0, prix=g["prix"][q], habituel=g["u"][q])))
A = pd.concat(L).set_index(["numero", "seance"]); S = pd.read_csv(sortie + "/positions.csv.gz"); S["seance"] = S.seance.str[:10]; S = S.set_index(["numero", "seance"]); print("positions :", len(A), "contre", len(S)); T = A.join(S, how="outer", lsuffix="_1", rsuffix="_2"); m = T.position_1.isna() | T.position_2.isna(); print("presentes d'un seul cote :", int(T.position_2.isna().sum()), "chez le premier seulement,", int(T.position_1.isna().sum()), "chez le second seulement"); Q = T[~m]
print("sur les positions communes : sens differents", int((Q.position_1 != Q.position_2).sum()), "| entree", int((Q.entree_1 != Q.entree_2).sum()), "| sortie", int((Q.sortie_1 != Q.sortie_2).sum()), "| prix (ecart relatif > 1e-6)", int((np.abs(Q.prix_1 / Q.prix_2 - 1) > 1e-6).sum()), "| mouvement habituel (> 1e-6)", int((np.abs(Q.habituel_1 / Q.habituel_2 - 1) > 1e-6).sum()))
if m.any() or (Q.position_1 != Q.position_2).any() or (Q.entree_1 != Q.entree_2).any() or (Q.sortie_1 != Q.sortie_2).any():
    z = T[m].reset_index(); z["famille"] = z.numero.map(lambda n: nom[n]["famille"]); z["signal"] = z.numero.map(lambda n: nom[n]["signal"]); print(z.groupby(["famille", "signal"]).size().to_string()); print(z.head(8).to_string()); print(Q[(Q.entree_1 != Q.entree_2) | (Q.sortie_1 != Q.sortie_2)].head(8).to_string())
if os.path.exists(sortie + "/gains.csv"):
    G = pd.read_csv(sortie + "/gains.csv").set_index("numero"); R = {}
    for v, g in zip(V, J):
        x = (g["brut"] - g["cout"])[k]; o = g["joue"][k]; n = int(o.sum()); y = x[o > 0]; e = dict(trades=n, brut=g["brut"][k][o > 0].mean(), net=y.mean(), net_mng=(g["brut"] - g["mng"])[k][o > 0].mean(), net_severe=(g["brut"] - g["severe"])[k][o > 0].mean(), net_cfd=g["cfd"][k][o > 0].mean(), taux_reussite=(y > 0).mean(), facteur_profit=y[y > 0].sum() / -y[y < 0].sum(), t_net=M.t_(x, o, 5)[1], t_mng=M.t_((g["brut"] - g["mng"])[k], o, 5)[1]); R[v["numero"]] = e
    R = pd.DataFrame(R).T; print("ecart le plus grand par chiffre :", {c: float(f"{np.nanmax(np.abs(R[c] - G[c].reindex(R.index))):.2g}") for c in R.columns if c in G.columns})
if os.path.exists(sortie + "/restes.csv"):
    r2 = pd.read_csv(sortie + "/restes.csv"); print(r2.head(3).to_string()); print({s: np.round(B.reste(N, s, k, dict(P, statistique=dict(P["statistique"], tirages_pentes=2)))["habituels"]["pente"], 4).tolist() for s in X.W.SIGNAUX})
