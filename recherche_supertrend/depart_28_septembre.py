"""Challenge 50K EOD lance le 28 septembre 2026 : ou en seraient les 224 regles deja essayees autour du Supertrend, et les memes sorties sur C inverse ? Lecture CH-DEPART-REGLES du registre du laboratoire, sans verdict.
Usage : python recherche_supertrend/depart_28_septembre.py <dossier prepare par recherche_supertrend/preparer.sh>. 1 MNQ, 2 $ par point, 3 $ par aller-retour, 2 $ de plus quand un ordre stop est touche. Le compte et ses controles viennent de labo/challenge_depart.py. N'envoie aucun ordre."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "labo"))
import etape1 as E1, etape2 as E2, etape3 as E3, etape7 as E7, etape8 as E8, etape10 as E10, etape11 as E11
from challenge_depart import DEPART, DEPARTS, FIN, Reel, depuis_aout, jambes, juger
RS = Path(__file__).resolve().parent / "resultats"


def supertrend_regles():
    """nom -> (famille, trades). Chaque regle est d'abord comparee au resultat publie par son etape."""
    J, X, ok, ref, T, bo, inv, _ = E10.prepare("2026-12-27"); V = E3.volumes(J)[:len(J)]; s = T[:, 0].astype(int); an = np.array([int(x[:4]) for x in J[s]]); g = 2 * ref * T[:, 1] * (T[:, 5] - T[:, 4]) / T[:, 4] - 3; o = {}; dev, val = an <= 2018, (an >= 2019) & (an <= 2022)
    def pareil(nom, x, w, publie): assert abs(x[w].sum() - publie) < .02, (nom, x[w].sum(), publie)
    c = pd.read_csv(RS / "etape1_grille.csv").set_index(["atr", "multiple", "minutes", "periode"]).net; gr = lambda t: 2 * ref * t[:, 1] * (t[:, 5] - t[:, 4]) / t[:, 4] - 3; y = lambda t: J[t[:, 0].astype(int)]
    for k in E1.GRILLE:
        if k != E1.REF: t = E1.trades(X, ok, *k); pareil(k, gr(t), y(t) <= "2018-12-31", c[(*k, "developpement")]); o[f"reglage ATR {k[0]}, multiple {k[1]}, {k[2]} min"] = ("reglage", jambes(t))
    c = pd.read_csv(RS / "etape2_sorties.csv").set_index(["famille", "valeur", "periode"]).net
    for f, v in E2.VARIANTES[1:]: t = E2.trades(X, ok, E2.NOMS.index(f), float(v), ref); r = t[:, 6]; pareil((f, v), E2.gains(t, ref), y(t) <= "2018-12-31", c[f, v, "developpement"]); o[f"sortie {f} {v}"] = ("sortie", jambes(t, np.where(r >= 2, r, 0), 2.0 * (r == 2)))
    K = E3.contexte(X, V, ok, T); c = pd.read_csv(RS / "etape3_filtres.csv").set_index(["famille", "valeur", "periode"]).net
    for f, v in E3.VARIANTES: q = E3.accepte(K, f, v); pareil((f, v), g, q & val, c[f, v, "validation"]); o[f"filtre {f} {v}"] = ("filtre", jambes(T[q]))
    reg, _, Z, atr = E7.contexte(X, V, ok, T); u = g * T[:, 4] / (2 * ref * atr); mauvais = [i for i in range(8) if (reg[dev] == i).sum() >= 100 and g[dev & (reg == i)].mean() < 0]; F = np.where(np.isnan(Z), np.nanmedian(Z[an <= 2022], 0), Z); q3 = np.ones(len(T), bool)
    for a in range(2015, 2027):                                                    # la regle 3 rapprend chaque annee sur les annees passees seulement
        p, w = an < a, an == a; mu, sd = F[p].mean(0), F[p].std(0); N = np.clip((F - mu) / sd, -3, 3); t = np.clip(u[p], *np.quantile(u[p], [.01, .99])); A_ = N[p]; z = N @ np.linalg.solve(A_.T @ A_ + .1 * p.sum() * np.eye(13), A_.T @ (t - t.mean())); q3[w] = z[w] > np.quantile(z[p], 1 / 3)
    c = pd.read_csv(RS / "etape7_regles.csv").set_index(["regle", "periode"]).net
    for nom, q in (("1 apprise", ~np.isin(reg, mauvais)), ("2 theorique", ~np.isin(reg, [6, 5, 0])), ("3 combinee", q3)): pareil(nom, g, q & val, c[nom, "val"]); o[f"regime {nom[2:]}"] = ("regime", jambes(T[q]))
    c = pd.read_csv(RS / "etape8_architectures.csv").set_index(["architecture", "periode"]).net; A = E8.architectures(X, V, ok, T)
    for a in E8.REGLES: k, t, st = A[a]; x = np.where(k, 2 * ref * t[:, 1] * (t[:, 5] - t[:, 4]) / t[:, 4] - 3 - 2 * st, 0); pareil(a, x, val, c[a, "val"]); o[f"entree {a}"] = ("entree", jambes(t[k], 0, 2.0 * st))
    c = pd.read_csv(RS / "etape10_sorties.csv").set_index(["reference", "sens", "famille", "valeur", "periode"]).net
    for f, v in E10.VAR:
        if f[0] == "F": continue                                                   # sortie partielle : il faudrait deux contrats
        r = E10.lance(X, T, bo, f, v); x = E10.gains(T, r, ref); t = T.copy(); t[:, 3], t[:, 5] = r[:, 0], r[:, 1]; z = r[:, 2]; l = jambes(t, np.where((z == 2) | (z == 3), z, 0), 2.0 * (z == 2))
        for rn, m in (("A", np.ones(len(T), bool)), ("C inverse", inv)): pareil((rn, f, v), x, m & val, c[rn, "ensemble", f, v, "val"]); o[f"sortie {f} {v}" + (" sur C inverse" if rn != "A" else "")] = ("sortie axe 4" if rn == "A" else "complement", jambes(t[m], l[m, 6], l[m, 7]))
    W = E11.monde("2026-12-27"); P1, P2, P3 = (E11.regle(n, v, W[5]["A"], W)[2] for n, v in (("P1", 4), ("P2", 20), ("P3", 300))); assert np.array_equal(W[1], T)
    for n, m in (("P1 pause apres 4 pertes", P1), ("P2 sous la moyenne du gain", P2), ("P3 risque de 300 $ au plus", P3)): o[f"protection {n}"] = ("protection", jambes(T[m]))
    return J, X, ok, ref, T, inv, o, W


