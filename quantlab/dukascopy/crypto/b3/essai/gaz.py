"""Batterie 3 : jouer le gaz naturel (fonds UNG a la place du contrat MNG) dans le sens de la revision de la nuit, de 9 h 35 a 15 h 55. Statistiques : memes fonctions que la batterie 1, importees sans modification."""
import os, sys
import numpy as np, pandas as pd
P_ = os.environ["P"]; sys.path.append(P_ + "/crypto/essai")
import mesure as M, donnees as B1          # programmes scelles de la batterie 1
from calcul import habituel
import demande

SENS = {"direct": 1, "inverse": -1}; DOSSIER = P_ + "/crypto/b3/donnees"


def prix(coupe):
    """Ouvertures des bougies de 5 minutes du fonds UNG, une ligne par seance pleine du CME, et derniere cloture de la seance de Bourse precedente."""
    d = pd.read_csv(P_ + "/labo/donnees/etf5/UNG.csv.gz", usecols=["t", "o", "c"]); t = pd.to_datetime(d.t); d = d.assign(j=t.dt.normalize(), h=t.dt.strftime("%H:%M")); d = d[d.j <= pd.Timestamp(coupe)]; assert not d.duplicated(["j", "h"]).any() and (d[["o", "c"]] > 0).all().all()
    J = pd.DatetimeIndex(sorted(d.j.unique())); pleines = set(B1.seances("2016-01-04", pd.Timestamp(coupe))); pause = pd.Series(J, J).diff().dt.days > 1; J = J[[x in pleines for x in J]]; return dict(o=d.pivot(index="j", columns="h", values="o").reindex(J), veille=d.groupby("j").c.last().shift(1).reindex(J), pause=pause.reindex(J))


def charger(P, etape, meteo=None, cours=None):
    coupe = P["periodes"][etape][1]; j, T, w = meteo(coupe) if meteo else demande.lire(DOSSIER + "/gefs", DOSSIER + "/villes.csv", coupe, P["demande"]); x = cours(coupe) if cours else prix(coupe); return dict(jours=j, T=T, poids=w, **x)


def jouer(D, P, seuil=None, memoire=None, jours=None, entree=None):
    """Une ligne par seance : position du sens direct, gain brut et frais en mouvements habituels de la fenetre, reaction deja faite avant l'entree."""
    p, f = P["demande"], P["fenetre"]; z = pd.Series(demande.ecart(demande.revision(D["T"], D["poids"], p, jours), p, memoire), D["jours"]).reindex(D["o"].index).to_numpy(); a, b = D["o"][entree or f["entree"]].to_numpy(), D["o"][f["sortie"]].to_numpy(); r = b / a - 1; u = habituel(r, P["mouvement_habituel"]); s = np.where(np.isfinite(z) & (np.abs(z) >= (seuil or p["seuil"])), np.sign(z), 0.); ok = (s != 0) & np.isfinite(r) & np.isfinite(u)
    n = D["o"][f["entree"]].to_numpy() / D["veille"].to_numpy() - 1; return pd.DataFrame(dict(z=z, position=np.where(ok, s, 0.), brut=np.where(ok, s * r / u, 0.), cout=np.where(ok, P["frais_pb"] / 1e4 / u, 0.), severe=np.where(ok, P["frais_severes_pb"] / 1e4 / u, 0.), joue=ok.astype(float), variation=r / u, frais=P["frais_pb"] / 1e4 / u, nuit=n / habituel(n, P["mouvement_habituel"]), pause=D["pause"].to_numpy()), D["o"].index)


def hasard(d, sens, P):
    """Meme suite de positions, decalee en rond dans la periode de tous les decalages d'au moins 20 seances."""
    Z = P["statistique"]; e = d.iloc[np.flatnonzero(d.position != 0)[0]:]; T = len(e); q = np.arange(Z["decalage_minimum"], T - Z["decalage_minimum"] + 1); s = sens * e.position.to_numpy()[(np.arange(T) - q[:, None]) % T]; ok = np.isfinite(e.variation.to_numpy()); s = s * ok; return M.t_(s * np.where(ok, e.variation, 0.) - np.abs(s) * np.where(ok, e.frais, 0.), (s != 0).astype(float), Z["retards_nw"])[1]


