"""La regle nuit contre jour, dans les deux sens. Un sens est l'exact oppose de l'autre : aucun reglage ne favorise l'un des deux.
RETOUR : acheter les marches qui ont le plus baisse la nuit, vendre ceux qui ont le plus monte. CONTINUATION : l'inverse. Entree a 9 h, sortie a 15 h (New York)."""
import numpy as np
import pandas as pd

SENS = {"retour": 1., "continuation": -1.}


def sigma_passee(x, propre, P):
    """Ecart-type des 60 dernieres seances propres du marche, la seance jugee exclue. Vide tant qu'il y en a moins de 30, et vide les jours non propres."""
    V = P["volatilite"]; c = x[propre]; assert c.notna().all()
    return c.rolling(V["seances"], min_periods=V["minimum"]).std(ddof=1).shift(1).reindex(x.index)


def frais_dollars(c, sigma_dollars, facteur):
    """Aller-retour d'un contrat, en dollars : deux commissions, puis ecart achat-vente et glissement = la plus grande de deux valeurs : 2 crans, ou une part de l'ecart-type du mouvement du jour (l'ecart grandit avec la volatilite). `facteur` multiplie cette seconde partie."""
    return 2 * c["commission"] + facteur * np.maximum(2 * c["cran"] * c["multiplicateur"], c["part_ecart"] * sigma_dollars)


def frais_futures(P, facteur):
    def f(m, entree, s): c = P["contrats"][m]; montant = entree * c["multiplicateur"]; return frais_dollars(c, s / 1e4 * montant, facteur) / montant * 1e4
    return f


def frais_fixes(pb): return lambda m, entree, s: pd.Series(float(pb[m]), index=entree.index)          # points de base constants
def frais_indices(P): return lambda m, entree, s: P["indices"][m]["frais_dollars"] / (P["indices"][m]["multiplicateur"] * entree) * 1e4


def preparer(T, marches, frais, P):
    """Tableaux seances x marches. `frais(marche, prix de 9 h, ecart-type passe du jour)` rend l'aller-retour en points de base. z : mouvement de nuit en ecarts-types ; s : ecart-type passe du mouvement de jour ; tout est vide quand le marche n'est pas utilisable ce jour-la."""
    index = T[marches[0]].index; assert all(T[m].index.equals(index) for m in marches)
    lire = lambda col: pd.DataFrame({m: T[m][col] for m in marches}); nuit, jour, propre = lire("nuit"), lire("jour"), lire("propre").astype(bool)
    sn, sj = (pd.DataFrame({m: sigma_passee(x[m], propre[m], P) for m in marches}) for x in (nuit, jour)); ok = propre & sn.notna() & sj.notna(); assert (sn[ok].min().min() > 0) and (sj[ok].min().min() > 0)
    F = pd.DataFrame({m: frais(m, T[m].entree, sj[m]) for m in marches}).where(ok); assert F[ok].notna().sum().sum() == ok.sum().sum(); return dict(index=index, marches=list(marches), nuit=nuit.where(ok).values, z=(nuit / sn).where(ok).values, jour=jour.where(ok).values, s=sj.where(ok).values, frais=F.values, ok=ok.values)


def positions(z, cotes, minimum):
    """Positions du RETOUR : +1 sur les `cotes` marches au z le plus bas, -1 sur les `cotes` au z le plus haut, 0 ailleurs. Rien si moins de `minimum` marches utilisables. Egalite : ordre de la liste des marches."""
    assert 2 * cotes <= minimum; vu = np.isfinite(z); n = vu.sum(axis=1, keepdims=True); rang = np.argsort(np.argsort(np.where(vu, z, np.inf), axis=1, kind="stable"), axis=1, kind="stable")
    return np.where(n >= minimum, (rang < cotes) * 1. - ((rang >= n - cotes) & (rang < n)) * 1., 0.)


def gains(W, X, normaliser):
    """Par seance jouee, moyenne des jambes, sens RETOUR : (numero de seance, gain brut, frais). normaliser=True : unite = un ecart-type du jour par jambe (risque egal) ; False : points de base a montants egaux."""
    k = np.flatnonzero(W.any(axis=1)); w = W[k]; d = X["s"][k] if normaliser else np.ones_like(w); jambes = np.abs(w).sum(axis=1)
    rapport = lambda a: np.where(w != 0, a[k] / d, 0.); brut = (w * rapport(X["jour"])).sum(axis=1) / jambes; frais = (np.abs(w) * rapport(X["frais"])).sum(axis=1) / jambes; assert np.isfinite(brut).all() and np.isfinite(frais).all() and (frais >= 0).all()
    return k, brut, frais


def poids_etude(X, minimum):
    """Ponderation de l'etude d'origine : ecart du mouvement de nuit (brut, non normalise) a la moyenne des marches, montants achetes = montants vendus = 1. Mesure secondaire, sens RETOUR."""
    r = np.where(X["ok"], X["nuit"], np.nan); assez = X["ok"].sum(axis=1) >= minimum; e = np.zeros_like(r); e[assez] = np.nan_to_num(-(r[assez] - np.nanmean(r[assez], axis=1, keepdims=True))); total = np.abs(e).sum(axis=1, keepdims=True); return np.divide(2 * e, total, out=np.zeros_like(e), where=total > 0)
