"""Les 16 familles du protocole. Position tenue pendant chaque minute, decidee au plus tard a la cloture de la minute precedente ; a plat hors de 9 h 30 - 16 h, sauf F12 et F13 (nuit, par heure).
Une famille = la moyenne de toutes ses variantes. Aucune variante n'est choisie."""
from dataclasses import dataclass
import numpy as np
from numba import njit, prange
MIN = 390; N14 = 14


# ---------------------------------------------------------------- contexte : tout ce qui se calcule avec le passe
def habituel(A, complete, n=N14):
    """Moyenne des n dernieres seances completes, strictement avant la seance. Les cases absentes sont ignorees ; il en faut au moins la moitie."""
    r = np.flatnonzero(complete); X = np.abs(A[r]).reshape(len(r), -1).astype(float); v = ~np.isnan(X); a = np.vstack([np.zeros(X.shape[1]), np.cumsum(np.where(v, X, 0), 0)]); b = np.vstack([np.zeros(X.shape[1]), np.cumsum(v, 0)])
    k = np.searchsorted(r, np.arange(len(complete))); d = np.maximum(k - n, 0); nb = b[k] - b[d]
    with np.errstate(invalid="ignore", divide="ignore"): m = np.where((k[:, None] >= n) & (nb >= n / 2), (a[k] - a[d]) / nb, np.nan)
    return m.reshape(len(complete), *A.shape[1:])


@njit(cache=True)
def _precedente(complete, contrat):
    """Derniere seance complete avant s, si elle porte le meme contrat ; -1 sinon."""
    S = len(complete); p = np.full(S, -1, np.int64)
    for s in range(S):
        i = s - 1
        while i >= 0 and not (complete[i] or contrat[i] != contrat[s]): i -= 1
        if i >= 0 and contrat[i] == contrat[s]: p[s] = i
    return p


@njit(cache=True)
def _extremes(h, l, prec, J):
    """Plus haut et plus bas des J dernieres seances completes du meme contrat."""
    S = len(prec); H = np.full(S, np.nan); L = np.full(S, np.nan)
    for s in range(S):
        i = prec[s]; k = 0
        while i >= 0 and k < J:
            a = h[i].max(); b = l[i].min(); H[s] = a if k == 0 else max(H[s], a); L[s] = b if k == 0 else min(L[s], b); i = prec[i]; k += 1
    return H, L


@njit(cache=True)
def _suites(C5, prec, ok, o):
    """Sur les clotures de 5 minutes, d'une seance a la suivante : moyenne exponentielle 20 et RSI(2) de Wilder. Remis a zero au changement de contrat."""
    S, n = C5.shape; E = np.full((S, n), np.nan); R = np.full((S, n), np.nan); fe = np.zeros(S); fg = np.zeros(S); fp = np.zeros(S); fait = np.zeros(S, np.bool_)
    for s in range(S):
        if not ok[s]: continue
        i = prec[s]; suite = i >= 0 and fait[i]; e = fe[i] if suite else o[s, 0]; g = fg[i] if suite else 0.0; p = fp[i] if suite else 0.0; a = C5[i, n - 1] if suite else o[s, 0]
        for k in range(n):
            x = C5[s, k]; e += (x - e) * 2.0 / 21.0; d = x - a; a = x; g += (max(d, 0.0) - g) / 2.0; p += (max(-d, 0.0) - p) / 2.0; E[s, k] = e; R[s, k] = 50.0 if g + p == 0 else 100.0 * g / (g + p)
        fe[s] = e; fg[s] = g; fp[s] = p; fait[s] = True
    return E, R


@dataclass
class Contexte:
    m: object; court: np.ndarray; ok: np.ndarray; prec: np.ndarray; pc: np.ndarray; u: np.ndarray; vw: np.ndarray; C5: np.ndarray; H5: np.ndarray; L5: np.ndarray; E: np.ndarray; R: np.ndarray; rv: np.ndarray; s5: np.ndarray; s20: np.ndarray; s60: np.ndarray; amp: np.ndarray


