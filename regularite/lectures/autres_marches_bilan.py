import chemins
import os, sys, io, gzip, json; sys.path.insert(0, os.environ["REG"]); os.chdir(os.environ["REG"])
import warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, prix, familles as Fa, moteur as M, modele2 as M2, mesures as Me, chaine as Ch
D = prix.lire(); an = np.array([int(j[:4]) for j in D.J]); vide = np.full((len(D.J), 17), np.nan)
def marche(nom, fichier):
    d = pd.read_csv(io.BytesIO(gzip.decompress(prix._git(prix.K, fichier))))[["t", "o", "h", "l", "c", "v", "contrat"]]; d = d[np.isin(d.t.str[:10].to_numpy(), D.J)].reset_index(drop=True); o, h, l, c, v, ct, ok = prix._ranger(d, D.J); return prix.Marche(nom, o, h, l, c, v, ct, ok, vide, vide[:, :15], vide[:, :15], vide[:, :15], np.zeros(len(D.J), bool))
Q = {"NQ": D.NQ, "ES": D.ES, "YM": marche("YM", "zone_multi/donnees/dow_1min.csv.gz"), "RTY": marche("RTY", "zone_multi/donnees/russell_1min.csv.gz")}; z = [np.load(os.environ["REGULARITE_CACHE"] + f"/autres_{k}.npz") for k in range(2)]; ref = np.load(os.environ["REGULARITE_CACHE"] + "/ouverture_controle.npz")["Z"]; L = []
prix.NOTIONNEL |= {"YM": 52057 * .5, "RTY": 2851.3 * 5}; M.FRAIS |= {"YM": 1.5, "RTY": 1.5}          # MYM et M2K : 1 $ + 1 tick (0,50 $) par ordre
for k, m in Q.items():
    X = Fa.contexte(m, D.court); Z = np.nanmean([a[k] for a in z], 0) if k else None; p = M2.positions(X, Z) * M.levier(X)[:, None].astype(np.float32); g = M.gains(m, p)[0]; b = M.gains(m, p, frais=0.0)[0]
    if k == "NQ": i = X.ok & (an >= 2014); print("ecart avec la chaine (NQ) :", float(np.nanmax(np.abs(Z[i] - ref[i]))))
    for per, (u, v) in {"2014-2026": (2014, 2026), **Ch.PERIODES}.items():
        i = X.ok & (an >= u) & (an <= v)
        if i.sum() < 100: continue
        r = Me.resume(g[i], D.J[i]); y = M2.cible(X, 390); w = i[:, None] & ~np.isnan(y) & ~np.isnan(Z); L.append(dict(marche=k, periode=per, seances=int(i.sum()), t=float(r["t"]), sharpe=float(r["sharpe"]), t_sans_frais=float(Me.T.t_hac(b[i])), semaines=float(r["semaines"]), correlation=float(np.corrcoef(Z[w], y[w])[0, 1])))
d = pd.DataFrame(L); print(d.round(3).to_string(index=False)); json.dump(L, open("resultats/lectures_autres_marches.json", "w"), indent=1)
