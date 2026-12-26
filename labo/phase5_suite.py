"""Phase 5, suite descriptive : robustesse du resultat sur la volatilite, et effet d'un depart immediat (prix de fin de minute) au lieu d'une seconde plus tard."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import phase5 as F, stats as S, variables as V


def un(noms, bloc, h, cible, immediat=False, reduit=None):
    J, B, ent, fin, sig, M = F.cadre(noms); n = len(J); X0 = np.concatenate([B["M0"], B["M1"], B["M2"]], 2); X1 = B[bloc][:, :, reduit] if reduit is not None else B[bloc]
    if cible == "rendement": y = V.avenir(fin if immediat else ent, h) / (sig * np.sqrt(h))
    else: r2 = np.diff(fin, axis=1, prepend=fin[:, :1]) ** 2; y = np.full(r2.shape, np.nan); c = V.recul(r2, h); y[:, :-h] = np.log(np.maximum(np.sqrt(c[:, h:] / h), .1))
    k = np.zeros((n, 390), bool); k[10:, 29:390 - h - 1:max(1, h if h < 15 else 5)] = True; k &= ~np.isnan(y) & ~np.isnan(X0).any(2) & ~np.isnan(X1).any(2); y = y[k]; s = np.nonzero(k)[0]
    if cible == "rendement": y = np.clip(y, -8, 8)
    o, f, g, *_ = S.information(y, X0[k], X1[k], s, S.plis(len(np.unique(s)), 8 if n > 60 else 4, .4 if n > 60 else .5)); return o, f


if __name__ == "__main__":
    l = []
    for bloc in ("carnet", "intensite"):
        for h in (5, 15, 30, 60):
            o, f = un(F.NQ, bloc, h, "volatilite"); q = np.array_split(f, 4); e = un(F.ES, bloc, h, "volatilite")[0]; l.append(dict(etude="volatilite", bloc=bloc, minutes=h, r2=o["r2"], t=o["t"], quarts_positifs=sum(x.sum() > 0 for x in q), t_sans_5_meilleurs=S.t_hac(np.sort(f)[:-5]), ES_r2=e["r2"], ES_t=e["t"]))
    for i, nom in enumerate(("carnet 10 s", "carnet fin", "ecart achat-vente")): o, f = un(F.NQ, "carnet", 15, "volatilite", reduit=[i]); l.append(dict(etude="volatilite, une variable", bloc=nom, minutes=15, r2=o["r2"], t=o["t"]))
    for bloc in ("carnet", "ofi", "flux"):
        for im in (True, False):
            o, f = un(F.NQ, bloc, 1, "rendement", im); e = un(F.ES, bloc, 1, "rendement", im)[0]; l.append(dict(etude="rendement 1 min, depart " + ("immediat" if im else "minute suivante"), bloc=bloc, minutes=1, r2=o["r2"], t=o["t"], ES_r2=e["r2"], ES_t=e["t"]))
    d = pd.DataFrame(l); d.round(4).to_csv(F.R / "phase5_suite.csv", index=False); pd.set_option("display.width", 220); print(d.round(3).to_string())
