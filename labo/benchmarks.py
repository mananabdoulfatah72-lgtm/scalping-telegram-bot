"""Benchmarks figes, reecrits a part : Supertrend A (ATR 10, multiple 3, 5 minutes) et C inverse. Sert a comparer, jamais a decouvrir.
Sortie commune a toute strategie : table [jour, sens, m_in, m_out, entree, sortie, gain]."""
import numpy as np, pandas as pd
import donnees as D
VERSION = "1.0"; REF = 28143.5  # prix du NQ au 23 decembre 2026 : 1 MNQ exprime en dollars de cette date, comme dans les rapports


def nq_complet():
    """Archive Databento jusqu'au 23 sept. 2025, puis fichier du robot (Databento, puis Yahoo depuis le 30 sept. 2026) : meme montage que les rapports."""
    a, _ = D.table(*D.MINUTES["NQ"][:2]); b, _ = D.table(D._M, "zone/robot/nq_1min.csv.gz")
    d = pd.concat([a[a.t < "2025-09-24"], b[b.t >= "2025-09-24"]], ignore_index=True)[["t", "o", "h", "l", "c", "v"]]; pc = d.c.shift().where(d.t.str[:10] == d.t.str[:10].shift())
    for k in "ohl":  # faux prix : plus de 300 points et de 1 % d'ecart avec les deux clotures voisines
        f = np.minimum((d[k] - pc).abs(), (d[k] - d.c).abs()) > np.maximum(300, .01 * d.c); d.loc[f, k] = pc[f] if k == "o" else np.nan
    d["h"], d["l"] = d[["o", "h", "c"]].max(axis=1), d[["o", "l", "c"]].min(axis=1); return D.ranger(d, "NQ", 570, 960, 1, .25, 2.0, "montage")


def supertrend(m):
    c1 = pd.DataFrame(m.c).ffill(axis=1).bfill(axis=1).to_numpy(); o, h, l = (np.where(np.isnan(x), c1, x) for x in (m.o, m.h, m.l)); S = len(m.J); u = ~np.isnan(m.c); ok = u[:, 0] & u[:, -1] & (u.sum(1) >= 370)
    H, L, C = h.reshape(S, 78, 5).max(2).ravel(), l.reshape(S, 78, 5).min(2).ravel(), c1[:, 4::5].ravel(); n = len(C); dr = np.zeros(n, int); atr = up = dn = 0.0; d = 1
    for i in range(1, n):
        p = C[i - 1]; tr = max(H[i] - L[i], abs(H[i] - p), abs(L[i] - p)); atr = tr if i == 1 else (9 * atr + tr) / 10; a, b = (H[i] + L[i]) / 2 + 3 * atr, (H[i] + L[i]) / 2 - 3 * atr
        if i > 1:
            if p <= up: a = min(a, up)
            if p >= dn: b = max(b, dn)
            d = -1 if d > 0 and C[i] < b else 1 if d < 0 and C[i] > a else d
        up, dn = a, b; dr[i] = d if i >= 10 else 0
    st = np.zeros(n, int); so, cr = [], []  # structure : deux derniers sommets et creux confirmes par 3 bougies
    for i in range(6, n):
        if H[i - 3] == H[i - 6:i + 1].max(): so = [H[i - 3], *so[:1]]
        if L[i - 3] == L[i - 6:i + 1].min(): cr = [L[i - 3], *cr[:1]]
        if len(so) == len(cr) == 2: st[i] = 1 if so[0] > so[1] and cr[0] > cr[1] else -1 if so[0] < so[1] and cr[0] < cr[1] else 0
    T = []
    for s in np.flatnonzero(ok):
        pos = None
        for k in range(1, 77):
            x = dr[s * 78 + k - 1]; t = 5 * k
            if x and (pos is None or pos[0] != x):
                if pos: T.append((m.J[s], *pos[:2], t, pos[2], o[s, t], pos[3])); pos = None
                if t <= 360: pos = (x, t, o[s, t], bool(x * st[s * 78 + k - 1] <= 0))
        if pos: T.append((m.J[s], *pos[:2], 385, pos[2], c1[s, 384], pos[3]))
    T = pd.DataFrame(T, columns=["jour", "sens", "m_in", "m_out", "entree", "sortie", "c_inverse"]); T["gain"] = 2 * REF * T.sens * (T.sortie - T.entree) / T.entree - 3; return T
