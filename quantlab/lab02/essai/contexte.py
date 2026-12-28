"""LAB-02, lectures descriptives : regimes de marche, indices americains, vrai futures bitcoin. Aucune ne peut autoriser quoi que ce soit."""
import gzip
import numpy as np
import pandas as pd
import compte_seances as K, mesures as M, signaux as S


def etats(F, P):
    """Etat du bitcoin a chaque heure, connu a cette heure : volatilite (contre sa mediane d'un an) et tendance (contre son prix d'il y a 60 jours)."""
    R = P["regimes"]; T = F[P["bitcoin"]]["T"]; s = S.mesures(T, P)["s"]; med = s.shift(1).rolling(24 * R["volatilite_jours"], min_periods=24 * R["volatilite_minimum_jours"]).median(); vieux = T["prix"].shift(24 * R["tendance_jours"])
    return pd.DataFrame(dict(agite=(s > med).where(med.notna() & s.notna()), hausse=(T["prix"] > vieux).where(vieux.notna() & T["prix"].notna())))


def par_regime(E, X, jours, P):
    """Gain brut du retour dans chaque situation, connue a l'heure de decision. « Stable » : meme signe partout."""
    x = X.reindex(E["h"]); l = K.new_york(E["h"]); us = (l.hour >= 9) & (l.hour < 16) & (l.day_of_week < 5); nb = E.groupby("h")["symbole"].transform("size").to_numpy(); fin = E["h"].dt.day_of_week.to_numpy() >= 5; an = E["h"].dt.year.to_numpy(); large = P["regimes"]["large"]
    cas = {"bitcoin agite": x["agite"].to_numpy() == True, "bitcoin calme": x["agite"].to_numpy() == False, "bitcoin en hausse sur 60 jours": x["hausse"].to_numpy() == True, "bitcoin en baisse sur 60 jours": x["hausse"].to_numpy() == False, "purge a la baisse": E["sens"].to_numpy() < 0, "purge a la hausse": E["sens"].to_numpy() > 0,
           "semaine": ~fin, "week-end": fin, "seance americaine": us, "autres heures": ~us, "purge generale": nb >= large, "purge isolee": nb < large, **{f"annee {a}": an == a for a in sorted(set(an))}}
    out = {k: dict(episodes=int(m.sum()), **M.court(E["h"][m], E["retour"][m], jours, P)) for k, m in cas.items()}; s = {np.sign(v["moyenne"]) for v in out.values() if v["jours"] > 30}; return dict(situations=out, stable=len(s) == 1)


def _lire(f):
    with gzip.open(f, "rt") as g: d = pd.read_csv(g, usecols=["t", "o"])
    d["t"] = pd.to_datetime(d["t"], format="%Y-%m-%d %H:%M"); return d.drop_duplicates("t").set_index("t")["o"].astype(float).sort_index()


def _bilan(h, sens, x, frais, jours, P):
    """x : mouvement en points de base. Rend le brut et le net dans les deux sens."""
    ok = np.isfinite(x); y, u = -sens[ok] * x[ok], h[ok]; f = lambda v: {k: r for k, r in M.court(u, v, jours, P).items() if k in ("moyenne", "t")}; return dict(n=len(y), retour_brut=f(y), retour_net=f(y - frais), continuation_net=f(-y - frais))


def indices(dossier, E, P):
    """Les purges du bitcoin jugees sur les indices. 1 : fonds QQQ et SPY, decision de 10 h a 14 h (New York), entree 10 minutes plus tard, sortie 4 heures apres ou a 15 h 55. 2 : futures a l'heure depuis mai 2024, entree a l'heure pleine suivante, sortie 4 heures apres, dans la meme seance."""
    I, out = P["indices"], {}; e = E[E["purge"] & (E["symbole"] == P["bitcoin"])]; h = K.new_york(e["h"]); u = pd.DatetimeIndex(e["h"]); J = pd.date_range(u[0].floor("D"), u[-1].floor("D"), freq="D"); s = e["sens"].to_numpy(); a, d = P["trade"]["attente_minutes"], P["trade"]["duree_heures"]
    for m in ("NQ", "ES"):
        o = _lire(f"{dossier}/etf5/{I[m]['fonds']}.csv.gz"); ok = (h.hour >= I["heures_ny_fonds"][0]) & (h.hour <= I["heures_ny_fonds"][1]); entree = h + pd.Timedelta(minutes=a); sortie = np.minimum(entree + pd.Timedelta(hours=d), h.normalize() + pd.Timedelta(I["sortie_fonds"] + ":00"))
        out[m] = dict(fonds=_bilan(u, s, np.where(ok, np.log(o.reindex(sortie).to_numpy() / o.reindex(entree).to_numpy()) * 1e4, np.nan), I[m]["frais_pb"], J, P), futures=_bilan(u, s, _une_heure_apres(dossier, m, h, d), I[m]["frais_pb"], J, P))
    return out


def _une_heure_apres(dossier, m, h, d):
    o = _lire(f"{dossier}/heure/{m}.csv.gz"); x, y = h + pd.Timedelta(hours=1), h + pd.Timedelta(hours=1 + d); meme = (x + pd.Timedelta(hours=6)).normalize() == (y + pd.Timedelta(hours=6)).normalize(); return np.where(meme, np.log(o.reindex(y).to_numpy() / o.reindex(x).to_numpy()) * 1e4, np.nan)


def vrai_futures(dossier, E, F, P):
    """Le vrai futures bitcoin du CME (barres d'une heure, 30 mai 2024 - 21 octobre 2026) aux memes episodes, contre le prix au comptant aux memes heures."""
    e = E[E["purge"] & (E["symbole"] == P["bitcoin"])]; h = K.new_york(e["h"]); s = e["sens"].to_numpy(); d = P["trade"]["duree_heures"]; x = _une_heure_apres(dossier, "BTC", h, d); c = np.log(F[P["bitcoin"]]["comptant"]["c"]); y = (c.reindex(pd.DatetimeIndex(e["h"]) + pd.Timedelta(hours=1 + d)).to_numpy() - c.reindex(pd.DatetimeIndex(e["h"]) + pd.Timedelta(hours=1)).to_numpy()) * 1e4; ok = np.isfinite(x) & np.isfinite(y)
    C = P["contrat"]; frais = (C["commission_aller_retour"] + C["ecart_glissement"]) / C["valeur_dollars"] * 1e4; u = pd.DatetimeIndex(e["h"]); J = pd.date_range(u[0].floor("D"), u[-1].floor("D"), freq="D"); return dict(futures=_bilan(u[ok], s[ok], x[ok], frais, J, P), comptant_memes_heures=_bilan(u[ok], s[ok], y[ok], frais, J, P), ecart_type_de_la_difference_pb=float(np.std(x[ok] - y[ok])) if ok.sum() > 2 else None)
