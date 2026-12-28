"""Nombres de seances connus d'avance, a ecrire dans le protocole. Presence des prix, ecarts-types passes et frais seulement : aucun gain n'est calcule."""
import json, os
import numpy as np, pandas as pd
import donnees as D, etapes, regle as R
P = json.load(open("parametres.json")); d0 = os.environ["DONNEES"]; B = P["paniers"]
def bilan(nom, T, b, frais):
    X = R.preparer(T, B[b]["marches"], frais, P); n = X["ok"].sum(1) >= B[b]["minimum"]; i = X["index"][n]; print(f"{nom:28} {n.sum():5} seances jouables, du {i[0].date()} au {i[-1].date()} ; par an {pd.Series(1, index=i).groupby(i.year).sum().to_dict()}"); return X
T = {m: D.futures(d0, m, P) for m in B["validation"]["marches"]}; print({m: T[m].attrs["comptes"] for m in T}); X = bilan("validation, sept futures", T, "validation", R.frais_futures(P, 1.)); Z = bilan("trois micros", T, "compte", R.frais_futures(P, 1.))
bilan("cotations", {m: D.cotations(d0, m, P) for m in B["decouverte"]["marches"]}, "decouverte", R.frais_fixes(P["frais_pb_decouverte"])); f0 = R.frais_fixes({m: 0. for m in B["fonds"]["marches"]})
for q in ("fonds", "fonds_recent"): bilan(q, {m: D.fonds(d0, m, P, q) for m in B["fonds"]["marches"]}, "fonds", f0)
for q in ("decouverte", "validation"): I = {m: D.indices(d0, m, P, q) for m in P["indices"]}; Y = R.preparer(I, list(I), R.frais_indices(P), P); print("indices", q, Y["ok"].sum(0), "frais pb", np.nanmedian(Y["frais"], axis=0).round(2))
for e in P['seances_annoncees']: vu = etapes.compter(d0, e, P); print('annonce' if vu == P['seances_annoncees'][e] else 'DIFFERENT', e, vu)
for j, m in enumerate(X["marches"]):
    c = P["contrats"][m]; e = T[m].entree.values; s = X["s"][:, j] / 1e4 * e * c["multiplicateur"]; f = R.frais_dollars(c, s, 1.); q = {r: np.maximum(1, np.rint(r / s[np.isfinite(s)])) for r in P["compte"]["risques_jambe"]}
    print(f"{m} {c['nom']} : frais {np.nanmedian(f):.2f} $ (de {np.nanquantile(f, .1):.2f} a {np.nanquantile(f, .9):.2f}) ; ecart-type du jour {np.nanmedian(s):.0f} $ ; contrats " + ", ".join(f"{r:.0f} $ : {int(np.quantile(v, .1))} a {int(np.quantile(v, .9))}" for r, v in q.items()))
