"""Previsions d'ensemble GEFS (NOAA, archive publique). Pour chaque jour de Bourse D : la prevision de 12 h UTC du jour de Bourse PRECEDENT et celle de 0 h UTC de D, temperature a 2 m a 0 h UTC des jours D+1 a D+12, dans 50 agglomerations (point de grille le plus proche).
Avant le 23 septembre 2020, l'archive n'a pas la moyenne : elle est refaite ici avec les 21 membres (controle + 20). Apres, le fichier `geavg` est lu tel quel. Aucun prix n'est lu ici. usage : telecharger_gefs.py AAAA-MM AAAA-MM piece/pieces"""
import os, sys, time, threading, datetime as dt, numpy as np, pandas as pd, requests, eccodes as ec
from concurrent.futures import ThreadPoolExecutor
ICI = os.path.dirname(os.path.abspath(__file__)); P = os.environ["P"]; B = "https://noaa-gefs-pds.s3.amazonaws.com/"; NEUF = pd.Timestamp("2020-09-23 12:00"); JOURS = 12
V = pd.read_csv(ICI + "/villes.csv"); assert len(V) == 50; loc = threading.local()


class Etiquette(Exception):
    """Le contenu du fichier ne correspond pas a son nom (erreur de l'archive) : le fichier est ecarte et note dans etiquettes.txt."""


def session():
    if not hasattr(loc, "s"): loc.s = requests.Session(); loc.s.mount("https://", requests.adapters.HTTPAdapter(pool_connections=2, pool_maxsize=2, max_retries=requests.adapters.Retry(total=6, backoff_factor=.5, status_forcelist=(500, 502, 503, 504))))
    return loc.s


def octets(cle, essais=6):
    """Relit le fichier quand la connexion se coupe au milieu ; au bout de six coupures, l'erreur arrete le programme."""
    for i in range(essais):
        try: return _octets(cle)
        except (requests.exceptions.ChunkedEncodingError, requests.exceptions.ConnectionError, requests.exceptions.Timeout):
            if i == essais - 1: raise
            time.sleep(2 ** i)


def _octets(cle):
    """Message GRIB de la temperature a 2 m, ou rien si le fichier n'existe pas (404). Toute autre erreur arrete le programme."""
    x = session().get(B + cle + ".idx", timeout=60)
    if x.status_code == 404: return None, None
    x.raise_for_status(); L = x.text.splitlines(); k = [i for i, l in enumerate(L) if ":TMP:2 m above ground:" in l]
    if len(k) != 1 or k[0] + 1 >= len(L): return None, None
    a, b = int(L[k[0]].split(":")[1]), int(L[k[0] + 1].split(":")[1]) - 1; r = session().get(B + cle, headers={"Range": f"bytes={a}-{b}"}, timeout=120)
    if r.status_code == 404: return None, None
    r.raise_for_status(); assert len(r.content) == b - a + 1, cle; return r.content, r.headers["Last-Modified"]


def villes(o, passe, h):
    """Temperatures (degres Celsius) aux 50 points, apres verification de la date, de l'heure et de l'echeance ecrites dans le message."""
    g = ec.codes_new_from_message(o); f = lambda k: ec.codes_get(g, k)
    try:
        if not (f("shortName") == "2t" and f("units") == "K" and f("dataDate") == int(passe.strftime("%Y%m%d")) and f("dataTime") == passe.hour * 100 and str(f("stepRange")) == str(h)): raise Etiquette(f"passe {passe} echeance {h} ; contenu : {f('shortName')} {f('dataDate')} {f('dataTime')} echeance {f('stepRange')}")
        ni, nj, p = f("Ni"), f("Nj"), f("iDirectionIncrementInDegrees"); assert f("latitudeOfFirstGridPointInDegrees") == 90 and f("longitudeOfFirstGridPointInDegrees") == 0; v = ec.codes_get_values(g).reshape(nj, ni)
    finally: ec.codes_release(g)
    t = v[np.rint((90 - V.lat) / p).astype(int), np.rint((V.lon % 360) / p).astype(int) % ni] - 273.15; assert (np.abs(t) < 60).all(); return t.astype(np.float32)