def etude(d, sens, P):
    """Tous les chiffres d'un sens sur les seances de d."""
    k = np.arange(len(d)); r = M.resume(d.brut.to_numpy(), d.cout.to_numpy(), d.joue.to_numpy(), k, sens, P)
    if r["t"] is None: return r
    g = (sens * d.brut - d.cout) * d.joue; j = d.joue > 0; h = hasard(d, sens, P); r["hasard"] = dict(tirages=len(h), rang=float((h < r["t"]).mean()), t_median=float(np.median(h))); r["net_severe"] = float((sens * d.brut - d.severe)[j].mean()); r["annees"] = {int(a): (float(x.sum()), int(j[x.index].sum())) for a, x in g.groupby(d.index.year)}
    froid, pause = d.index.month.isin(P["hiver"]), d.pause.to_numpy(bool); r["hiver"], r["ete"], r["apres_une_pause"], r["lendemain"] = [dict(trades=int(j[m].sum()), net=float(g[m][j[m]].mean())) for m in (froid, ~froid, pause, ~pause)]; n = (sens * d.position * d.nuit)[j].dropna(); r["avant_l_entree"] = dict(moyenne=float(n.mean()), t=float(n.mean() / n.std(ddof=1) * np.sqrt(len(n)))); return r


def periode(d, a, b): return d[(d.index >= pd.Timestamp(a)) & (d.index <= pd.Timestamp(b))]


def decouverte(P, **monde):
    d = periode(jouer(charger(P, "decouverte", **monde), P), *P["periodes"]["decouverte"]); r = {f"W01/{q}": etude(d, s, P) for q, s in SENS.items()}; g = {q: ((s * d.brut - d.cout) * d.joue).tolist() for q, s in SENS.items()}; return dict(essais=r, survivantes=[k for k, m in r.items() if m["t"] is not None and m["t"] >= P["decision"]["t_decouverte"]], suite=dict(jours=[str(x.date()) for x in d.index], **g))


def validation(P, dec, **monde):
    D = charger(P, "validation", **monde); c = P["decision"]; V = []; per = P["periodes"]; tout = (per["decouverte"][0], per["validation"][1])
    for cle in dec["survivantes"]:
        s = SENS[cle.split("/")[1]]; d = jouer(D, P); refait = etude(periode(d, *per["decouverte"]), s, P); assert refait["trades"] == dec["essais"][cle]["trades"] and abs(refait["t"] - dec["essais"][cle]["t"]) < 1e-9, "la decouverte refaite avec toutes les donnees change : une position lit le futur"
        v, e = etude(periode(d, *per["validation"]), s, P), etude(periode(d, *tout), s, P); vo = {f"{k}={x}": etude(periode(jouer(D, P, **{k: x}), *tout), s, P).get("net") for k, L in P["voisins"].items() for x in L}; an = [z for z, n in e["annees"].values() if n]; m = v["t"] is not None
        so = dict(hasard=e["hasard"]["rang"] >= c["rang_hasard"], annees=c["annees_positives"][1] * sum(z > 0 for z in an) >= c["annees_positives"][0] * len(an), meilleurs=m and v["sans_meilleurs"] > 0, voisins=None not in vo.values() and min(vo.values()) > 0 and np.mean(list(vo.values())) >= c["voisins_part"] * e["net"], severe=e["net_severe"] > 0); so = {k: bool(x) for k, x in so.items()}
        verdict = "non conclue" if not m or v["trades"] < c["trades_minimum"] else "rejetée à la validation" if v["net"] <= 0 else "non conclue" if v["t"] < c["t_validation"] else "retenue" if e["t"] >= c["t_ensemble"] and all(so.values()) else "indice"; V.append(dict(essai=cle, verdict=verdict, validation=v, ensemble=e, voisins=vo, solidite=so))
    return dict(verdicts=V)
