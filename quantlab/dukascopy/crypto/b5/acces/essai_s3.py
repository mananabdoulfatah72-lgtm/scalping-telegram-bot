"""Essai du telechargement sur un faux depot Amazon, sans reseau, avec des cours inventes. usage : essai_s3.py (dans l'environnement ou boto3 et moto sont installes)"""
import datetime as dt, glob, io, json, lzma, os, stat, subprocess, sys, tempfile, contextlib
import numpy as np
D = tempfile.mkdtemp(prefix="duka_", dir=os.path.join(os.path.dirname(os.path.abspath(__file__)), "essais")); os.environ["DUKA"] = D; CLE, SECRET = "IDENTIFIANT-INVENTE-0001", "faux/secret+tres+long+0123456789abcdef"
for v in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_PROFILE"): os.environ.pop(v, None)
os.environ["AWS_SHARED_CREDENTIALS_FILE"] = os.environ["AWS_CONFIG_FILE"] = os.devnull; os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
import boto3, telecharger_s3 as T
from moto import mock_aws
R = []; dire = lambda nom, bon, plus="": (R.append(bool(bon)), print("REUSSI" if bon else "RATE  ", nom, plus))


def bougies(rng, minutes):
    p = 28000 + np.cumsum(rng.integers(-9, 10, len(minutes))); x = np.empty(len(minutes), np.dtype([("s", ">u4"), ("o", ">u4"), ("c", ">u4"), ("b", ">u4"), ("h", ">u4"), ("v", ">f4")])); x["s"], x["o"], x["c"] = minutes * 60, p, p + 3; x["b"], x["h"], x["v"] = p - 5, p + 8, rng.uniform(0, 5, len(minutes)); return x


def fichier(x): return lzma.compress(x.tobytes(), format=lzma.FORMAT_ALONE)


def sortie(f, *a):
    e, o = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(e), contextlib.redirect_stdout(o):
        try: r = f(*a); code = 0
        except SystemExit as x: r, code = None, x.code
    return r, code, o.getvalue() + e.getvalue()


def ligne(*a):
    """Le programme lance comme en vrai, par sa ligne de commande."""
    import runpy; ancien, sys.argv = sys.argv, [T.__file__, *a]
    try: return sortie(lambda: runpy.run_path(T.__file__, run_name="__main__"))
    finally: sys.argv = ancien


