"""Regimes connus la veille au soir : VIX, tendance de 200 seances, jour de decision de la Fed. Sert aux decoupages du rapport et a la classe de volatilite du hasard. Aucun gain."""
import os, numpy as np, pandas as pd


def vix_veille(J):
    """Cloture du VIX du dernier jour cote strictement avant chaque seance."""
    v = pd.read_csv(os.environ["ALPHA_CACHE"] + "/vix-daily.csv"); c = {x.lower(): x for x in v.columns}; vj = pd.to_datetime(v[c["date"]]).dt.strftime("%Y-%m-%d").to_numpy(); vc = v[c["close"]].to_numpy(float); assert (np.sort(vj) == vj).all()
    i = np.searchsorted(vj, J) - 1; e = np.array(J, "datetime64[D]") - np.array(vj[i], "datetime64[D]"); assert (vj[i] < J).all() and np.isfinite(vc[i]).all() and e.astype(int).max() <= 6, "VIX trop ancien"; return vc[i]


def niveau_chaine(o, c, contrat, complete):
    """Niveau de 16 h d'un placement sur le contrat du moment. Au changement de contrat, seule la variation de la seance compte : l'ecart de prix entre deux contrats n'entre pas. Vide si la seance est incomplete."""
    k = np.flatnonzero(complete); f = c[k, 389]; a = np.r_[o[k[0], 0], f[:-1]]; q = np.r_[False, contrat[k][1:] == contrat[k][:-1]]; n = np.full(len(complete), np.nan); n[k] = np.exp(np.cumsum(np.log(f / np.where(q, a, o[k, 0])))); return n


def au_dessus_200(niveau):
    """Vrai si le dernier niveau connu avant la seance depasse la moyenne des 200 derniers. La seance elle-meme n'entre jamais dans le calcul."""
    s = pd.Series(niveau).ffill(); m = s.rolling(200).mean(); h = (s > m).astype(float).where(m.notna()).shift(1); return h.to_numpy()
