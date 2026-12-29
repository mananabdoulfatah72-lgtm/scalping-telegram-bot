"""Profondeur du carnet du bitcoin perpetuel : moyenne par tranche de 5 minutes des montants (en bitcoins) offerts a l'achat et a la vente a moins de 1 % et de 2 % du prix. Rien d'autre n'est garde. Ligne t = photos prises entre t et t + 5 minutes."""
import io, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
import lecture as L


def un_jour(c):
    d = pd.read_csv(io.BytesIO(c), usecols=["timestamp", "percentage", "depth"]); d = d[d["percentage"].isin([-2, -1, 1, 2]) & (d["depth"] > 0)]; t = pd.to_datetime(d["timestamp"], format="%Y-%m-%d %H:%M:%S").dt.floor("5min"); return d.assign(t=t).groupby(["t", "percentage"])["depth"].agg(["mean", "size"])


if __name__ == "__main__":
    f = f"{L.NEUF}/carnet_BTCUSDT.zip"
    with ProcessPoolExecutor(3) as ex: M = list(ex.map(un_jour, (c for _, c in L.membres(f)), chunksize=8))
    a = pd.concat(M); m = a["mean"].unstack(); n = a["size"].unstack(); g = pd.date_range("2023-01-01", L.FIN, freq="5min"); d = pd.DataFrame({"achat_1": m[-1.0], "achat_2": m[-2.0], "vente_1": m[1.0], "vente_2": m[2.0]}).reindex(g); d.to_pickle(L.P + "/crypto/donnees/panneau/carnet.pkl")
    print(d.shape, "absents %", (d.isna().groupby(d.index.year).mean() * 100).round(2).to_dict()); print("photos par tranche :", n[1.0].describe()[["min", "25%", "50%", "max"]].to_dict()); print(d.groupby(d.index.year).median().round(0).to_string())
