"""Preparation de la piste 60/40 : tout ce qui se compte sans calculer un seul gain. Ecrit preparation.json.
1. Couverture des prix ES et ZN, comparaison avec les fonds SPY et IEF. 2. Forme du signal contre les tableaux publies. 3. Nombre de seances et de trades prevus par periode, avec leur sens.
Aucun rendement posterieur au signal n'est lu ici : le tableau `P` ne contient que des signaux et des dates."""
import io, gzip, json, os, subprocess, numpy as np, pandas as pd, donnees6040 as D6, signal6040 as S
FENETRE = 250                                                                      # seances precedentes qui definissent l'habitude
PERIODES = {"choix": ("2012-06-01", "2023-03-17"), "validation": ("2023-03-20", "2025-12-31"), "final": ("2026-01-02", "2026-09-25")}
O = {}; T = D6.tableau(); O["jours_bourse"] = len(T); O["manquants"] = {n: T.index[T[n].isna()].tolist() for n in ("ES", "ZN")}; V = T[["ES", "ZN"]].dropna(); R = np.expm1(V.diff()).iloc[1:]
f = pd.read_csv(io.BytesIO(gzip.decompress(subprocess.run(["git", "-C", D6.G, "show", "origin/main:tendance/donnees/prix.csv.gz"], capture_output=True, check=True).stdout))); A = f.pivot(index="date", columns="ticker", values="adjclose")[["SPY", "IEF"]].dropna(); q = A.pct_change().reindex(R.index).dropna(); r = R.loc[q.index]
O["fonds"] = dict(debut=A.index[0], fin=A.index[-1], correlation_ES_SPY=round(float(np.corrcoef(r.ES, q.SPY)[0, 1]), 3), correlation_ZN_IEF=round(float(np.corrcoef(r.ZN, q.IEF)[0, 1]), 3))
def fins_de_mois(J): m = pd.Series([j[:7] for j in J]); x = (m != m.shift(-1)).to_numpy().copy(); x[-1] = False; return x
def forme(x): s = pd.Series(100 * x); return dict(ecart_type=round(float(s.std()), 2), persistance=round(float(s.autocorr()), 2), asymetrie=round(float(s.skew()), 2), aplatissement=round(float(s.kurt()), 2))
O["forme"] = {"publie": dict(ecart_type=.50, persistance=.61, asymetrie=-.98, aplatissement=2.69)}; B = A[A.index <= "2023-03-17"].pct_change().iloc[1:]; a = R.index <= "2023-03-17"
for nom, x, y in (("SPY et IEF, 2002-2023", B.SPY, B.IEF), ("ES et ZN, 2010-2023", R.ES[a], R.ZN[a])):
    for lecture in ("soir", "lendemain"): O["forme"][f"{nom}, retour le {lecture}"] = forme(S.signal_seuil(x.to_numpy(), y.to_numpy(), lecture))
s = pd.Series(S.signal_seuil(R.ES.to_numpy(), R.ZN.to_numpy(), "soir"), index=R.index); hab = s.rolling(FENETRE).median().shift(1); x = s - hab; seuil = x.abs().rolling(FENETRE).median().shift(1); brut = s.abs().rolling(FENETRE).median().shift(1)
z = np.load(os.environ["REGULARITE_CACHE"] + "/donnees.npz", allow_pickle=True); Jm = z["J"].astype(str); ok, nuit = dict(zip(Jm, z["ES_complete"].astype(bool))), dict(zip(Jm, z["ES_nuit"].astype(bool))); rang_bourse = {j: i for i, j in enumerate(T.index)}
E = pd.Series(np.log1p(R.ES).to_numpy(), index=R.index); xr = E - E.rolling(FENETRE).median().shift(1); sr = xr.abs().rolling(FENETRE).median().shift(1)
P = pd.DataFrame({"jour": R.index[1:], "x": x.to_numpy()[:-1], "trade": (x.abs() > seuil).to_numpy()[:-1], "valide": seuil.notna().to_numpy()[:-1], "signal": s.to_numpy()[:-1], "trade_brut": (s.abs() > brut).to_numpy()[:-1], "x_retour": xr.to_numpy()[:-1], "trade_retour": (xr.abs() > sr).to_numpy()[:-1]})      # la ligne du jour j ne porte que le signal de la veille
P["veille"] = [rang_bourse[j] - rang_bourse[h] == 1 for h, j in zip(R.index[:-1], R.index[1:])]          # le signal vient bien de la seance d'avant, pas d'une plus ancienne
P["complete"] = [ok.get(j, False) and v for j, v in zip(P.jour, P.veille)]; P["nuit"] = [ok.get(j, False) and nuit.get(j, False) for j in P.jour]
for nom, (d, e) in PERIODES.items():
    q = P[(P.jour >= d) & (P.jour <= e) & P.valide & P.complete]; t = q[q.trade]; b = q[q.trade_brut]; c = q[q.trade & q.trade_retour]
    O[nom] = dict(debut=q.jour.iloc[0], fin=q.jour.iloc[-1], seances=len(q), trades=len(t), ventes=int((t.x > 0).sum()), achats=int((t.x < 0).sum()), avec_nuit=int(t.nuit.sum()), brut_trades=len(b), brut_ventes=int((b.signal > 0).sum()), meme_sens_que_retour_simple=round(float((np.sign(c.x) == np.sign(c.x_retour)).mean()), 2))
# elan de l'etude : moyenne des signes des avances des actions sur 11 a 20, puis 21, 42, 63, 126 et 252 seances (tableau 1) ; lie au signal brut, moins au signal compare a son habitude ?
d = (R.ES - R.ZN).to_numpy(); cu = np.r_[0.0, np.cumsum(d)]; sg = lambda n: np.array([np.sign(cu[i + 1] - cu[i + 1 - n]) if i + 1 >= n else np.nan for i in range(len(d))]); elan = (np.mean([sg(n) for n in range(11, 21)], 0) + np.mean([sg(n) for n in (21, 42, 63, 126, 252)], 0)) / 2
g = ~np.isnan(elan) & x.notna().to_numpy() & (R.index <= "2023-03-17"); O["lien_avec_elan"] = dict(publie="plus de 0,67", signal_brut=round(float(np.corrcoef(s.to_numpy()[g], elan[g])[0, 1]), 2), ecart_a_l_habitude=round(float(np.corrcoef(x.to_numpy()[g], elan[g])[0, 1]), 2), signal_et_ecart=round(float(np.corrcoef(x.to_numpy()[g], s.to_numpy()[g])[0, 1]), 2))
u = np.c_[np.ones(len(R) - 5), *[(R.ES - R.ZN).to_numpy()[5 - k:len(R) - k] for k in range(5)]]; y = s.to_numpy()[5:]; b = np.linalg.lstsq(u, y, rcond=None)[0]; O["part_expliquee_par_5_jours"] = round(float(1 - ((y - u @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()), 2); O["trades_par_an"] = {str(k): int(v) for k, v in P[P.complete & P.valide & P.trade].groupby(P.jour.str[:4]).size().items()}
json.dump(O, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "preparation.json"), "w"), indent=1, ensure_ascii=False); print(json.dumps(O, ensure_ascii=False, indent=1))