_, code, texte = sortie(T.client); dire("sans cle : arret avant toute demande", code == 2 and "aucune cle" in texte and not os.path.exists(D + "/journal_s3.jsonl"))
with mock_aws():
    os.environ.update(AWS_ACCESS_KEY_ID=CLE + "\n", AWS_SECRET_ACCESS_KEY=SECRET); _, code, texte = sortie(T.client); dire("cle avec un retour a la ligne : arret, cle jamais montree", code == 2 and CLE not in texte and SECRET not in texte)
    os.environ["AWS_ACCESS_KEY_ID"] = CLE; s3 = T.client(); vus = []; s3.meta.events.register("before-send.s3", lambda request, **k: vus.append((request.method, request.headers.get("x-amz-request-payer")))and None)
    s3.create_bucket(Bucket=T.DEPOT, CreateBucketConfiguration=dict(LocationConstraint=T.REGION)); vus.clear(); rng = np.random.default_rng(5); a, b = dt.date(2020, 12, 20), dt.date(2021, 2, 10); vrai, n = {}, 0
    for i in range((b - a).days + 1):
        j = a + dt.timedelta(days=i)
        if j.weekday() == 5 or j in (dt.date(2020, 12, 25), dt.date(2021, 1, 1)): continue                     # samedi, jours feries : rien dans le depot
        m = np.arange(23 * 60, 1440) if j.weekday() == 6 else np.arange(0, 1440 if j.weekday() < 4 else 22 * 60)
        for c in T.COTES: x = bougies(rng, m); x["v"][rng.random(len(m)) < .1] = 0; o = fichier(x); k = f"GASCMDUSD/{j.year}/{j.month - 1:02d}/{j.day:02d}/{c}_candles_min_1.bi5"; s3.put_object(Bucket=T.DEPOT, Key=k, Body=o); vrai[k] = o
        s3.put_object(Bucket=T.DEPOT, Key=f"GASCMDUSD/{j.year}/{j.month - 1:02d}/{j.day:02d}_ticks.bi5", Body=b"x" * 50); s3.put_object(Bucket=T.DEPOT, Key=f"EURUSD/{j.year}/{j.month - 1:02d}/{j.day:02d}/BID_candles_min_1.bi5", Body=b"y")
    vus.clear(); F = T.voulus(a, b, False); (reste, mo, dollars), _, texte = sortie(T.devis, s3, F); dire("devis : bons fichiers, absents reconnus, rien de telecharge", set(reste) == set(vrai) and "4 absents" in texte and not glob.glob(D + "/brut/*/*") and abs(mo - sum(map(len, vrai.values())) / 2 ** 20) < 1e-9, texte.split("\n")[0]); dire("aucun autre instrument, aucun tick", all(k.startswith("GASCMDUSD/") and "ticks" not in k for k in reste))
    _, code, texte = sortie(T.telecharger, s3, F, .01, 1.); dire("plafond de taille depasse : refus, rien de telecharge", code == 2 and not glob.glob(D + "/brut/*/*")); _, code, texte = sortie(T.telecharger, s3, F, 1e3, 1e-9); dire("plafond de cout depasse : refus, rien de telecharge", code == 2 and not glob.glob(D + "/brut/*/*"))
    vrai_get, k0 = s3.get_object, [0]
    def coupe(**k):
        k0[0] += 1
        if k0[0] > 20: raise ConnectionError(f"coupure inventee Credential={CLE}")
        return vrai_get(**k)
    s3.get_object = coupe
    try: sortie(T.telecharger, s3, F, 1e3, 1.); coupee = False
    except ConnectionError: coupee = True
    n1 = len(glob.glob(D + "/brut/*/*.bi5")); s3.get_object = vrai_get; vus.clear(); r, code, _ = sortie(T.telecharger, s3, F, 1e3, 1.); G = sorted(glob.glob(D + "/brut/*/*.bi5")); dire("coupure au 21e fichier, puis reprise : seulement les manquants", coupee and 0 < n1 <= 20 and r == len(vrai) - n1 and len(G) == len(vrai), f"{n1} puis {r}")
    dire("fichiers identiques au depot, en lecture seule, aucun morceau oublie", all(open(F[k], "rb").read() == o for k, o in vrai.items()) and all(stat.S_IMODE(os.stat(f).st_mode) == 0o444 for f in G) and not glob.glob(D + "/**/*.part", recursive=True)); vus2 = list(vus); r, _, _ = sortie(T.telecharger, s3, F, 1e3, 1.); dire("second lancement : aucune demande", r == 0 and len(vus) == len(vus2)); dire("chaque demande annonce que le demandeur paie", vus and all(p in ("requester", b"requester") for _, p in vus))
    (manque, mauvais), _, _ = sortie(T.controler, False); f = F[sorted(vrai)[3]]; os.chmod(f, 0o644); x = bytearray(open(f, "rb").read()); x[40] ^= 1; open(f, "wb").write(x); (m2, x2), _, _ = sortie(T.controler, False); dire("controle du disque : tout est bon, puis un octet change est vu", (manque, mauvais, m2, x2) == (0, 0, 0, 1)); os.remove(f)
    s3.put_object(Bucket=T.DEPOT, Key=sorted(vrai)[3], Body=b"autre contenu"); _, code, texte = sortie(T.telecharger, s3, F, 1e3, 1.); dire("fichier different de l'annonce : refuse et pas garde", code == 2 and not os.path.exists(f)); s3.put_object(Bucket=T.DEPOT, Key=sorted(vrai)[3], Body=vrai[sorted(vrai)[3]]); sortie(T.telecharger, s3, F, 1e3, 1.)
    _, code, texte = ligne("acces"); dire("commande acces", code == 0 and "2020 a 2021" in texte, texte.strip()); _, code, texte = ligne("noms", "gas"); dire("commande noms", code == 0 and "GASCMDUSD" in texte and "EURUSD" not in texte, texte.strip()); _, code, texte = ligne("devis", "2021-01-04", "2021-01-08"); dire("commande devis", code == 0 and "10 fichiers voulus : 10 dans le depot" in texte); _, code, texte = ligne("devis", "2021-01-04", "2021-01-08", "--ticks"); dire("commande devis, cotations une par une", code == 0 and "5 fichiers voulus : 5 dans le depot" in texte); _, code, texte = ligne("devis", "2021-01-04", str(dt.date.today())); dire("jours trop recents : refuses", code != 0)
    from botocore.exceptions import ClientError
    def refuse(**k): raise ClientError(dict(Error=dict(Code="AccessDenied", Message=CLE)), "ListObjectsV2")
    n2 = [0]; s3.list_objects_v2 = lambda **k: (n2.__setitem__(0, n2[0] + 1), refuse())[1]; _, code, texte = sortie(T.lister, s3, "GASCMDUSD/2020/00/"); dire("refus d'Amazon : arret a la premiere demande, cle jamais montree", code == 2 and n2[0] == 1 and CLE not in texte and "AccessDenied" in texte); J = open(D + "/journal_s3.jsonl").read() + open(D + "/inventaire.json").read(); dire("aucune cle dans le journal ni dans l'inventaire", CLE not in J and SECRET not in J)
# la lecture par le programme deja ecrit
sys.path.insert(0, os.path.join(os.path.dirname(T.ICI), "donnees")); import duka; duka.BRUT = D + "/brut"; x = duka.mois("2021-01"); k = "GASCMDUSD/2021/00/05/BID_candles_min_1.bi5"; y = np.frombuffer(lzma.decompress(vrai[k]), duka.ENR); y = y[y["v"] > 0]; z = np.frombuffer(lzma.decompress(vrai[k.replace("BID", "ASK")]), duka.ENR); z = z[z["v"] > 0]; c = np.intersect1d(y["s"], z["s"]); t0 = (dt.date(2021, 1, 5) - dt.date(1970, 1, 1)).days * 1440; w = x[(x[:, 0] >= t0) & (x[:, 0] < t0 + 1440)]; dire("lecture par duka.py : minutes et prix du 5 janvier 2021", len(w) == len(c) and (w[:, 0] == t0 + c // 60).all() and np.allclose(w[:, 1], y["o"][np.isin(y["s"], c)] / 1e4) and np.allclose(w[:, 5], z["o"][np.isin(z["s"], c)] / 1e4))
r = subprocess.run([sys.executable, T.__file__, "telecharger", "2021-01-01", "2021-02-01"], capture_output=True, text=True); dire("sans plafond donne : refus de la ligne de commande", r.returncode == 2 and "plafond" in r.stderr)
print(sum(R), "reussis sur", len(R)); sys.exit(not all(R))
