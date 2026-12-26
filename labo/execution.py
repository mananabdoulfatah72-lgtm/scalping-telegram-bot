"""Phase 11 : simulateur d'execution pas a pas et bilan global. N'envoie aucun ordre. Usage : python labo/execution.py
Un ordre = (seance, sens, minute d'entree, minute de sortie, stop ou NaN), decide avant la minute d'entree. Execution au marche a l'ouverture de la minute, stop servi au pire des deux entre stop et ouverture."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import benchmarks as B, decouverte as C, donnees as D, phase6 as F, registre as G, stats as S
VERSION = "1.0"; R = Path(__file__).parent / "resultats"
SCENARIOS = {"sans frais": (0, 0.0), "normal": (0, 1.0), "retard 1 minute": (1, 1.0), "severe": (1, 2.0), "extreme": (2, 3.0)}  # (retard en minutes a l'entree et a la sortie, multiple des frais)


def executer(m, ordres, retard=0, mult=1.0, ref=None):
    """m : donnees.Marche. Renvoie le gain net de chaque ordre, en dollars d'un micro au prix de reference."""
    ref = ref or F.REF[m.nom]; K = m.c.shape[1]; o = []; pos = {j: i for i, j in enumerate(m.J)}
    for j, sens, a, z, stop in ordres:
        s = pos[j]; a, z = a + retard, z + (retard if z < K - 1 else 0); p = m.o[s, a] if a < K - 1 else np.nan
        if a >= min(z, K - 1): o.append(0.0); continue
        if np.isnan(p): p = next((m.c[s, i] for i in range(a - 1, -1, -1) if not np.isnan(m.c[s, i])), np.nan)
        x = None
        for i in range(a, min(z, K)):
            if np.isnan(m.c[s, i]): continue
            if not np.isnan(stop) and ((sens > 0 and m.l[s, i] <= stop) or (sens < 0 and m.h[s, i] >= stop)): x = min(stop, m.o[s, i]) if sens > 0 else max(stop, m.o[s, i]); break
            der = m.c[s, i]
        if x is None: x = m.o[s, z] if z < K - 1 and not np.isnan(m.o[s, z]) else der
        o.append(m.dollar * ref * sens * (x - p) / p - F.FRAIS[m.nom] * m.dollar * mult)
    return np.array(o)


def stats_ordres(J, ordres, g):
    q = pd.Series(g, [x[0] for x in ordres]).groupby(level=0).sum().reindex(J).fillna(0); a, b = q[q.index <= F.FIN], q[q.index > F.FIN]; sh = lambda z: float(z.mean() / z.std() * np.sqrt(252)); return dict(trades=len(g), gain_moyen=float(g.mean()), sharpe=sh(a), p=S.p_blocs(a.to_numpy()), sharpe_2023=sh(b), pire_baisse=float((q.cumsum().cummax() - q.cumsum()).max()))


def ordres_a04(m):
    """Cassure de 30 minutes, reecrite pas a pas : sert de controle croise avec decouverte.py."""
    v = np.nan_to_num(m.v)[m.valide]; J = m.J[m.valide]; q = v[:, :30].sum(1); o = []; ix = np.flatnonzero(m.valide)
    for s in range(20, len(J)):
        if q[s] <= q[s - 20:s].mean(): continue
        i = ix[s]; a, b = np.nanmax(m.h[i, :30]), np.nanmin(m.l[i, :30])
        for k in range(30, m.c.shape[1] - 2):
            c = m.c[i, k]
            if c > a or c < b: o.append((J[s], 1 if c > a else -1, k + 1, m.c.shape[1], b if c > a else a)); break
    return o


if __name__ == "__main__":
    l = []; m = B.nq_complet(); m.nom = "NQ"; T = B.supertrend(m); J = np.array(sorted(m.J[(~np.isnan(m.c)).sum(1) >= 370])); J = J[J <= "2026-12-23"]; T = T[T.jour <= "2026-12-23"]
    for nom, t in (("Supertrend A", T), ("C inverse", T[T.c_inverse])):
        o = [(a, b, c, d, np.nan) for a, b, c, d in zip(t.jour, t.sens, t.m_in, t.m_out)]
        for sc, (r, k) in SCENARIOS.items(): l.append(dict(strategie=nom, scenario=sc, **stats_ordres(J, o, executer(m, o, r, k))))
    es = D.charger("ES"); o = ordres_a04(es)
    for sc, (r, k) in SCENARIOS.items(): l.append(dict(strategie="P8-A04 sur ES", scenario=sc, **stats_ordres(es.J[es.valide], o, executer(es, o, r, k))))
    d = pd.DataFrame(l); d.round(4).to_csv(R / "phase11_execution.csv", index=False); pd.set_option("display.width", 200); print(d.round(3).to_string())
    x = pd.read_csv(D.CACHE / "series_a.csv", index_col=0); k = [c for c in x if c != "P8-A10"]; a = x.loc[(x.index >= "2016-02-01") & (x.index <= F.FIN)].fillna(0); t, p = S.max_t(a.to_numpy(), 1999); print("famille A, max-T depuis 2016 :", dict(zip(a, p.round(3))))
    e = pd.DataFrame(G.lire("experiences")); e = e[e.niveau != "note"]; h = G.lire("hypotheses"); n = pd.read_csv(R / "phase6_information.csv").shape
    b = e.assign(famille=e.id.str.extract(r"^(P\d+(?:-[AB])?)")[0]).groupby(["famille", "niveau"]).size().unstack(fill_value=0); b.to_csv(R / "phase11_registre.csv"); print(b.to_string()); print("hypotheses", len(h), "essais annonces", sum(x["essais"] for x in h), "seances vierges dans nos donnees", int((B.nq_complet().J > max(x["date"] for x in h)).sum()))
