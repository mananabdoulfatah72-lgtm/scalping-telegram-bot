"""Quel contrat Yahoo cote-t-il ? Comparaison, seance par seance, avec les minutes des vrais futures (or, petrole) et les heures ES, NQ.
On compare seulement des NIVEAUX de prix pris a la meme heure dans deux fichiers. AUCUN lien nuit -> jour."""
import os
import numpy as np, pandas as pd
D = os.path.join(os.environ["P"], "lab01", "donnees")
def yahoo(m): return pd.read_csv(f"{D}/heure/{m}.csv.gz", parse_dates=["t"]).set_index("t")
for m in ("GC", "CL"):
    y = yahoo(m); u = pd.read_csv(f"{D}/minute/{m}.csv.gz", parse_dates=["t"]).set_index("t")
    y9, u9 = y[y.index.hour == 9], u[(u.index.hour == 9) & (u.index.minute == 0)]
    y9.index, u9.index = y9.index.normalize(), u9.index.normalize()
    e = pd.DataFrame({"y": y9.o, "u": u9.o, "contrat": u9.contrat}).dropna(); e["pb"] = (e.y / e.u - 1) * 1e4
    memes = e.pb.abs() < 3
    print(f"\n=== {m} : {len(e)} seances comparees a 9 h ; ecart < 3 pb : {memes.mean():.1%} ; mediane {e.pb.abs().median():.2f} pb")
    aut = e[~memes]; g = (aut.index.to_series().diff().dt.days > 5).cumsum()
    for _, b in aut.groupby(g): print(f"   autre contrat : {b.index[0]:%Y-%m-%d} -> {b.index[-1]:%Y-%m-%d}, {len(b)} seances, ecart median {b.pb.median():+.1f} pb")
    # meme heure sur les autres heures : alignement de l'horloge
    for h in (10, 11, 12, 13):
        a = y[y.index.hour == h].o; b = u[(u.index.hour == h) & (u.index.minute == 0)].o; x = pd.DataFrame({"a": a, "b": b}).dropna(); print(f"   {h} h : ecart median {((x.a / x.b - 1) * 1e4).abs().median():.2f} pb sur {len(x)}", end=" |")
    print()
for m, f in (("ES", "ES_1h"), ("NQ", "NQ_1h")):
    y = yahoo(m); u = pd.read_csv(f"{D}/indices/{f}.csv.gz", parse_dates=["t"]).set_index("t")
    e = pd.DataFrame({"y": y.o, "u": u.o}).dropna(); e["pb"] = (e.y / e.u - 1) * 1e4; memes = e.pb.abs() < 3
    print(f"\n=== {m} : {len(e)} heures comparees ; ecart < 3 pb : {memes.mean():.1%} ; mediane {e.pb.abs().median():.2f} pb")
    j = e[~memes]; s = (j.index + pd.Timedelta(hours=6)).normalize(); n = pd.Series(1, index=s).groupby(level=0).sum(); n = n[n >= 12]
    print("   seances ou le contrat differe :", " ".join(x.strftime("%Y-%m-%d") for x in n.index))
