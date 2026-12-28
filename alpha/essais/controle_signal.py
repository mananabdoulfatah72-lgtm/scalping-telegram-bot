"""Le signal reconstruit a-t-il la forme publiee (tableaux C.1 et C.2) ? Periode des auteurs seulement, aucun rendement du lendemain."""
import os, io, gzip, subprocess, numpy as np, pandas as pd, signal6040 as S
FIN = "2023-03-17"; b = subprocess.run(["git", "-C", os.environ["DEPOT"], "show", "origin/main:tendance/donnees/prix.csv.gz"], capture_output=True, check=True).stdout
d = pd.read_csv(io.BytesIO(gzip.decompress(b))); d = d[d.date <= FIN]; A = d.pivot(index="date", columns="ticker", values="adjclose"); C = d.pivot(index="date", columns="ticker", values="close")
print("publie : seuil ecart-type 0,504 % (0,08/racine 252), AR1 0,61, asymetrie -0,98, aplatissement 2,69 | calendrier 1,008 %, 0,91, -1,43, 6,27 | correlation 0,605 | 16 retours par an (mediane)")
def forme(nom, rs, rb, J):
    m = pd.Series([j[:7] for j in J]); der = (m != m.shift(-1)).to_numpy()
    for rep in ("lendemain", "soir"):
        T = S.signal_seuil(rs, rb, rep); K = S.signal_calendrier(rs, rb, der, rep); f = lambda x: (round(100 * x.std(ddof=1), 3), round(pd.Series(x).autocorr(), 2), round(float(pd.Series(x).skew()), 2), round(float(pd.Series(x).kurt()), 2))
        print(f"{nom:34s} {rep:10s} {len(J)} seances {J[0]} - {J[-1]} | seuil {f(T)} | calendrier {f(K)} | correlation {np.corrcoef(T, K)[0, 1]:.3f}")
x = A[["SPY", "IEF"]].dropna().pct_change().dropna(); forme("SPY et IEF, dividendes compris", x.SPY.to_numpy(), x.IEF.to_numpy(), list(x.index))
x = C[["ES=F", "ZN=F"]].dropna().pct_change().dropna(); forme("ES et ZN continus de Yahoo", x["ES=F"].to_numpy(), x["ZN=F"].to_numpy(), list(x.index))
y = pd.DataFrame({"SPY": A["SPY"], "TNX": C["^TNX"]}).dropna(); r = y.TNX / 100; dy = r.diff(); D = (1 - (1 + r / 2) ** -20) / r; rb = (r.shift(1) / 252 - D.shift(1) * dy + .5 * 80 * dy ** 2).iloc[1:]; rs = y.SPY.pct_change().iloc[1:]; forme("SPY et taux a 10 ans", rs.to_numpy(), rb.to_numpy(), list(y.index[1:]))
