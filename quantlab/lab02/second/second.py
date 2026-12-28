"""Second programme LAB-02, écrit à partir du seul texte du protocole.

Usage : python second.py <dossier> <sortie>   (<dossier> contient brut/)
"""
import datetime as dt
import io
import json
import sys
import zipfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

SYMBOLES = [c + "USDT" for c in (
    "BTC ETH SAND 1000SHIB MANA GALA SOL LRC BNB XRP AVAX LTC DOT ADA DOGE FTM CHR "
    "IOTX LINK AXS LUNA OMG ALICE MATIC TLM CHZ ENJ FIL ALGO EOS").split()]

H1 = pd.Timedelta("1h")
M5 = pd.Timedelta("5min")
M10 = pd.Timedelta("10min")

# Section 5 et annexe
FEN_S, MIN_S = 720, 480          # écarts-types s et v
FEN_C, MIN_C = 2160, 1440        # centile des positions
SEUIL_CHOC, CENTILE, VERROU_H = 2.0, 0.05, 4

DECOUVERTE = (dt.date(2022, 2, 1), dt.date(2024, 6, 29))
VALIDATION = (dt.date(2024, 7, 1), dt.date(2026, 12, 26))
SEPARATION = dt.date(2024, 6, 30)
MICRO = (dt.date(2020, 12, 1), dt.date(2026, 12, 26))
FRAIS, NOTIONNEL = 7.0, 8500.0


def csv_du_zip(chemin):
    """Contenu (octets) de chaque CSV d'un zip de zips."""
    with zipfile.ZipFile(chemin) as z:
        noms = sorted(z.namelist())
        assert noms, chemin
        for nom in noms:
            with zipfile.ZipFile(io.BytesIO(z.read(nom))) as y:
                (interne,) = y.namelist()
                assert interne.endswith(".csv"), (chemin, interne)
                yield y.read(interne)


def lire_positions(chemin, symbole):
    morceaux = [pd.read_csv(io.BytesIO(b), usecols=["create_time", "symbol", "sum_open_interest",
                                                      "sum_open_interest_value"])
                for b in csv_du_zip(chemin)]
    d = pd.concat(morceaux, ignore_index=True)
    assert (d["symbol"] == symbole).all(), (chemin, "symbole inattendu")
    d["t"] = pd.to_datetime(d["create_time"], format="%Y-%m-%d %H:%M:%S")
    assert d["t"].notna().all(), chemin
    # identiques : même heure, mêmes positions, même valeur
    d = d[["t", "sum_open_interest", "sum_open_interest_value"]].drop_duplicates()
    d = d[~d["t"].duplicated(keep=False)]
    d = d[d["t"] == d["t"].dt.floor("5min")]
    d = d[d["sum_open_interest"] > 0]     # écarte aussi les valeurs vides
    return d.set_index("t")["sum_open_interest"].astype(float).sort_index()


