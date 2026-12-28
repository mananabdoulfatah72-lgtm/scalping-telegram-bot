"""Archive GDELT, fichiers « GKG » : un article par ligne, avec des themes tires du texte entier. Aucun prix ici.
Pour chaque seance, les 12 fichiers nommes de 8 h 15 a 11 h (New York). On garde, par fichier : l'heure reelle de depot (en-tete du serveur) et le nombre d'articles par combinaison de themes (masque de bits). Les textes ne sont pas gardes.
usage : themes.py ANNEE [ANNEE ...]"""
import sys, os, io, json, gzip, zipfile, time, datetime as dt, collections, urllib.request, urllib.error, email.utils
from zoneinfo import ZoneInfo
from concurrent.futures import ProcessPoolExecutor
import numpy as np
NY, UTC = ZoneInfo("America/New_York"), dt.timezone.utc
BASE = "https://storage.googleapis.com/data.gdeltproject.org/gdeltv2/{}.gkg.csv.zip"
HEURES = [(8, 15), (8, 30), (8, 45), (9, 0), (9, 15), (9, 30), (9, 45), (10, 0), (10, 15), (10, 30), (10, 45), (11, 0)]
BITS = {"inflation": ("ECON_INFLATION", "WB_442_INFLATION", "ECON_DEFLATION"), "emploi": ("UNEMPLOYMENT", "WB_2747_UNEMPLOYMENT"), "taux": ("ECON_INTEREST_RATES",),
        "banque_centrale": ("ECON_CENTRALBANK", "WB_1235_CENTRAL_BANKS"), "monetaire": ("WB_444_MONETARY_POLICY",), "douane": ("ECON_TRADE_DISPUTE", "ECON_FREETRADE", "WB_775_TRADE_POLICY_AND_INTEGRATION", "WB_776_TRADE_POLICY"),
        "croissance": ("WB_471_ECONOMIC_GROWTH",), "bourse": ("ECON_STOCKMARKET",), "resultats": ("ECON_EARNINGSREPORT",), "petrole": ("ECON_OILPRICE",), "guerre": ("ARMEDCONFLICT",),
        "epu_fed": ("EPU_POLICY_FEDERAL_RESERVE",), "epu_monetaire": ("EPU_CATS_MONETARY_POLICY",), "epu_douane": ("EPU_CATS_TRADE_POLICY",)}      # les codes EPU n'existent pas en 2015 : gardes a part, jamais melanges aux autres
NOMS = list(BITS) + ["etats_unis"]; CODE = {c.encode(): 1 << i for i, k in enumerate(BITS) for c in BITS[k]}; US = 1 << len(BITS)


def masque(themes, lieux):
    m = 0
    for x in set(themes.split(b";")): m |= CODE.get(x, 0)
    return m | US if b"#US#" in lieux else m


def fichier(nom):
    for essai in range(5):
        try:
            with urllib.request.urlopen(BASE.format(nom), timeout=60) as r: b = r.read(); depot = email.utils.parsedate_to_datetime(r.headers["Last-Modified"]).astimezone(NY)
            break
        except urllib.error.HTTPError as e:
            if e.code == 404: return dict(nom=nom, etat="absent", depot=None, articles=None, masques=None)
            if essai == 4: raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if essai == 4: raise
        time.sleep(2 ** essai)
    try: z = zipfile.ZipFile(io.BytesIO(b)); brut = z.read(z.namelist()[0])
    except zipfile.BadZipFile: return dict(nom=nom, etat="illisible", depot=depot.isoformat(), articles=None, masques=None)
    c = collections.Counter(); n = courtes = 0
    for l in brut.split(b"\n"):
        if not l: continue
        x = l.split(b"\t", 10)
        if len(x) < 11: courtes += 1; continue
        n += 1; c[masque(x[7], x[9])] += 1
    return dict(nom=nom, etat="lu", depot=depot.isoformat(), articles=n, lignes_courtes=courtes, masques={str(k): v for k, v in sorted(c.items())})


def seance(a):
    j, dossier = a; f = os.path.join(dossier, j + ".json.gz")
    if os.path.exists(f): return 0
    d = dt.date.fromisoformat(j); R = [fichier(dt.datetime(d.year, d.month, d.day, h, m, tzinfo=NY).astimezone(UTC).strftime("%Y%m%d%H%M%S")) for h, m in HEURES]; t = f"{f}.{os.getpid()}"
    with gzip.open(t, "wt") as g: json.dump(dict(bits=NOMS, fichiers=R), g)
    os.replace(t, f); return 1


if __name__ == "__main__":
    J = np.load(os.environ["REGULARITE_CACHE"] + "/donnees.npz", allow_pickle=True)["J"].astype(str); dossier = os.environ["ALPHA_CACHE"] + "/themes"; os.makedirs(dossier, exist_ok=True); an = sys.argv[1:]; L = [j for j in J if j[:4] in an and j >= "2015-02-19"]; t0 = time.time()
    with ProcessPoolExecutor(6) as ex: n = sum(ex.map(seance, [(j, dossier) for j in L], chunksize=1))
    print(an, len(L), "seances,", n, "nouvelles,", round(time.time() - t0), "s", flush=True)
