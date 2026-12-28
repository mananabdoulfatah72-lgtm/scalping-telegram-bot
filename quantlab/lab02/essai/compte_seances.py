"""Quand le micro bitcoin est jouable dans un compte : entree de 18 h 10 a 11 h 10 (New York), sortie 4 heures plus tard, donc jamais apres 15 h 10 ; seances completes seulement ; jamais le week-end. Aucun prix ici."""
import pandas as pd
import calendrier as K


def new_york(h): return pd.DatetimeIndex(h).tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)


def seance(h, P):
    """Date de la seance du CME (elle commence la veille a 18 h, New York), ou absente si l'heure de decision n'est pas jouable."""
    C = P["contrat"]; l = new_york(h); j = (l + pd.Timedelta(hours=24 - C["premiere_heure_ny"])).normalize(); ok = ((l.hour >= C["premiere_heure_ny"]) | (l.hour <= C["derniere_heure_ny"])) & j.isin(K.seances_pleines("2020-01-01", "2028-12-31")); return pd.Series(j, index=range(len(j))).where(ok).to_numpy()
