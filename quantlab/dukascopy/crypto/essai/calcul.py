"""Batterie 1 : petits calculs communs. Chaque valeur de la seance k n'utilise que les seances AVANT k, jamais k elle-meme pour les moyennes de reference."""
import numpy as np
import pandas as pd


def prendre(a, k):
    k = np.asarray(k); return np.where(k >= 0, a[np.maximum(k, 0)], np.nan)


def somme(a, debut, fin, part):
    """Somme de a sur [debut, fin) et nombre de valeurs presentes ; absente s'il en manque trop ou si la fenetre sort du tableau."""
    ok = np.isfinite(a); s = np.concatenate([[0.], np.cumsum(np.where(ok, a, 0.))]); n = np.concatenate([[0], np.cumsum(ok)]); d, f = np.asarray(debut), np.asarray(fin); bon = (d >= 0) & (f >= 0) & (f <= len(a)) & (f > d); d, f = np.where(bon, d, 0), np.where(bon, f, 0); m = n[f] - n[d]; bon &= m >= part * np.maximum(f - d, 1); return np.where(bon, s[f] - s[d], np.nan), np.where(bon, m, 0)


def moyenne(a, debut, fin, part): s, n = somme(a, debut, fin, part); return s / np.where(n > 0, n, np.nan)


def ecart(x, memoire, part):
    """Valeur du jour, en ecarts-types de ses `memoire` seances precedentes."""
    s = pd.Series(x); r = s.shift(1).rolling(memoire, min_periods=int(np.ceil(part * memoire))); return ((s - r.mean()) / r.std().where(lambda v: v > 0)).to_numpy()


def residu(y, x, memoire, part):
    """Part de y non expliquee par x : droite ajustee sur les seances precedentes ; rendue en ecarts-types du residu de ces memes seances."""
    ok = np.isfinite(y) & np.isfinite(x); Y, X = pd.Series(np.where(ok, y, np.nan)), pd.Series(np.where(ok, x, np.nan)); mini = int(np.ceil(part * memoire)); f = lambda s: s.shift(1).rolling(memoire, min_periods=mini); n = f(Y).count(); my, mx = f(Y).mean(), f(X).mean(); vx, vy = f(X).var(ddof=0), f(Y).var(ddof=0); cxy = f(X * Y).mean() - mx * my; b = cxy / vx.where(vx > 0); s2 = (vy - b * cxy).clip(lower=0) * n / (n - 2); return ((Y - my - b * (X - mx)) / np.sqrt(s2.where(s2 > 0))).to_numpy()


def sens(z, seuil): return np.where(np.isfinite(z) & (np.abs(z) >= seuil), np.sign(z), 0.)


def habituel(r, H): s = pd.Series(r) ** 2; return np.sqrt(s.dropna().shift(1).rolling(H["seances"], min_periods=H["minimum"]).mean()).reindex(s.index).to_numpy()
