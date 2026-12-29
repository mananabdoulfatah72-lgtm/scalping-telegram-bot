"""Voie gratuite : fichiers CSV exportes a la main depuis la page officielle de Dukascopy (GAS.CMD/USD, bougies d'une minute, heure GMT, une serie BID et une serie ASK). Produit les memes tableaux mensuels que « duka.py lire ».
Les fichiers d'origine ne sont jamais modifies. Un en-tete inconnu, une autre heure que GMT/UTC, un prix incoherent ou deux fichiers qui se contredisent arretent le programme.
usage : lire_export.py DOSSIER_DES_CSV DOSSIER_DE_SORTIE"""
import glob, os, sys
import numpy as np, pandas as pd

HEURES = {"gmt time": "%d.%m.%Y %H:%M:%S.%f", "time (utc)": "%Y.%m.%d %H:%M:%S"}          # page web ; plateforme JForex


def lire(f):
    d = pd.read_csv(f); d.columns = [c.strip().lower() for c in d.columns]; h = d.columns[0]; assert h in HEURES and list(d.columns[1:]) == ["open", "high", "low", "close", "volume"], f"{f} : en-tete inconnu {list(d.columns)} ; il faut l'heure GMT"
    t = pd.to_datetime(d[h], format=HEURES[h]).to_numpy().astype("datetime64[s]").astype(np.int64); assert (t % 60 == 0).all() and (np.diff(t) > 0).all(), f"{f} : ce ne sont pas des bougies d'une minute dans l'ordre"
    x = d[["open", "high", "low", "close", "volume"]].to_numpy(float); assert np.isfinite(x).all() and (x[:, :4] > 0).all() and (x[:, 2] <= np.minimum(x[:, 0], x[:, 3])).all() and (x[:, 1] >= np.maximum(x[:, 0], x[:, 3])).all(), f"{f} : prix incoherents"; return t // 60, x


def cote(dossier, nom):
    """Toutes les minutes cotees d'une cote ; les minutes sans cotation (volume nul) sont retirees ; deux fichiers qui se recouvrent doivent etre d'accord."""
    F = [f for f in sorted(glob.glob(os.path.join(dossier, "**", "*.csv"), recursive=True)) if nom in os.path.basename(f).upper()]; assert F, f"aucun fichier {nom} dans {dossier} : le nom doit contenir {nom}"; T, X = map(np.concatenate, zip(*map(lire, F))); o = np.argsort(T, kind="stable"); T, X = T[o], X[o]; d = np.flatnonzero(np.diff(T) == 0); assert np.array_equal(X[d], X[d + 1]), "deux fichiers donnent des prix differents pour la meme minute"; g = np.r_[True, np.diff(T) > 0] & (X[:, 4] > 0); return T[g], X[g], len(F)


if __name__ == "__main__":
    entree, sortie = sys.argv[1:]; (ta, a, na), (tv, v, nv) = cote(entree, "BID"), cote(entree, "ASK"); t, i, k = np.intersect1d(ta, tv, return_indices=True); x = np.column_stack([a[i][:, :4], v[k][:, :4], a[i][:, 4], v[k][:, 4]]); m = (t * 60).astype("datetime64[s]").astype("datetime64[M]").astype(str); os.makedirs(sortie, exist_ok=True)
    for q in np.unique(m): z = m == q; np.savez_compressed(os.path.join(sortie, q + ".npz"), t=t[z].astype(np.int64), x=x[z].astype(np.float32)); print(q, int(z.sum()), "minutes cotees")
    print(na, "fichiers BID,", nv, "fichiers ASK ;", len(ta) - len(t), "minutes sans prix vendeur,", len(tv) - len(t), "sans prix acheteur, retirees")
