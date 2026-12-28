"""Prix INVENTES, dans le meme format et aux memes heures que les vrais fichiers. Seules les heures presentes (et les numeros de contrat des indices) viennent des vrais fichiers : aucun vrai prix n'est lu.
Un effet choisi peut etre plante : pendant la seance de 9 h a 15 h, chaque marche derive de -beta x (son mouvement de nuit - la moyenne des marches), en ecarts-types. beta > 0 : retour ; beta < 0 : continuation ; 0 : rien."""
import glob, os
import numpy as np
import pandas as pd
import calendrier as K

NUIT, JOUR = {"CL": 120, "RB": 110, "HO": 110, "GC": 55, "SI": 110, "HG": 80, "PL": 90, "ES": 45, "NQ": 60}, {"CL": 150, "RB": 130, "HO": 130, "GC": 65, "SI": 140, "HG": 105, "PL": 135, "ES": 75, "NQ": 100}          # ecarts-types inventes, points de base
BLOC = {"CL": "e", "RB": "e", "HO": "e", "GC": "m", "SI": "m", "HG": "m", "PL": "m", "ES": "i", "NQ": "i"}; RHO = .6; PRIX = {"CL": 75., "RB": 2.2, "HO": 2.4, "GC": 2500., "SI": 30., "HG": 4.3, "PL": 1000., "ES": 5000., "NQ": 18000.}


def marches(temps, beta, rng, minutes):
    """temps : marche -> heures de New York des barres. Rend marche -> tableau o, h, l, c."""
    tout = pd.DatetimeIndex(sorted(set().union(*temps.values()))); F = {b: pd.Series(rng.standard_normal(len(tout)), index=tout) for b in "emi"}; R, S = {}, {}
    for m, t in temps.items():
        h = t.hour; nuit = (h >= 18) | (h < 8); jour = (h >= 9) & (h < 15); s = np.where(nuit, NUIT[m] / np.sqrt(14 * 60 / minutes), JOUR[m] / np.sqrt(6 * 60 / minutes)); e = np.sqrt(RHO) * F[BLOC[m]].reindex(t).values + np.sqrt(1 - RHO) * rng.standard_normal(len(t))
        r = pd.Series(s * e, index=t); j = (t + pd.Timedelta(hours=6)).normalize(); R[m] = (r, j, jour); S[m] = r[nuit].groupby(j[nuit]).sum() / NUIT[m]
    Z = pd.DataFrame({m: S[m] for m in temps if BLOC[m] != "i"}); D = Z.sub(Z.mean(axis=1), axis=0) if Z.shape[1] else Z; out = {}
    for m, (r, j, jour) in R.items():
        r = r.copy()
        if BLOC[m] != "i": r[jour] += (-beta * D[m].reindex(j[jour]).fillna(0.).values * JOUR[m] / (6 * 60 / minutes))
        c = PRIX[m] * np.exp(np.cumsum(r.values) / 1e4 * 1.); o = np.concatenate([[PRIX[m]], c[:-1]]); a = np.abs(rng.standard_normal((2, len(c)))) * 6 / 1e4
        out[m] = pd.DataFrame(dict(o=o, h=np.maximum(o, c) * (1 + a[0]), l=np.minimum(o, c) * (1 - a[1]), c=c), index=r.index)
    return out


def heures(f): return pd.read_csv(f, usecols=["t"], parse_dates=["t"]).t


def ecrire(d, t, f, **plus): os.makedirs(os.path.dirname(f), exist_ok=True); pd.DataFrame(dict(t=np.asarray(t), **{k: d[k].values for k in "ohlc"}, **plus)).to_csv(f, index=False, compression=dict(method="gzip", compresslevel=1))


