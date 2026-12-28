"""Evaluation de l'archive des nouvelles, annee par annee, sans aucun prix : fichiers, heures reelles de depot, nombre d'articles importants, reconnaissance des jours d'annonce.
Article important : il parle des Etats-Unis et d'au moins trois des sept sujets economiques (regle choisie sur 2015 seulement)."""
import gzip, json, os, glob, sys, datetime as dt, collections, numpy as np
from concurrent.futures import ProcessPoolExecutor
ECO = ("inflation", "emploi", "taux", "banque_centrale", "monetaire", "douane", "croissance"); SEC = ("guerre", "petrole"); LIMITE = dt.time(10, 55); FICHIERS_MIN, FENETRE, DEBUT = 10, 12, 8


def lire(f):
    x = json.load(gzip.open(f, "rt")); j = os.path.basename(f)[:10]; b = {k: 1 << i for i, k in enumerate(x["bits"])}; us = b["etats_unis"]; e = [b[k] for k in ECO]; s = sum(b[k] for k in SEC); r = dict(jour=j, lus=0, absents=0, illisibles=0, retard=0, bons=0, articles=0, important=0, secondaire=0, bourse=0, delais=[])
    for q in x["fichiers"]:
        if q["etat"] != "lu": r["absents" if q["etat"] == "absent" else "illisibles"] += 1; continue
        r["lus"] += 1; p = dt.datetime.fromisoformat(q["depot"]); n = dt.datetime.strptime(q["nom"], "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc); r["delais"].append((p - n).total_seconds() / 60)
        if p.date().isoformat() != j or p.time() > LIMITE: r["retard"] += 1; continue
        r["bons"] += 1; r["articles"] += q["articles"]
        for k, v in q["masques"].items():
            k = int(k)
            if k & us:
                if sum(bool(k & m) for m in e) >= 3: r["important"] += v
                if k & s: r["secondaire"] += v
                if k & b["bourse"]: r["bourse"] += v
    return r


def rang(a, valide, w):
    """Rang (0 a 1) parmi les 12 memes jours de semaine lisibles precedents (lundi avec lundis...) ; vide avant 8. Le jour lui-meme n'entre jamais dans la comparaison. Matin charge = rang > 0,5."""
    o = np.full(len(a), np.nan); v = {}
    for i in range(len(a)):
        if not valide[i]: continue
        z = np.array(v.setdefault(int(w[i]), [])[-FENETRE:]); o[i] = np.nan if len(z) < DEBUT else (z < a[i]).mean() + .5 * (z == a[i]).mean(); v[int(w[i])].append(a[i])
    return o


def tout():
    F = sorted(glob.glob(os.environ["ALPHA_CACHE"] + "/themes/20*.json.gz"))
    with ProcessPoolExecutor(3) as ex: return list(ex.map(lire, F, chunksize=30))
if __name__ == "__main__":
    R = tout(); J = np.array([r["jour"] for r in R]); an = np.array([j[:4] for j in J]); ok = np.array([r["bons"] >= FICHIERS_MIN for r in R]); N = np.array([max(r["articles"], 1) for r in R], float); g = lambda k: np.array([r[k] for r in R], float); D = np.load(os.environ["REGULARITE_CACHE"] + "/donnees.npz", allow_pickle=True); fed = dict(zip(D["J"].astype(str), D["fed"].astype(bool)))
    F = np.array([fed[j] for j in J]); LF = np.r_[False, F[:-1]]; w = np.array(J, "datetime64[D]").astype(int) % 7; EMP = (w == 1) & (np.array([int(j[8:]) for j in J]) <= 7); G = F | LF | EMP; x = rang(g("important") / N, ok, w); s = rang(g("secondaire") / N, ok, w)
    nq = dict(zip(D["J"].astype(str), D["NQ_complete"].astype(bool))); nq = np.array([nq[j] for j in J]); lisible = ok & ~np.isnan(x); H = x > .5; O = {"annees": {}, "periodes": {}}; pc = lambda k, y=x: round(100 * float(np.mean(y[k & ok & ~np.isnan(y)] > .5)), 1) if (k & ok & ~np.isnan(y)).any() else None
    for a in sorted(set(an)):
        q = an == a; d = np.concatenate([R[i]["delais"] for i in np.flatnonzero(q)]); O["annees"][a] = dict(seances=int(q.sum()), lisibles=int((q & ok).sum()), fichiers_lus=int(g("lus")[q].sum()), absents=int(g("absents")[q].sum()), illisibles=int(g("illisibles")[q].sum()), retard=int(g("retard")[q].sum()), delai=[round(float(v), 1) for v in np.percentile(d, (.5, 50, 99.5))], delai_extremes=[round(float(d.min()), 1), round(float(d.max()), 1)], plus_d_une_heure=int((d > 60).sum()),
            articles=int(np.median(g("articles")[q & ok])), importants=int(np.median(g("important")[q & ok])), secondaires=int(np.median(g("secondaire")[q & ok])), jours_annonce=int((q & G & lisible).sum()), annonces=pc(q & G), autres=pc(q & ~G), emploi=pc(q & EMP), fed=pc(q & F), lendemain_fed=pc(q & LF), secondaire_annonces=pc(q & G, s), secondaire_autres=pc(q & ~G, s), charges=pc(q))
    for nom, a, b in (("validation", "2016-01-01", "2022-12-31"), ("final", "2023-01-01", "2026-12-23")):
        q = (J >= a) & (J <= b); u = q & lisible & nq; O["periodes"][nom] = dict(seances_nq=int((q & nq).sum()), utilisables=int(u.sum()), charges=int((u & H).sum()), calmes=int((u & ~H).sum()), annonces=pc(q & G), autres=pc(q & ~G), jours_annonce=int((q & G & lisible).sum()), secondaire_annonces=pc(q & G, s), secondaire_autres=pc(q & ~G, s), semaine=[pc(q & (w == d)) for d in (4, 5, 6, 0, 1)], accord_secondaire=round(100 * float(np.mean((x > .5)[q & lisible] == (s > .5)[q & lisible])), 1))
    q = an > "2015"; T = np.concatenate([r["delais"] for r in R]); O["delais"] = dict(fichiers=len(T), centre_99=[round(float(v), 1) for v in np.percentile(T, (.5, 99.5))], extremes=[round(float(T.min()), 1), round(float(T.max()), 1)], plus_d_une_heure=int((T > 60).sum())); O["seances_attendues"] = int((D["J"].astype(str) >= "2015-02-19").sum()); O["ensemble"] = dict(annonces=pc(q & G), autres=pc(q & ~G), jours_annonce=int((q & G & lisible).sum()), secondaire_annonces=pc(q & G, s), secondaire_autres=pc(q & ~G, s)); print("2016 et apres", O["ensemble"])
    json.dump(O, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gdelt.json"), "w"), indent=1); [print(k, v) for k, v in O["annees"].items()]; [print(k, v) for k, v in O["periodes"].items()]
