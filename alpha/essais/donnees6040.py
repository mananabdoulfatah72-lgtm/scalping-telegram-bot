"""Rendements quotidiens de l'ES et du billet a 10 ans (ZN), de 16 h a 16 h, sur le meme contrat, a partir des barres horaires du projet.
Au changement de contrat, on enchaine : ancien contrat jusqu'au changement, nouveau contrat ensuite. L'ecart de prix entre les deux contrats n'entre jamais dans un rendement.
Seances = jours ouverts de la Bourse de New York (jours courts compris pour le signal, jamais pour les trades)."""
import io, gzip, subprocess, os, sys, datetime as dt, numpy as np, pandas as pd
G = os.environ["DEPOT"]; K = "7f06a9888f2886ce1741845d09ef9778c96e4016"
SOURCES = {"ES": (K, "nuit/donnees/sp500_1h.csv.gz"), "ZN": ("origin/claude/keen-babbage-r686cl", "tournoi5/donnees/ZN_1h.csv.gz")}


def barres(nom):
    r, p = SOURCES[nom]; d = pd.read_csv(io.BytesIO(gzip.decompress(subprocess.run(["git", "-C", G, "show", f"{r}:{p}"], capture_output=True, check=True).stdout)))
    assert not d.t.duplicated().any() and d.t.is_monotonic_increasing and (d[["o", "h", "l", "c"]] > 0).all().all(); return d


def indice_chaine(d):
    """Niveau d'un placement qui passe d'un contrat au suivant sans prendre l'ecart de prix : log cumule, a la fin de chaque barre."""
    c, o, k = d.c.to_numpy(float), d.o.to_numpy(float), d.contrat.to_numpy(); av = np.r_[o[0], c[:-1]]; neuf = np.r_[True, k[1:] != k[:-1]]; return np.cumsum(np.log(c / np.where(neuf, o, av)))


def seances(debut, fin):
    sys.path.insert(0, os.environ["REG"]); import prix
    a = [dt.date.fromisoformat(debut) + dt.timedelta(i) for i in range((dt.date.fromisoformat(fin) - dt.date.fromisoformat(debut)).days + 1)]; F = {x for y in range(int(debut[:4]), int(fin[:4]) + 1) for x in prix.feries(y)}
    return [x.isoformat() for x in a if x.weekday() < 5 and x not in F]


def cloture(d, J, heure_max="15"):
    """Niveau chaine a la fin de la derniere barre commencee a 15 h au plus tard (16 h) le jour meme ; vide si le jour n'a aucune barre entre 9 h et 15 h."""
    x = pd.DataFrame({"j": d.t.str[:10], "h": d.t.str[11:13], "n": indice_chaine(d)}); x = x[(x.h >= "09") & (x.h <= heure_max)]; g = x.groupby("j").last(); return g.n.reindex(J), g.h.reindex(J)


def tableau(debut="2010-06-07", fin="2026-09-25"):
    J = seances(debut, fin); r = {}
    for n in SOURCES: v, h = cloture(barres(n), J); r[n], r[n + "_h"] = v, h
    return pd.DataFrame(r)
if __name__ == "__main__":
    T = tableau(); print(len(T), "jours de Bourse", T.index[0], T.index[-1]); print("manquants :", {n: T.index[T[n].isna()].tolist() for n in SOURCES}); print("derniere barre :", {n: T[n + "_h"].value_counts().to_dict() for n in SOURCES})
    b = subprocess.run(["git", "-C", G, "show", "origin/main:tendance/donnees/prix.csv.gz"], capture_output=True, check=True).stdout; d = pd.read_csv(io.BytesIO(gzip.decompress(b))); A = d.pivot(index="date", columns="ticker", values="adjclose")
    R = np.expm1(T[["ES", "ZN"]].dropna().diff().dropna()); q = A[["SPY", "IEF"]].dropna().pct_change().reindex(R.index).dropna(); R2 = R.loc[q.index]
    print("jours communs avec les fonds SPY et IEF :", len(q), "| correlation ES-SPY", round(np.corrcoef(R2.ES, q.SPY)[0, 1], 4), "ZN-IEF", round(np.corrcoef(R2.ZN, q.IEF)[0, 1], 4), "| ecart moyen annuel (points de %)", round(25200 * (R2.ES - q.SPY).mean(), 2), round(25200 * (R2.ZN - q.IEF).mean(), 2))
    for a, f in (("ES", "SPY"), ("ZN", "IEF")): e = (R2[a] - q[f]).abs().sort_values(ascending=False); print("plus grands ecarts", a, f, [(j, round(100 * R2.loc[j, a], 2), round(100 * q.loc[j, f], 2)) for j in e.index[:6]])
