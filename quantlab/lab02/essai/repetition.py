"""Repetition generale : vraies positions et vrais prix du contrat perpetuel (donc vraie liste de purges et vrais formats de fichiers), mais prix au comptant INVENTES, tires au hasard sans aucun lien avec les vrais. Aucun gain reel ne peut etre vu.
usage : repetition.py <dossier> <graine> <effet>. effet : 0, ou un retour plante par nous dans les prix inventes apres chaque vraie purge (en parts du mouvement habituel de 4 heures) ; le verdict attendu est alors connu d'avance."""
import io, json, os, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd, pyarrow as pa, pyarrow.csv as pc
import gains as G, lecture as L, signaux as S
ICI = os.path.dirname(os.path.abspath(__file__)); P = json.load(open(ICI + "/parametres.json")); VRAI = os.environ["DONNEES"] + "/brut"; NOM = {"1000SHIBUSDT": "SHIBUSDT"}


def planter(dossier, s, t, r, effet):
    """Apres chaque vraie purge, un mouvement inverse au choc, etale sur les 48 bougies de l'entree a la sortie."""
    pos, _ = L.positions(dossier + "/brut", s); M = S.mesures(S.horaire(pos, L.bougies(dossier + "/brut", "perpetuel", s)), P); a, _ = S.evenements(S.chocs(M, P), P); b = pd.DataFrame(dict(cloture=np.exp(np.cumsum(r)), ouverture=1.), index=t); v = G.volatilite(G.grille(b, M.index, ()), P).reindex(a).to_numpy(); e = -np.sign(M["r"].reindex(a).to_numpy()) * effet * v / 48; k = t.get_indexer(a + pd.Timedelta(minutes=P["trade"]["attente_minutes"])); plus = np.zeros(len(r))
    for j, x in zip(k, e):
        if j >= 0 and np.isfinite(x): plus[j:j + 48] += x
    return plus


def une(a):
    dossier, i, s, graine, effet = a; rng = np.random.default_rng([graine, i])
    for n in ("positions", "perpetuel"): c = f"{dossier}/brut/{n}_{s}.zip"; os.path.lexists(c) or os.symlink(f"{VRAI}/{n}_{s}.zip", c)
    t = pd.date_range("2020-09-01" if s == P["bitcoin"] else "2021-12-01", "2026-12-27 23:55", freq="5min"); n = len(t); v = np.zeros(n // 288 + 2)
    for k in range(1, len(v)): v[k] = .95 * v[k - 1] + .12 * rng.standard_normal()
    r = .0015 * (1 + i / 20) * np.exp(np.repeat(v, 288)[:n]) * rng.standard_t(4, n) / np.sqrt(2); r = r - r.mean() + (planter(dossier, s, t, r - r.mean(), effet) if effet else 0.); c = 100 * np.exp(np.cumsum(r)); o = np.r_[100., c[:-1]]; e = np.abs(rng.standard_normal(n)) * .0008; ms = t.asi8 // (10**6 if t.unit == "ns" else 10**3 if t.unit == "us" else 1); d = pd.DataFrame(dict(a=ms, o=o, h=np.maximum(o, c) * (1 + e), l=np.minimum(o, c) * (1 - e), c=c))
    with zipfile.ZipFile(f"{dossier}/brut/comptant_{NOM.get(s, s)}.zip", "w", zipfile.ZIP_STORED) as z:
        for y in range(2020, 2027):
            w, b = io.BytesIO(), io.BytesIO(); x = d[t.year == y]
            if len(x) == 0: continue
            pc.write_csv(pa.Table.from_pandas(x, preserve_index=False), b, pc.WriteOptions(include_header=False)); zz = zipfile.ZipFile(w, "w", zipfile.ZIP_DEFLATED, compresslevel=1); zz.writestr(f"{y}.csv", b.getvalue()); zz.close(); z.writestr(f"comptant-{y}.zip", w.getvalue())
    return s


if __name__ == "__main__":
    dossier, graine, effet = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]); os.makedirs(dossier + "/brut", exist_ok=True)
    with ProcessPoolExecutor(3) as ex: print(len(list(ex.map(une, [(dossier, i, s, graine, effet) for i, s in enumerate(P["univers"])]))), "cryptomonnaies : vraies purges, prix au comptant inventes")
