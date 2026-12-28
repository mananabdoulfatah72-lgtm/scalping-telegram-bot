"""Controle positif sur les vrais prix, APRES le test : la nuit et le jour mesures sur les futures (ou les cotations) ressemblent-ils a ceux des fonds cotes, une source independante ? Ne relie jamais une nuit a un jour : ce n'est pas un essai de la regle."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.environ["P"] + "/lab01/essai"); import donnees as D
P = json.load(open(os.environ["P"] + "/lab01/essai/parametres.json")); Z = os.environ["DONNEES"]; M = ["CL", "GC", "SI", "PL"]
def lien(a, b):
    i = a.propre.astype(bool) & b.propre.reindex(a.index, fill_value=False).astype(bool); j = a.index[i]; r = {}
    for c in ("nuit", "jour"): x, y = a.loc[j, c], b.loc[j, c]; r[c] = float(np.corrcoef(x, y)[0, 1]); r[c + "_veille"] = float(np.corrcoef(x[1:], y[:-1])[0, 1]); r[c + "_ampleur"] = float(y.std() / x.std())
    return len(j), r
for nom, lire, per, ms in (("futures contre fonds, 2024-2026", lambda m: D.futures(Z, m, P), "fonds_recent", M), ("cotations contre fonds, 2016-2023", lambda m: D.cotations(Z, m, P), "fonds", ["CL", "GC", "SI"])):
    print(nom)
    for m in ms:
        n, r = lien(lire(m), D.fonds(Z, m, P, per)); print(f"  {m} {n} seances : nuit {r['nuit']:.3f} (decale d'un jour {r['nuit_veille']:+.3f}), jour {r['jour']:.3f} (decale {r['jour_veille']:+.3f}), ampleur fonds/futures nuit {r['nuit_ampleur']:.2f} jour {r['jour_ampleur']:.2f}")
