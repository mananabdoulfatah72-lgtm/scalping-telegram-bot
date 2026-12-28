"""Second programme LAB-01, écrit à partir du seul texte du protocole.
Usage : python second.py <dossier de prix> <dossier de sortie>
"""
import glob
import json
import os
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

ICI = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(ICI, "..", "essai", "parametres.json")))
H, NET, VOL = P["heures"], P["nettoyage"], P["volatilite"]
PB = 10000
UN_JOUR = timedelta(days=1)


# ---------- calendrier ----------
def nieme(an, mois, jour_semaine, n):
    d = date(an, mois, 1)
    d += timedelta((jour_semaine - d.weekday()) % 7)
    return d + timedelta(7 * (n - 1))


def dernier(an, mois, jour_semaine):
    d = date(an, mois + 1, 1) - UN_JOUR
    return d - timedelta((d.weekday() - jour_semaine) % 7)


def observe(d):
    return d - UN_JOUR if d.weekday() == 5 else d + UN_JOUR if d.weekday() == 6 else d


def paques(an):
    a, b, c = an % 19, an // 100, an % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mois, jour = divmod(h + l - 7 * m + 114, 31)
    return date(an, mois, jour + 1)


ANNEES = range(2010, 2029)
FERIES, DEMI = set(), set()
for an in ANNEES:
    merci = nieme(an, 11, 3, 4)
    FERIES |= {observe(date(an, 1, 1)), nieme(an, 1, 0, 3), nieme(an, 2, 0, 3),
               paques(an) - timedelta(2), dernier(an, 5, 0), observe(date(an, 7, 4)),
               nieme(an, 9, 0, 1), merci, observe(date(an, 12, 25))}
    if an >= 2022:
        FERIES.add(observe(date(an, 6, 19)))
    DEMI |= {date(an, 7, 3), merci + UN_JOUR, date(an, 12, 24)}

OUVRES = []  # jours ouvrés (demi-séances comprises)
d = date(ANNEES[0], 1, 1)
while d <= date(ANNEES[-1], 12, 31):
    if d.weekday() < 5 and d not in FERIES:
        OUVRES.append(d)
    d += UN_JOUR
RANG = {d: i for i, d in enumerate(OUVRES)}
PLEINS = [d for d in OUVRES if d not in DEMI]  # jours ouvrés complets

# mois du pivot = mois qui précède le mois d'échéance cité par le protocole
AVANT = {"GC": [2, 4, 6, 8, 10, 12], "SI": [3, 5, 7, 9, 12],
         "HG": [3, 5, 7, 9, 12], "PL": [1, 4, 7, 10]}


