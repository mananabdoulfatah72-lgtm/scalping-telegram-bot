"""Batterie 5 : cours du gaz jour et nuit, minute par minute, acheteur et vendeur. Aucun signal n'est lu ici.
Fichiers mensuels `duka/mois/AAAA-MM.npz` : t = minute UTC depuis 1970 ; x = [acheteur ouverture, haut, bas, cloture, vendeur ouverture, haut, bas, cloture, volumes]. Seules les minutes ou les deux cotes sont cotees y figurent."""
import glob, os
import numpy as np

COL = dict(ao=0, ah=1, ab=2, vo=4, vh=5, vb=6)             # a = acheteur (prix auquel on vend), v = vendeur (prix auquel on achete)


class Cours:
    def __init__(self, t, x):
        """Grille reguliere des minutes ; `suivante[i]` = premiere minute cotee a partir de i."""
        assert (np.diff(t) > 0).all(); self.t0 = int(t[0]); n = int(t[-1]) - self.t0 + 2; i = (t - self.t0).astype(np.int64); c = np.zeros(n, bool); c[i] = True
        for k, q in COL.items():
            y = np.full(n, np.nan); y[i] = x[:, q]; setattr(self, k, y)
        self.milieu, self.haut, self.bas = (self.ao + self.vo) / 2, (self.ah + self.vh) / 2, (self.ab + self.vb) / 2; p = np.where(c, np.arange(n), n - 1); self.suivante = np.minimum.accumulate(p[::-1])[::-1]; self.n = n

    def indice(self, m, tolerance):
        """Rang de la premiere minute cotee dans [m, m + tolerance] ; -1 si rien n'est cote ou si m est absent."""
        m = np.asarray(m, float); bon = np.isfinite(m); i = np.where(bon, m, self.t0).astype(np.int64) - self.t0; bon &= (i >= 0) & (i < self.n - 1); s = self.suivante[np.clip(i, 0, self.n - 1)]; return np.where(bon & (s < self.n - 1) & (s - i <= tolerance), s, -1)

    def prix(self, i, quoi="milieu"): return np.where(i >= 0, getattr(self, quoi)[np.maximum(i, 0)], np.nan)


def lire(dossier, coupe):
    """Tous les mois jusqu'a `coupe` ; les suivants ne sont pas ouverts."""
    T, X = [], []
    for f in sorted(glob.glob(dossier + "/*.npz")):
        if os.path.basename(f)[:7] <= str(coupe)[:7]:
            with np.load(f, allow_pickle=False) as z: T.append(z["t"]); X.append(z["x"])
    return Cours(np.concatenate(T), np.concatenate(X).astype(float))
