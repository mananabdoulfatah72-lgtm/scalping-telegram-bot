"""Les deux voies donnent les memes tableaux mensuels : memes bougies inventees, une fois en fichiers du depot, une fois en CSV exportes."""
import datetime as dt, lzma, os, subprocess, sys, tempfile
import numpy as np
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(ICI), "donnees")); import duka
D = tempfile.mkdtemp(dir=ICI + "/essais"); duka.BRUT = D + "/brut"; rng = np.random.default_rng(3); L = {c: [] for c in duka.COTES}
for i in range(12):
    j = dt.date(2021, 1, 25) + dt.timedelta(days=i)
    if j.weekday() == 5: continue
    p = 28000 + np.cumsum(rng.integers(-9, 10, 1440))
    for c in duka.COTES:
        x = np.empty(1440, duka.ENR); x["s"], x["o"], x["c"], x["b"], x["h"] = np.arange(1440) * 60, p, p + 3, p - 5, p + 8; x["v"] = np.where(rng.random(1440) < .1, 0, rng.uniform(.1, 5, 1440)); os.makedirs(f"{D}/brut/2021", exist_ok=True); open(f"{D}/brut/2021/{j}_{c}.bi5", "wb").write(lzma.compress(x.tobytes(), format=lzma.FORMAT_ALONE)); L[c].append((j, x))
for c in duka.COTES:
    for a, b in ((0, 6), (5, 12)):                     # deux fichiers qui se recouvrent d'un jour
        os.makedirs(D + "/csv", exist_ok=True)
        with open(f"{D}/csv/GAS.CMDUSD_Candlestick_1_M_{c}_{a}.csv", "w") as f:
            f.write("Gmt time,Open,High,Low,Close,Volume\n")
            for j, x in L[c][a:b]:
                for r in x: f.write(f"{j:%d.%m.%Y} {r['s'] // 3600:02d}:{r['s'] // 60 % 60:02d}:00.000,{r['o'] / 1e4},{r['h'] / 1e4},{r['b'] / 1e4},{r['c'] / 1e4},{float(r['v']):.6f}\n")
r = subprocess.run([sys.executable, ICI + "/lire_export.py", D + "/csv", D + "/mois"], capture_output=True, text=True); print(r.stdout, r.stderr); ok = r.returncode == 0
for m in ("2021-01", "2021-02"): y = duka.mois(m); z = np.load(f"{D}/mois/{m}.npz"); ok &= np.array_equal(z["t"], y[:, 0].astype(np.int64)) and np.allclose(z["x"], y[:, 1:].astype(np.float32), atol=2e-6)
q = open(f"{D}/csv/GAS.CMDUSD_Candlestick_1_M_BID_0.csv").read(); open(f"{D}/csv/GAS.CMDUSD_Candlestick_1_M_BID_0.csv", "w").write(q.replace("Gmt time", "Local time")); r = subprocess.run([sys.executable, ICI + "/lire_export.py", D + "/csv", D + "/mois"], capture_output=True, text=True); ok &= r.returncode != 0 and "en-tete inconnu" in r.stderr; print("REUSSI" if ok else "RATE"); sys.exit(not ok)
