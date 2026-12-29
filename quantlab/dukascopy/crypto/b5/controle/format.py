"""Controle du lecteur sur un fichier invente au format Dukascopy : on ecrit des bougies connues, on les relit."""
import sys, os, lzma, tempfile, datetime as dt, numpy as np
sys.path.insert(0, os.environ["P"] + "/crypto/b5/donnees"); import duka as D
r = np.random.default_rng(1); n = 1440; o = np.cumsum(r.integers(-9, 10, n)) + 28000; c = o + r.integers(-9, 10, n); h = np.maximum(o, c) + r.integers(0, 5, n); b = np.minimum(o, c) - r.integers(0, 5, n); v = np.where(np.arange(n) // 60 == 21, 0, r.random(n) + .1); D.BRUT = tempfile.mkdtemp(dir=os.environ["P"] + "/crypto/b5/controle"); os.makedirs(D.BRUT + "/2019")
for cote, e in (("BID", 0), ("ASK", 30)):
    x = np.zeros(n, D.ENR); x["s"], x["o"], x["c"], x["b"], x["h"], x["v"] = np.arange(n) * 60, o + e, c + e, b + e, h + e, v
    with open(f"{D.BRUT}/2019/2019-01-15_{cote}.bi5", "wb") as g: g.write(lzma.compress(x.tobytes(), format=lzma.FORMAT_ALONE))
x = D.mois("2019-01"); k = np.arange(n)[v > 0]; assert len(x) == 1380 and (x[:, 0] == (dt.date(2019, 1, 15) - dt.date(1970, 1, 1)).days * 1440 + k).all(); assert np.allclose(x[:, 1], o[k] / 1e4) and np.allclose(x[:, 5], (o[k] + 30) / 1e4) and np.allclose(x[:, 2], h[k] / 1e4) and np.allclose(x[:, 3], b[k] / 1e4) and np.allclose(x[:, 8], (c[k] + 30) / 1e4)
assert D.adresse(dt.date(2019, 1, 15), "BID").endswith("/GASCMDUSD/2019/00/15/BID_candles_min_1.bi5"); print("format : le lecteur rend exactement les bougies ecrites (1 380 minutes cotees sur 1 440), mois compte a partir de 00")