def cles(passe, h):
    j, H = passe.strftime("%Y%m%d"), f"{passe.hour:02d}"
    if passe >= NEUF: return [[f"gefs.{j}/{H}/atmos/pgrb2ap5/geavg.t{H}z.pgrb2a.0p50.f{h:03d}"]]
    m = ["gec00"] + [f"gep{i:02d}" for i in range(1, 21)]; return [[f"gefs.{j}/{H}/{x}.t{H}z.pgrb2af{h:03d}", f"gefs.{j}/{H}/pgrb2a/{x}.t{H}z.pgrb2af{h:02d}"] for x in m]


style = {}
def lire(a):
    passe, h, choix = a; k = style.get(passe, 0) if len(choix) > 1 else 0
    for i in ([k, 1 - k] if len(choix) > 1 else [0]):
        o, quand = octets(choix[i])
        if o is not None:
            style[passe] = i
            try: return villes(o, passe, h), quand
            except Etiquette as e:
                with open(ICI + "/etiquettes.txt", "a") as g: g.write(f"{choix[i]} | {e}\n")
                return None, None
    return None, None


def mois(m, jours):
    """jours : liste de (D, jour de Bourse precedent) du mois."""
    T = np.full((len(jours), 2, JOURS, len(V)), np.nan, np.float32); C = T.copy(); N = np.zeros((len(jours), 2, JOURS), int); Q = np.full((len(jours), 2), "", object); A, ou = [], []
    for i, (d, av) in enumerate(jours):
        for r, passe in enumerate((av + pd.Timedelta(hours=12), d)):
            for k in range(1, JOURS + 1):
                h = int((d + pd.Timedelta(days=k) - passe) / pd.Timedelta(hours=1))
                if h > 384: continue
                for x, c in enumerate(cles(passe, h)): A.append((passe, h, c)); ou.append((i, r, k - 1, x))
    with ThreadPoolExecutor(int(os.environ["FILS"])) as e: R = list(e.map(lire, A, chunksize=8))
    S = np.zeros(T.shape)
    for (i, r, k, x), (t, quand) in zip(ou, R):
        if t is None: continue
        S[i, r, k] += t; N[i, r, k] += 1
        if x == 0: C[i, r, k] = t
        if k == JOURS - 1 and x == 0: Q[i, r] = quand
    ok = N > 0; T[ok] = (S[ok] / N[ok][:, None]).astype(np.float32); np.savez_compressed(f"{ICI}/gefs/{m}.npz", jours=np.array([str(d.date()) for d, _ in jours]), veille=np.array([str(a.date()) for _, a in jours]), moyenne=T, premier=C, membres=N, depot=Q.astype(str)); return N


if __name__ == "__main__":
    a, b, piece = sys.argv[1:]; i, n = map(int, piece.split("/")); os.makedirs(ICI + "/gefs", exist_ok=True)
    u = pd.read_csv(P + "/labo/donnees/etf5/UNG.csv.gz", usecols=["t"]); J = pd.DatetimeIndex(sorted(pd.to_datetime(u.t).dt.normalize().unique())); X = [(J[k], J[k - 1]) for k in range(1, len(J)) if a <= str(J[k])[:7] <= b and J[k - 1] >= pd.Timestamp("2017-01-01")]
    M = sorted({str(d)[:7] for d, _ in X}); t0 = time.time()
    for m in M[i::n]:
        if os.path.exists(f"{ICI}/gefs/{m}.npz"): continue
        N = mois(m, [x for x in X if str(x[0])[:7] == m]); print(m, len(N), "seances ; membres lus", sorted(set(N.ravel().tolist())), "| cases vides", int((N == 0).sum()), "|", round(time.time() - t0), "s", flush=True)
