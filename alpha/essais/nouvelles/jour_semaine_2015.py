"""2015 seulement, sans prix : comparer la part d'articles importants aux 60 seances precedentes, ou aux 12 memes jours de semaine precedents ? But : que « beaucoup de nouvelles » ne veuille pas dire « jeudi ou vendredi »."""
import numpy as np, os, evaluer_gdelt as E
R = [r for r in E.tout() if r["jour"] < "2016"]; J = np.array([r["jour"] for r in R]); ok = np.array([r["bons"] >= E.FICHIERS_MIN for r in R]); a = np.array([r["important"] / max(r["articles"], 1) for r in R]); w = np.array(J, "datetime64[D]").astype(int) % 7
D = np.load(os.environ["REGULARITE_CACHE"] + "/donnees.npz", allow_pickle=True); fed = dict(zip(D["J"].astype(str), D["fed"].astype(bool))); F = np.array([fed[j] for j in J]); LF = np.r_[False, F[:-1]]
CPI = np.isin(J, ["2015-" + x for x in ("04-17", "05-22", "06-18", "07-17", "08-19", "09-16", "10-15", "11-17")]); EMP = np.isin(J, ["2015-" + x for x in ("05-08", "06-05", "07-02", "08-07", "09-04", "10-02", "11-06", "12-04")]); G = F | LF | CPI | EMP
def meme_jour_60(a):
    o = np.full(len(a), np.nan); v = []
    for i in range(len(a)):
        if ok[i]: z = np.array(v[-60:]); o[i] = np.nan if len(z) < 40 else (z < a[i]).mean() + .5 * (z == a[i]).mean(); v.append(a[i])
    return o
def meme_jour(a, n, mini):
    o = np.full(len(a), np.nan); v = {}
    for i in range(len(a)):
        if not ok[i]: continue
        z = np.array(v.setdefault(w[i], [])[-n:]); o[i] = np.nan if len(z) < mini else (z < a[i]).mean() + .5 * (z == a[i]).mean(); v[w[i]].append(a[i])
    return o
for nom, x in (("60 seances precedentes", meme_jour_60(a)), ("12 memes jours de semaine", meme_jour(a, 12, 8))):
    q = ~np.isnan(x); h = lambda m: f"{np.mean(x[q & m] > .5):.0%}"; sd = x[q & ~G].std(ddof=1); t = (x[q & G].mean() - x[q & ~G].mean()) / (sd / np.sqrt((q & G).sum()))
    print(f"{nom:28s} {int(q.sum())} seances | rang moyen des annonces {x[q & G].mean():.2f}, autres {x[q & ~G].mean():.2f}, t {t:.1f} | au-dessus de la normale : emploi {h(EMP)} ({int((q & EMP).sum())}), inflation {h(CPI)} ({int((q & CPI).sum())}), Fed {h(F)} ({int((q & F).sum())}), lendemain {h(LF)} ({int((q & LF).sum())}), ENSEMBLE {h(G)} ({int((q & G).sum())}), autres {h(~G)} | lun-ven {[h(w == d) for d in (4, 5, 6, 0, 1)]}")
