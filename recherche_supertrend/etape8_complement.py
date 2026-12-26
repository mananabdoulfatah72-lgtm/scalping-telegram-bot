"""Etape 8, complement : mise a l'epreuve de la regle C inverse, 2011-2022. Regles : PROTOCOLE.md. Usage : comme etape8.py."""
import json
import numpy as np, pandas as pd
from etape1 import DEV, R, VAL, charger, mesures, trades
from etape3 import volumes
from etape7 import VARS, contexte, structure
J, X, ok, ref = charger(); T = trades(X, ok, 10, 3.0, 5); S = int((J <= VAL[1]).sum()); V = volumes(J)[:S]; J, X, ok = J[:S], X[:, :S], ok[:S]; T = T[T[:, 0] < S]; s = T[:, 0].astype(int); q = T[:, 1]; j = J[s]; dev = j <= DEV[1]; n = len(T); g = 2 * ref * q * (T[:, 5] - T[:, 4]) / T[:, 4] - 3; Z = contexte(X, V, ok, T)[2]; O = {}
h, l = X[1].reshape(S, 78, 5).max(2).ravel(), X[2].reshape(S, 78, 5).min(2).ravel(); b = s * 78 + T[:, 2].astype(int) // 5 - 1; pris = Z[:, 1] <= 0
jr = np.where(ok)[0]; pos = np.full(S, -1); pos[jr] = np.arange(len(jr)); deb = np.flatnonzero(np.r_[True, np.diff(pos[s]) > 0]); N = len(jr); ratio = lambda Q: (lambda d: d.mean(1) * 0 + (d.sum(1) / N) / np.sqrt((d * d).sum(1) / N - (d.sum(1) / N) ** 2) * 252 ** .5)(np.add.reduceat(Q * g, deb, axis=1))
O["a. taille des sommets"] = {}
for k in (0, 2, 3, 4, 5):
    m = np.ones(n, bool) if k == 0 else q * structure(h, l, k)[b] <= 0; r = {p: mesures(X, J, T[m], w, ref)[0] for p, w in (("dev", DEV), ("val", VAL))}; O["a. taille des sommets"]["base" if k == 0 else k] = dict(garde=round(float(m.mean()), 3), rapport=round(float(ratio(m[None])[0]), 3), **{f"{a}_{p}": round(float(r[p][c]), 2) for p in r for a, c in (("net", "net"), ("baisse", "baisse_minute"), ("pf", "pf_net"))})
Q, nom = [], []
for i, v in enumerate(VARS):
    x = Z[:, i]; lo, hi = (-.5, .5) if v == "structure" else np.nanquantile(x[dev], [1 / 3, 2 / 3]); Q += [~(x < lo), ~(x > hi)]; nom += [v + " : refuse bas", v + " : refuse haut"]
Q = np.array(Q); c = nom.index("structure : refuse haut"); assert (Q[c] == pris).all(); S0 = ratio(Q); D = np.array([ratio(np.roll(Q, d, 1)) for d in np.random.default_rng(7).integers(50, n - 50, 2000)]); z = (S0 - D.mean(0)) / D.std(0); mx = ((D - D.mean(0)) / D.std(0)).max(1); F = pd.DataFrame(dict(filtre=nom, garde=Q.mean(1), rapport=S0, z=z, p_corrige_26=[(1 + (mx >= y).sum()) / 2001 for y in z])).sort_values("z", ascending=False); F.round(4).to_csv(R / "etape8_decouverte.csv", index=False)
O["b. C inverse parmi 26"] = dict(rang=int((z > z[c]).sum() + 1), z=round(float(z[c]), 2), p_corrige=round(float((1 + (mx >= z[c]).sum()) / 2001), 4))
ref_ = -g * ~pris; an = pd.Series(ref_).groupby([int(x[:4]) for x in j]).sum(); O["c. ecart avec la base par annee"] = an.round().to_dict(); mars = np.char.startswith(j.astype(str), "2020-03"); top = g >= np.sort(g)[-int(n * .05)]
O["c. ecart"] = {k: [round(float(ref_[w & p].sum())) for p in (dev, ~dev)] for k, w in (("total", g == g), ("sans mars 2020", ~mars), ("achats", q > 0), ("ventes", q < 0), ("sans les 5 % meilleurs trades", ~top))}
for k, w in (("base", np.ones(n, bool)), ("C inverse", pris)): O[f"c. {k} sans mars 2020, 2019-2022"] = {a: round(float(v), 2) for a, v in mesures(X, J, T[w & ~mars], VAL, ref)[0].items() if a in ("net", "baisse_minute", "pf_net")}
(R / "etape8_complement.json").write_text(json.dumps(O, indent=1, ensure_ascii=False)); print(json.dumps(O, indent=1, ensure_ascii=False)); print(F.head(7).round(3).to_string())
