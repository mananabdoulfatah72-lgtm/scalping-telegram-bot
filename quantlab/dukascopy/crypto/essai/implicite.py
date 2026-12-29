"""Volatilite implicite du bitcoin et de l'ether (indice BVOL de Binance, une valeur par seconde) : derniere valeur de chaque tranche de 5 minutes, donc connue a la fin de la tranche. En % par an. usage : implicite.py BTC|ETH"""
import io, json, os, sys
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
import lecture as L


def un_jour(c): d = pd.read_csv(io.BytesIO(c), usecols=["calc_time", "index_value"]); t = pd.to_datetime(d["calc_time"], unit="us" if d["calc_time"].iloc[0] > 1e14 else "ms"); return pd.Series(d["index_value"].to_numpy(float), index=t).sort_index().resample("5min").last()


if __name__ == "__main__":
    s, = sys.argv[1:]
    with ProcessPoolExecutor(2) as ex: M = list(ex.map(un_jour, (c for _, c in L.membres(f"{L.NEUF}/volatilite_{s}.zip")), chunksize=8))
    d = pd.concat(M); d = d[~d.index.duplicated()].sort_index(); d = d.where(d > 0); g = pd.date_range("2023-06-20", L.FIN, freq="5min"); r = d.reindex(g); r.to_pickle(f"{L.P}/crypto/donnees/panneau/implicite_{s}.pkl"); print(s, len(r), "absentes %", round(float(r.isna().mean()) * 100, 2), "par an", (r.isna().groupby(r.index.year).mean() * 100).round(2).to_dict(), "quantiles", r.quantile([0, .01, .5, .99, 1]).round(1).to_dict())
