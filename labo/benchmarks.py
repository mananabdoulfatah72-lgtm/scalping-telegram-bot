"""Benchmarks figes, reecrits a part : Supertrend A (ATR 10, multiple 3, 5 minutes) et C inverse. Sert a comparer, jamais a decouvrir.
Sortie commune a toute strategie : table [jour, sens, m_in, m_out, entree, sortie, gain]."""
import numpy as np, pandas as pd
import donnees as D
VERSION = "1.0"; REF = 28143.5  # prix du NQ au 23 decembre 2026 : 1 MNQ exprime en dollars de cette date, comme dans les rapports


def nq_complet():
    """Archive Databento jusqu'au 23 sept. 2025, puis fichier du robot (Databento, puis Yahoo depuis le 30 sept. 2026) : meme montage que les rapports."""
    a, _ = D.table(*D.MINUTES["NQ"][:2]); b, _ = D.table(D._M, "zone/robot/nq_1min.csv.gz")
    d = pd.concat([a[a.t < "2025-09-24"], b[b.t >= "2025-09-24"]], ignore_index=True)[["t", "o", "h", "l", "c", "v", "contrat"]]; pc = d.c.shift().where(d.t.str[:10] == d.t.str[:10].shift())
    for k in "ohl":  # faux prix : plus de 300 points et de 1 % d'ecart avec les deux clotures voisines
        f = np.minimum((d[k] - pc).abs(), (d[k] - d.c).abs()) > np.maximum(300, .01 * d.c); d.loc[f, k] = pc[f] if k == "o" else np.nan
    d["h"], d["l"] = d[["o", "h", "c"]].max(axis=1), d[["o", "l", "c"]].min(axis=1); return D.ranger(d, "NQ", 570, 960, 1, .25, 2.0, "montage")


def jour_court(j):
    """Fetes et demi-seances ou la zone ne trade pas (regle du robot, connue d'avance)."""
    import datetime as dt
    d = dt.date.fromisoformat(j); a, m, n, w = d.year, d.month, d.day, d.weekday(); ouvre, lundi = w < 5, w == 0
    return (m in (1, 2) and lundi and 15 <= n <= 21) or (m == 5 and lundi and n >= 25) or (m == 9 and lundi and n <= 7) or (a >= 2022 and m == 6 and ((n == 19 and ouvre) or (n == 18 and w == 4) or (n == 20 and lundi))) \
        or (m == 7 and ((n in (3, 4) and ouvre) or (n == 5 and lundi))) or (m == 11 and ((w == 3 and 22 <= n <= 28) or (w == 4 and 23 <= n <= 29))) or (m == 12 and n == 24 and ouvre)


def zone(m, sans_retour=False, q1=False, permis=None):
    """Zone de bruit d'origine du Bot 3 en 1, reecrite a part, sans filtre delta. Decision a la cloture des minutes 30, 60 ... 360 ; m_in, m_out = minute de decision ; prix = cloture de cette minute, comme le robot.
    sans_retour (C2) : plus d'entree dans un sens qui a perdu dans la seance. q1 (Q1) : achat refuse si l'ouverture est sous la veille, vente refusee si elle est au-dessus.
    permis : sens autorise par seance (1 achats seuls, -1 ventes seules, 0 les deux)."""
    u = ~np.isnan(m.c); ok = u[:, 0] & u[:, -1] & (u.sum(1) >= 370); c = pd.DataFrame(m.c).ffill(axis=1).to_numpy(); h, l = np.where(u, m.h, c), np.where(u, m.l, c); v = np.nan_to_num(m.v); vw = np.cumsum((h + l + c) / 3 * v, 1) / np.maximum(np.cumsum(v, 1), 1e-12); K = np.arange(30, 361, 30); mv = np.abs(c[:, K] / m.o[:, :1] - 1); T = []; passe = []
    for s in range(len(m.J)):
        veille = next((c[i, -1] for i in range(s - 1, -1, -1) if ok[i] or m.contrat[i] != m.contrat[s]), np.nan) if s else np.nan; i = next((i for i in range(s - 1, -1, -1) if ok[i] or m.contrat[i] != m.contrat[s]), None)
        if ok[s] and len(passe) >= 14 and i is not None and m.contrat[i] == m.contrat[s] and not jour_court(m.J[s]):
            sg = mv[passe[-14:]].mean(0); o0 = m.o[s, 0]; H, B = max(o0, veille), min(o0, veille); pos = None; perdu = 0; seul = permis[s] if permis is not None else np.sign(o0 - veille) if q1 else 0
            for k, q in enumerate(K):
                p = c[s, q]; a, b = H * (1 + sg[k]), B * (1 - sg[k])
                if pos and ((pos[0] > 0 and p <= max(a, vw[s, q])) or (pos[0] < 0 and p >= min(b, vw[s, q]))):
                    T.append((m.J[s], pos[0], pos[1], q, pos[2], p)); perdu = pos[0] if pos[0] * (p - pos[2]) < 1.5 else perdu; pos = None
                x = 1 if p > a else -1 if p < b else 0
                if pos is None and x and not (sans_retour and x == perdu) and x * seul >= 0: pos = (x, q, p)
            if pos: T.append((m.J[s], pos[0], pos[1], 389, pos[2], c[s, 389]))
        if ok[s]: passe.append(s)
    return pd.DataFrame(T, columns=["jour", "sens", "m_in", "m_out", "entree", "sortie"])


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
