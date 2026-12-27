"""Une seule definition de la regularite pour tout le monde. Une semaine ou un mois sans gain compte comme non positif."""
import os, sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "labo"))          # en dernier : les modules d ici passent avant ceux du labo
import numpy as np, pandas as pd
import stats as T


def resume(g, J, pf=True):
    """g : gain net de chaque seance de la periode ; J : dates."""
    x = np.asarray(g, float); d = pd.to_datetime(J); s = pd.Series(x, d); n = len(x); w = s.resample("W-FRI"); w = w.sum()[w.count() > 0]; m = s.resample("MS").sum(); an = s.resample("YS").sum(); tot = x.sum(); tri = np.sort(x)[::-1]; c = np.cumsum(x); pic = np.maximum.accumulate(np.r_[0.0, c]); dd = pic[1:] - c; a = np.flatnonzero(np.r_[True, c >= pic[1:]]); mx = k = 0
    for v in x[x != 0]: k = k + 1 if v < 0 else 0; mx = max(mx, k)
    return dict(seances=n, total=tot, t=float(T.t_hac(x)) if x.std() > 0 else 0.0, sharpe=x.mean() / x.std(ddof=1) * 252 ** .5 if x.std() > 0 else 0.0, ecart=x.std(ddof=1), jouees=(x != 0).mean(), semaines=(w > 0).mean(), mois=(m > 0).mean(), n_semaines=len(w), n_mois=len(m), annees=int((an > 0).sum()), n_annees=len(an), pf=x[x > 0].sum() / max(-x[x < 0].sum(), 1e-9), gagnantes=(x > 0).mean(), gain_moyen=x[x > 0].mean() if (x > 0).any() else 0.0, perte_moyenne=x[x < 0].mean() if (x < 0).any() else 0.0,
                sans2=tot - tri[:2].sum(), sans5=tot - tri[:5].sum(), sans10=tot - tri[:10].sum(), part10=tri[:10].sum() / tot if tot > 0 else np.nan, baisse=dd.max(), attente=int(np.max(np.diff(np.r_[a, n + 1]))), pertes_suite=mx, pire_mois=m.min(), mois_median=m.median())
