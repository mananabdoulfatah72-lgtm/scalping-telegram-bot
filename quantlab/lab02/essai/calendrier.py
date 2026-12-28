"""Jours ouvres complets du CME, calcules a partir de regles ecrites d'avance. Aucun prix ici. Repris du premier test."""
import pandas as pd
from pandas.tseries.holiday import AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr, USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday


class Feries(AbstractHolidayCalendar):
    rules = [Holiday("nouvel an", month=1, day=1, observance=nearest_workday), USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay, Holiday("19 juin", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
             Holiday("4 juillet", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay, Holiday("noel", month=12, day=25, observance=nearest_workday)]


def seances_pleines(debut, fin):
    """Jours ouvres, sans les jours feries ni les demi-seances (3 juillet, lendemain de Thanksgiving, 24 decembre)."""
    a, b = pd.Timestamp(debut), pd.Timestamp(fin); feries = lambda x, y: Feries().holidays(pd.Timestamp(x), pd.Timestamp(y)); demi = []
    for an in range(a.year, b.year + 1): demi += [pd.Timestamp(an, 7, 3), feries(f"{an}-11-01", f"{an}-11-30")[-1] + pd.Timedelta(days=1), pd.Timestamp(an, 12, 24)]
    return pd.bdate_range(a, b).difference(feries(a, b)).difference(pd.DatetimeIndex(demi))
