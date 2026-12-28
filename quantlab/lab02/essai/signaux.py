"""LAB-02, detection des purges et des chocs ordinaires. Ce module ne lit QUE le passe : prix du contrat perpetuel et positions ouvertes, jusqu'a l'heure de decision H comprise. Aucun prix d'apres H n'y entre."""
import numpy as np
import pandas as pd
HEURE = pd.Timedelta(hours=1)


def horaire(positions, perpetuel):
    """Une ligne par heure pleine H : dernier prix connu a H (cloture de la bougie de 5 minutes qui finit a H) et positions photographiees a H."""
    debut, fin = positions.index[0].ceil("h"), positions.index[-1].floor("h"); h = pd.date_range(debut, fin, freq="h"); prix = perpetuel["cloture"].copy(); prix.index = prix.index + pd.Timedelta(minutes=5)
    return pd.DataFrame(dict(prix=prix.reindex(h), positions=positions["positions"].reindex(h)), index=h)


def mesures(T, P):
    """Mouvement et variation des positions sur l'heure ecoulee, puis leurs normes calculees sur les heures d'AVANT (l'heure jugee est exclue)."""
    S = P["signal"]; n = S["fenetre_heures"]; assert n == 1; r = np.log(T["prix"]).diff(n); q = np.log(T["positions"]).diff(n); s = r.shift(1).rolling(S["volatilite_heures"], min_periods=S["volatilite_minimum"]).std(ddof=1); c = q.shift(1).rolling(S["centile_heures"], min_periods=S["centile_minimum"]).quantile(S["centile"] / 100)
    return pd.DataFrame(dict(r=r, q=q, s=s, c=c), index=T.index)


def chocs(M, P):
    """Choc : mouvement d'au moins k ecarts-types. Purge : choc avec une chute des positions sous le centile. Ordinaire : choc sans aucune baisse des positions. Entre les deux : ni l'un ni l'autre."""
    S = P["signal"]; connu = M.notna().all(axis=1) & (M["s"] > 0); choc = connu & (M["r"].abs() >= S["ecarts_types"] * M["s"]); purge = choc & (M["q"] <= M["c"]) & (M["q"] < 0); ordinaire = choc & (M["q"] >= S["positions_ordinaires"]); return pd.DataFrame(dict(connu=connu, choc=choc, purge=purge, ordinaire=ordinaire), index=M.index)


def evenements(C, P):
    """Heures retenues : une position a la fois. Une purge bloque les purges suivantes jusqu'a la sortie. Un choc ordinaire n'est retenu que si aucune purge ni aucun choc ordinaire n'est encore en cours."""
    d = P["trade"]["duree_heures"]; purges, ordinaires = [], []; lp = lo = -10**9
    for i, (p, o) in enumerate(zip(C["purge"].to_numpy(), C["ordinaire"].to_numpy())):
        if p and i - lp >= d: purges.append(i); lp = i
        elif o and i - lp >= d and i - lo >= d: ordinaires.append(i); lo = i
    return C.index[purges], C.index[ordinaires]
