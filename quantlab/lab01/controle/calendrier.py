"""Calendrier officiel des echeances (regles CME ecrites d'avance) et seances ecartees. AUCUN prix ici, sauf dans la verification finale (ecarts de niveau entre deux fichiers). AUCUN lien nuit -> jour."""
import os
import numpy as np, pandas as pd
from pandas.tseries.holiday import AbstractHolidayCalendar, Holiday, USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay, USLaborDay, USThanksgivingDay, nearest_workday
class Feries(AbstractHolidayCalendar):
    rules = [Holiday("an", month=1, day=1, observance=nearest_workday), USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay, Holiday("juin", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
             Holiday("juillet", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay, Holiday("noel", month=12, day=25, observance=nearest_workday)]
def feries(a, b): return Feries().holidays(pd.Timestamp(a), pd.Timestamp(b))
def jours_ouvres(a, b): return pd.bdate_range(a, b).difference(feries(a, b))
def courtes(a, b):
    """Veilles et lendemains de fete a cloture avancee : 3 juillet, lendemain de Thanksgiving, 24 decembre."""
    out = []
    for an in range(pd.Timestamp(a).year, pd.Timestamp(b).year + 1):
        th = [x for x in feries(f"{an}-11-01", f"{an}-11-30")][-1]; out += [pd.Timestamp(an, 7, 3), th + pd.Timedelta(days=1), pd.Timestamp(an, 12, 24)]
    return pd.DatetimeIndex([x for x in out if x.dayofweek < 5 and pd.Timestamp(a) <= x <= pd.Timestamp(b)])
def echeances(m, a, b, ouvres):
    """Date pivot du changement de contrat. Petrole : 3 jours ouvres avant le 25 du mois. Essence, fioul : dernier jour ouvre du mois. Metaux : dernier jour ouvre du mois qui precede un mois de livraison actif."""
    actifs = {"GC": (2, 4, 6, 8, 10, 12), "SI": (3, 5, 7, 9, 12), "HG": (3, 5, 7, 9, 12), "PL": (1, 4, 7, 10)}
    out = []
    for p in pd.period_range(pd.Timestamp(a) - pd.DateOffset(months=1), pd.Timestamp(b) + pd.DateOffset(months=1), freq="M"):
        du_mois = ouvres[(ouvres >= p.start_time) & (ouvres <= p.end_time.normalize())]
        if len(du_mois) == 0: continue
        if m == "CL":
            j25 = pd.Timestamp(p.year, p.month, 25); base = ouvres[ouvres <= j25]; out.append(base[-4] if j25 in ouvres else ouvres[ouvres < j25][-4])
        elif m in ("RB", "HO"): out.append(du_mois[-1])
        elif (p + 1).month in actifs[m]: out.append(du_mois[-1])
    return pd.DatetimeIndex(sorted(set(out)))
def fenetre(ech, ouvres, avant, apres):
    pos = ouvres.get_indexer(ech); ok = pos >= 0; assert ok.all(), ech[~ok]
    ens = {ouvres[i] for k in pos for i in range(k - avant, k + apres + 1) if 0 <= i < len(ouvres)}; return pd.DatetimeIndex(sorted(ens))
if __name__ == "__main__":
    A, B = "2024-04-01", "2026-12-31"; ouv = jours_ouvres(A, B)
    for m in ("CL", "RB", "GC", "SI", "HG", "PL"): print(m, " ".join(x.strftime("%y-%m-%d") for x in echeances(m, "2024-06-01", "2026-10-31", ouv)))
    print("courtes", " ".join(x.strftime("%y-%m-%d") for x in courtes("2024-06-01", "2026-10-31"))); print("feries", " ".join(x.strftime("%y-%m-%d") for x in feries("2024-06-01", "2026-10-31")))
