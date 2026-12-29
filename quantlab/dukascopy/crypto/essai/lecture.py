"""Programme crypto et futures : lecture des fichiers figes et mise sur une grille de 5 minutes. Heures en UTC. Aucune valeur absente n'est inventee : elle reste absente. Aucun rendement apres signal n'est calcule ici.
Convention : la ligne t contient ce qui est CONNU a la fin de la bougie qui commence a t, donc a t + 5 minutes."""
import io, os, zipfile
import numpy as np
import pandas as pd

P = os.environ["P"]; CINQ = pd.Timedelta(minutes=5); FIN = pd.Timestamp("2026-12-27 23:55")
LAB2, NEUF = P + "/lab02/donnees/brut", P + "/crypto/donnees/brut"


def membres(chemin):
    with zipfile.ZipFile(chemin) as z:
        for n in sorted(z.namelist()):
            with zipfile.ZipFile(io.BytesIO(z.read(n))) as y: assert len(y.namelist()) == 1, n; yield n, y.read(y.namelist()[0])


def bougies(chemins, colonnes):
    """colonnes : {numero de colonne: nom}. Doublons exacts : un seul garde ; contradictions : la premiere lue, comptees."""
    M = []
    for f in chemins:
        for n, c in membres(f):
            a = pd.read_csv(io.BytesIO(c), header=None, skiprows=0 if c[:1].isdigit() else 1, usecols=[0, *colonnes]); u = "us" if a[0].iloc[0] > 1e14 else "ms"; a["t"] = pd.to_datetime(a[0], unit=u); M.append(a)
    d = pd.concat(M, ignore_index=True).drop(columns=0).rename(columns=colonnes); lues = len(d); d = d.drop_duplicates(); dbl = int(d["t"].duplicated().sum()); d = d.drop_duplicates("t"); h = d["t"] != d["t"].dt.floor("5min"); hors = int(h.sum())
    if hors: d.loc[h, "t"] = d.loc[h, "t"].dt.ceil("5min"); d = pd.concat([d[~h], d[h]]).drop_duplicates("t")      # bougies decalees de quelques minutes (fevrier 2018) : rangees a la case SUIVANTE, jamais avant d'etre connues
    d = d.set_index("t").sort_index(); return d.astype(float), dict(lues=lues, gardees=len(d), contradictions=dbl, hors_grille=hors, debut=str(d.index[0]), fin=str(d.index[-1]), trous=int((d.index[-1] - d.index[0]) / CINQ) + 1 - len(d))


def financement(chemin):
    M = [pd.read_csv(io.BytesIO(c)) for _, c in membres(chemin)]; d = pd.concat(M, ignore_index=True); t = pd.to_datetime(d["calc_time"], unit="ms").dt.floor("min"); assert t.is_unique and (d["funding_interval_hours"] == 8).all(); s = pd.Series(d["last_funding_rate"].to_numpy(float), index=t).sort_index(); return s


def positions(chemin):
    C = ["create_time", "sum_open_interest", "sum_open_interest_value", "count_toptrader_long_short_ratio", "sum_toptrader_long_short_ratio", "count_long_short_ratio", "sum_taker_long_short_vol_ratio"]
    d = pd.concat([pd.read_csv(io.BytesIO(c), usecols=C) for _, c in membres(chemin)], ignore_index=True); d["t"] = pd.to_datetime(d["create_time"], format="%Y-%m-%d %H:%M:%S"); lues = len(d); d = d.drop(columns="create_time").drop_duplicates(); contredites = d["t"].duplicated(keep=False); hors = d["t"] != d["t"].dt.floor("5min"); d = d[~contredites & ~hors].set_index("t").sort_index(); d = d.where(d > 0)
    d.columns = ["oi", "oi_valeur", "top_comptes", "top_positions", "foule", "preneurs"]; return d, dict(lues=lues, gardees=len(d), contredites=int(contredites.sum()), hors_grille=int(hors.sum()), debut=str(d.index[0]), fin=str(d.index[-1]), trous=int((d.index[-1] - d.index[0]) / CINQ) + 1 - len(d), vides={c: int(d[c].isna().sum()) for c in d})


