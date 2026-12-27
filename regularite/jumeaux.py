"""Jumeaux de bruit : chaque minute garde sa taille, son heure et son volume, mais son sens est tire a pile ou face, le meme pour le NQ et l'ES. La nuit : meme chose heure par heure. Toute la chaine y repasse."""
import copy, json, os, sys, time
from pathlib import Path
import numpy as np
import prix, mesures as Me, familles as Fa


def _retourner(m, prec, e, eg, en):
    """e : signe [seance, minute] ; eg : signe de l'ecart d'ouverture ; en : signe [seance, 17] du saut de 18 h puis des 16 heures de nuit."""
    S = len(prec); cp = np.hstack([m.o[:, :1], m.c[:, :-1]])
    with np.errstate(invalid="ignore", divide="ignore"):
        a = {k: np.log(getattr(m, k) / cp) for k in "ohlc"}; c = np.where(e > 0, a["c"], -a["c"]); av = np.hstack([np.zeros((S, 1)), np.cumsum(c, 1)[:, :-1]]); r = {"o": np.where(e > 0, a["o"], -a["o"]), "h": np.where(e > 0, a["h"], -a["l"]), "l": np.where(e > 0, a["l"], -a["h"]), "c": c}
        pc = np.where(prec >= 0, m.c[prec, -1], np.nan); hn = np.log(m.no[:, 1:] / m.no[:, :-1]); saut = np.where(m.nuit & (prec >= 0), np.log(m.no[:, 0] / pc), 0.0); g = np.where(m.nuit, en[:, 0] * saut + (en[:, 1:] * hn).sum(1), eg * np.log(m.o[:, 0] / pc)); fin = c.sum(1)
        O = np.zeros(S)
        for s in range(S): O[s] = np.log(m.o[s, 0]) if prec[s] < 0 or np.isnan(g[s]) else O[prec[s]] + fin[prec[s]] + g[s]
        q = copy.copy(m)
        for k in "ohlc": setattr(q, k, np.exp(O[:, None] + av + r[k]))
        n0 = O - (en[:, 1:] * hn).sum(1); L = np.hstack([n0[:, None], n0[:, None] + np.cumsum(en[:, 1:] * hn, 1)]); u = en[:, 1:16]; b = {k: np.log(getattr(m, k) / m.no[:, :15]) for k in ("nh", "nl", "nc")}
        q.no = np.where(m.nuit[:, None], np.exp(L), m.no); q.no[:, 16] = q.o[:, 0]; w = m.nuit[:, None]; q.nh = np.where(w, np.exp(L[:, :15] + np.where(u > 0, b["nh"], -b["nl"])), m.nh); q.nl = np.where(w, np.exp(L[:, :15] + np.where(u > 0, b["nl"], -b["nh"])), m.nl); q.nc = np.where(w, np.exp(L[:, :15] + u * b["nc"]), m.nc)
    return q


def jumeau(D, graine):
    r = np.random.default_rng([2026, 12, graine]); S = len(D.J); s = lambda *n: r.integers(0, 2, n) * 2.0 - 1.0; e, eg, en = s(S, 390), s(S), s(S, 17); q = copy.copy(D)
    for n in ("NQ", "ES"): m = getattr(D, n); setattr(q, n, _retourner(m, Fa._precedente(m.complete, m.contrat), e, eg, en))
    return q


def bilan(D, fin=2026, risque=250):
    import chaine as Ch
    X, Y, an, P, G, GS, Z = Ch.sources(D, fin); K = Ch.candidates(D, X, Y, P, GS, fin); R = {}; per = {"2014-2026": (2014, 2026), **Ch.PERIODES}
    def u(g, d=2014): i = X.ok & (an >= d); r = {p: Me.resume(g[i & (an >= a) & (an <= b)], D.J[i & (an >= a) & (an <= b)]) for p, (a, b) in per.items()}; return {p: [round(float(v[c]), 4) for c in ("t", "sharpe", "semaines", "mois", "total")] for p, v in r.items()}
    for c, g in GS.items(): R[c] = u(g)
    for n, k in K.items(): R[n] = u(k.marche_avant(risque))
    return R


if __name__ == "__main__":
    k, n, fin = (int(x) for x in sys.argv[1:4]); d = prix.CACHE / "jumeaux"; d.mkdir(parents=True, exist_ok=True); D = prix.lire()
    for g in range(k, fin, n):
        f = d / f"{g}.json"
        if f.exists(): continue
        t = time.time(); r = bilan(jumeau(D, g)); f.write_text(json.dumps(r)); print(g, round(time.time() - t), "s", r["K5"]["2014-2026"], flush=True)
