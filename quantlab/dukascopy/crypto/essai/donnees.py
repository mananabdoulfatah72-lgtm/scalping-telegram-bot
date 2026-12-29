"""Batterie 1 : les prix et les mesures ranges pour le calcul. Heures d'entree en New York, calcul en UTC. `coupe` : date (New York) apres laquelle rien n'est charge en memoire ; c'est ce qui garde la validation fermee pendant la decouverte."""
import importlib.util, os
import numpy as np
import pandas as pd

P_ = os.environ["P"]; _s = importlib.util.spec_from_file_location("calendrier_lab02", P_ + "/lab02/essai/calendrier.py"); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)          # jours ouvres complets du CME : module deja controle, lu sans modification
PANNEAU, FONDS = P_ + "/crypto/donnees/panneau", P_ + "/labo/donnees/etf5"
CINQ = np.timedelta64(5, "m"); COLONNES = ["o_c", "h_c", "b_c", "c_c", "v_c", "a_c", "v_p", "a_p", "prime", "oi", "top_positions", "foule", "coinbase", "financement", "base", "implicite"]
BARRES = [f"{m // 60:02d}:{m % 60:02d}" for m in range(570, 960, 5)]                                                          # 09:30 ... 15:55


def utc(jours, heure, decale=0):
    """Instants UTC (numpy) de `heure` (New York) `decale` jours apres chaque date."""
    h, m = heure.split(":"); return (pd.DatetimeIndex(jours) + pd.Timedelta(days=decale, hours=int(h), minutes=int(m))).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None).to_numpy()


def seances(debut, fin):
    """Seances completes du CME. Le module repris de LAB-02 retire a tort le vendredi 31 decembre 2021 : quand le nouvel an tombe un samedi, il n'est pas rattrape et la Bourse est ouverte. Le jour est remis ici, sans toucher au module scelle."""
    J = K.seances_pleines(debut, fin); oubli = pd.DatetimeIndex(["2021-12-31"]); oubli = oubli[(oubli >= pd.Timestamp(debut)) & (oubli <= pd.Timestamp(fin))]; return J.union(oubli)


class Donnees:
    def __init__(self, coupe, crypto=None, fonds=None, dollar=None, carnet=None):
        """Sans tableaux fournis, lit les fichiers prepares par lecture.py et carnet.py. Les tests donnent des tableaux inventes de meme forme."""
        fin = utc([pd.Timestamp(coupe)], "17:00")[0]; crypto = crypto or self._lire()
        self.coupe = pd.Timestamp(coupe); self.t0 = crypto["BTC"].index[0].to_datetime64(); self.n = min(len(crypto["BTC"]), int((fin - self.t0) / CINQ)); g = crypto["BTC"].index[:self.n]
        self.crypto = {s: {c: d[c].to_numpy(float)[:self.n].copy() for c in COLONNES} for s, d in crypto.items()}
        dollar = pd.read_pickle(PANNEAU + "/dollar.pkl") if dollar is None else dollar; carnet = pd.read_pickle(PANNEAU + "/carnet.pkl") if carnet is None else carnet
        self.dollar = dollar.reindex(g).to_numpy(float).copy(); self.carnet = {c: carnet[c].reindex(g).to_numpy(float).copy() for c in carnet}
        self.seances = seances("2017-08-21", self.coupe); self.fonds = {}
        for s in ("SPY", "QQQ", "VXX", "GLD", "SLV", "USO", "UNG", "TLT"): self.fonds[s] = self._fonds(s) if fonds is None else {c: m[: len(self.seances)].copy() for c, m in fonds[s].items()}

    @staticmethod
    def _lire():
        """Tableaux prepares, avec la base des contrats trimestriels et la volatilite implicite a cote."""
        r = {}; b = pd.read_pickle(PANNEAU + "/base.pkl")
        for s in ("BTC", "ETH"): d = pd.read_pickle(f"{PANNEAU}/{s}.pkl"); d["base"] = b[s].reindex(d.index); d["implicite"] = pd.read_pickle(f"{PANNEAU}/implicite_{s}.pkl").reindex(d.index); r[s] = d
        return r

    def _fonds(self, s):
        """Une ligne par seance, une colonne par bougie de 5 minutes. `veille` : derniere cloture de la seance de bourse precedente, meme si elle n'est pas une seance complete."""
        d = pd.read_csv(f"{FONDS}/{s}.csv.gz", usecols=["t", "o", "h", "l", "c"]); t = pd.to_datetime(d["t"]); d["j"] = t.dt.normalize(); d["b"] = t.dt.strftime("%H:%M"); d = d[(d["j"] <= self.coupe)]; assert not d.duplicated(["j", "b"]).any() and (d[["o", "h", "l", "c"]] > 0).all().all(), s
        r = {}
        for c in "ohlc": m = d.pivot(index="j", columns="b", values=c).reindex(columns=BARRES); r[c] = m.reindex(self.seances).to_numpy(float)
        soir = d.sort_values("t").groupby("j")["c"].last(); v = soir.shift(1).reindex(self.seances); r["veille"] = v.to_numpy(float)[:, None]; return r

    def i(self, instants):
        """Numero de la case de 5 minutes qui COMMENCE a chaque instant ; -1 hors du tableau."""
        k = ((np.asarray(instants, "datetime64[ns]") - self.t0) // CINQ).astype(np.int64); return np.where((k >= 0) & (k < self.n), k, -1)
