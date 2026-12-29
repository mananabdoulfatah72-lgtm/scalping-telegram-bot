"""Batterie 5 : signaux meteo de la nuit et heure a laquelle chacun devient lisible. Aucun prix n'est lu ici.
Fichiers mensuels `meteo/AAAA-MM.npz` : moyenne[seance D, passe, jour k = 1..12, ville] (degres Celsius, a 0 h UTC de D + k) pour les passes de 12 h et 18 h UTC du jour calendaire precedent, 0 h et 6 h UTC de D ; heures[seance, passe] : minute UTC de mise en ligne du 12e jour, -1 si inconnue ; heures9 : la meme pour le 9e jour."""
import glob, os
import numpy as np, pandas as pd

PASSES = (-12, -6, 0, 6)                                   # heures UTC comptees depuis 0 h UTC de la seance
SIGNAUX = {"18h": (0, 1, 12), "0h": (1, 2, 12), "6h": (2, 3, 12), "18h+0h": (0, 2, 12), "18h+0h+6h": (0, 3, 12), "18h, 9 jours": (0, 1, 9), "0h, 9 jours": (1, 2, 9), "6h, 9 jours": (2, 3, 9)}   # nom -> (passe de reference, passe nouvelle, nombre de jours prevus lus)
LUS = (12, 9)                                              # derniere dimension du tableau des heures : heure du 12e jour, heure du 9e jour


def lire(dossier, villes, coupe):
    """Previsions de toutes les seances jusqu'a `coupe` comprise ; les mois suivants ne sont pas ouverts."""
    J, T, H = [], [], []
    for f in sorted(glob.glob(dossier + "/*.npz")):
        if os.path.basename(f)[:7] <= str(coupe)[:7]:
            with np.load(f, allow_pickle=False) as z: J.append(z["jours"]); T.append(z["moyenne"].astype(float)); H.append(np.stack([z["heures"], z["heures9"]], -1))
    j = pd.DatetimeIndex(np.concatenate(J)); T, H = np.concatenate(T), np.concatenate(H); v = pd.read_csv(villes); assert j.is_monotonic_increasing and j.is_unique and T.shape[1:] == (4, 12, len(v)); k = j <= pd.Timestamp(coupe); return j[k], T[k], H[k], v.millions.to_numpy(float)


def mise_en_ligne(j, H, p):
    """Minute UTC ou chaque passe est lisible, jusqu'au 12e et jusqu'au 9e jour : [seance, passe, 2]. Inconnue (archive versee en bloc) : heure prudente fixe. Plus tard que `retard_maximal` : absente (nan), personne ne pouvait compter dessus."""
    debut = (j.to_numpy().astype("datetime64[m]").astype(np.int64)[:, None] + 60 * np.array(PASSES))[:, :, None]; h = np.where(H < 0, debut + np.array([p["minutes_si_inconnue"][str(n)] for n in LUS]), H).astype(float); return np.where(h - debut > p["retard_maximal_minutes"], np.nan, h)


def demande(T, w, p):
    """Ecart a 65 degres Fahrenheit, moyenne des villes ponderee par la population : [seance, passe, jour]."""
    return (np.abs(T * 9 / 5 + 32 - p["reference_fahrenheit"]) * w).sum(-1) / w.sum()


def revision(d, a, b, p, jours):
    """Somme, sur les jours prevus presents dans les deux passes, de (demande selon la passe b - demande selon la passe a). Absente s'il manque plus d'un tiers des jours."""
    x = (d[:, b] - d[:, a])[:, :jours]; ok = np.isfinite(x); return np.where(3 * ok.sum(1) >= 2 * jours, np.where(ok, x, 0.).sum(1), np.nan)


def ecart(x, p, memoire):
    """Revision du jour moins la moyenne des revisions precedentes, en ecarts-types (n - 1) de ces memes revisions."""
    r = pd.Series(x).shift(1).rolling(memoire, min_periods=int(np.ceil(p["part_minimale"] * memoire))); return ((x - r.mean()) / r.std(ddof=1)).to_numpy()


def signaux(j, T, H, w, p, memoire=None, jours=None):
    """Pour chaque signal : z par seance, minute UTC ou il est connu, et les revisions qui le composent (pour savoir si elles vont dans le meme sens). La passe de reference doit etre complete avant la nouvelle ; pour les revisions qui composent un signal, meme regle a chaque etape. `jours` : regle voisine, nombre de jours additionnes a la place de 12 et de 9."""
    d, h = demande(T, w, p), mise_en_ligne(j, H, p); R = {}
    for nom, (a, b, lus) in SIGNAUX.items():
        n = jours[str(lus)] if jours else lus; x = revision(d, a, b, p, n); ref, nouv = h[:, a, 0], h[:, b, LUS.index(lus)]; connu = np.where(np.isfinite(ref) & (ref < nouv), nouv, np.nan); x = np.where(np.isfinite(connu), x, np.nan); R[nom] = dict(revision=x, z=ecart(x, p, memoire or p["memoire"]), connu=connu, morceaux=np.column_stack([np.where(h[:, q, 0] < h[:, q + 1, LUS.index(lus) if q + 1 == b else 0], revision(d, q, q + 1, p, n), np.nan) for q in range(a, b)]))
    return R
