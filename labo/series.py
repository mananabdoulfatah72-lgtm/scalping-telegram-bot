"""Series quotidiennes en R (gain net / risque connu la veille). Recalculees a la demande, jamais ecrites dans le depot."""
import numpy as np, pandas as pd
import benchmarks as B, decouverte as C
VERSION = "1.0"


def toutes():
    a = C.voie_a(1.0); m = C.Mkt("NQ"); T = B.supertrend(B.nq_complet()); o = {}
    for nom, t in (("Supertrend A", T), ("C inverse", T[T.c_inverse])): g = t.groupby("jour").gain.sum() / (2 * B.REF) * 1e4; o[nom] = (pd.Series(g.reindex(m.J).fillna(0).to_numpy() / m.u, m.J))
    for n, x in a[11].items(): o["Tendance " + n] = x
    o["Fin de mois ES"] = a[10].mean(axis=1); o["Tendance 7 marches"] = a[11].mean(axis=1); return pd.DataFrame(o).sort_index()
