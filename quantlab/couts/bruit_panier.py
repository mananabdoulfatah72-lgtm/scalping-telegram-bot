"""Bruit d'un panier « 2 achetes, 2 vendus » tires AU HASARD parmi les marches de LAB-01, seance 9 h - 15 h (New York). Aucun signal, aucune moyenne affichee : seulement des ecarts-types, des correlations et des niveaux de prix, pour calculer la puissance.
Variance exacte moyenne sur tous les tirages possibles, a partir de la matrice de covariance des seances. Panier en dollars egaux : +1/2, +1/2, -1/2, -1/2."""
import itertools, json, os
import numpy as np, pandas as pd
P = os.environ["P"]; D = f"{P}/quantlab/donnees/heure"
SPEC = {"CL": (100, .01, 1.0, "MCL"), "RB": (42000, .0001, 2.5, "RB"), "HO": (42000, .0001, 2.5, "HO"), "NG": (1000, .001, 1.0, "MNG"), "GC": (10, .1, 1.0, "MGC"), "SI": (1000, .005, 1.0, "SIL"), "HG": (2500, .0005, 1.0, "MHG"), "PL": (50, .1, 2.5, "PL")}
def seance(m):
    d = pd.read_csv(f"{D}/{m}.csv.gz", index_col="t", parse_dates=True); assert d.index.is_unique and d.index.is_monotonic_increasing, m
    e, s = d[d.index.hour == 9].o, d[d.index.hour == 14].c                      # ouverture de 9 h, fin de la barre de 14 h = 15 h
    e.index, s.index = e.index.normalize(), s.index.normalize(); r = np.log(s / e).dropna() * 1e4; assert len(r) > 500, (m, len(r)); return r, float(d.c.iloc[-250:].median())
R, V = {}, {}
for m in SPEC: R[m], V[m] = seance(m)
T = pd.DataFrame(R).dropna(); C = T.cov(); out = {"seances_communes": len(T), "marches": {}}
for m, (mult, tick, com, nom) in SPEC.items():
    val, cout = V[m] * mult, 2 * com + 2 * tick * mult; out["marches"][m] = dict(contrat=nom, valeur=round(val), cout_dollars=round(cout, 2), cout_pb=round(cout / val * 1e4, 2), bruit_pb=round(C.loc[m, m] ** .5, 1), bruit_dollars=round(C.loc[m, m] ** .5 * val / 1e4))
def panier(noms, S):
    v = []
    for a in itertools.combinations(noms, 2):
        for b in itertools.combinations([x for x in noms if x not in a], 2):
            w = np.zeros(len(noms)); w[[noms.index(x) for x in a]] = .5; w[[noms.index(x) for x in b]] = -.5; v.append(w @ S.loc[noms, noms].values @ w)
    return float(np.mean(v)) ** .5
groupes = {"8 marches": list(SPEC), "7 marches, sans le gaz": [m for m in SPEC if m != "NG"], "4 micros : petrole, or, argent, cuivre": ["CL", "GC", "SI", "HG"]}
sd = np.sqrt(np.diag(C.values)); K = pd.DataFrame(C.values / np.outer(sd, sd) * 100 ** 2, index=C.index, columns=C.columns)     # chaque marche ramene a 100 pb de bruit
out["paniers"] = {n: dict(marches=g, bruit_pb=round(panier(g, C), 1), frais_pb=round(2 * np.mean([out["marches"][m]["cout_pb"] for m in g]), 2), bruit_a_risque_egal=round(panier(g, K), 1)) for n, g in groupes.items()}
out["correlation_moyenne"] = round(float((K.values.sum() - np.trace(K.values)) / (len(K) * (len(K) - 1)) / 1e4), 2)
json.dump(out, open(f"{P}/quantlab/couts/bruit_panier.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))