def de_compte(W, ref, J, X):
    """L2, P4 et P5 dependent du compte ou du gain du jour : simulateur de l'etape 11, en dollars du jour."""
    T, jours = W[1].copy(), W[0]; T[:, 1] *= T[:, 4] / ref; Dn = E11.chemins(X, T, ref)[1]; q = lambda a, z: np.flatnonzero((jours >= a) & (jours <= z)); t, F, D_ = q(DEPART, FIN), q("2026-08-03", FIN), q(*DEPARTS); o = []
    for nom, sc in (("reference", [1000, 0, 0, 0]), ("L2 quart de la marge par jour", [1000, .25, 0, 0]), ("P4 moitie du gain du jour", [1000, 0, 400, 0]), ("P5 moitie du gain acquis", [1000, 0, 0, 1500])):
        sc = np.array(sc, float); i, n, s = E11.phase(Dn, t, len(t), 1, sc, 3000., 0., 2500., 100.); I = ("en cours", "perdu", "reussi", "arrete"); r = dict(regle=f"protection {nom}", famille="protection" if nom[0] == "P" else "complement", issue=I[int(i)], date=jours[t[min(int(n), len(t)) - 1]], solde=50000 + s)
        if i == 2 and n < len(t): i2, n2, s2 = E11.phase(Dn, t[int(n):], len(t) - int(n), 1, sc, 0., 0., 2500., 100.); r |= dict(finance=I[int(i2)], finance_date=jours[t[int(n):][min(int(n2), len(t) - int(n)) - 1]], finance_solde=50000 + s2)
        y = np.array([E11.phase(Dn, F[F >= d], int((F >= d).sum()), 1, sc, 3000., 0., 2500., 100.)[0] for d in D_]); o.append(r | dict(departs_reussis=(y == 2).mean(), departs_perdus=(y == 1).mean()))
    return o


if __name__ == "__main__":
    J, X, ok, ref, T, inv, o, W = supertrend_regles(); print(len(o), "regles identiques aux resultats publies de leur etape")
    # la base et C inverse doivent redonner les memes journees que le moteur du laboratoire
    w = Reel(); b = []; un = np.ones(len(T), bool)
    for nom, m in (("Supertrend A", un), ("C inverse", inv)):
        for l in (1000.0, 1e12):
            j, ob, v = depuis_aout(J, X, ok, jambes(T[m]), l); q = w.jeu(nom, l); i = np.array([w.pos[x] for x in j[ob]]); assert all(np.allclose(v[z][ob], q[z][i], atol=1e-6) for z in range(4)), nom
        b.append(dict(regle=nom, famille="reference", **juger(*depuis_aout(J, X, ok, jambes(T[m])))))
    b += [dict(regle=n, famille=f, **juger(*depuis_aout(J, X, ok, t))) for n, (f, t) in o.items()]; z = de_compte(W, ref, J, X); assert z[0]["issue"] == b[0]["issue"] and z[0]["date"] == b[0]["date"] and abs(z[0]["finance_solde"] - b[0]["finance_solde"]) < 1; b += z[1:]
    A = pd.DataFrame(b); A.round(3).to_csv(RS / "depart_28_septembre.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 400)
    F_ = A[~A.famille.isin(["reference", "complement"])]; print(len(F_), "regles comptees parmi les 224"); S_ = lambda x: pd.Series(dict(regles=len(x), reussis=(x.issue == "reussi").sum(), perdus=(x.issue == "perdu").sum(), en_cours=(x.issue == "en cours").sum(), finance_encore_ouvert=(x.finance == "en cours").sum(), finance_perdu=(x.finance == "perdu").sum(), departs_reussis=x.departs_reussis.mean()))
    print(A.groupby("famille").apply(S_, include_groups=False).to_string()); print(S_(F_).to_string()); print("\n20 plus hauts soldes de compte finance"); print(F_[F_.finance == "en cours"].sort_values("finance_solde", ascending=False).head(20).round(2).to_string()); print("\nreferences et complement"); print(A[A.famille == "reference"].round(2).to_string()); print(A[A.famille == "complement"].round(2).to_string())
    print("\ndates de reussite", F_[F_.issue == "reussi"].date.value_counts().sort_index().to_dict()); print("dates de perte", F_[F_.issue == "perdu"].date.value_counts().sort_index().to_dict()); print("solde sans regles, quantiles 0 5 25 50 75 95 100", F_.sans_regles.quantile([0, .05, .25, .5, .75, .95, 1]).round().tolist())
