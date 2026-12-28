"""Bruit de la mesure principale (gain moyen par heure de purge), sur 2020 - novembre 2021 : une periode que le test n'utilise pas, prix au comptant de 29 cryptomonnaies. Seules des dispersions sont affichees, aucune moyenne.
Les positions ouvertes n'existent pas pour cette periode : une « purge » y est un choc tire au sort, de facon groupee par heure pour ressembler aux vraies purges (nombre de cryptomonnaies par heure)."""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
P = os.environ["P"]; sys.path.insert(0, P + "/lab02/essai"); import gains as G, lecture as L, mesures as M
Q = json.load(open(P + "/lab02/essai/parametres.json")); D = P + "/lab02/bruit/brut"; U = sorted(f[9:-4] for f in os.listdir(D))


def une(s): b = L.bougies(D, "comptant", s); h = pd.date_range(b.index[0].ceil("h"), b.index[-1].floor("h"), freq="h"); g = G.grille(b, h, (10,)); r = np.log(g["c"]).diff(); s1 = r.shift(1).rolling(720, min_periods=480).std(); return s, pd.DataFrame(dict(z=r / s1, y=G.mouvement(g, Q) / G.volatilite(g, Q)))


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: T = dict(ex.map(une, U))
    z, y = pd.DataFrame({k: v.z for k, v in T.items()}), pd.DataFrame({k: v.y for k, v in T.items()}); debut = "2020-10-01"; z, y = z[z.index >= debut], y[y.index >= debut]; J = pd.date_range(z.index[0].floor("D"), z.index[-1].floor("D"), freq="D"); print("cryptomonnaies presentes en moyenne :", round(z.notna().sum(axis=1).mean(), 1), "| jours", len(J)); A, B = float(sys.argv[1]), float(sys.argv[2]); rng = np.random.default_rng(3); L_ = []; jours = []
    for essai in range(int(sys.argv[3])):
        u = rng.beta(A, B, len(z)); choc = (z.abs() >= 2) & y.notna(); p = choc.to_numpy() & (rng.random(z.shape) < u[:, None]); dernier = np.full(z.shape[1], -99); E = []
        for i in np.flatnonzero(p.any(axis=1)):
            for c in np.flatnonzero(p[i] & (i - dernier >= 4)): E.append((i, c)); dernier[c] = i
        i, c = np.array(E).T; v = -np.sign(z.to_numpy()[i, c]) * y.to_numpy()[i, c]; h = z.index[i]; S, N = M.journal(h, v, J); m, a, b, t = M.estimer(S, N, Q); e = S - m * N; L_.append(dict(episodes=len(v), heures=int(N.sum()), jours=int((N > 0).sum()), par_heure=len(v) / N.sum(), seules=float((pd.Series(h).value_counts() == 1).mean()), ecart_simple=float(abs(m / a)), ecart_nw=float(abs(m / b)), par_heure_sd=float(pd.Series(v).groupby(h).mean().std()))); jours.append(np.c_[e, N])
    d = pd.DataFrame(L_); print(d.mean().round(3).to_dict()); r = d.mean()
    for nom, T_, H in (("decouverte", 880, 2228), ("validation", 909, 2276)): k = np.sqrt(len(J) / T_); print(nom, "erreur type attendue, en mouvement habituel : a structure egale", round(r.ecart_simple * k, 4), "| ramenee au nombre d'heures", round(r.ecart_simple * np.sqrt(r.heures / H), 4), "| avec influence des jours voisins", round(r.ecart_nw * np.sqrt(r.heures / H), 4))
    np.save(P + "/lab02/puissance/jours_bruit.npy", np.array(jours)); json.dump(dict(r), open(P + "/lab02/puissance/bruit_heures.json", "w"), indent=1)