def contexte(m, court):
    S = len(court); prec = _precedente(m.complete, m.contrat); pc = np.where(prec >= 0, m.c[prec, -1], np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        u = habituel(m.c / m.o[:, :1] - 1, m.complete); vw = np.cumsum((m.h + m.l + m.c) / 3 * m.v, 1) / np.maximum(np.cumsum(m.v, 1), 1e-12); b = lambda x: x.reshape(S, MIN // 5, 5)
        C5 = b(m.c)[:, :, -1]; H5 = b(m.h).max(2); L5 = b(m.l).min(2); r = np.diff(np.log(np.hstack([m.o[:, :1], C5])), axis=1); rv = np.where(m.complete, (r ** 2).sum(1), np.nan)
        amp = np.where(m.complete, (m.h.max(1) - m.l.min(1)) / m.o[:, 0], np.nan)
    s = lambda n: np.sqrt(habituel(rv[:, None], m.complete, n)[:, 0]); E, R = _suites(C5, prec, m.complete, m.o); s20 = s(20)
    return Contexte(m, court, m.complete & ~court & ~np.isnan(u[:, 0]) & ~np.isnan(s20), prec, pc, u, vw, C5, H5, L5, E, R, rv, s(5), s20, s(60), amp)


def borne(x): return np.clip(np.nan_to_num(x), -1.0, 1.0)


def tenir(X, dm, S, fin=MIN):
    """X[seance, decision] tenu de la minute qui suit la decision jusqu'a la suivante."""
    p = np.zeros((S, MIN), np.float32)
    for k, m in enumerate(dm): p[:, m + 1:(dm[k + 1] + 1 if k + 1 < len(dm) else fin)] = X[:, k:k + 1]
    return p


def pas_de(p, a=30, z=360): return np.arange(a, z + 1, p)


# ---------------------------------------------------------------- automates
@njit(cache=True, parallel=True)
def _bande(c, H, L, SH, SB, ok, pas):
    """Achat au-dessus de H, vente sous L ; sortie de l'achat a SH ou dessous, de la vente a SB ou dessus. Decisions toutes les `pas` minutes de 10 h a 15 h 30."""
    S = len(ok); out = np.zeros((S, MIN), np.float32)
    for s in prange(S):
        if not ok[s]: continue
        x = 0
        for m in range(30, 361, pas):
            p = c[s, m]
            if x > 0 and p <= SH[s, m]: x = 0
            elif x < 0 and p >= SB[s, m]: x = 0
            if x == 0: x = 1 if p > H[s, m] else -1 if p < L[s, m] else 0
            if x != 0: out[s, m + 1:(m + pas + 1 if m + pas <= 360 else MIN)] = x
    return out


@njit(cache=True, parallel=True)
def _ouverture(c, h, l, ok, k, milieu):
    S = len(ok); out = np.zeros((S, MIN), np.float32)
    for s in prange(S):
        if not ok[s]: continue
        H = h[s, :k].max(); L = l[s, :k].min(); M = (H + L) / 2; x = 0; fh = False; fb = False
        for m in range(k, MIN - 1):
            p = c[s, m]
            if x > 0 and p < (M if milieu else L): x = 0
            elif x < 0 and p > (M if milieu else H): x = 0
            if x == 0 and m <= 360:
                if p > H and not fh: x = 1; fh = True
                elif p < L and not fb: x = -1; fb = True
            out[s, m + 1] = x
    return out


@njit(cache=True, parallel=True)
def _repli(C5, H5, L5, REF, u5, o, ok, a, objectif):
    S, n = C5.shape; out = np.zeros((S, MIN), np.float32)
    for s in prange(S):
        if not ok[s]: continue
        t = 0; touche = False; creux = 0.0; cible = 0.0; stop = 0.0; but = 0.0; x = 0; hj = H5[s, :5].max(); bj = L5[s, :5].min()
        for k in range(5, n - 1):
            p = C5[s, k]; mv = p / o[s, 0] - 1.0; hj = max(hj, H5[s, k]); bj = min(bj, L5[s, k]); m = 5 * k + 4
            if x > 0 and (p < stop or (objectif and p >= but)): x = 0
            elif x < 0 and (p > stop or (objectif and p <= but)): x = 0
            nt = 1 if mv > a * u5[s, k] else -1 if mv < -a * u5[s, k] else t
            if nt != t: t = nt; touche = False
            if t * mv < 0: t = 0; touche = False
            if x == 0 and t != 0:
                if touche:
                    creux = min(creux, L5[s, k]) if t > 0 else max(creux, H5[s, k])
                    if m <= 345 and ((t > 0 and p > H5[s, k - 1] and p > REF[s, k]) or (t < 0 and p < L5[s, k - 1] and p < REF[s, k])): x = t; stop = creux; but = cible; touche = False
                elif (t > 0 and L5[s, k] <= REF[s, k]) or (t < 0 and H5[s, k] >= REF[s, k]): touche = True; creux = L5[s, k] if t > 0 else H5[s, k]; cible = hj if t > 0 else bj
            out[s, m + 1:m + 6] = x
    return out


@njit(cache=True, parallel=True)
def _retour(D, ok, k, sortie):
    """D : ecart au VWAP, en mouvements habituels."""
    S = len(ok); out = np.zeros((S, MIN), np.float32)
    for s in prange(S):
        if not ok[s]: continue
        x = 0; bh = False; bb = False
        for m in range(30, 361, 5):
            d = D[s, m]
            if d <= 0: bh = False
            if d >= 0: bb = False
            if x < 0:
                if d <= sortie: x = 0
                elif d > k + 1: x = 0; bh = True
            elif x > 0:
                if d >= -sortie: x = 0
                elif d < -k - 1: x = 0; bb = True
            if x == 0:
                if k < d <= k + 1 and not bh: x = -1
                elif -k - 1 <= d < -k and not bb: x = 1
            if x != 0: out[s, m + 1:(m + 6 if m + 5 <= 360 else MIN)] = x
    return out


@njit(cache=True, parallel=True)
def _rsi(R, calme, ok):
    S, n = R.shape; out = np.zeros((S, MIN), np.float32)
    for s in prange(S):
        if not ok[s]: continue
        x = 0
        for k in range(5, n - 1):
            r = R[s, k]
            if (x > 0 and r >= 50) or (x < 0 and r <= 50): x = 0
            if x == 0 and 5 * k + 4 <= 345 and calme[s, k]: x = 1 if r < 10 else -1 if r > 90 else 0
            out[s, 5 * k + 5:5 * k + 10] = x
    return out


@njit(cache=True, parallel=True)
def _fausse(c, h, l, HH, LL, ok, m0, N, milieu):
    """Le prix depasse un niveau puis cloture de nouveau dedans en moins de N minutes : on prend l'autre sens. Une tentative par cote."""
    S = len(ok); out = np.zeros((S, MIN), np.float32)
    for s in prange(S):
        H = HH[s]; L = LL[s]
        if not ok[s] or np.isnan(H): continue
        M = (H + L) / 2; x = 0; th = -1; tb = -1; fh = False; fb = False; eh = 0.0; eb = 0.0; stop = 0.0
        for m in range(m0, MIN - 1):
            p = c[s, m]
            if x < 0 and (p > stop or (milieu and p <= M)): x = 0
            elif x > 0 and (p < stop or (milieu and p >= M)): x = 0
            if not fh:
                if th < 0 and h[s, m] > H: th = m; eh = h[s, m]
                if th >= 0:
                    eh = max(eh, h[s, m])
                    if m - th >= N: fh = True
                    elif p < H:
                        fh = True
                        if x == 0 and m <= 345: x = -1; stop = eh
            if not fb:
                if tb < 0 and l[s, m] < L: tb = m; eb = l[s, m]
                if tb >= 0:
                    eb = min(eb, l[s, m])
                    if m - tb >= N: fb = True
                    elif p > L:
                        fb = True
                        if x == 0 and m <= 345: x = 1; stop = eb
            out[s, m + 1] = x
    return out


@njit(cache=True)
def _nuit(no, nc, sel, arret, a, z):
    """Achat a l'heure a (rang), vente a l'heure z ; arret lu aux clotures d'une heure."""
    S = len(sel); out = np.zeros((S, 16), np.float32)
    for s in range(S):
        if not sel[s]: continue
        e = no[s, a]
        for k in range(a, z):
            if k > a and arret > 0 and nc[s, k - 1] < e * (1 - arret): break
            out[s, k] = 1
    return out


# ---------------------------------------------------------------- les familles : chacune rend la liste de ses variantes
def f1(D, X):
    h = np.fmax(X.m.o[:, 0], X.pc)[:, None]; b = np.fmin(X.m.o[:, 0], X.pc)[:, None]; ok = X.ok & ~np.isnan(X.pc)
    for a in (.8, 1.0, 1.2):
        H, L = h * (1 + a * X.u), b * (1 - a * X.u)
        for p in (5, 15, 30): yield f"a={a} pas={p}", _bande(X.m.c, H, L, np.maximum(H, X.vw), np.minimum(L, X.vw), ok, p)


def f2(D, X):
    for k in (5, 15, 30, 60):
        for q in (False, True): yield f"k={k} sortie={'milieu' if q else 'bord'}", _ouverture(X.m.c, X.m.h, X.m.l, X.ok, k, q)


def _mouvement(X, L, dm):
    """Mouvement des L dernieres minutes a chaque decision ; la fenetre remonte a la seance precedente du meme contrat."""
    av = np.where(X.prec[:, None] >= 0, X.m.c[X.prec], np.nan); E = np.hstack([av, X.m.c])
    with np.errstate(invalid="ignore", divide="ignore"): return X.m.c[:, dm] / E[:, MIN + dm - L] - 1


def _relatif(A, X):
    with np.errstate(invalid="ignore", divide="ignore"): return borne(A / habituel(A, X.m.complete)) * X.ok[:, None]


def f3(D, X):
    for L in (30, 60, 120, 240):
        for p in (15, 30): dm = pas_de(p); yield f"L={L} pas={p}", tenir(_relatif(_mouvement(X, L, dm), X), dm, len(X.ok))


def f4(D, X):
    for b in (0.0, .25, .5, 1.0):
        for p in (5, 30): yield f"b={b} pas={p}", _bande(X.m.c, X.vw * (1 + b * X.u), X.vw * (1 - b * X.u), X.vw, X.vw, X.ok, p)


def _niveaux(X, H, L, noms, pas=(5, 30)):
    ok = X.ok & ~np.isnan(H); P = np.ones((1, MIN)); H, L = H[:, None] * P, L[:, None] * P; M = (H + L) / 2
    for q in (False, True):
        for p in pas: yield f"{noms} sortie={'milieu' if q else 'niveau'} pas={p}", _bande(X.m.c, H, L, M if q else H, M if q else L, ok, p)


def f5(D, X):
    for J in (1, 2, 5): yield from _niveaux(X, *_extremes(X.m.h, X.m.l, X.prec, J), f"J={J}")


def f6(D, X):
    fin = np.arange(4, MIN, 5); u5 = X.u[:, fin]; V = X.vw[:, fin]
    for a in (.5, 1.0):
        for n, ref in (("VWAP", V), ("EMA20", X.E)):
            for q in (False, True): yield f"a={a} repere={n} sortie={'extreme' if q else 'soir'}", _repli(X.C5, X.H5, X.L5, ref, u5, X.m.o, X.ok, a, q)


def f7(D, X):
    with np.errstate(invalid="ignore", divide="ignore"): E = np.nan_to_num((X.m.c / X.vw - 1) / X.u)
    for k in (.5, .75, 1.0):
        for q in (0.0, k / 2): yield f"k={k} sortie={q}", _retour(E, X.ok, k, q)
    fin = np.arange(4, MIN, 5)
    with np.errstate(invalid="ignore"): calme = np.abs(X.C5 / X.m.o[:, :1] - 1) <= X.u[:, fin]
    for n, z in (("toujours", np.ones_like(calme)), ("calme", calme)): yield f"RSI2 {n}", _rsi(X.R, z, X.ok)


def f8(D, X):
    o30 = X.m.h[:, :30].max(1), X.m.l[:, :30].min(1)
    for n, (H, L), m0 in (("veille", _extremes(X.m.h, X.m.l, X.prec, 1), 0), ("5 seances", _extremes(X.m.h, X.m.l, X.prec, 5), 0), ("ouverture", o30, 30)):
        for N in (15, 60):
            for q in (False, True): yield f"{n} N={N} sortie={'milieu' if q else 'soir'}", _fausse(X.m.c, X.m.h, X.m.l, H, L, X.ok, m0, N, q)


def resserrees(X):
    """Seances qui suivent une seance resserree : plus petite amplitude de 4, de 7 ; interieure ; volatilite 5 < 0,8 x volatilite 60."""
    r = np.flatnonzero(X.m.complete); S = len(X.ok); k = np.searchsorted(r, np.arange(S)); a = X.amp[r]; hi = X.m.h[r].max(1); lo = X.m.l[r].min(1); nr = lambda n: np.array([j >= n and a[j - 1] <= a[j - n:j].min() for j in k])
    inte = np.array([j >= 2 and X.prec[s] == r[j - 1] and X.prec[r[j - 1]] == r[j - 2] and hi[j - 1] < hi[j - 2] and lo[j - 1] > lo[j - 2] for s, j in enumerate(k)])
    with np.errstate(invalid="ignore"): return {"NR4": nr(4), "NR7": nr(7), "interieure": inte, "calme 5/60": X.s5 < .8 * X.s60}


def f9(D, X):
    for n, sel in resserrees(X).items():
        for k in (15, 30): yield f"{n} k={k}", _ouverture(X.m.c, X.m.h, X.m.l, X.ok & sel, k, False)


def f10(D, X):
    S = len(X.ok); c, o = X.m.c, X.m.o
    with np.errstate(invalid="ignore", divide="ignore"):
        for m in (329, 359):
            for n, r in (("veille", X.pc), ("ouverture", o[:, 0])): yield f"{'15 h' if m == 329 else '15 h 30'} depuis {n}", tenir(_relatif((c[:, m] / r - 1)[:, None], X), [m], S)
        d = np.arange(0, MIN, 30); R = c[:, d + 29] / o[:, d] - 1
    r = np.flatnonzero(X.m.complete); k = np.searchsorted(r, np.arange(S)); Z = np.vstack([np.zeros(13), np.cumsum(R[r], 0)]); A = np.vstack([np.zeros(13), np.cumsum(np.abs(R[r]), 0)])
    for n in (5, 20):
        j = np.maximum(k - n, 0)
        with np.errstate(invalid="ignore", divide="ignore"): z = np.where(k[:, None] >= n, (Z[k] - Z[j]) / (A[k] - A[j]) * np.sqrt(n), 0.0)
        yield f"meme demi-heure, {n} seances", tenir((borne(z) * X.ok[:, None])[:, 1:], d[1:] - 1, S)


def f11(D, X):
    for n, sel, fin in (("fin et debut de mois", D.mois, MIN), ("semaine d'expiration", D.expiration, MIN), ("veille de ferie", D.veille_ferie, MIN), ("Fed jusqu'a 14 h", D.fed, 270)): p = np.zeros((len(sel), MIN), np.float32); p[X.ok & sel, :fin] = 1; yield n, p


def f12(D, X):
    """Position par heure, de 18 h a 9 h 30 (16 intervalles)."""
    m = X.m; ok = m.nuit & X.ok; baisse = np.where(X.prec >= 0, m.c[X.prec, -1] < m.o[X.prec, 0], False)
    for n, sel in (("toutes", ok), ("apres une baisse", ok & baisse)):
        for a in (0.0, .005, .01): yield f"{n}, arret {a}", _nuit(m.no, m.nc, sel, a, 0, 16)
    yield "minuit - 9 h 30", _nuit(m.no, m.nc, ok, 0.0, 6, 16); yield "2 h - 4 h", _nuit(m.no, m.nc, ok, 0.0, 8, 10)


def f13(D, X):
    m = X.m; ok = m.nuit & X.ok
    for h in (4, 5, 6):
        for n, r in (("18 h", 0), ("3 h", 9)):
            with np.errstate(invalid="ignore", divide="ignore"): A = np.where(m.nuit, m.nc[:, 6 + h - 1] / m.no[:, r] - 1, np.nan)[:, None]; x = borne(A / habituel(A, m.complete)) * ok[:, None]
            p = np.zeros((len(ok), 16), np.float32); p[:, 6 + h:] = x; yield f"{h} h depuis {n}", p


def f14(D, X): sel = X.m.nuit; f = lambda A, g: np.where(sel, g(np.where(sel[:, None], A, 0), axis=1), np.nan); yield from _niveaux(X, f(X.m.nh, np.max), f(X.m.nl, np.min), "nuit")


def beta(X, Y):
    """Pente du NQ sur l'ES, barres de 5 minutes des 14 dernieres seances completes communes."""
    deux = X.m.complete & Y.m.complete; r = lambda Z: np.diff(np.log(np.hstack([Z.m.o[:, :1], Z.C5])), axis=1)
    with np.errstate(invalid="ignore", divide="ignore"): a, b = r(X), r(Y); n = habituel(np.where(deux, (a * b).sum(1), np.nan)[:, None], deux)[:, 0]; d = habituel(np.where(deux, (b * b).sum(1), np.nan)[:, None], deux)[:, 0]; return n / d


def _entre(X, Y, L, dm, signe):
    c, e = X.m.c, Y.m.c; o, q = X.m.o[:, :1], Y.m.o[:, :1]; a = np.maximum(dm - L, -1); B = beta(X, Y)[:, None]; p = lambda P, O: np.hstack([O, P])[:, a + 1]
    with np.errstate(invalid="ignore", divide="ignore"): r = c[:, dm] / p(c, o) - 1; t = e[:, dm] / p(e, q) - 1; A = np.where((X.m.complete & Y.m.complete)[:, None], signe * (r - B * t), np.nan); return borne(A / habituel(A, X.m.complete)) * (X.ok & Y.m.complete)[:, None]


def f15(D, X, Y):
    for L in (5, 10, 15, 30):
        for p in (5, 15): dm = pas_de(p); yield f"L={L} pas={p}", tenir(_entre(X, Y, L, dm, -1), dm, len(X.ok))


def f16(D, X, Y):
    dm = pas_de(30)
    for L in (MIN, 60, 120, 240): yield f"L={'ouverture' if L == MIN else L}", tenir(_entre(X, Y, L, dm, 1), dm, len(X.ok))


JOUR = {"F1": f1, "F2": f2, "F3": f3, "F4": f4, "F5": f5, "F6": f6, "F7": f7, "F8": f8, "F9": f9, "F10": f10, "F11": f11}; NUIT = {"F12": f12, "F13": f13}; AUTRES = {"F14": f14}; CROISE = {"F15": f15, "F16": f16}
NOMS = {"F1": "Zone de bruit", "F2": "Cassure de l'ouverture", "F3": "Momentum temporel", "F4": "Tendance autour du VWAP", "F5": "Cassure des extrêmes récents", "F6": "Repli dans la tendance", "F7": "Retour à la moyenne", "F8": "Fausse cassure", "F9": "Compression puis expansion", "F10": "Fin de séance", "F11": "Calendrier", "F12": "Nuit", "F13": "Séance européenne", "F14": "Niveaux de la nuit", "F15": "L'ES en avance sur le NQ", "F16": "Force relative NQ contre ES", "M": "Modèle appris"}


def variantes(cle, D, X, Y=None):
    if cle in JOUR: return JOUR[cle](D, X)
    if cle in NUIT: return NUIT[cle](D, X)
    return AUTRES[cle](D, X) if cle in AUTRES else CROISE[cle](D, X, Y)
