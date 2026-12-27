"""Audit : lecture des prix du NQ a la minute, depuis l'historique Git, sans passer par le code du laboratoire. Rien n'est ecrit dans le depot."""
import gzip
import hashlib
import io
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
DEPOT = Path(os.environ.get("DEPOT", "/home/user/scalping-telegram-bot"))
ARCHIVE = ("7f06a9888f2886ce1741845d09ef9778c96e4016", "intraday/donnees/nasdaq100_1min.csv.gz")
ROBOT = ("f569a717ac66b265b400de388d024a6329c2c8c0", "zone/robot/nq_1min.csv.gz")          # origin/main au moment de l'audit
BASCULE = "2025-09-24"          # a partir de cette date, le fichier du robot
DERNIERE = "2026-12-23"         # derniere seance complete
MINUTES = 390                   # 9 h 30 - 16 h, New York


def fichier(commit, chemin):
    b = subprocess.run(["git", "-C", str(DEPOT), "show", f"{commit}:{chemin}"], capture_output=True, check=True).stdout
    return pd.read_csv(io.BytesIO(gzip.decompress(b))), hashlib.sha256(b).hexdigest()


@dataclass
class Seances:
    """Tableaux [seance, minute]. Une minute absente reste signalee dans `vu` ; pour les calculs, elle reprend la derniere cloture connue."""
    jours: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray
    vu: np.ndarray
    contrat: np.ndarray
    complete: np.ndarray
    corrections: int
    empreintes: tuple


def faux_prix(d):
    """Prix aberrants : ouverture, plus haut ou plus bas a plus de 300 points et de 1 % des deux clotures voisines de la meme seance."""
    jour = d["t"].str[:10]
    avant = d["c"].where(jour == jour.shift(-1)).shift(1)
    n = 0
    for col in ("o", "h", "l"):
        ecart = pd.concat([(d[col] - avant).abs(), (d[col] - d["c"]).abs()], axis=1).min(axis=1, skipna=False)
        faux = ecart > np.maximum(300.0, 0.01 * d["c"])
        n += int(faux.sum())
        d.loc[faux, col] = avant[faux] if col == "o" else np.nan
    d["h"] = d[["o", "h", "c"]].max(axis=1)
    d["l"] = d[["o", "l", "c"]].min(axis=1)
    return n


def lire(fin=DERNIERE):
    a, ha = fichier(*ARCHIVE)
    b, hb = fichier(*ROBOT)
    cols = ["t", "o", "h", "l", "c", "v", "contrat"]
    d = pd.concat([a.loc[a["t"] < BASCULE, cols], b.loc[b["t"] >= BASCULE, cols]], ignore_index=True)
    d = d[d["t"].str[:10] <= fin].reset_index(drop=True)
    corr = faux_prix(d)
    minute = d["t"].str[11:13].astype(int) * 60 + d["t"].str[14:16].astype(int) - 570
    dans = (minute >= 0) & (minute < MINUTES)
    d, minute = d[dans], minute[dans].to_numpy()
    jours, s = np.unique(d["t"].str[:10].to_numpy(), return_inverse=True)
    assert len(np.unique(s * MINUTES + minute)) == len(d), "minutes en double"
    m = {}
    for col in ("o", "h", "l", "c", "v"):
        x = np.full((len(jours), MINUTES), np.nan)
        x[s, minute] = d[col].to_numpy(float)
        m[col] = x
    vu = ~np.isnan(m["c"])
    contrat = np.zeros(len(jours), np.int64)
    contrat[s] = d["contrat"].to_numpy()
    assert (contrat[s] == d["contrat"].to_numpy()).all(), "deux contrats dans une seance"
    complete = vu[:, 0] & vu[:, -1] & (vu.sum(1) >= 370)
    c = pd.DataFrame(m["c"]).ffill(axis=1).to_numpy()
    o, h, l = (np.where(vu, m[k], c) for k in ("o", "h", "l"))
    return Seances(jours, o, h, l, c, np.nan_to_num(m["v"]), vu, contrat, complete, corr, (ha, hb))


def controles(s):
    """Controles de base, et comparaison des deux sources sur les seances qu'elles ont en commun."""
    vu, r = s.vu, {}
    r["seances"], r["completes"] = len(s.jours), int(s.complete.sum())
    r["premiere"], r["derniere"] = s.jours[0], s.jours[-1]
    r["minutes manquantes dans les seances completes"] = int((~vu[s.complete]).sum())
    r["barres incoherentes"] = int(((s.h < np.maximum(s.o, s.c) - 1e-9) | (s.l > np.minimum(s.o, s.c) + 1e-9))[vu].sum())
    r["prix hors du pas de 0,25"] = int((np.abs(s.c[vu] * 4 - np.round(s.c[vu] * 4)) > 1e-6).sum())
    r["faux prix corriges"] = s.corrections
    with np.errstate(invalid="ignore", divide="ignore"):
        saut = np.abs(np.diff(np.log(np.where(vu, s.c, np.nan)), axis=1))
    r["plus grand mouvement d'une minute, en %"] = round(100 * float(np.nanmax(saut)), 2)
    d = pd.to_datetime(pd.Series(s.jours))
    r["plus long trou entre deux seances, en jours"] = int(d.diff().dt.days.max())
    r["seances incompletes"] = int((~s.complete).sum())
    r["changements de contrat"] = int((s.contrat[1:] != s.contrat[:-1]).sum())
    a, b = fichier(*ARCHIVE)[0], fichier(*ROBOT)[0]
    x = a[a["t"] >= BASCULE].merge(b, on="t", suffixes=("_a", "_b"))
    r["minutes communes aux deux sources"] = len(x)
    r["part des clotures identiques, en %"] = round(100 * float((x["c_a"] == x["c_b"]).mean()), 3)
    r["ecart de cloture maximal, en points"] = float((x["c_a"] - x["c_b"]).abs().max())
    r["contrat different, minutes"] = int((x["contrat_a"] != x["contrat_b"]).sum())
    r["sources du robot"] = sorted(b["t"].str[:10].unique())[0] + " -> " + sorted(b["t"].str[:10].unique())[-1]
    return r


if __name__ == "__main__":
    S = lire()
    for k, v in controles(S).items():
        print(f"{k:55s} {v}")
    print("empreintes", *S.empreintes)
