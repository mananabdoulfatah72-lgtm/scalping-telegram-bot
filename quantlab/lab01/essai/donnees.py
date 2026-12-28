"""Des barres de prix aux seances. Une seance J va de 18 h la veille au soir a 17 h le jour J, heure de New York.
nuit = mouvement de 18 h a 8 h ; jour = mouvement de 9 h a 15 h ; en points de base (logarithme x 10 000). Rien ici ne compare la nuit et le jour."""
import glob
import numpy as np
import pandas as pd
import calendrier as K

pb = lambda fin, debut: np.log(fin / debut) * 1e4
COLONNES = ["ouverture_soir", "fin_nuit", "entree", "sortie"]


def controler(d, nom):
    assert d.index.is_unique and d.index.is_monotonic_increasing, (nom, "heures en double ou en desordre")
    assert d[["o", "h", "l", "c"]].notna().all().all() and (d[["o", "h", "l", "c"]] > 0).all().all(), (nom, "prix manquant ou negatif")


def finir(T, propre):
    """Ajoute les mouvements ; un marche non propre ne sert ni au classement, ni a la volatilite, ni au resultat."""
    T = T.astype(float); T["nuit"], T["jour"], T["total"] = pb(T.fin_nuit, T.ouverture_soir), pb(T.sortie, T.entree), pb(T.sortie, T.ouverture_soir)
    T["propre"] = np.asarray(propre, bool); assert T.loc[T.propre, COLONNES].notna().all().all(); return T


def lire_futures(dossier, marche, P):
    """Barres d'une heure et leur seance. Les rares barres de 17 h, pendant la fermeture quotidienne, sont ignorees partout."""
    d = pd.read_csv(f"{dossier}/heure/{marche}.csv.gz", parse_dates=["t"]).set_index("t"); controler(d, marche); d = d[d.index.hour != P["heures"]["soir"] - 1].copy(); d["seance"] = (d.index + pd.Timedelta(hours=6)).normalize(); return d


def seances_melangees(d, jours, P):
    """Seances pleines ecartees parce que le fichier passe d'une echeance a l'autre. Signe du passage : une barre s'ouvre, dans une meme seance, loin de la cloture precedente ; seuil = amplitude habituelle d'une barre (mediane passee).
    On ecarte la seance du passage, la seance pleine d'avant et celle d'apres ; un passage un jour ferie ou une demi-seance compte aussi. Ces deux premieres exclusions utilisent des prix posterieurs a l'entree :
    avec exclusions_apres_entree = false, seul ce qui est connu a l'heure d'entree est utilise (passage du jour avant 9 h, ou passage depuis la seance pleine precedente)."""
    N, H = P["nettoyage"], P["heures"]; ampleur = pb(d.h, d.l).rolling(N["amplitude_barres"], min_periods=N["amplitude_min"]).median().shift(1); vu = pb(d.o, d.c.shift(1)).abs().where(d.seance == d.seance.shift(1)) > N["seuil_saut"] * ampleur; h = d.index.hour
    dates = lambda masque: pd.DatetimeIndex(d.seance[masque].unique()); tout, tot = dates(vu), dates(vu & ((h >= H["soir"]) | (h < H["entree"]))); out = pd.Series(False, index=jours); ici = lambda x: jours.intersection(x)
    apres = jours.searchsorted(tout, side="right"); out.iloc[apres[apres < len(jours)]] = True
    if N["exclusions_apres_entree"]: avant = jours.searchsorted(tout, side="left") - 1; out.iloc[avant[avant >= 0]] = True; out[ici(tout)] = True
    else: out[ici(tot)] = True
    return out


def futures(dossier, marche, P):
    """Vrais futures en barres d'une heure (Yahoo, heure de New York). Rend une ligne par seance pleine, avec les hauts et bas de chaque heure de 9 h a 15 h."""
    d = lire_futures(dossier, marche, P); H, N = P["heures"], P["nettoyage"]; a, b = P["periodes"]["validation"]; jours = K.seances_pleines(a, b); h = d.index.hour; prendre = lambda col, heure: d[col][h == heure].set_axis(d.seance[h == heure]).reindex(jours)
    T = pd.DataFrame({"ouverture_soir": prendre("o", H["soir"]), "fin_nuit": prendre("c", H["fin_nuit"] - 1), "entree": prendre("o", H["entree"]), "sortie": prendre("c", H["sortie"] - 1)}, index=jours)
    compte = lambda masque: d[masque].groupby("seance").size().reindex(jours).fillna(0)
    complet = T.notna().all(axis=1) & (compte((h >= H["soir"]) | (h < H["fin_nuit"])) >= N["barres_nuit_min"]) & (compte((h >= H["entree"]) & (h < H["sortie"])) == N["barres_jour"])
    roulement = pd.Series(jours.isin(K.fenetre(marche, a, b, N["avant"], N["apres"])), index=jours); passage = seances_melangees(d, jours, P); T = finir(T, complet & ~roulement & ~passage)
    for k in range(H["entree"], H["sortie"]): T[f"haut{k}"], T[f"bas{k}"] = prendre("h", k), prendre("l", k)
    T.attrs["comptes"] = dict(seances=len(jours), barres_absentes=int((~complet).sum()), changement_echeance=int(roulement.sum()), melange_detecte=int(passage.sum()), propres=int(T.propre.sum())); return T


