"""LAB-02, donnees INVENTEES, au meme format et sur le meme calendrier que les vraies : prix, positions ouvertes, purges et chocs ordinaires. Un choc commence et finit dans la meme heure pleine : rien n'en deborde apres la decision. Un effet connu peut etre cache apres les purges. Aucun vrai prix n'est lu.
usage : inventes.py <dossier> <effet> <graine>   effet en parts de mouvement habituel de 4 heures ; positif = retour, negatif = continuation"""
import io, json, os, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
import pyarrow as pa, pyarrow.csv as pc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import gains as G, signaux as S
P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parametres.json"))); DEBUT, FIN = "2021-11-15", "2026-12-27 23:55"


def _csv(d, entete):
    b = io.BytesIO(); pc.write_csv(pa.Table.from_pandas(d, preserve_index=False), b, pc.WriteOptions(include_header=entete, quoting_style="none")); return b.getvalue()


def commun(graine):
    """Ce que toutes les cryptomonnaies partagent : volatilite du jour, bruit commun, chocs generaux (heure, sens, purge ou non)."""
    rng = np.random.default_rng([graine, 0]); t = pd.date_range(DEBUT, FIN, freq="5min"); n = len(t); j = n // 288 + 2; v = np.zeros(j)
    for i in range(1, j): v[i] = .93 * v[i - 1] + .16 * rng.standard_normal()
    k = np.sort(rng.choice(n - 400, int(n / 288 * 1.1), replace=False)) + 100; return t, np.exp(np.repeat(v, 288)[:n]), rng.standard_t(5, n) / np.sqrt(5 / 3), k, rng.choice([-1, 1], len(k)), rng.random(len(k)) < .40


def une(a):
    dossier, i, s, effet, graine = a; t, vol, z, k, sens, purge = commun(graine); rng = np.random.default_rng([graine, i + 1]); n = len(t); ech = 21.7e-4 * (1 if i == 0 else rng.uniform(1.2, 2.4)); r = ech * vol * (.65 * z + .76 * rng.standard_t(5, n) / np.sqrt(5 / 3)); q = rng.standard_normal(n) * 5e-4
    ici = rng.random(len(k)) < .5; m = int(n / 288 * .25); k2 = rng.choice(n - 400, m, replace=False) + 100; K = np.concatenate([k[ici], k2]); D = np.concatenate([sens[ici], rng.choice([-1, 1], m)]); U = np.concatenate([purge[ici], rng.random(m) < .40])
    for x, d, u in zip(K, D, U): L = rng.integers(5, 10); x = x - x % 12 + rng.integers(0, 13 - L); h = ech * vol[x] * np.sqrt(12); r[x:x + L] += d * h * rng.uniform(2.2, 5) / L; q[x:x + L] += (-rng.uniform(.02, .08) if u else rng.uniform(.005, .03)) / L
    base = 1000. / (i + 1); o = lambda y: base * np.exp(np.cumsum(y)); pos = 1e6 * np.exp(np.cumsum(q - q.mean()))
    if effet:          # effet cache : meme detection que le vrai programme, puis derive reguliere de l'entree a la sortie
        for passage in range(2):
            c = o(r if passage == 0 else r + ajout); b = pd.DataFrame(dict(ouverture=np.concatenate([[base], c[:-1]]), cloture=c), index=t); T = S.horaire(pd.DataFrame(dict(positions=pos), index=t), b); a_, _ = S.evenements(S.chocs(S.mesures(T, P), P), P); g = G.grille(b, T.index, (10,)); v = G.volatilite(g, P); mv = np.sign(S.mesures(T, P)["r"]); ajout = np.zeros(n)
            for h in a_:
                if np.isfinite(v[h]) and h + pd.Timedelta(hours=5) <= t[-1]: x = t.get_loc(h) + 2; ajout[x:x + 48] += -mv[h] * effet * v[h] / 48
        r = r + ajout
    c = o(r); ouv = np.concatenate([[base], c[:-1]]); ecart = np.abs(rng.standard_normal(n)) * ech * vol * .4; haut, bas = np.maximum(ouv, c) * (1 + ecart), np.minimum(ouv, c) * (1 - ecart); an = t.year
    def ecrire(nom, d, colonnes):
        with zipfile.ZipFile(f"{dossier}/brut/{nom}.zip", "w", zipfile.ZIP_STORED) as z_:
            for y in sorted(set(an)):
                w = io.BytesIO()
                with zipfile.ZipFile(w, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as zz: zz.writestr(f"{nom}-{y}.csv", _csv(d[an == y], colonnes))
                z_.writestr(f"{nom}-{y}.zip", w.getvalue())
    ms = t.asi8 // (10**6 if t.unit == "ns" else 10**3 if t.unit == "us" else 1); bougie = pd.DataFrame(dict(a=ms, o=np.round(ouv, 7), h=np.round(haut, 7), l=np.round(bas, 7), c=np.round(c, 7))); ecrire(f"perpetuel_{s}", bougie, False); ecrire(f"comptant_{dict(P_COMPTANT).get(s, s)}", bougie, False)
    ecrire(f"positions_{s}", pd.DataFrame(dict(create_time=t.strftime("%Y-%m-%d %H:%M:%S"), symbol=s, sum_open_interest=np.round(pos, 3), sum_open_interest_value=np.round(pos * ouv, 3))), True); return s


P_COMPTANT = {"1000SHIBUSDT": "SHIBUSDT"}
if __name__ == "__main__":
    dossier, effet, graine = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]); os.makedirs(dossier + "/brut", exist_ok=True)
    with ProcessPoolExecutor(4) as ex: print(len(list(ex.map(une, [(dossier, i, s, effet, graine) for i, s in enumerate(P["univers"])]))), "cryptomonnaies inventees, effet", effet)
