"""LAB-02, gains. Tout ce qui lit un prix posterieur a l'heure de decision H est dans ce fichier et dans compte.py, nulle part ailleurs. Prix au comptant, mouvements en logarithme."""
import numpy as np
import pandas as pd


def grille(b, index, attentes):
    """Bougies de 5 minutes ramenees aux heures pleines : `c`, dernier prix connu a H ; `o<m>`, premier prix de la bougie qui commence a H + m minutes."""
    c = b["cloture"].copy(); c.index = c.index + pd.Timedelta(minutes=5); out = dict(c=c.reindex(index))
    for m in attentes: out[f"o{m}"] = pd.Series(b["ouverture"].reindex(index + pd.Timedelta(minutes=m)).to_numpy(), index=index)
    return pd.DataFrame(out, index=index)


def volatilite(C, P):
    """Ecart-type des mouvements de meme duree que le trade (d'heure pleine en heure pleine), sur les 720 mouvements termines au plus tard une heure avant H. Passe seulement."""
    S, d = P["signal"], P["trade"]["duree_heures"]; return np.log(C["c"]).diff(d).shift(1).rolling(S["volatilite_heures"], min_periods=S["volatilite_minimum"]).std(ddof=1)


def mouvement(C, P):
    """Mouvement entre l'entree (H + attente) et la sortie (H + attente + duree), pour CHAQUE heure H. Absent si l'un des deux prix manque."""
    o = np.log(C[f"o{P['trade']['attente_minutes']}"]); return o.shift(-P["trade"]["duree_heures"]) - o


def episodes(symbole, r, purges, ordinaires, g, s):
    """Une ligne par episode. `retour` : gain, en parts de mouvement habituel, de qui prend le sens INVERSE du choc ; la continuation gagne exactement l'oppose. Un episode sans prix ou sans volatilite est ecarte, et compte."""
    h = purges.append(ordinaires); E = pd.DataFrame(dict(symbole=symbole, h=h, purge=[True] * len(purges) + [False] * len(ordinaires))); E["sens"] = np.sign(r.reindex(h).to_numpy()); E["mouvement"] = g.reindex(h).to_numpy(); E["s"] = s.reindex(h).to_numpy(); E["retour"] = -E["sens"] * E["mouvement"] / E["s"]
    manque = E["retour"].isna(); return E[~manque].reset_index(drop=True), int(manque.sum())
