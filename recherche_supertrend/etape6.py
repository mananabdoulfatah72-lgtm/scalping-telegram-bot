"""Etape 6 : autopsie des 173 variantes, 2011-2022. Aucune variante nouvelle. Regles : PROTOCOLE.md, phase 2.
Usage : uv run --no-project --with numba --with pandas python recherche_supertrend/etape6.py <dossier prepare par preparer.sh>"""
import csv, json
import numpy as np, pandas as pd
import etape1 as E1, etape2 as E2, etape3 as E3
from etape1 import DEV, R, VAL, W, charger
PER = {"developpement": DEV, "validation": VAL}; O = {}; rang = lambda x: pd.Series(x).rank().to_numpy(); spear = lambda a, b: float(np.corrcoef(rang(a), rang(b))[0, 1])


def auc(x, y):
    q = ~np.isnan(x); x, y = rang(x[q]), y[q]; n = y.sum(); return float((x[y].sum() - n * (n + 1) / 2) / (n * (~y).sum()))


J, X, ok, ref = charger(); fin = J <= VAL[1]; T = E1.trades(X, ok, 10, 3.0, 5)
vrai = [(r["jour"], *(float(r[k]) for k in ("sens", "m_in", "m_out", "entree", "sortie"))) for r in csv.DictReader(open(W / "st15.csv"))]; assert [(J[int(t[0])], *t[1:]) for t in T] == vrai
K = E3.contexte(X, E3.volumes(J), ok, T); garde = fin[T[:, 0].astype(int)]; T = T[garde]; K = {k: v[garde] for k, v in K.items()}; s = T[:, 0].astype(int); j = J[s]; dev = j <= DEV[1]
gain = lambda t: 2 * ref * t[:, 1] * (t[:, 5] - t[:, 4]) / t[:, 4] - 3; g = gain(T); jours = np.where(ok & fin)[0]; pos = np.full(len(J), -1); pos[jours] = np.arange(len(jours)); N = len(jours)
par_jour = lambda t, x: np.bincount(pos[t[:, 0].astype(int)], x, N)
# journal des 173 variantes
nom, G = ["base"], [par_jour(T, g)]; sorties = {}
for c in E1.GRILLE:
    if c != E1.REF: t = E1.trades(X, ok, *c); t = t[fin[t[:, 0].astype(int)]]; nom.append(f"reglage {c}"); G.append(par_jour(t, gain(t)))
for f, v in E2.VARIANTES[1:]:
    t = E2.trades(X, ok, E2.NOMS.index(f), float(v), ref); t = t[fin[t[:, 0].astype(int)]]; assert np.array_equal(t[:, [0, 1, 2, 4]], T[:, [0, 1, 2, 4]]); sorties[f, v] = E2.gains(t, ref); nom.append(f"sortie {f} {v}"); G.append(par_jour(t, sorties[f, v]))
masques = {v: E3.accepte(K, *v) for v in E3.VARIANTES}
for v, q in masques.items(): nom.append(f"filtre {v[0]} {v[1]}"); G.append(par_jour(T[q], g[q]))
G = np.array(G); fam = np.array([n.split()[0] for n in nom]); assert len(G) == 174
# 1. essais differents ?
C = np.corrcoef(G); O["1 correlation mediane avec la base"] = {f: round(float(np.median(C[0, fam == f])), 2) for f in ("reglage", "sortie", "filtre")}
eff = lambda A: float(np.trace(A) ** 2 / (A * A).sum()); O["1 essais effectifs"] = dict(tous=eff(C), **{f: eff(C[np.ix_(fam == f, fam == f)]) for f in ("reglage", "sortie", "filtre")})
O["1 variantes au gain total superieur a la base"] = {f: f"{int((G[fam == f].sum(1) > G[0].sum()).sum())}/{int((fam == f).sum())}" for f in ("reglage", "sortie", "filtre")}
# 2. d'ou vient le gain
o = np.sort(g)[::-1]; O["2 gain total, frais"] = [g.sum(), 3 * len(g), len(g)]; O["2 gain des meilleurs trades"] = {f"{p} %": [int(len(g) * p / 100), o[:int(len(g) * p / 100)].sum()] for p in (1, 2, 5, 10)}; O["2 trades a retirer pour gain nul"] = int(np.argmax(o.cumsum() >= g.sum()) + 1)
duree = T[:, 3] - T[:, 2]; tab = []
for nm, q in {"0-15 min": duree <= 15, "16-30": (duree > 15) & (duree <= 30), "31-60": (duree > 30) & (duree <= 60), "61-120": (duree > 60) & (duree <= 120), "121-240": (duree > 120) & (duree <= 240), "> 240": duree > 240, "ferme par retournement": T[:, 3] < 385, "ferme a 15 h 55": T[:, 3] == 385}.items():
    for p, w in (("developpement", dev), ("validation", ~dev)): x = g[q & w]; tab.append(dict(groupe=nm, periode=p, trades=len(x), net=x.sum(), moyenne=x.mean(), gagnants=(x > 0).mean()))
