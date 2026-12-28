"""Jours ouvres, demi-seances et changements d'echeance, calcules a partir des regles du CME ecrites d'avance. Aucun prix ici."""
import pandas as pd
from pandas.tseries.holiday import AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr, USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday

LIVRAISONS = {"GC": (2, 4, 6, 8, 10, 12), "SI": (3, 5, 7, 9, 12), "HG": (3, 5, 7, 9, 12), "PL": (1, 4, 7, 10)}          # mois de livraison actifs des metaux


class Feries(AbstractHolidayCalendar):
    rules = [Holiday("nouvel an", month=1, day=1, observance=nearest_workday), USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
             Holiday("19 juin", month=6, day=19, start_date="2022-01-01", observance=nearest_workday), Holiday("4 juillet", month=7, day=4, observance=nearest_workday),
             USLaborDay, USThanksgivingDay, Holiday("noel", month=12, day=25, observance=nearest_workday)]


def feries(debut, fin): return Feries().holidays(pd.Timestamp(debut), pd.Timestamp(fin))


def jours_ouvres(debut, fin): return pd.bdate_range(debut, fin).difference(feries(debut, fin))


def demi_seances(debut, fin):
    """3 juillet, lendemain de Thanksgiving, 24 decembre : le marche ferme avant 15 h."""
    a, b = pd.Timestamp(debut), pd.Timestamp(fin); out = []
    for an in range(a.year, b.year + 1):
        thanksgiving = feries(f"{an}-11-01", f"{an}-11-30")[-1]; out += [pd.Timestamp(an, 7, 3), thanksgiving + pd.Timedelta(days=1), pd.Timestamp(an, 12, 24)]
    return pd.DatetimeIndex([x for x in out if a <= x <= b])


def seances_pleines(debut, fin): return jours_ouvres(debut, fin).difference(demi_seances(debut, fin))


def echeances(marche, debut, fin):
    """Date pivot du changement d'echeance. Petrole : 3 jours ouvres avant le 25 du mois (4 si le 25 n'est pas ouvre). Essence et fioul : dernier jour ouvre du mois.
    Metaux : dernier jour ouvre du mois qui precede un mois de livraison actif."""
    a, b = pd.Timestamp(debut) - pd.DateOffset(months=2), pd.Timestamp(fin) + pd.DateOffset(months=2); ouvres = jours_ouvres(a, b); out = []
    for p in pd.period_range(a + pd.DateOffset(months=1), b - pd.DateOffset(months=1), freq="M"):
        mois = ouvres[(ouvres >= p.start_time) & (ouvres <= p.end_time.normalize())]
        if marche == "CL":
            j25 = pd.Timestamp(p.year, p.month, 25); out.append(ouvres[ouvres < j25][-3 if j25 in ouvres else -4])
        elif marche in ("RB", "HO"): out.append(mois[-1])
        elif (p + 1).month in LIVRAISONS[marche]: out.append(mois[-1])
    return pd.DatetimeIndex(sorted(set(out)))


def fenetre(marche, debut, fin, avant, apres):
    """Seances ecartees autour de chaque changement d'echeance : de `avant` jours ouvres avant la date pivot a `apres` jours ouvres apres."""
    ouvres = jours_ouvres(pd.Timestamp(debut) - pd.DateOffset(months=3), pd.Timestamp(fin) + pd.DateOffset(months=3)); pos = ouvres.get_indexer(echeances(marche, debut, fin)); assert (pos >= 0).all()
    return pd.DatetimeIndex(sorted({ouvres[i] for k in pos for i in range(k - avant, k + apres + 1)}))
