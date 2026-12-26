"""Moteur de donnees : lit l'existant a un commit fixe, le controle, le range par seance. N'ecrit aucun prix dans le depot.
Cache local hors depot : variable LABO_CACHE, sinon ~/.cache/labo."""
import gzip, hashlib, io, os, subprocess
from dataclasses import dataclass
from pathlib import Path
import numpy as np, pandas as pd
VERSION = "1.0"
RACINE = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("LABO_CACHE", Path.home() / ".cache/labo"))
_K, _A, _M = "7f06a9888f2886ce1741845d09ef9778c96e4016", "280d09bd5a525baa5b384b0a979060cdb269a244", "origin/main"
CME = "Databento, donnees CME : usage interne, aucune redistribution"
# nom -> (commit, chemin, debut de seance en minutes, fin exclue, pas en minutes, tick, $ par point du micro, licence)
MINUTES = {"NQ": (_K, "intraday/donnees/nasdaq100_1min.csv.gz", 570, 960, 1, .25, 2.0, CME), "ES": (_K, "intraday/donnees/sp500_1min.csv.gz", 570, 960, 1, .25, 5.0, CME), "YM": (_K, "zone_multi/donnees/dow_1min.csv.gz", 570, 960, 1, 1.0, .5, CME),
           "RTY": (_K, "zone_multi/donnees/russell_1min.csv.gz", 570, 960, 1, .1, 5.0, CME), "GC": (_K, "zone_multi/donnees/or_1min.csv.gz", 500, 810, 1, .1, 10.0, CME), "CL": (_K, "zone_multi/donnees/petrole_1min.csv.gz", 540, 870, 1, .01, 100.0, CME),
           "6E": (_K, "zone_multi/donnees/euro_1min.csv.gz", 500, 900, 1, .00005, 12500.0, CME), "IEF": (_A, "donnees_libres/etf_5min/IEF.csv.gz", 570, 960, 5, .01, np.nan, "Alpaca, usage personnel ; approximation des taux, pas ZN"), "TLT": (_A, "donnees_libres/etf_5min/TLT.csv.gz", 570, 960, 5, .01, np.nan, "Alpaca, usage personnel")}
FLUX = {"NQ_flux_3": (_K, "orderflow/donnees/nq_secondes_3.csv.gz"), "NQ_flux_2": (_K, "orderflow/donnees/nq_secondes_2.csv.gz"), "NQ_flux_1": (_K, "orderflow/donnees/nq_secondes_1.csv.gz"), "ES_flux": (_K, "ordres/donnees/es_secondes.csv.gz")}
FED = ("7b74a5a438486427043ab7c1933523c9bf536245", "ml/arene/donnees/fomc.txt")
JOURNALIER = {"FUTURES": (_K, "fonds/donnees/futures_1d.csv.gz"), "VIX": (_A, "donnees_libres/yahoo/jour/VIX.csv.gz")}


@dataclass
class Marche:
    """Prix [seance, barre]. Barre k connue a la fin de la barre k. Case absente = NaN, jamais inventee."""
    nom: str; J: np.ndarray; o: np.ndarray; h: np.ndarray; l: np.ndarray; c: np.ndarray; v: np.ndarray; contrat: np.ndarray; debut: int; pas: int; tick: float; dollar: float; empreinte: str

    @property
    def valide(self):
        """Seance complete : premiere et derniere barre presentes, 95 % des barres au moins."""
        u = ~np.isnan(self.c); return u[:, 0] & u[:, -1] & (u.mean(1) >= .95)

    @property
    def roulement(self):
        """Vrai si le contrat differe de celui de la seance precedente : aucun rendement ne doit traverser cette date."""
        return np.r_[False, self.contrat[1:] != self.contrat[:-1]]

    def coupe(self, a, b):
        k = (self.J >= a) & (self.J <= b); return Marche(self.nom, self.J[k], *(x[k] for x in (self.o, self.h, self.l, self.c, self.v, self.contrat)), self.debut, self.pas, self.tick, self.dollar, self.empreinte)


def octets(commit, chemin):
    """Contenu exact du fichier dans l'historique Git, garde en cache local."""
    f = CACHE / f"{commit.replace('/', '_')}_{chemin.replace('/', '_')}"
    if commit == _M or not f.exists():
        b = subprocess.run(["git", "-C", str(RACINE), "show", f"{commit}:{chemin}"], capture_output=True, check=True).stdout
        CACHE.mkdir(parents=True, exist_ok=True); t = f.with_suffix(f".{os.getpid()}"); t.write_bytes(b); t.replace(f)
    return f.read_bytes()


