"""2015, sans aucun prix : les themes tires du texte entier reconnaissent-ils les jours de grande nouvelle economique ?
Reperes connus d'avance : jours de Fed (liste officielle du projet) et premiers vendredis du mois (chiffres de l'emploi americain, publies a 8 h 30)."""
import gzip, json, os, glob, datetime as dt, collections, numpy as np
D = np.load(os.environ["REGULARITE_CACHE"] + "/donnees.npz", allow_pickle=True); fed = dict(zip(D["J"].astype(str), D["fed"].astype(bool))); L = []; b = None
for f in sorted(glob.glob(os.environ["ALPHA_CACHE"] + "/themes/2015-*.json.gz")):
    x = json.load(gzip.open(f, "rt")); j = os.path.basename(f)[:10]; b = {k: 1 << i for i, k in enumerate(x["bits"])}; c = collections.Counter(); n = ok = 0
    for r in x["fichiers"]:
        if r["etat"] != "lu": continue
        p = dt.datetime.fromisoformat(r["depot"])
        if p.date().isoformat() != j or p.time() > dt.time(10, 55): continue
        ok += 1; n += r["articles"]; c.update({int(k): v for k, v in r["masques"].items()})
    if ok >= 10: L.append((j, ok, n, c))
J = [l[0] for l in L]; w = np.array(J, "datetime64[D]").astype(int) % 7; F = np.array([fed[j] for j in J]); V = (w == 1) & (np.array([int(j[8:]) for j in J]) <= 7); N = np.array([l[2] for l in L]); us = b["etats_unis"]
def nb(noms, pays=True, mini=1):
    m = [b[k] for k in noms]; return np.array([sum(v for k, v in l[3].items() if (not pays or k & us) and sum(bool(k & q) for q in m) >= mini) for l in L])
def rg(a, n=60, m=40): return np.array([np.nan if i < m else (a[max(0, i - n):i] < a[i]).mean() + .5 * (a[max(0, i - n):i] == a[i]).mean() for i in range(len(a))])
# dates officielles de 2015 : inflation (fichiers cpi_MMJJ2015 et calendrier du Bureau of Labor Statistics), emploi (fichiers empsit et liste des declarations du meme bureau ; 09-04 et 11-06 : premier vendredi du mois)
CPI = np.isin(J, ["2015-" + x for x in ("04-17", "05-22", "06-18", "07-17", "08-19", "09-16", "10-15", "11-17")]); EMP = np.isin(J, ["2015-" + x for x in ("05-08", "06-05", "07-02", "08-07", "09-04", "10-02", "11-06", "12-04")]); LF = np.r_[False, F[:-1]]; GRAND = CPI | EMP | F | LF
E = ("inflation", "emploi", "taux", "banque_centrale", "monetaire", "douane", "croissance"); print(len(J), "seances lisibles | articles par matinee, mediane", int(np.median(N)))
for k in b: x = nb((k,)); r = rg(x / N); print(f"  {k:16s} mediane {int(np.median(x)):6d} (de {int(x.min())} a {int(x.max())}) | rang moyen : emploi {np.nanmean(r[EMP]):.2f} inflation {np.nanmean(r[CPI]):.2f} Fed {np.nanmean(r[F]):.2f} lendemain de Fed {np.nanmean(r[LF]):.2f}")
def juge(nom, x):
    r = rg(x); ok = ~np.isnan(r); o = ok & ~GRAND; sd = r[o].std(ddof=1); m = lambda q: f"{r[ok & q].mean():.2f} ({(r[ok & q].mean() - r[o].mean()) / (sd / np.sqrt((ok & q).sum())):4.1f})"; g = ok & GRAND
    print(f"{nom:46s} emploi {m(EMP)} inflation {m(CPI)} Fed {m(F)} lendemain Fed {m(LF)} | ENSEMBLE {m(GRAND)} sur {int(g.sum())} j, au-dessus de la mediane {np.mean(r[g] > .5):.0%} contre {np.mean(r[o] > .5):.0%} | lun-ven {[round(float(r[ok & (w == d)].mean()), 2) for d in (4, 5, 6, 0, 1)]}")
    return r
R = {}
for pays in (True, False):
    for m in (1, 2, 3): R[pays, m] = juge(f"{m} theme(s) ou plus, {'Etats-Unis' if pays else 'tous pays'}, part", nb(E, pays, m) / N)
juge("somme des 7 themes, Etats-Unis, part", np.sum([nb((k,)) for k in E], 0) / N); r = np.mean([rg(nb((k,)) / N) for k in E], 0); juge("moyenne des 7 rangs, Etats-Unis", r)
print("SECONDAIRE"); juge("guerre ou petrole, Etats-Unis, part", nb(("guerre", "petrole")) / N); juge("bourse, Etats-Unis, part", nb(("bourse",)) / N); juge("resultats d'entreprises, Etats-Unis, part", nb(("resultats",)) / N)
r = R[True, 2]; print("plus hauts, 2 themes, Etats-Unis :", [J[i][5:] for i in np.argsort(np.where(np.isnan(r), -1, r))[::-1][:14]])
