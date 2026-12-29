"""Le futur ne doit rien changer : pour des seances tirees au hasard, tout ce qui suit la minute d'entree (cours) et la passe utilisee (meteo) est remplace par n'importe quoi ; position, minute d'entree, frais et mouvement habituel doivent rester identiques."""
import sys, numpy as np, monde as K, nuit as X, cours as C
rng = np.random.default_rng(int(sys.argv[1])); P = K.P; m = K.meteo(rng); c = K.cours(rng, m); D = X.charger(P, "decouverte", meteo=lambda z: m, cours=lambda z: c); N, V = X.Nuit(D, P), X.variantes(P); J = [N.jouer(v) for v in V]; t = c.t0 + np.flatnonzero(np.isfinite(c.ao)); x = np.column_stack([getattr(c, q)[t - c.t0] for q in ("ao", "ah", "ab")] + [np.ones(len(t))] + [getattr(c, q)[t - c.t0] for q in ("vo", "vh", "vb")] + [np.ones((len(t), 3))]); f = 0; vus = 0
for i in rng.choice(np.flatnonzero(D["pleine"])[100:], int(sys.argv[2]), replace=False):
    for s in X.W.SIGNAUX:
        q = X.W.SIGNAUX[s][1]; e = N.E0[s][i]
        if not np.isfinite(e): continue
        for famille in ("deux sens", "après confirmation", "passes d'accord", "sur correction", "publication partielle"):
            L = [n for n, v in enumerate(V) if v["signal"] == s and v["famille"] == famille and v["delai"] == 0]
            if not L: continue
            coupure = e if famille != "sur correction" else None; ent = [J[n]["entree"][i] for n in L]
            if famille == "sur correction": coupure = (max(ent) + c.t0) if max(ent) >= 0 else e
            y = x.copy(); y[t > coupure] *= rng.uniform(.5, 2, ((t > coupure).sum(), 1)); T, H = m[1].copy(), m[2].copy(); T[i, q + 1:] += rng.normal(0, 9, T[i, q + 1:].shape); T[i, q, X.W.SIGNAUX[s][2]:] += 9; T[i + 1:] += rng.normal(0, 9, T[i + 1:].shape); H[i, q + 1:] += 777; H[i + 1:] += 333
            D2 = X.charger(P, "decouverte", meteo=lambda z: (m[0], T, H, m[3]), cours=lambda z: C.Cours(t, y)); N2 = X.Nuit(D2, P)
            assert abs(N2.S[s]["z"][i] - N.S[s]["z"][i]) < 1e-12 or not np.isfinite(N.S[s]["z"][i])
            for n in L:
                g, h = J[n], N2.jouer(V[n]); vus += 1
                if g["entree"][i] >= 0 and h["entree"][i] >= 0: f += not (g["position"][i] == h["position"][i] and g["entree"][i] == h["entree"][i] and abs(g["u"][i] - h["u"][i]) < 1e-12 and abs(g["cout"][i] - h["cout"][i]) < 1e-12)
                else: f += famille != "sur correction" and (g["position"][i] != 0) and h["entree"][i] >= 0
print("decisions comparees :", vus, "| differentes :", f)
