"""Challenge 50K EOD lance le 28 septembre 2026, suite : 8 regles simples du laboratoire sur le NQ (voie A de la phase 8). Lecture CH-DEPART-REGLES, sans verdict. Usage : python labo/challenge_depart_labo.py. N'envoie aucun ordre."""
import decouverte as V8, donnees as D
from challenge_depart import *


def laboratoire():
    """Les 8 regles de la voie A jouables dans la journee sur le NQ, avec les prix jusqu'au 23 decembre. Rend J, X et les trades."""
    m0 = B.nq_complet(); garde = D.charger
    try: D.charger = lambda n, fin=None: m0; m = V8.Mkt("NQ")
    finally: D.charger = garde
    c = np.exp(m.lc / 1e4); op = np.exp(m.lo / 1e4); X = (op, np.exp(m.h / 1e4), np.exp(m.l / 1e4), c); n = len(m.J); fed = set(D.octets(*D.FED).decode().split()); ici = ~np.isnan(m.u); T = {}
    def simple(sens, a, b): q = ici & (np.nan_to_num(sens) != 0); i = np.flatnonzero(q); return np.c_[i, sens[q], np.full(len(i), a), np.full(len(i), b), op[i, a], c[i, b - 1], np.zeros(len(i)), np.zeros(len(i))]
    y, z = m.lc[:, 29] - m.veille, m.lc[:, 359] - m.veille; T["A01 mouvement du matin, 15 h 30 - 16 h"] = simple(np.sign(y), 360, 390); T["A02 mouvement du jour, 15 h 30 - 16 h"] = simple(np.sign(z), 360, 390); T["A03 meme regle, grand mouvement"] = simple(np.sign(z) * (np.abs(z) > m.u), 360, 390)
    a, b = m.h[:, :30].max(1), m.l[:, :30].min(1); q = m.v[:, :30].sum(1); fort = q > pd.Series(q).rolling(20).mean().shift(1).to_numpy(); l = []
    for s in np.flatnonzero(fort & ici):
        k = m.lc[s, 30:-2]; i = np.flatnonzero((k > a[s]) | (k < b[s]))
        if not len(i): continue
        k = 30 + i[0]; d = 1 if m.lc[s, k] > a[s] else -1; st = b[s] if d > 0 else a[s]; t = np.flatnonzero((m.l[s, k + 1:] <= st) if d > 0 else (m.h[s, k + 1:] >= st))
        if len(t): j = k + 1 + t[0]; x = min(st, m.lo[s, j]) if d > 0 else max(st, m.lo[s, j]); l.append((s, d, k + 1, j, op[s, k + 1], np.exp(x / 1e4), 2, 2))
        else: l.append((s, d, k + 1, 390, op[s, k + 1], c[s, 389], 0, 0))
    T["A04 cassure de la premiere demi-heure"] = np.array(l, float); se, ga = V8.cassure(m); v = T["A04 cassure de la premiere demi-heure"]; assert np.allclose(v[:, 1] * np.log(v[:, 5] / v[:, 4]) * 1e4, (se * ga)[v[:, 0].astype(int)], atol=1e-6) and len(v) == ((se != 0) & ici).sum()
    l = []
    for k in range(29, m.K - 30, 30): z = (m.lc[:, k] - m.lo[:, k - 29]) / (m.u * np.sqrt(30 / m.K)); l.append(simple(np.where(np.abs(z) > 2.5, -np.sign(z), 0), k + 1, k + 31))
    l = np.concatenate(l); T["A05 retour apres un mouvement extreme"] = l[np.lexsort((l[:, 2], l[:, 0]))]; T["A08 achat le matin des jours de Fed"] = simple(np.array([j in fed for j in m.J], float), 0, 270)
    d, f = V8.calendrier(m.J, m.m.J); T["A09 achat au changement de mois"] = simple(((d <= 2) | (f == 0)).astype(float), 0, 390); p = pd.Series(np.log(m.vol)); pr = (p + p.rolling(5).mean() + p.rolling(22).mean()) / 3; T["A12 achat quand la volatilite prevue est basse"] = simple((pr < pr.rolling(252).median()).shift(1, fill_value=False).to_numpy(float), 0, 390)
    return m.J, X, T


if __name__ == "__main__":
    J, X, T = laboratoire(); A = pd.DataFrame([dict(regle=n, famille="laboratoire", **juger(*depuis_aout(J, X, np.ones(len(J), bool), t))) for n, t in T.items()]); A.round(3).to_csv(R / "challenge_depart_labo.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); print(A.round(2).to_string())
