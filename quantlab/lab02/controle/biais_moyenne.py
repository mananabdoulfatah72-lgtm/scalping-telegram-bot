"""Demonstration sur un modele jouet, sans aucun vrai prix : la moyenne par jour est-elle juste quand une purge en entraine d'autres ?
Prix sans memoire (aucun effet). Une purge est plus probable quand le prix vient de continuer dans le sens de la purge precedente. Gain du retour mesure sur 4 heures.
A : moyenne des episodes du jour, puis moyenne des jours. B : chaque heure de purge compte une fois (total des gains / nombre d'heures de purge)."""
import numpy as np
rng = np.random.default_rng(20261228); J, R = 900, 400; a, b = [], []
for _ in range(R):
    x = rng.standard_normal((J, 30)); A, S, N = [], 0., 0
    c = np.concatenate([np.zeros((J, 1)), np.cumsum(x, axis=1)], axis=1); sens = np.zeros(J); derniere = np.full(J, -99); gains = [[] for _ in range(J)]; base = rng.random((J, 24)) < .04; suite = rng.random((J, 24)) < .5
    for h in range(1, 24):
        r = x[:, h - 1]; continue_ = (derniere >= 0) & (h - derniere >= 1) & (np.sign(r) == sens) & (np.abs(r) > 1) & suite[:, h]; e = base[:, h] | continue_
        for j in np.flatnonzero(e): s = np.sign(r[j]); gains[j].append(-s * (c[j, h + 4] - c[j, h]) / 2); sens[j] = s; derniere[j] = h
    A = [np.mean(g) for g in gains if g]; a.append(np.mean(A) / (np.std(A, ddof=1) / np.sqrt(len(A)))); s_, n_ = np.array([sum(g) for g in gains]), np.array([len(g) for g in gains]); m = s_.sum() / n_.sum(); b.append(m / (np.sqrt(((s_ - m * n_) ** 2).sum()) / n_.sum()))
for k, t in (("A moyenne par jour", np.array(a)), ("B par heure de purge", np.array(b))): print(f"{k} : t moyen {t.mean():+.2f} (devrait etre 0), ecart-type {t.std():.2f} (devrait etre 1), au-dessus de 2 : {100*(t>2).mean():.1f} %, en dessous de -2 : {100*(t<-2).mean():.1f} %")
