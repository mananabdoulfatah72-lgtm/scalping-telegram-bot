"""LAB-02, fichiers inventes pour les lectures descriptives : fonds QQQ et SPY en 5 minutes, futures NQ, ES et BTC a l'heure (heure de New York). Le BTC a l'heure suit le bitcoin invente, avec un petit bruit."""
import gzip, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import calendrier as K, compte_seances as N, lecture as L
dossier, graine = sys.argv[1], int(sys.argv[2]); rng = np.random.default_rng([graine, 999]); os.makedirs(dossier + "/etf5", exist_ok=True); os.makedirs(dossier + "/heure", exist_ok=True); J = K.seances_pleines("2020-11-01", "2026-12-24")
def ecrire(f, t, o):
    with gzip.open(f, "wt") as g: pd.DataFrame(dict(t=t.strftime("%Y-%m-%d %H:%M"), o=np.round(o, 4))).to_csv(g, index=False)
b5 = pd.DatetimeIndex([j + pd.Timedelta(minutes=570 + 5 * k) for j in J for k in range(78)]); h = pd.date_range("2024-05-30", "2026-10-21 15:00", freq="h"); l = N.new_york(h); ouvert = (l.hour != 17) & ~((l.day_of_week == 5) | ((l.day_of_week == 4) & (l.hour > 17)) | ((l.day_of_week == 6) & (l.hour < 18))); u = ~l.duplicated(keep=False)
for m in ("QQQ", "SPY"): ecrire(f"{dossier}/etf5/{m}.csv.gz", b5, 400 * np.exp(np.cumsum(rng.standard_normal(len(b5)) * 1.1e-3)))
for m in ("NQ", "ES"): ecrire(f"{dossier}/heure/{m}.csv.gz", l[ouvert & u], 20000 * np.exp(np.cumsum(rng.standard_normal(len(h)) * 3e-3))[ouvert & u])
o = L.bougies(dossier + "/brut", "comptant", "BTCUSDT")["ouverture"].reindex(h).to_numpy(); ecrire(f"{dossier}/heure/BTC.csv.gz", l[ouvert & u], (o * np.exp(rng.standard_normal(len(h)) * 3e-4))[ouvert & u]); print("fichiers d'indices inventes")
