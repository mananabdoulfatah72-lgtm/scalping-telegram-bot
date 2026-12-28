"""LAB-02, lecture des fichiers figes de l'archive publique de Binance. Heures en UTC. Rien n'est rempli a la main : une valeur absente reste absente.
Positions : une photo toutes les 5 minutes, en unites de la cryptomonnaie. Bougies : 5 minutes, contrat perpetuel ou marche au comptant."""
import io, os, zipfile
import numpy as np
import pandas as pd

COMPTANT = {"1000SHIBUSDT": "SHIBUSDT"}          # le contrat porte sur 1 000 jetons, le marche au comptant sur un seul : meme variation en %
CINQ = pd.Timedelta(minutes=5)


def _membres(chemin):
    with zipfile.ZipFile(chemin) as z:
        for n in sorted(z.namelist()):
            with zipfile.ZipFile(io.BytesIO(z.read(n))) as y: assert len(y.namelist()) == 1, n; yield n, y.read(y.namelist()[0])


def positions(dossier, s):
    """Positions ouvertes de 5 en 5 minutes. Lignes en double : une seule est gardee si elles sont identiques, aucune si elles se contredisent. Zero ou negatif : absent. Rend (serie, controle)."""
    morceaux = [pd.read_csv(io.BytesIO(c), usecols=["create_time", "sum_open_interest", "sum_open_interest_value"]) for _, c in _membres(f"{dossier}/positions_{s}.zip")]
    d = pd.concat(morceaux, ignore_index=True); d["t"] = pd.to_datetime(d["create_time"], format="%Y-%m-%d %H:%M:%S"); lues = len(d); d = d.drop_duplicates(["t", "sum_open_interest", "sum_open_interest_value"]); contredites = d["t"].duplicated(keep=False); hors_grille = d["t"] != d["t"].dt.floor("5min")
    nulles = d["sum_open_interest"] <= 0; ok = d[~contredites & ~hors_grille & ~nulles].set_index("t").sort_index(); assert ok.index.is_unique
    v = ok["sum_open_interest_value"]; prix = (v / ok["sum_open_interest"]).where(v > 0); attendues = int((ok.index[-1] - ok.index[0]) / CINQ) + 1
    return pd.DataFrame(dict(positions=ok["sum_open_interest"].astype(float), prix_photo=prix.astype(float))), dict(lignes=lues, gardees=len(ok), contredites=int(contredites.sum()), hors_grille=int(hors_grille.sum()), nulles=int(nulles.sum()), trous=attendues - len(ok), debut=str(ok.index[0]), fin=str(ok.index[-1]))


def bougies(dossier, nature, s):
    """Ouverture et cloture de chaque bougie de 5 minutes, indexees par l'heure de DEBUT. nature = perpetuel | comptant."""
    nom = COMPTANT.get(s, s) if nature == "comptant" else s; morceaux = []
    for _, c in _membres(f"{dossier}/{nature}_{nom}.zip"):
        saut = 0 if c[:1].isdigit() else 1; a = pd.read_csv(io.BytesIO(c), header=None, skiprows=saut, usecols=[0, 1, 2, 3, 4]); u = "us" if a[0].iloc[0] > 1e14 else "ms"; a["t"] = pd.to_datetime(a[0], unit=u); morceaux.append(a)
    d = pd.concat(morceaux, ignore_index=True).drop_duplicates("t").set_index("t").sort_index(); assert (d.index == d.index.floor("5min")).all() and (d[[1, 2, 3, 4]] > 0).all().all()
    return pd.DataFrame(dict(ouverture=d[1].astype(float), haut=d[2].astype(float), bas=d[3].astype(float), cloture=d[4].astype(float)))