A = pd.DataFrame(tab); A.round(3).to_csv(R / "etape6_durees.csv", index=False)
# 3. sorties
b = []
for v, x in sorties.items():
    d = x - g; b.append(dict(famille=v[0], valeur=v[1], trades_changes=int((np.abs(d) > .01).sum()), perdants_economie=d[g <= 0].sum(), gagnants_perte=d[g > 0].sum(), top5_pct=d[g >= o[int(len(g) * .05) - 1]].sum(), bilan=d.sum(), bilan_dev=d[dev].sum(), bilan_val=d[~dev].sum(), gagnants_devenus_perdants=int(((g > 0) & (x <= 0)).sum())))
B = pd.DataFrame(b); B.round(1).to_csv(R / "etape6_sorties.csv", index=False)
# 4. filtres
b = []; gros = g >= o[int(len(g) * .05) - 1]
for v, q in masques.items(): b.append(dict(famille=v[0], valeur=v[1], refuses=(~q).mean(), perdants_refuses=(~q)[g <= 0].mean(), gagnants_refuses=(~q)[g > 0].mean(), top5_refuses=(~q)[gros].mean(), moyenne_refuses_dev=g[~q & dev].mean(), moyenne_refuses_val=g[~q & ~dev].mean(), net_refuses_dev=g[~q & dev].sum(), net_refuses_val=g[~q & ~dev].sum()))
F = pd.DataFrame(b); F.round(3).to_csv(R / "etape6_filtres.csv", index=False); b = []
for k, x in K.items(): b.append(dict(indicateur=str(k), auc_gagnant_dev=auc(x[dev], (g > 0)[dev]), auc_gagnant_val=auc(x[~dev], (g > 0)[~dev]), auc_top5_dev=auc(x[dev], gros[dev]), auc_top5_val=auc(x[~dev], gros[~dev]), auc_perte_forte_dev=auc(x[dev], (g <= np.quantile(g, .05))[dev]), auc_perte_forte_val=auc(x[~dev], (g <= np.quantile(g, .05))[~dev])))
U = pd.DataFrame(b); U.round(3).to_csv(R / "etape6_indicateurs.csv", index=False)
# 5. baisses
def creux(x): c = np.r_[0, x.cumsum()]; h = np.maximum.accumulate(c); k = int((c - h).argmin()); return int(np.flatnonzero(c[:k + 1] == h[k])[0]), k, float((c - h)[k])
x = G[0].copy(); e = []; libre = [(0, N)]
for _ in range(5):
    r = min(((*creux(x[a:z]), a, z) for a, z in libre if z - a > 1), key=lambda r: r[2]); a0, k, v, a, z = r; e.append(dict(debut=J[jours[a + a0]], fin=J[jours[a + k - 1]], seances=k - a0, baisse=round(v))); libre.remove((a, z)); libre += [(a, a + a0), (a + k, z)]
