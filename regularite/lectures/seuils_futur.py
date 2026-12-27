"""Seuils des lectures du test futur : depense de l'erreur a la O'Brien-Fleming (Lan et DeMets), 5 % au total pour trois strategies suivies (1,67 % chacune), lectures a 60, 125, 250 et 500 seances. Mathematique pure : aucun prix."""
import chemins
import json, os
import numpy as np
from scipy.stats import norm, multivariate_normal
from scipy.optimize import brentq
N = np.array([60, 125, 250, 500]); t = N / N[-1]; A = .05 / 3; dep = 2 * (1 - norm.cdf(norm.ppf(1 - A / 2) / np.sqrt(t))); rng = np.random.default_rng(3); M = 3_000_000
W = np.cumsum(rng.standard_normal((M, 4)) * np.sqrt(np.diff(np.r_[0, t])), 1); Z = W / np.sqrt(t); C = np.sqrt(np.minimum.outer(t, t) / np.maximum.outer(t, t)); c = []
for k in range(4):          # calcul exact par loi normale multivariee ; la simulation sert de controle
    if k == 0: c.append(norm.ppf(1 - dep[0])); continue
    f = lambda x: 1 - multivariate_normal(np.zeros(k + 1), C[:k + 1, :k + 1], abseps=1e-9, releps=1e-9).cdf(np.r_[c, x]) - dep[k]; c.append(brentq(f, 1.0, 9.0, xtol=1e-4))
c = np.array(c); print("depense", dep.round(6), "seuils t", c.round(2), "| controle par simulation", [round(float((Z[:, :k + 1] >= c[:k + 1]).any(1).mean()), 5) for k in range(4)])
e = 1 / 252 ** .5 * np.sqrt(N) + norm.ppf(.05); print("ligne d'echec t (Sharpe 1, 5 %)", e.round(2), "$ a 250 $ par seance", (e * 250 * np.sqrt(N)).round()); R = {}
for S in (-.5, 0, .5, .7, 1, 1.06, 1.26, 1.43, 1.5, 2, 2.5, 3):
    z = Z[:1_000_000] + S / 252 ** .5 * np.sqrt(N); ok = z >= c; ko = z < e; p = np.where(ok.any(1), ok.argmax(1), 9); q = np.where(ko.any(1), ko.argmax(1), 9); R[S] = dict(confirmee=[float(((p <= k) & (p < q)).mean()) for k in range(4)], abandonnee=[float(((q <= k) & (q < p)).mean()) for k in range(4)]); print("Sharpe", S, {u: [round(x, 3) for x in v] for u, v in R[S].items()})
json.dump(dict(seances=N.tolist(), seuils=c.tolist(), echec=e.tolist(), puissance=R), open(os.environ["REG"] + "/resultats/seuils_futur.json", "w"), indent=1)