def jours_pivot_exclus(marche):
    exclus = set()
    for an in ANNEES[1:-1]:
        for mois in range(1, 13):
            suivant = mois % 12 + 1
            if marche == "CL":
                le25 = date(an, mois, 25)
                n = 3 if le25 in RANG else 4
                pivot = [j for j in OUVRES if le25 - timedelta(20) < j < le25][-n]
            elif marche in ("RB", "HO") or suivant in AVANT[marche]:
                fin = date(an + mois // 12, suivant, 1)
                pivot = [j for j in OUVRES if fin - timedelta(15) < j < fin][-1]
            else:
                continue
            i = RANG[pivot]
            exclus |= set(OUVRES[i - NET["avant"]: i + NET["apres"] + 1])
    return exclus


# ---------- lecture des prix : une ligne par séance, colonnes nuit, jour, prix_entree ----------
def lire(chemin):
    x = pd.read_csv(chemin)
    x["t"] = pd.to_datetime(x["t"])
    return x


def futures(dossier, marche):
    """Rend les deux versions : la règle, puis la version « connue à 9 h »."""
    x = lire(f"{dossier}/heure/{marche}.csv.gz").sort_values("t")
    soir = H["soir"]
    # les barres de 17 h sont retirées avant tout calcul
    x = x[x.t.dt.hour != soir - 1].reset_index(drop=True)
    heure = x.t.dt.hour
    seance = (x.t.dt.normalize() + pd.to_timedelta((heure >= soir).astype(int), unit="D")).dt.date
    # mélange d'échéances
    habituel = np.log(x.h / x.l).rolling(NET["amplitude_barres"],
                                         min_periods=NET["amplitude_min"]).median().shift(1)
    saut = np.log(x.o / x.c.shift(1)).abs()
    saute = (seance == seance.shift(1)) & (saut > NET["seuil_saut"] * habituel)
    melanges = set(seance[saute])
    # mélanges vus dans les barres d'avant 9 h de leur propre séance
    avant_entree = set(seance[saute & ((heure >= soir) | (heure < H["entree"]))])
    # la règle : la séance du mélange, la dernière complète d'avant, la première d'après
    apres_coup = set()
    plein = np.array(PLEINS)
    for s in melanges:
        gauche = np.searchsorted(plein, s, side="left")
        droite = np.searchsorted(plein, s, side="right")
        apres_coup |= {s} | set(plein[max(gauche - 1, 0):gauche]) | set(plein[droite:droite + 1])
    # connue à 9 h : avant 9 h le jour même, ou depuis la séance complète précédente
    a_9h = set(avant_entree)
    for veille, s in zip(PLEINS, PLEINS[1:]):
        if any(veille <= m < s for m in melanges):
            a_9h.add(s)
    pivots = jours_pivot_exclus(marche)

    x["seance"], x["heure"] = seance, heure
    nuit_h = (heure >= soir) | (heure < H["fin_nuit"])
    jour_h = (heure >= H["entree"]) & (heure < H["sortie"])
    nb_nuit = x[nuit_h].groupby("seance").heure.nunique()
    nb_jour = x[jour_h].groupby("seance").heure.nunique()

    def prix(h, col):
        return x[x.heure == h].groupby("seance")[col].first()

    r = pd.DataFrame({"o_soir": prix(soir, "o"), "c_nuit": prix(H["fin_nuit"] - 1, "c"),
                      "o_entree": prix(H["entree"], "o"), "c_sortie": prix(H["sortie"] - 1, "c"),
                      "nb_nuit": nb_nuit, "nb_jour": nb_jour}).dropna()
    r = r[(r.nb_nuit >= NET["barres_nuit_min"]) & (r.nb_jour >= NET["barres_jour"])]
    pleins = set(PLEINS)

    def version(melange_exclus):
        v = r[[s in pleins and s not in pivots and s not in melange_exclus for s in r.index]]
        return pd.DataFrame({"nuit": np.log(v.c_nuit / v.o_soir) * PB,
                             "jour": np.log(v.c_sortie / v.o_entree) * PB,
                             "prix_entree": v.o_entree})

    assert NET["exclusions_apres_entree"]  # vrai = la règle
    return version(apres_coup), version(a_9h)


def cotations(dossier, marche):
    nom = P["cotations"][marche]
    fichiers = sorted(glob.glob(f"{dossier}/cotations/{nom}_*_5m.csv.gz"))
    x = pd.concat([lire(f) for f in fichiers])
    x["t"] = x.t.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    x = x.drop_duplicates("t", keep="first").sort_values("t")
    minute = x.t.dt.hour * 60 + x.t.dt.minute
    jour = x.t.dt.normalize()

    def prix(debut, fin, col, decalage=0):
        choix = (minute >= debut) & (minute <= fin)
        cle = (jour[choix] + pd.Timedelta(days=decalage)).dt.date
        return x.loc[choix, col].groupby(cle).first()

    s, f, e, so = (60 * H[k] for k in ("soir", "fin_nuit", "entree", "sortie"))
    r = pd.DataFrame({"o_soir": prix(s, s + 25, "o", 1), "c_nuit": prix(f - 5, f - 5, "c"),
                      "o_entree": prix(e, e, "o"), "c_sortie": prix(so - 5, so - 5, "c")}).dropna()
    return pd.DataFrame({"nuit": np.log(r.c_nuit / r.o_soir) * PB,
                         "jour": np.log(r.c_sortie / r.o_entree) * PB,
                         "prix_entree": r.o_entree})


def fonds(dossier, marche):
    x = lire(f"{dossier}/fonds/{P['fonds'][marche]}.csv.gz").drop_duplicates("t")
    jour, heure = x.t.dt.date, x.t.dt.strftime("%H:%M")

    def prix(h, col):
        return pd.Series(x.loc[heure == h, col].values, index=jour[heure == h].values)

    veille_c = prix("15:55", "c")
    # reporte la clôture sur le jour ouvré suivant
    veille_c = pd.Series({OUVRES[RANG[d] + 1]: v for d, v in veille_c.items() if d in RANG})
    r = pd.DataFrame({"veille": veille_c, "ouv": prix("09:30", "vw"), "entree": prix("09:35", "vw"),
                      "sortie": prix("14:55", "c")}).dropna()
    return pd.DataFrame({"nuit": np.log(r.ouv / r.veille) * PB,
                         "jour": np.log(r.sortie / r.entree) * PB,
                         "prix_entree": r.entree})


# ---------- écarts-types passés, frais, règle ----------
def preparer(table, periode):
    t = table[[s in set(PLEINS) for s in table.index]].sort_index().copy()
    for col in ("nuit", "jour"):
        t["sd_" + col] = t[col].rolling(VOL["seances"], min_periods=VOL["minimum"]).std().shift(1)
    a, b = (date.fromisoformat(v) for v in periode)
    t = t[(t.index >= a) & (t.index <= b)]
    return t.dropna(subset=["sd_nuit", "sd_jour"])


def frais_futures(t, marche):
    k = P["contrats"][marche]
    valeur = k["multiplicateur"] * t.prix_entree
    sd_dollars = t.sd_jour / PB * valeur
    ecart = np.maximum(2 * k["cran"] * k["multiplicateur"], k["part_ecart"] * sd_dollars)
    return (2 * k["commission"] + ecart) / valeur * PB


def jouer(tables, panier):
    marches = panier["marches"]
    cotes, minimum = panier["cotes"], panier["minimum"]
    lignes = []
    for s in sorted(set().union(*[tables[m].index for m in marches])):
        dispo = [m for m in marches if s in tables[m].index]
        if len(dispo) < minimum:
            continue
        v = {m: tables[m].loc[s] for m in dispo}
        # sorted est stable : à égalité, l'ordre de la liste est gardé
        ordre = sorted(dispo, key=lambda m: v[m].nuit / v[m].sd_nuit)
        pos = {m: 1 for m in ordre[:cotes]}
        pos.update({m: -1 for m in ordre[-cotes:]})
        brut = np.mean([sens * v[m].jour / v[m].sd_jour for m, sens in pos.items()])
        frais = np.mean([v[m].frais_pb / v[m].sd_jour for m in pos])
        lignes.append({"seance": s, "brut_retour": brut, "frais": frais,
                       **{m: pos.get(m, 0) for m in marches}})
    return pd.DataFrame(lignes, columns=["seance", "brut_retour", "frais"] + marches)


def main(dossier, sortie):
    os.makedirs(sortie, exist_ok=True)
    paniers, periodes = P["paniers"], P["periodes"]
    brut_f = {m: futures(dossier, m) for m in paniers["validation"]["marches"]}
    val, val_9h = {}, {}
    for m, versions in brut_f.items():
        for cible, table in zip((val, val_9h), versions):
            cible[m] = preparer(table, periodes["validation"])
            cible[m]["frais_pb"] = frais_futures(cible[m], m)
    dec = {}
    for m in paniers["decouverte"]["marches"]:
        dec[m] = preparer(cotations(dossier, m), periodes["decouverte"])
        dec[m]["frais_pb"] = P["frais_pb_decouverte"][m]
    fds = {}
    for m in paniers["fonds"]["marches"]:
        fds[m] = preparer(fonds(dossier, m), periodes["fonds"])
        fds[m]["frais_pb"] = 0.0
    for nom, tables, panier in [("validation", val, "validation"), ("micros", val, "compte"),
                                ("validation_9h", val_9h, "validation"),
                                ("decouverte", dec, "decouverte"), ("fonds", fds, "fonds")]:
        r = jouer(tables, paniers[panier])
        r.to_csv(f"{sortie}/{nom}.csv", index=False, float_format="%.17g")
        print(f"{nom}: {len(r)} séances, brut retour moyen {r.brut_retour.mean():+.5f}, "
              f"frais moyens {r.frais.mean():.5f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
