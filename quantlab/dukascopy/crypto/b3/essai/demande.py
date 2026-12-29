"""Batterie 3 : demande de gaz prevue. Lit les previsions d'ensemble (temperature a 2 m, degres Celsius) et rend, pour chaque seance, la revision de la nuit. Aucun prix n'est lu ici.
Tableau `moyenne` : [seance, passe, jour, ville] ; passe 0 = prevision de 12 h UTC du jour de Bourse precedent, passe 1 = prevision de 0 h UTC de la seance ; jour k = temperature a 0 h UTC, k jours apres la date de la seance."""
import glob, os
import numpy as np, pandas as pd


def lire(dossier, villes, coupe, p):
    """Previsions de toutes les seances jusqu'a `coupe` comprise ; les mois suivants ne sont pas ouverts. Une prevision mise en ligne apres l'heure d'entree de la seance est absente : personne ne pouvait la lire. L'heure de mise en ligne n'est connue que depuis `heures_connues_depuis` (avant, l'archive a ete versee en bloc)."""
    v = pd.read_csv(villes); J, T, H = [], [], []
    for f in sorted(glob.glob(dossier + "/*.npz")):
        if os.path.basename(f)[:7] <= str(coupe)[:7]:
            with np.load(f, allow_pickle=False) as z: J.append(z["jours"]); T.append(z["moyenne"].astype(float)); H.append(z["depot"])
    j = pd.DatetimeIndex(np.concatenate(J)); T = np.concatenate(T); h, m = map(int, p["heure_limite"].split(":")); limite = (j + pd.Timedelta(hours=h, minutes=m)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None); depot = pd.to_datetime(np.concatenate(H).ravel(), format="%a, %d %b %Y %H:%M:%S GMT").to_numpy().reshape(-1, 2)
    T[(depot > limite.to_numpy()[:, None]) & (j >= pd.Timestamp(p["heures_connues_depuis"])).reshape(-1, 1)] = np.nan; assert j.is_monotonic_increasing and j.is_unique and T.shape[1:] == (2, 12, len(v)); k = j <= pd.Timestamp(coupe); return j[k], T[k], v.millions.to_numpy(float)


def degres_jours(T, poids, p):
    """Ecart a 65 degres Fahrenheit, moyenne des villes ponderee par la population : [seance, passe, jour]."""
    return (np.abs(T * 9 / 5 + 32 - p["reference_fahrenheit"]) * poids).sum(-1) / poids.sum()


def revision(T, poids, p, jours=None):
    """Demande prevue par la passe de la nuit moins demande prevue par la passe de la veille, sur les memes jours, en degres-jours. Absente si moins de `jours_minimum` jours sur 12 sont presents dans les deux passes."""
    n = jours or p["jours"]; d = degres_jours(T, poids, p)[:, :, :n]; ok = np.isfinite(d).all(axis=1); r = np.where(ok, d[:, 1] - d[:, 0], 0.).sum(axis=1); return np.where(ok.sum(axis=1) >= p["jours_minimum"] * n / p["jours"], r, np.nan)


def ecart(x, p, memoire=None):
    """Revision du jour, moins la moyenne des revisions precedentes, en ecarts-types (n - 1) de ces memes revisions. Le jour lui-meme n'y entre pas."""
    m = memoire or p["memoire"]; r = pd.Series(x).shift(1).rolling(m, min_periods=int(np.ceil(p["part_minimale"] * m))); return ((x - r.mean()) / r.std(ddof=1)).to_numpy()
