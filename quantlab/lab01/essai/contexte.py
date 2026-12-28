"""Regimes de marche et transposition aux indices ES et NQ. Mesures descriptives : elles n'entrent pas dans le verdict et n'autorisent rien a elles seules."""
import numpy as np
import pandas as pd
import mesures as M, regle as R


def etats(X, T, volatilites, P):
    """Etat de chaque seance, avec les seules informations d'avant 9 h. Vide quand le passe est trop court."""
    G = P["regimes"]; index = X["index"]; out = {}
    v = pd.concat(volatilites, axis=1).dropna().mean(axis=1); haut = (v > v.rolling(G["mediane_seances"]).median().shift(1)).where(v.rolling(G["mediane_seances"]).median().shift(1).notna())          # niveau d'un jour contre la mediane des 252 jours precedents
    pos = v.index.searchsorted(index) - 1; assert (pos >= 0).all() and (v.index[pos] < index).all(); etat = haut.iloc[pos].values; out["volatilite"] = np.where(pd.isna(etat), "", np.where(etat == 1, "haute", "basse"))          # derniere cloture strictement avant la seance
    n = G["tendance_seances"]; t = pd.DataFrame({m: (lambda c: c.rolling(n).sum() / (c.rolling(n).std(ddof=1) * np.sqrt(n)))(T[m].total[T[m].propre]).shift(1).reindex(index) for m in X["marches"]}).where(X["ok"]).mean(axis=1)
    out["tendance"] = np.where(t.isna(), "", np.where(t > 0, "matieres en hausse", "matieres en baisse"))
    with np.errstate(invalid="ignore"): d = pd.Series(np.where(X["ok"].sum(axis=1) >= 2, np.nanmax(np.where(X["ok"], X["z"], -np.inf), axis=1) - np.nanmin(np.where(X["ok"], X["z"], np.inf), axis=1), np.nan), index=index)
    c = d.dropna(); med = c.rolling(G["dispersion_seances"]).median().shift(1).reindex(index); out["ecart entre marches la nuit"] = np.where(med.isna() | d.isna(), "", np.where(d > med, "grand", "petit"))
    out["annee"] = np.array([str(a) for a in index.year]); return out


def par_regime(serie, E, P):
    """Gain par seance selon l'etat du marche, dans les deux sens."""
    out = {}
    for nom, etat in E.items():
        e = etat[serie["k"]]; out[nom] = {}
        for v in sorted(set(e) - {""}):
            i = e == v; b, f = serie["brut"][i], serie["frais"][i]
            out[nom][v] = dict(seances=int(i.sum()), brut_retour=float(b.mean()), t_brut_retour=float(M.t_prudent(b, P)) if i.sum() > 20 else None, net_retour=float((b - f).mean()), net_continuation=float((-b - f).mean()))
    return out


def transposition(T, X_matieres, minimum, P):
    """Trois lectures sur ES et NQ, chacune dans les deux sens : (1) la meme regle, l'indice qui a le plus baisse la nuit contre l'autre ; (2) la nuit de l'indice lui-meme ;
    (3) la nuit moyenne des matieres premieres. Pour (2) et (3), RETOUR = vendre l'indice apres une nuit en hausse, l'acheter apres une nuit en baisse."""
    noms = list(P["indices"]); X = R.preparer(T, noms, R.frais_indices(P), P); assert X["index"].equals(X_matieres["index"]); out = {}
    def mesurer(W, Y): k, b, f = R.gains(W, Y, True); return {s: dict(brut=M.resume(e * b, P), net=M.resume(e * b - f, P)) for s, e in R.SENS.items()}
    out["indice contre indice"] = mesurer(R.positions(X["z"], 1, 2), X)
    seul = lambda j: {c: X[c][:, j:j + 1] for c in ("jour", "s", "frais", "ok", "z")}; assez = X_matieres["ok"].sum(axis=1) >= minimum; commun = np.where(assez, np.nansum(np.where(X_matieres["ok"], X_matieres["z"], 0.), axis=1) / np.maximum(X_matieres["ok"].sum(axis=1), 1), np.nan)
    for j, m in enumerate(noms):
        Y = seul(j); out[f"nuit de {m} -> jour de {m}"] = mesurer(np.where(Y["ok"], -np.sign(np.nan_to_num(Y["z"])), 0.), Y)
        out[f"nuit des matieres premieres -> jour de {m}"] = mesurer(np.where(Y["ok"] & np.isfinite(commun)[:, None], -np.sign(np.nan_to_num(commun))[:, None], 0.), Y)
    return out