def cotations(dossier, marche, P):
    """Cotations continues en barres de 5 minutes (HistData, heures UTC dans le fichier). Memes heures que les futures."""
    d = pd.concat([pd.read_csv(f, parse_dates=["t"]) for f in sorted(glob.glob(f"{dossier}/cotations/{P['cotations'][marche]}_*.csv.gz"))], ignore_index=True); assert d.t.is_unique
    d.index = d.t.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None); d = d[~d.index.duplicated(keep="first")].sort_index(); controler(d, marche)          # l'heure repetee du passage a l'heure d'hiver tombe le dimanche a 1 h, marche ferme
    H = P["heures"]; a, b = P["periodes"]["decouverte"]; jours = K.seances_pleines(a, b); seance = (d.index + pd.Timedelta(hours=6)).normalize(); hm = d.index.hour * 100 + d.index.minute
    prendre = lambda col, heure: d[col][hm == heure].set_axis(seance[hm == heure]).reindex(jours); debut = (d.index.hour == H["soir"]) & (d.index.minute <= 25); premiere = d.o[debut].groupby(seance[debut]).first().reindex(jours)
    T = pd.DataFrame({"ouverture_soir": premiere, "fin_nuit": prendre("c", (H["fin_nuit"] - 1) * 100 + 55), "entree": prendre("o", H["entree"] * 100), "sortie": prendre("c", (H["sortie"] - 1) * 100 + 55)}, index=jours)
    T = finir(T, T.notna().all(axis=1)); T.attrs["comptes"] = dict(seances=len(jours), propres=int(T.propre.sum())); return T


def fonds(dossier, marche, P, periode):
    """Fonds cotes a New York, barres de 5 minutes. Regle voisine, faute de prix avant 9 h 30 : nuit = cloture de la veille (15 h 55 - 16 h) au prix moyen de 9 h 30 - 9 h 35 ; entree au prix moyen de 9 h 35 - 9 h 40."""
    d = pd.read_csv(f"{dossier}/fonds/{P['fonds'][marche]}.csv.gz", parse_dates=["t"]).set_index("t"); controler(d, marche); a, b = P["periodes"][periode]; ouvres = K.jours_ouvres(P["periodes"]["fonds"][0], P["periodes"]["fonds_recent"][1]); pleins = K.seances_pleines(a, b)
    hm = d.index.hour * 100 + d.index.minute; prendre = lambda col, heure: d[col][hm == heure].set_axis(d.index[hm == heure].normalize()).reindex(ouvres)
    T = pd.DataFrame({"ouverture_soir": prendre("c", 1555).shift(1), "fin_nuit": prendre("vw", 930), "entree": prendre("vw", 935), "sortie": prendre("c", (P["heures"]["sortie"] - 1) * 100 + 55)}, index=ouvres).reindex(pleins)
    T = finir(T, T.notna().all(axis=1)); T.attrs["comptes"] = dict(seances=len(pleins), propres=int(T.propre.sum())); return T


def indices(dossier, marche, P, periode):
    """ES et NQ, vrais contrats en barres d'une heure. Une seance ou l'echeance change est ecartee."""
    d = pd.read_csv(f"{dossier}/indices/{marche}_1h.csv.gz", parse_dates=["t"]).set_index("t"); controler(d, marche); d["seance"] = (d.index + pd.Timedelta(hours=6)).normalize(); H = P["heures"]; a, b = P["periodes"][periode]; jours = K.seances_pleines(a, b); h = d.index.hour
    prendre = lambda col, heure: d[col][h == heure].set_axis(d.seance[h == heure]).reindex(jours); T = pd.DataFrame({"ouverture_soir": prendre("o", H["soir"]), "fin_nuit": prendre("c", H["fin_nuit"] - 1), "entree": prendre("o", H["entree"]), "sortie": prendre("c", H["sortie"] - 1)}, index=jours)
    utile = (h >= H["soir"]) | (h < H["sortie"]); un_seul = d[utile].groupby("seance").contrat.nunique().reindex(jours).fillna(0) == 1
    T = finir(T, T.notna().all(axis=1) & un_seul); T.attrs["comptes"] = dict(seances=len(jours), propres=int(T.propre.sum())); return T


def volatilite_publiee(dossier, nom):
    """Cloture quotidienne d'un indice de volatilite (OVX pour le petrole, GVZ pour l'or)."""
    d = pd.read_csv(f"{dossier}/jour/{nom}.csv.gz", parse_dates=["t"]).set_index("t"); assert d.index.is_unique and d.index.is_monotonic_increasing; return d.c
