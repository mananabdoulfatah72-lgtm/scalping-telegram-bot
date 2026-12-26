"""Etape 9 : controle final de C inverse, 2023 au 25 septembre 2026, une seule ouverture. Regles : PROTOCOLE.md.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape9.py <dossier prepare par preparer.sh>"""
import csv, json
import numpy as np, pandas as pd
from etape1 import FINAL, R, RECENT, W, charger, mesures, trades
from etape7 import structure
J, X, ok, ref = charger(); T = trades(X, ok, 10, 3.0, 5); vrai = [(r["jour"], *(float(r[k]) for k in ("sens", "m_in", "m_out", "entree", "sortie"))) for r in csv.DictReader(open(W / "st15.csv"))]; assert [(J[int(t[0])], *t[1:]) for t in T] == vrai
S = len(J); s = T[:, 0].astype(int); st = structure(X[1].reshape(S, 78, 5).max(2).ravel(), X[2].reshape(S, 78, 5).min(2).ravel())[s * 78 + T[:, 2].astype(int) // 5 - 1]; pris = T[:, 1] * st <= 0; j = J[s]; O, lignes = {}, []
for p, w in (("controle", FINAL), ("recent", RECENT)):
    for nom, m in (("base", np.ones(len(T), bool)), ("C inverse", pris)):
        r, t, g = mesures(X, J, T[m], w, ref); mo = pd.Series(g).groupby([d[:7] for d in J[t[:, 0].astype(int)]]).sum(); lignes.append(dict(periode=p, regle=nom, **r, mois_gagnants=(mo > 0).mean()))
L = pd.DataFrame(lignes); q = (j >= FINAL[0]) & (j <= FINAL[1]); T, pris, j, s = T[q], pris[q], j[q], s[q]; g = 2 * ref * T[:, 1] * (T[:, 5] - T[:, 4]) / T[:, 4] - 3; jr = np.where(ok & (J >= FINAL[0]) & (J <= FINAL[1]))[0]; N = len(jr); pos = np.full(S, -1); pos[jr] = np.arange(N)
sh = lambda m, m2: m / np.sqrt(m2 - m * m) * 252 ** .5; jour = lambda m: np.bincount(pos[s], g * m, N); G = np.array([jour(np.ones(len(g))), jour(pris)]); S0 = sh(G.mean(1), (G * G).mean(1)); alea = np.random.default_rng(7)
H = np.array([sh((y := jour(np.roll(pris, d))).mean(), (y * y).mean()) for d in alea.integers(50, len(g) - 50, 2000)]); nb = -(-N // 20); I = [((alea.integers(0, N, nb)[:, None] + np.arange(20)) % N).ravel()[:N] for _ in range(2000)]; e = np.array([(G[1] - G[0])[i].sum() for i in I])
b, c = L.iloc[0], L.iloc[1]; O["conditions"] = {"gain positif": bool(c.net > 0), "80 % du gain": bool(c.net >= .8 * b.net), "baisse plus petite": bool(c.baisse_minute > b.baisse_minute), "rapport superieur": bool(S0[1] > S0[0])}; O["verdict"] = "reussi" if all(O["conditions"].values()) else "rejete"
O |= {"rapport base, C inverse": S0.round(3).tolist(), "p refus au hasard": round(float((1 + (H >= S0[1]).sum()) / 2001), 4), "ecart de gain et intervalle 90 %": [round(float(x)) for x in ((G[1] - G[0]).sum(), *np.quantile(e, [.05, .95]))], "trades refuses": [int((~pris).sum()), round(float(g[~pris].sum()))], "par annee, base puis C inverse": {a: [round(float(g[k].sum())), round(float(g[k & pris].sum()))] for a in ("2023", "2024", "2025", "2026") for k in [np.char.startswith(j.astype(str), a)]}}
L.round(4).to_csv(R / "etape9_controle.csv", index=False); (R / "etape9_bilan.json").write_text(json.dumps(O, indent=1, ensure_ascii=False)); pd.DataFrame(dict(jour=j, m=T[:, 2].astype(int), pris=pris.astype(int), g=g)).to_csv(W / "etape9_trades.csv", index=False)
if __name__ == "__main__": print(L.T.to_string()); print(json.dumps(O, indent=1, ensure_ascii=False))