def fabriquer(vrais, sortie, beta, graine, melanger, P):
    """Ecrit un dossier complet de prix inventes. `melanger` : pendant les fenetres de changement d'echeance, chaque seance passe pendant 4 a 16 heures de suite sur une echeance voisine, 2 % plus chere (le defaut observe dans les vrais fichiers).
    `melanger` = 2 : en plus, 15 % de toutes les seances, jours feries compris, passent sur une echeance dont l'ecart vaut 0,3 a 3 amplitudes habituelles, et 1 % des barres manquent. Ce jeu sert a comparer les deux programmes sur des fichiers tres abimes."""
    rng = np.random.default_rng(graine); V = P["paniers"]["validation"]["marches"]; T = {m: pd.DatetimeIndex(heures(f"{vrais}/heure/{m}.csv.gz")) for m in V}; Q = marches(T, beta, rng, 60)
    for m in V:
        d = Q[m]
        if melanger:
            j = (d.index + pd.Timedelta(hours=6)).normalize(); w = np.zeros(len(d), bool); d = d.copy()
            for x in np.unique(np.asarray(j[j.isin(K.fenetre(m, j[0], j[-1], 3, 0))])): i = np.flatnonzero(j == x); a = rng.integers(0, len(i)); w[i[a:a + rng.integers(4, 17)]] = True
            d.loc[w, list("ohlc")] *= 1.02
        if melanger == 2:
            ampleur = np.median(np.log(d.h / d.l)); seances = np.unique(np.asarray(j))
            for x in rng.choice(seances, round(.15 * len(seances)), replace=False): i = np.flatnonzero(j == x); a = rng.integers(0, len(i)); d.iloc[i[a:a + rng.integers(1, 13)], [d.columns.get_loc(k) for k in "ohlc"]] *= np.exp(rng.choice([-1, 1]) * rng.uniform(.3, 3) * ampleur)
            d = d[rng.random(len(d)) > .01]
        ecrire(d, d.index, f"{sortie}/heure/{m}.csv.gz", v=1)
    I = {m: pd.read_csv(f"{vrais}/indices/{m}_1h.csv.gz", usecols=["t", "contrat"], parse_dates=["t"]) for m in P["indices"]}; Q = marches({m: pd.DatetimeIndex(I[m].t) for m in I}, 0., rng, 60)
    for m in I: ecrire(Q[m], I[m].t, f"{sortie}/indices/{m}_1h.csv.gz", v=1, contrat=I[m].contrat.values)
    U, N = {}, {}          # cotations : heures UTC dans les fichiers
    for m, x in P["cotations"].items(): U[m] = {os.path.basename(f): heures(f) for f in sorted(glob.glob(f"{vrais}/cotations/{x}_*.csv.gz"))}; u = pd.DatetimeIndex(pd.concat(U[m].values())); N[m] = u.tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)
    garde = {m: ~N[m].duplicated() for m in N}; Q = marches({m: N[m][garde[m]] for m in N}, beta, rng, 5)
    for m in U:
        plein = Q[m].reindex(N[m]); a = 0
        for f, t in U[m].items(): ecrire(plein.iloc[a:a + len(t)], t, f"{sortie}/cotations/{f}"); a += len(t)
    t = {m: pd.DatetimeIndex(heures(f"{vrais}/fonds/{f}.csv.gz")) for m, f in P["fonds"].items()}; jours = pd.DatetimeIndex(sorted(set().union(*(x.normalize() for x in t.values())))); g = {b: rng.standard_normal(len(jours)) for b in "em"}; Z = pd.DataFrame({m: np.sqrt(RHO) * g[BLOC[m]] + np.sqrt(1 - RHO) * rng.standard_normal(len(jours)) for m in t}, index=jours); D = Z.sub(Z.mean(axis=1), axis=0)
    for m, x in t.items():
        j = x.normalize(); premier = ~j.duplicated(); r = rng.standard_normal(len(x)) * JOUR[m] / np.sqrt(78); r[~premier & ((x.hour * 100 + x.minute) >= 935) & (x.hour < 15)] += (-beta * D[m].reindex(j).values * JOUR[m] / 65)[~premier & ((x.hour * 100 + x.minute) >= 935) & (x.hour < 15)]
        saut = np.where(premier, Z[m].reindex(j).values * NUIT[m], 0.); c = 100 * np.exp(np.cumsum(r + saut) / 1e4); o = c * np.exp(-r / 1e4); d = pd.DataFrame(dict(o=o, h=np.maximum(o, c) * 1.0004, l=np.minimum(o, c) * .9996, c=c)); ecrire(d, x, f"{sortie}/fonds/{P['fonds'][m]}.csv.gz", v=1000, n=10, vw=(o + c) / 2)
    for v in ("OVX", "GVZ"): x = heures(f"{vrais}/jour/{v}.csv.gz"); c = 30 * np.exp(.3 * np.sin(np.arange(len(x)) / 90) + .05 * rng.standard_normal(len(x))); d = pd.DataFrame(dict(o=c, h=c, l=c, c=c)); ecrire(d, x, f"{sortie}/jour/{v}.csv.gz", v=0)


if __name__ == "__main__":
    import json, sys
    nom, beta, graine, melanger = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]); fabriquer(os.environ["DONNEES"], os.path.join(os.environ["INVENTES"], nom), beta, graine, melanger, json.load(open("parametres.json"))); print(nom, "ecrit")