def coinbase(s):
    """Heure de debut de bougie ecrite en heure de New York : remise en UTC. L'heure repetee de l'automne est ambigue : ses lignes sont levees par l'ordre du fichier."""
    M = []
    for a in range(2017, 2027):
        x = pd.read_csv(f"{P}/crypto/donnees/coinbase/{s}_{a}_5m.csv.gz", usecols=["t", "c"]); M.append(x)
    d = pd.concat(M, ignore_index=True); t = pd.DatetimeIndex(pd.to_datetime(d["t"])); rang = pd.Series(1, index=range(len(t))).groupby(t).cumcount().to_numpy(); u = t.tz_localize("America/New_York", ambiguous=rang == 0, nonexistent="NaT").tz_convert("UTC").tz_localize(None); ok = ~u.isna(); s_ = pd.Series(d["c"].to_numpy(float)[ok], index=u[ok]); s_ = s_[~s_.index.duplicated()].sort_index(); return s_, dict(lues=len(d), gardees=len(s_), heures_impossibles=int((~ok).sum()), debut=str(s_.index[0]), fin=str(s_.index[-1]), trous=int((s_.index[-1] - s_.index[0]) / CINQ) + 1 - len(s_))


def panneau(s):
    """Tableau de 5 minutes d'une cryptomonnaie. Suffixes : _c comptant, _p perpetuel."""
    q = {}; B = {1: "o", 2: "h", 3: "b", 4: "c", 7: "v", 10: "a"}                       # v : volume en dollars ; a : part des acheteurs pressés, en dollars
    c, q["comptant"] = bougies([f"{NEUF}/comptant_{s}USDT_avant.zip", f"{LAB2}/comptant_{s}USDT.zip"], B); p, q["perpetuel"] = bougies([f"{NEUF}/perpetuel_{s}USDT_avant.zip", f"{LAB2}/perpetuel_{s}USDT.zip"], B)
    pr, q["prime"] = bougies([f"{NEUF}/prime_{s}USDT.zip"], {4: "prime"}); m, q["positions"] = positions(f"{LAB2}/positions_{s}USDT.zip"); cb, q["coinbase"] = coinbase(s.lower()); f = financement(f"{NEUF}/financement_{s}USDT.zip"); q["financement"] = dict(lignes=len(f), debut=str(f.index[0]), fin=str(f.index[-1]))
    g = pd.date_range("2017-08-17", FIN, freq="5min"); d = pd.concat([c.add_suffix("_c"), p.add_suffix("_p"), pr, m, cb.rename("coinbase")], axis=1).reindex(g); d["financement"] = f.reindex(g); q["financement"]["hors_grille"] = int((~f.index.isin(g)).sum()); return d, q


def dollar():
    """Prix de 1 dollar en USDT, d'apres les jetons adosses au dollar : mediane de ceux qui sont cotes a cet instant."""
    M, q = [], {}
    for s in ("USDCUSDT", "BUSDUSDT", "TUSDUSDT", "PAXUSDT", "FDUSDUSDT"): x, q[s] = bougies([f"{NEUF}/dollar_{s}.zip"], {4: s, 7: s + "_v"}); M.append(x)
    d = pd.concat(M, axis=1); v = d[[c for c in d if c.endswith("_v")]]; c = d[[c for c in d if not c.endswith("_v")]]; c = c.where(v.to_numpy() > 0); g = pd.date_range("2018-05-01", FIN, freq="5min"); return c.reindex(g).median(axis=1).rename("dollar"), q


if __name__ == "__main__":
    import json, sys
    D = P + "/crypto/donnees/panneau"; Q = {}
    for s in ("BTC", "ETH"): d, Q[s] = panneau(s); d.to_pickle(f"{D}/{s}.pkl"); print(s, d.shape, flush=True)
    d, Q["dollar"] = dollar(); d.to_pickle(f"{D}/dollar.pkl"); json.dump(Q, open(f"{D}/qualite.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(Q, ensure_ascii=False, indent=0)[:6000])
