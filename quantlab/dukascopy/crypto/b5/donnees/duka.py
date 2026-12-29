"""Cours du gaz chez Dukascopy (contrat GAS.CMD/USD, un CFD) : bougies d'une minute, acheteur (BID) et vendeur (ASK), fichiers publics de l'export d'historiques. Un fichier brut par jour et par cote, jamais modifie.
Politesse : peu de demandes a la fois, pauses, attente si le site le demande (429). Refus (401, 403, 405, page de controle) : arret immediat, sans autre essai ni contournement.
usage : duka.py telecharger AAAA-MM-JJ AAAA-MM-JJ | duka.py lire AAAA-MM AAAA-MM"""
import datetime as dt, glob, lzma, os, sys, time
import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__)); BRUT = ICI + "/duka/brut"; RACINE = "https://datafeed.dukascopy.com/datafeed/GASCMDUSD"
ENR = np.dtype([("s", ">i4"), ("o", ">i4"), ("c", ">i4"), ("b", ">i4"), ("h", ">i4"), ("v", ">f4")]); ECHELLE = 1e4; COTES = ("BID", "ASK")
adresse = lambda j, cote: f"{RACINE}/{j.year}/{j.month - 1:02d}/{j.day:02d}/{cote}_candles_min_1.bi5"   # le mois commence a 00


class Refus(Exception): pass


def telecharger(a, b, par_lot, pause):
    import requests
    s = requests.Session(); s.headers["User-Agent"] = "python-requests"; J = [a + dt.timedelta(days=i) for i in range((b - a).days + 1)]; J = [j for j in J if j.weekday() != 5]; n = 0; t0 = time.time()   # ferme le samedi
    for j in J:
        for cote in COTES:
            f = f"{BRUT}/{j:%Y}/{j:%Y-%m-%d}_{cote}.bi5"
            if os.path.exists(f): continue
            for essai in range(7):
                r = s.get(adresse(j, cote), timeout=60)
                if r.status_code in (200, 404): break
                if r.status_code in (401, 403, 405, 451): raise Refus(f"{r.status_code} {r.text[:200]!r}")
                attente = float(r.headers.get("Retry-After", 0) or 0) or 10 * 2 ** essai; print(j, cote, "reponse", r.status_code, "attente", attente, "s", flush=True); time.sleep(attente)
            else: raise RuntimeError(f"{j} {cote} : pas de reponse correcte")
            assert r.status_code == 404 or "html" not in r.headers.get("Content-Type", "").lower(), "page web a la place d'un fichier"
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f + ".part", "wb") as g: g.write(r.content if r.status_code == 200 else b"")
            os.replace(f + ".part", f); n += 1
            if n % par_lot == 0: time.sleep(pause)
        if j.day == 1: print(j, n, "fichiers", round(time.time() - t0), "s", flush=True)
    print("fini", n, "fichiers", round(time.time() - t0), "s")


def decoder(octets):
    """Bougies d'une minute d'un jour (secondes depuis 0 h UTC). Les minutes sans cotation (volume nul) sont retirees."""
    if not octets: return np.empty(0, ENR)
    x = np.frombuffer(lzma.decompress(octets, format=lzma.FORMAT_AUTO), ENR); assert (np.diff(x["s"]) > 0).all() and x["s"].min() >= 0 and x["s"].max() < 86400 and (x["s"] % 60 == 0).all()
    x = x[x["v"] > 0]; assert (x["b"] <= np.minimum(x["o"], x["c"])).all() and (x["h"] >= np.maximum(x["o"], x["c"])).all() and (x["b"] > 0).all(); return x


def mois(m):
    """Tableau d'un mois sur la grille des minutes : t = minutes depuis 1970 (UTC), puis ouverture, haut, bas, cloture acheteur et vendeur, volume. Une minute n'est gardee que si les deux cotes sont cotees."""
    L = []
    for f in sorted(glob.glob(f"{BRUT}/{m[:4]}/{m}-??_BID.bi5")):
        j = dt.date.fromisoformat(os.path.basename(f)[:10]); X = []
        for cote in COTES:
            with open(f.replace("_BID", "_" + cote), "rb") as g: X.append(decoder(g.read()))
        c, i, k = np.intersect1d(X[0]["s"], X[1]["s"], return_indices=True); A, B = X[0][i], X[1][k]; t = (j - dt.date(1970, 1, 1)).days * 1440 + c // 60
        L.append(np.column_stack([t] + [Z[q] / ECHELLE for Z in (A, B) for q in ("o", "h", "b", "c")] + [A["v"], B["v"]]))
    return np.concatenate(L) if L else np.empty((0, 11))


if __name__ == "__main__":
    q, a, b = sys.argv[1:]
    if q == "telecharger": telecharger(dt.date.fromisoformat(a), dt.date.fromisoformat(b), 3, 1.5)
    else:
        y, m = map(int, a.split("-")); os.makedirs(ICI + "/duka/mois", exist_ok=True)
        while f"{y}-{m:02d}" <= b:
            x = mois(f"{y}-{m:02d}"); assert (np.diff(x[:, 0]) > 0).all(); np.savez_compressed(f"{ICI}/duka/mois/{y}-{m:02d}.npz", t=x[:, 0].astype(np.int64), x=x[:, 1:].astype(np.float32)); print(f"{y}-{m:02d}", len(x), "minutes cotees", flush=True); y, m = (y, m + 1) if m < 12 else (y + 1, 1)