O["5 cinq baisses du soir"] = e; vq = J[jours] >= VAL[0]; mois = [J[jours[vq]][creux(x[vq])[1] - 1][:7] for x in G]; O["5 mois du creux, validation"] = pd.Series(mois).value_counts().head(6).to_dict(); mois = [J[jours[~vq]][creux(x[~vq])[1] - 1][:7] for x in G]; O["5 mois du creux, developpement"] = pd.Series(mois).value_counts().head(6).to_dict()
L = pd.concat([pd.read_csv(R / "etape1_grille.csv").assign(id=lambda d: d.atr.astype(str) + "/" + d.multiple.astype(str) + "/" + d.minutes.astype(str), groupe="reglage"), pd.read_csv(R / "etape2_sorties.csv").assign(id=lambda d: d.famille + d.valeur.astype(str), groupe="sortie"), pd.read_csv(R / "etape3_filtres.csv").assign(id=lambda d: d.famille + d.valeur.astype(str), groupe="filtre")])
bs = L[(L.groupe == "sortie") & (L.famille == "base")].set_index("periode"); L = L[(L.famille != "base") & (L.id != "10/3.0/5")]; L["dd"] = L.baisse_minute >= .8 * L.periode.map(bs.baisse_minute); L["ga"] = L.net >= .8 * L.periode.map(bs.net)
P = L.pivot(index=["groupe", "id"], columns="periode", values=["dd", "ga"]).astype(bool); P.columns = [f"{a}_{b[:3]}" for a, b in P.columns]; P["dd_2"] = P.dd_dev & P.dd_val; P["ga_2"] = P.ga_dev & P.ga_val; P["tout"] = P.dd_2 & P.ga_2; O["5 condition 1"] = P.groupby("groupe").sum().assign(n=P.groupby("groupe").size()).to_dict("index")
# 6. puissance du test
alea = np.random.default_rng(7); nb = -(-N // 20); Q = np.array([np.bincount(((alea.integers(0, N, nb)[:, None] + np.arange(20)) % N).ravel()[:N], minlength=N) / N for _ in range(2000)]); sh = lambda m, m2: m / np.sqrt(m2 - m * m) * 252 ** .5
S = sh(G.mean(1), (G * G).mean(1)); SB = sh(Q @ G.T, Q @ (G * G).T); ec = (SB - SB[:, [0]]) - (S - S[0]); O["6 base : rapport annuel, erreur type"] = [S[0], SB[:, 0].std()]
O["6 progres minimal du rapport annuel"] = {f: dict(seul=float(np.median(np.quantile(ec[:, fam == f], .95, axis=0))), corrige=float(np.quantile(ec[:, fam == f].max(1), .95)), meilleur_obtenu=float((S - S[0])[fam == f].max())) for f in ("reglage", "sortie", "filtre")}
per = np.flatnonzero(g <= 0); b = []
for part in (.02, .05, .1, .15, .2):
    z = []
    for _ in range(100): q = np.ones(len(g), bool); q[alea.choice(per, int(part * len(per)), False)] = False; y = par_jour(T[q], g[q]); z.append(sh(y.mean(), (y * y).mean()) - S[0])
    b.append(dict(perdants_enleves=part, progres_rapport=np.mean(z), gain_total=g.sum() - part * g[per].sum()))
O["6 filtre parfait"] = b
# 7. type de journee
Cj = X[3][jours][:, 4::5]; Oj = X[0][jours, 0]; ch = np.abs(np.diff(np.c_[Oj, Cj], axis=1)).sum(1); eff_j = np.abs(Cj[:, -1] - Oj) / ch; amp = (X[1][jours].max(1) - X[2][jours].min(1)) / Oj; nt = par_jour(T, np.ones(len(g))); y = G[0]; b = []
for nm, x in (("efficacite", eff_j), ("amplitude", amp), ("nombre de trades", nt)):
    c = np.digitize(x, np.quantile(x, [.2, .4, .6, .8])) if nm[0] != "n" else np.minimum(nt, 6).astype(int)
    for k in np.unique(c):
        for p, w in (("developpement", ~vq), ("validation", vq)): q = (c == k) & w; b.append(dict(quoi=nm, classe=int(k) + (nm[0] != "n"), periode=p, seances=int(q.sum()), net=y[q].sum(), moyenne=y[q].mean(), gagnantes=(y[q] > 0).mean()))
D = pd.DataFrame(b); D.round(3).to_csv(R / "etape6_journees.csv", index=False)
O["7 persistance j vers j+1 (rang), dev puis val"] = {nm: [round(spear(x[w][:-1], x[w][1:]), 3) for w in (~vq, vq)] for nm, x in (("efficacite", eff_j), ("amplitude", amp), ("nombre de trades", nt), ("gain de la strategie", y))}; O["7 seances"] = [int((~vq).sum()), int(vq.sum())]
O["7 correlation du gain avec"] = {nm: [round(spear(x[w], y[w]), 3) for w in (~vq, vq)] for nm, x in (("efficacite", eff_j), ("amplitude", amp), ("nombre de trades", nt))}
(R / "etape6_bilan.json").write_text(json.dumps(O, indent=1, ensure_ascii=False, default=lambda v: v.item())); np.savez_compressed(W / "journal.npz", G=G, nom=np.array(nom))
if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    for k, v in O.items(): print(k, ":", v)
    for t in (A, B, F, U, D): print(t.round(3).to_string())
