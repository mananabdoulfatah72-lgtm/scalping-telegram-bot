"""Audit : les strategies, reecrites d'apres leur description (guide du Bot 3 en 1, rapport de l'axe 3), puis comparees au laboratoire.
Un trade = [seance, sens, premiere minute tenue, derniere minute tenue, prix d'entree, prix de sortie]. Entree a l'ouverture de la premiere minute ; sortie a l'ouverture de la minute qui suit la derniere, ou a la cloture du jour."""
import datetime as dt

import numpy as np
import pandas as pd
from numba import njit

REFERENCE = 28143.5             # NQ a la cloture du 23 decembre 2026


# ---------------------------------------------------------------- calendrier
def paques(a):
    g = a % 19; c = a // 100; h = (c - c // 4 - (8 * c + 13) // 25 + 19 * g + 15) % 30
    i = h - (h // 28) * (1 - (29 // (h + 1)) * ((21 - g) // 11)); j = (a + a // 4 + i + 2 - c + c // 4) % 7; e = i - j
    m = 3 + (e + 40) // 44
    return dt.date(a, m, e + 28 - 31 * (m // 4))


def jours_courts(jours):
    """Feries ou la Bourse americaine est fermee mais ou le future cote, et veilles de fete a seance courte : la zone n'y trade pas."""
    r = np.zeros(len(jours), bool)
    for i, j in enumerate(jours):
        d = dt.date.fromisoformat(j); m, n, w = d.month, d.day, d.weekday()
        lundi = w == 0
        r[i] = ((m == 1 and lundi and 15 <= n <= 21) or (m == 2 and lundi and 15 <= n <= 21) or (m == 5 and lundi and n >= 25) or (m == 9 and lundi and n <= 7)
                or (d.year >= 2022 and m == 6 and w < 5 and (n == 19 or (n == 18 and w == 4) or (n == 20 and lundi)))
                or (m == 7 and w < 5 and (n in (3, 4) or (n == 5 and lundi)))
                or (m == 11 and ((w == 3 and 22 <= n <= 28) or (w == 4 and 23 <= n <= 29))) or (m == 12 and n == 24 and w < 5))
    return r


# ---------------------------------------------------------------- zone de bruit
@njit(cache=True)
def _zone(o, h, l, c, v, complete, contrat, court, n_moy, largeur, premier, pas, dernier, q1, seuil_q1, c2, q2, n_q2, stop, propre):
    S, K = c.shape
    nq = (dernier - premier) // pas + 1
    mouv = np.zeros((S, nq)); passees = np.empty(S, np.int64); np_ = 0
    out = np.empty((S * 16, 6)); nt = 0
    for s in range(S):
        fait = False
        if (complete[s] if propre else True) and np_ >= n_moy and not court[s]:
            i = s - 1
            while i >= 0 and not (complete[i] or contrat[i] != contrat[s] or not propre):
                i -= 1
            if i >= 0 and contrat[i] == contrat[s] and (complete[s]):
                fait = True
        if fait:
            veille = c[i, K - 1]; o0 = o[s, 0]; haut0 = max(o0, veille); bas0 = min(o0, veille)
            permis = 0
            if q1:
                e = o0 / veille - 1.0
                permis = 1 if e > seuil_q1 else -1 if e < -seuil_q1 else 0
            if q2:                                              # tendance : derniere cloture complete contre la moyenne des n_q2 dernieres
                moyc = 0.0; x = 0.0
                if np_ >= n_q2:
                    for j in range(n_q2): moyc += c[passees[np_ - 1 - j], K - 1]
                    x = c[passees[np_ - 1], K - 1] - moyc / n_q2
                t = 1 if x > 0 else -1 if x < 0 else 0
                if np_ < n_q2: permis = 9                       # comme le robot : rien tant que la moyenne n'existe pas
                elif permis == 0: permis = t
                elif t != 0 and t != permis: permis = 9         # les deux filtres se contredisent : rien
            pv = 0.0; vol = 0.0; sens = 0; mi = 0; pe = 0.0; perdu = 0; k = 0
            for m in range(K):
                pv += (h[s, m] + l[s, m] + c[s, m]) / 3.0 * v[s, m]; vol += v[s, m]
                if m < premier or m > dernier or (m - premier) % pas: continue
                p = c[s, m]; moy = 0.0
                for j in range(n_moy): moy += mouv[passees[np_ - 1 - j], k]
                moy = largeur * moy / n_moy; k += 1
                a = haut0 * (1 + moy); b = bas0 * (1 - moy); vw = pv / max(vol, 1e-12)
                if sens > 0: sort = p <= (max(a, vw) if stop == 0 else vw if stop == 1 else a)
                elif sens < 0: sort = p >= (min(b, vw) if stop == 0 else vw if stop == 1 else b)
                else: sort = False
                if sort:
                    out[nt, 0] = s; out[nt, 1] = sens; out[nt, 2] = mi; out[nt, 3] = m; out[nt, 4] = pe; out[nt, 5] = o[s, m + 1]; nt += 1
                    if sens * (p - c[s, mi - 1]) < 1.5: perdu = sens
                    sens = 0
                x = 1 if p > a else -1 if p < b else 0
                if sens == 0 and x != 0 and not (c2 and x == perdu) and permis != 9 and x * permis >= 0:
                    sens = x; mi = m + 1; pe = o[s, m + 1]
            if sens != 0:
                out[nt, 0] = s; out[nt, 1] = sens; out[nt, 2] = mi; out[nt, 3] = K - 1; out[nt, 4] = pe; out[nt, 5] = c[s, K - 1]; nt += 1
        if complete[s] or not propre:
            for k in range(nq): mouv[s, k] = abs(c[s, premier + k * pas] / o[s, 0] - 1.0)
            passees[np_] = s; np_ += 1
    return out[:nt]


def zone(S, n_moy=14, largeur=1.0, premier=30, pas=30, dernier=360, q1=False, seuil_q1=0.0, c2=False, q2=False, n_q2=20, stop=0, propre=True):
    """stop : 0 = le plus serre entre la limite et le VWAP ; 1 = VWAP seul ; 2 = limite seule. propre=False : version du 27 septembre, avant la correction des seances incompletes."""
    return _zone(S.o, S.h, S.l, S.c, S.v, S.complete, S.contrat, jours_courts(S.jours), n_moy, largeur, premier, pas, dernier, q1, seuil_q1, c2, q2, n_q2, stop, propre)


# ---------------------------------------------------------------- Supertrend et structure
def barres(S, minutes=5):
    c = pd.DataFrame(np.where(S.vu, S.c, np.nan)).ffill(axis=1).bfill(axis=1).to_numpy()
    f = lambda x: np.where(S.vu, x, c)
    n = 390 // minutes; g = lambda x: x[:, :n * minutes].reshape(len(S.jours), n, minutes)
    return f(S.o), c, g(f(S.h)).max(2).ravel(), g(f(S.l)).min(2).ravel(), g(c)[:, :, -1].ravel()


@njit(cache=True)
def _sens_supertrend(H, L, C, periode, multiple):
    n = len(C); d = np.zeros(n, np.int64); atr = 0.0; hautf = 0.0; basf = 0.0; sens = 1
    for i in range(1, n):
        pc = C[i - 1]; tr = max(H[i] - L[i], abs(H[i] - pc), abs(L[i] - pc))
        atr = tr if i == 1 else atr + (tr - atr) / periode
        milieu = (H[i] + L[i]) / 2.0; hb = milieu + multiple * atr; bb = milieu - multiple * atr
        if i > 1:
            hb = hb if hb < hautf or pc > hautf else hautf
            bb = bb if bb > basf or pc < basf else basf
            if sens == 1 and C[i] < bb: sens = -1
            elif sens == -1 and C[i] > hb: sens = 1
        hautf, basf = hb, bb
        if i >= periode: d[i] = sens
    return d


@njit(cache=True)
def _structure(H, L, cote):
    """+1 : sommets et creux montants ; -1 : descendants ; 0 : ni l'un ni l'autre. Un sommet est confirme par `cote` barres de chaque cote."""
    n = len(H); st = np.zeros(n, np.int64); s1 = s2 = c1 = c2 = np.nan
    for i in range(2 * cote, n):
        x = H[i - cote]; y = L[i - cote]; som = True; cre = True
        for j in range(i - 2 * cote, i + 1):
            if H[j] > x: som = False
            if L[j] < y: cre = False
        if som: s2, s1 = s1, x
        if cre: c2, c1 = c1, y
        if s1 > s2 and c1 > c2: st[i] = 1
        elif s1 < s2 and c1 < c2: st[i] = -1
        elif st[i - 1] != 0 and not (som or cre): st[i] = st[i - 1]
    return st


@njit(cache=True)
def _trades_st(o, c1, complete, d, st, minutes, derniere_entree, sortie):
    S = o.shape[0]; n = 390 // minutes; out = np.empty((S * 40, 7)); nt = 0
    for s in range(S):
        if not complete[s]: continue
        sens = 0; mi = 0; pe = 0.0; inv = 0.0
        for k in range(1, n):
            t = k * minutes
            if t >= sortie: break
            x = d[s * n + k - 1]
            if x == 0 or x == sens: continue
            if sens != 0:
                out[nt] = np.array([s, sens, mi, t - 1, pe, o[s, t], inv]); nt += 1; sens = 0
            if t <= derniere_entree:
                sens = x; mi = t; pe = o[s, t]; inv = 1.0 if x * st[s * n + k - 1] <= 0 else 0.0
        if sens != 0:
            out[nt] = np.array([s, sens, mi, sortie - 1, pe, c1[s, sortie - 1], inv]); nt += 1
    return out[:nt]


def supertrend(S, periode=10, multiple=3.0, minutes=5, cote=3, derniere_entree=360, sortie=385):
    """Rend (tous les trades, masque de C inverse)."""
    o, c1, H, L, C = barres(S, minutes)
    T = _trades_st(o, c1, S.complete, _sens_supertrend(H, L, C, periode, multiple), _structure(H, L, cote), minutes, derniere_entree, sortie)
    return T[:, :6], T[:, 6] == 1


# ---------------------------------------------------------------- valeur du compte minute par minute
@njit(cache=True)
def _journees(o, h, l, S, K, T, echelle, n_mnq, frais, limite, gliss):
    """Valeur de la journee (realise + latent, frais payes a l'entree) au pire et au mieux de chaque minute. Plusieurs strategies peuvent se superposer : le compte ne voit que la somme.
    T trie par seance. echelle > 0 : mouvements en % ramenes a ce prix ; 0 : dollars du jour."""
    lo = np.zeros((S, K)); hi = np.zeros((S, K)); g = np.zeros(S); nt = np.zeros(S, np.int64); coupee = np.zeros(S, np.bool_)
    i = 0; N = len(T)
    while i < N:
        s = int(T[i, 0]); j = i
        while j < N and int(T[j, 0]) == s: j += 1
        caisse = 0.0; coupe = False
        for m in range(K):
            pas = 0.0; ouverts = 0; q = 0.0; ref = 0.0
            for t in range(i, j):
                if int(T[t, 3]) == m - 1 and int(T[t, 3]) < K - 1 and T[t, 5] != -1.0:                   # sortie a l'ouverture de m (ou cloture de m - 1, meme effet)
                    y = 2.0 * n_mnq * (echelle / T[t, 4] if echelle > 0 else 1.0); caisse += y * T[t, 1] * (T[t, 5] - T[t, 4])
            for t in range(i, j):
                if int(T[t, 2]) == m: caisse -= frais * n_mnq; nt[s] += 1
            for t in range(i, j):
                if int(T[t, 2]) <= m <= int(T[t, 3]):
                    y = 2.0 * n_mnq * (echelle / T[t, 4] if echelle > 0 else 1.0) * T[t, 1]; q += y; ref += y * T[t, 4]; ouverts += 1
            a = caisse + q * h[s, m] - ref; b = caisse + q * l[s, m] - ref
            lo[s, m] = min(a, b); hi[s, m] = max(a, b)
            if ouverts and lo[s, m] <= -limite:
                g[s] = min(caisse + q * o[s, m] - ref, -limite) - gliss * n_mnq * ouverts; lo[s, m] = min(lo[s, m], -limite); coupe = True; coupee[s] = True
                for k in range(m + 1, K): lo[s, k] = hi[s, k] = g[s]
                break
        if not coupe:
            for t in range(i, j):
                if int(T[t, 3]) == K - 1:
                    y = 2.0 * n_mnq * (echelle / T[t, 4] if echelle > 0 else 1.0); caisse += y * T[t, 1] * (T[t, 5] - T[t, 4])
            g[s] = caisse
        i = j
    return lo, hi, g, nt, coupee


def journees(S, *trades, n=1, frais=3.0, limite=1000.0, gliss=2.0, echelle=REFERENCE):
    T = np.concatenate([np.asarray(t, float)[:, :6] for t in trades]) if trades else np.empty((0, 6))
    T = np.ascontiguousarray(T[np.lexsort((T[:, 2], T[:, 0]))])
    return _journees(S.o, S.h, S.l, len(S.jours), 390, T, float(echelle), float(n), float(frais), float(limite), float(gliss))


def retarder(S, T, minutes=1):
    """Chaque ordre part `minutes` plus tard. Les sorties de fin de seance ne bougent pas."""
    T = np.array(T, float); s = T[:, 0].astype(int); mi = T[:, 2].astype(int) + minutes; mo = T[:, 3].astype(int); fixe = np.isin(mo, (389, 384)) & (np.abs(T[:, 5] - S.c[s, mo]) < 1e-9)
    mo2 = np.where(fixe, mo, mo + minutes); garde = mi <= mo2
    out = T.copy(); out[:, 2] = mi; out[:, 3] = mo2; out[:, 4] = S.o[s, np.minimum(mi, 389)]; out[:, 5] = np.where(fixe, T[:, 5], S.o[s, np.minimum(mo2 + 1, 389)])
    return out[garde]