def empreinte(b): return hashlib.sha256(b).hexdigest()


def table(commit, chemin): b = octets(commit, chemin); return pd.read_csv(io.BytesIO(gzip.decompress(b))), empreinte(b)


def ranger(d, nom, a, z, pas, tick, dollar, e):
    m = d.t.str[11:13].astype(int) * 60 + d.t.str[14:16].astype(int); d = d[(m >= a) & (m < z)]; k = ((m[d.index] - a) // pas).to_numpy(); j = d.t.str[:10].to_numpy()
    J, s = np.unique(j, return_inverse=True); n = (z - a) // pas; X = []
    if len(np.unique(s * n + k)) != len(d): raise ValueError(f"{nom} : barres en double")
    for col in "ohlcv": x = np.full((len(J), n), np.nan); x[s, k] = d[col].to_numpy(float); X.append(x)
    ct = np.zeros(len(J), int)
    if "contrat" in d:
        ct[s] = d.contrat.to_numpy()
        if (d.contrat.to_numpy() != ct[s]).any(): raise ValueError(f"{nom} : deux contrats dans une seance")
    return Marche(nom, J, *X, ct, a, pas, tick, dollar, e)


def charger(nom, fin=None):
    co, ch, a, z, pas, tick, dol, _ = MINUTES[nom]; d, e = table(co, ch)
    if fin: d = d[d.t.str[:10] <= fin]
    return ranger(d, nom, a, z, pas, tick, dol, e)


def charger_flux(nom):
    d, e = table(*FLUX[nom]); return d, e


def controler(m):
    u = ~np.isnan(m.c); mx, mn = np.fmax(m.o, m.c), np.fmin(m.o, m.c); r = np.abs(np.diff(np.log(np.where(u, m.c, np.nan)), axis=1)); med = np.nanmedian(r[r > 0])
    return dict(marche=m.nom, debut=m.J[0], fin=m.J[-1], seances=len(m.J), completes=int(m.valide.sum()), minutes=int(u.sum()), incoherentes=int(((m.h < mx) | (m.l > mn) | (m.h < m.l)).sum()), prix_non_positifs=int((m.c <= 0).sum()),
                hors_tick=int((np.abs(m.c / m.tick - np.round(m.c / m.tick)) > 1e-3).sum()) if m.pas == 1 else -1, manquantes_dans_completes=int((~u[m.valide]).sum()), roulements=int(m.roulement.sum()), plus_grand_saut=float(np.nanmax(r)), sauts_50x=int((r > 50 * med).sum()), empreinte=m.empreinte[:16])


def aligner(ms):
    """Seances et minutes communes a plusieurs marches. Renvoie J, minute absolue et, par marche, un jeu de matrices de meme forme."""
    J = ms[0].J
    for m in ms[1:]: J = np.intersect1d(J, m.J)
    a = max(m.debut for m in ms); z = min(m.debut + m.c.shape[1] * m.pas for m in ms); p = {m.pas for m in ms}
    if len(p) > 1: raise ValueError("pas differents : agreger d'abord")
    p = p.pop(); out = {}
    for m in ms: s = np.searchsorted(m.J, J); k = slice((a - m.debut) // p, (z - m.debut) // p); out[m.nom] = Marche(m.nom, J, *(x[s][:, k] for x in (m.o, m.h, m.l, m.c, m.v)), m.contrat[s], a, p, m.tick, m.dollar, m.empreinte)
    return J, np.arange(a, z, p), out


def agreger(m, pas):
    """Barres plus longues, alignees sur l'horloge, sans rien inventer : une barre sans aucune minute reste absente."""
    k = pas // m.pas; a = -(-m.debut // pas) * pas; i = (a - m.debut) // m.pas; n = (m.c.shape[1] - i) // k; f = lambda x: x[:, i:i + n * k].reshape(len(m.J), n, k)
    c = f(m.c); u = ~np.isnan(c); vide = ~u.any(2); p = u.argmax(2); q = k - 1 - u[:, :, ::-1].argmax(2); pr = lambda x, w: np.take_along_axis(x, w[:, :, None], 2)[:, :, 0]
    g = lambda x, h, w: np.where(vide, np.nan, h(np.where(np.isnan(x), w, x), axis=2))
    return Marche(m.nom, m.J, pr(f(m.o), p), g(f(m.h), np.max, -np.inf), g(f(m.l), np.min, np.inf), pr(c, q), g(f(m.v), np.sum, 0), m.contrat, a, pas, m.tick, m.dollar, m.empreinte)