def lire_prix(chemin):
    morceaux = []
    for b in csv_du_zip(chemin):
        entete = 0 if not b[:1].isdigit() else None
        d = pd.read_csv(io.BytesIO(b), header=entete, usecols=[0, 1, 2, 3, 4])
        d.columns = ["t", "o", "h", "l", "c"]
        morceaux.append(d)
    d = pd.concat(morceaux, ignore_index=True)
    t = d["t"].to_numpy()
    assert t.dtype.kind == "i", (chemin, "heure non entière")
    micro = t >= 10**14
    assert (t[micro] % 1000 == 0).all(), (chemin, "microsecondes non rondes")
    ms = np.where(micro, t // 1000, t)
    assert ((ms > 1.4e12) & (ms < 2.0e12)).all(), (chemin, "heure hors bornes")
    d["t"] = pd.to_datetime(ms, unit="ms")
    # deux bougies de même heure : la première lue (zips par nom, puis lignes)
    d = d.drop_duplicates(subset="t", keep="first")
    assert np.isfinite(d[["o", "c"]].to_numpy()).all() and (d[["o", "c"]] > 0).all().all(), chemin
    return d.set_index("t").sort_index()


def ecart_type_passe(x):
    """Écart-type (n-1) de x[H-720 .. H-1], au moins 480 valeurs, calcul fenêtre par fenêtre."""
    plein = np.concatenate([np.full(FEN_S, np.nan), x[:-1]])
    vues = np.lib.stride_tricks.sliding_window_view(plein, FEN_S)
    assert len(vues) == len(x)
    res = np.full(len(x), np.nan)
    for a in range(0, len(x), 4096):
        w = vues[a:a + 4096]
        ok = ~np.isnan(w)
        n = ok.sum(axis=1)
        moy = np.where(ok, w, 0.0).sum(axis=1) / np.maximum(n, 1)
        ecarts = np.where(ok, w - moy[:, None], 0.0)
        var = (ecarts ** 2).sum(axis=1) / np.maximum(n - 1, 1)
        res[a:a + 4096] = np.where(n >= MIN_S, np.sqrt(var), np.nan)
    return res


def traiter(args):
    brut, symbole = args
    comptant_nom = "SHIBUSDT" if symbole == "1000SHIBUSDT" else symbole
    pos = lire_positions(brut / f"positions_{symbole}.zip", symbole)
    perp = lire_prix(brut / f"perpetuel_{symbole}.zip")
    spot = lire_prix(brut / f"comptant_{comptant_nom}.zip")

    g = pd.date_range(pos.index[0].ceil("h"), pos.index[-1].floor("h"), freq="h")

    def prix(table, instants):
        """Prix à l'heure h : clôture de la bougie commençant à h - 5 min."""
        return table["c"].reindex(instants - M5).to_numpy()

    r = np.log(prix(perp, g) / prix(perp, g - H1))
    q = np.log(pos.reindex(g).to_numpy() / pos.reindex(g - H1).to_numpy())
    s = ecart_type_passe(r)
    c = pd.Series(q).shift(1).rolling(FEN_C, min_periods=MIN_C).quantile(
        CENTILE, interpolation="linear").to_numpy()
    r4 = np.log(prix(spot, g) / prix(spot, g - 4 * H1))
    v = ecart_type_passe(r4)

    connu = ~(np.isnan(r) | np.isnan(q) | np.isnan(s) | np.isnan(c))
    with np.errstate(invalid="ignore"):
        choc = connu & (s > 0) & (np.abs(r) >= SEUIL_CHOC * s)
        purge = choc & (q <= c) & (q < 0)
        ordinaire = choc & (q >= 0)

    entree = spot["o"].reindex(g + M10).to_numpy()
    sortie = spot["o"].reindex(g + 4 * H1 + M10).to_numpy()

    lignes = []
    der_purge = der_ord = -10**9
    for i in np.flatnonzero(purge | ordinaire):
        if purge[i]:
            if i - der_purge < VERROU_H:
                continue
            der_purge, genre = i, "purge"
        else:
            if i - der_purge < VERROU_H or i - der_ord < VERROU_H:
                continue
            der_ord, genre = i, "ordinaire"
        if i + 4 > len(g) - 1:          # H + 4 h après la dernière heure de la grille
            continue
        if np.isnan(entree[i]) or np.isnan(sortie[i]) or not v[i] > 0:
            continue
        sens = 1 if r[i] > 0 else -1
        assert r[i] != 0
        y = -sens * np.log(sortie[i] / entree[i]) / v[i]
        lignes.append((symbole, g[i], genre, sens, y, v[i]))
    return lignes


def jours_de(debut, fin):
    return [d.date() for d in pd.date_range(debut, fin, freq="D")]


def heures(ep):
    """Une observation par heure : moyenne des gains des cryptomonnaies."""
    return ep.groupby("h")["retour"].mean()


def par_jour(x, dates, jours):
    """S(d) et N(d) sur la liste ordonnée `jours`."""
    a = pd.DataFrame({"d": dates, "x": x}).groupby("d")["x"].agg(["sum", "count"])
    a = a.reindex(jours, fill_value=0)
    return a["sum"].to_numpy(float), a["count"].to_numpy(float)


def variances(e):
    simple = float(np.sum(e * e))
    nw = simple + 2 * sum((1 - k / 6) * float(np.sum(e[k:] * e[:-k])) for k in range(1, 6))
    return simple, nw


def mesure(x, dates, jours):
    S, N = par_jour(x, dates, jours)
    n, G = N.sum(), int((N > 0).sum())
    m = S.sum() / n
    e = (S - m * N) / n * np.sqrt(G / (G - 1))
    simple, nw = variances(e)
    t1, t2 = m / np.sqrt(simple), m / np.sqrt(nw)
    return {"heures": int(n), "jours": G, "moyenne": float(m), "t_simple": float(t1),
            "t_nw": float(t2), "t_retenu": float(t1 if abs(t1) <= abs(t2) else t2)}


def paques(a):
    """Dimanche de Pâques grégorien."""
    n = a % 19
    b, c = divmod(a, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * n + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (n + 11 * h + 19 * l) // 433
    mois = (h + l - 7 * m + 90) // 25
    return dt.date(a, mois, (h + l - 7 * m + 33 * mois + 19) % 32)


def nieme(a, mois, jour_sem, n):
    premier = dt.date(a, mois, 1)
    return premier + dt.timedelta((jour_sem - premier.weekday()) % 7 + 7 * (n - 1))


def observe(d):
    if d.weekday() == 5:
        return d - dt.timedelta(1)
    if d.weekday() == 6:
        return d + dt.timedelta(1)
    return d


def seances_completes(debut, fin):
    exclus = set()
    for a in range(debut.year, fin.year + 2):
        mai31 = dt.date(a, 5, 31)
        thanksgiving = nieme(a, 11, 3, 4)
        exclus |= {
            observe(dt.date(a, 1, 1)), nieme(a, 1, 0, 3), nieme(a, 2, 0, 3),
            paques(a) - dt.timedelta(2), mai31 - dt.timedelta(mai31.weekday()),
            observe(dt.date(a, 7, 4)), nieme(a, 9, 0, 1), thanksgiving,
            observe(dt.date(a, 12, 25)),
            dt.date(a, 7, 3), thanksgiving + dt.timedelta(1), dt.date(a, 12, 24)}
        if a >= 2022:
            exclus.add(observe(dt.date(a, 6, 19)))
    return [d for d in jours_de(debut, fin) if d.weekday() < 5 and d not in exclus]


def main(dossier, sortie):
    brut, sortie = Path(dossier) / "brut", Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    with Pool(4) as p:
        lots = p.map(traiter, [(brut, s) for s in SYMBOLES], chunksize=1)
    ep = pd.DataFrame([l for lot in lots for l in lot],
                      columns=["symbole", "h", "genre", "sens", "retour", "v"])
    ep[["symbole", "h", "genre", "sens", "retour"]].to_csv(
        sortie / "episodes.csv", index=False, date_format="%Y-%m-%d %H:%M", float_format="%.15g")
    ep["jour"] = ep["h"].dt.date

    res = {}
    purges = ep[ep["genre"] == "purge"]
    for nom, (a, b) in (("decouverte", DECOUVERTE), ("validation", VALIDATION)):
        x = heures(purges[(purges["jour"] >= a) & (purges["jour"] <= b)])
        res[nom] = mesure(x.to_numpy(), x.index.date, jours_de(a, b))

    jours = jours_de(DECOUVERTE[0], VALIDATION[1])
    moyennes, f = {}, {}
    for genre in ("purge", "ordinaire"):
        sel = ep[(ep["genre"] == genre) & (ep["jour"] >= jours[0]) & (ep["jour"] <= jours[-1])
                 & (ep["jour"] != SEPARATION)]
        x = heures(sel)
        S, N = par_jour(x.to_numpy(), x.index.date, jours)
        moyennes[genre] = S.sum() / N.sum()
        f[genre] = (S - moyennes[genre] * N) / N.sum()
    D = moyennes["purge"] - moyennes["ordinaire"]
    res["ensemble"] = {"difference": float(D),
                       "t": float(D / np.sqrt(max(variances(f["purge"] - f["ordinaire"]))))}

    btc = purges[purges["symbole"] == "BTCUSDT"].copy()
    ny = btc["h"].dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    btc["seance"] = (ny + pd.Timedelta("6h")).dt.date
    seances = seances_completes(*MICRO)
    dans_periode = btc["h"].dt.date.between(*MICRO)          # date de H en UTC
    btc = btc[dans_periode & ((ny.dt.hour >= 18) | (ny.dt.hour <= 11))
              & btc["seance"].isin(seances)].copy()
    frais = FRAIS / NOTIONNEL / btc["v"]
    btc["net_retour"] = btc["retour"] - frais
    btc["net_continuation"] = -btc["retour"] - frais
    btc[["h", "seance", "net_retour", "net_continuation"]].to_csv(
        sortie / "micro.csv", index=False, date_format="%Y-%m-%d %H:%M", float_format="%.15g")
    res["micro"] = {}
    for sens in ("retour", "continuation"):
        m = mesure(btc[f"net_{sens}"].to_numpy(), btc["seance"].to_numpy(), seances)
        res["micro"][f"moyenne_{sens}"] = m["moyenne"]
        res["micro"][f"t_{sens}"] = m["t_retenu"]

    (sortie / "mesures.json").write_text(json.dumps(res, indent=1, allow_nan=False) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
