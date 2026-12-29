"""Cours de nuit du gaz naturel chez Dukascopy (GAS.CMD/USD) : telechargement par la voie officielle, le depot Amazon S3 ou « le demandeur paie ».

Chaque demande est signee avec les cles Amazon de la personne et facturee a son compte. Ce programme :
  - lit les cles la ou le programme officiel d'Amazon les cherche (variables AWS_ACCESS_KEY_ID et AWS_SECRET_ACCESS_KEY, ou ~/.aws/credentials), ne les affiche jamais et ne les ecrit nulle part ;
  - compte les fichiers et le cout AVANT de telecharger, et refuse de depasser les plafonds donnes ;
  - ne prend que le gaz naturel, les jours cotes (pas le samedi), rien d'autre ;
  - ne telecharge jamais deux fois le meme fichier, reprend apres une coupure, verifie la taille et l'empreinte MD5 de chacun ;
  - garde les fichiers tels quels, en lecture seule, ranges comme les attend « duka.py lire ».

usage : telecharger_s3.py acces                                           une demande : les cles marchent-elles ?
        telecharger_s3.py noms GAS                                        dossiers du depot dont le nom contient GAS
        telecharger_s3.py devis DEBUT FIN [--ticks]                       nombre de fichiers, taille, cout estime ; ne telecharge rien
        telecharger_s3.py telecharger DEBUT FIN --plafond-mo N --plafond-dollars X [--ticks]
        telecharger_s3.py controler [--ticks]                             relit tout ce qui est sur le disque, sans aucune demande
(DEBUT et FIN : AAAA-MM-JJ, jours UTC)"""
import argparse, concurrent.futures as cf, datetime as dt, hashlib, json, os, sys, threading, time

DEPOT, REGION, DOSSIER, COTES = "cfg-public-proper-wallaby", "eu-west-1", "GASCMDUSD", ("BID", "ASK")
ICI = os.path.dirname(os.path.abspath(__file__)); DISQUE = os.environ.get("DUKA", os.path.join(os.path.dirname(ICI), "donnees", "duka"))
DOLLARS = dict(go_bas=.02, go_haut=.09, get=.0004 / 1000, liste=.005 / 1000)        # tarifs d'Amazon releves en decembre 2026 ; a relire sur sa page
FILS, VARIABLES = 8, ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"); VERROU = threading.Lock()


class Arret(SystemExit):
    def __init__(self, texte): print("ARRET :", sans_secret(texte), file=sys.stderr); super().__init__(2)


def sans_secret(texte):
    """Aucune cle ne doit apparaitre dans un message, meme quand le programme d'Amazon la recopie dans une erreur."""
    for v in VARIABLES:
        for x in {os.environ.get(v, ""), *os.environ.get(v, "").split()}:
            if len(x) >= 8: texte = texte.replace(x, f"({v} masquee)")
    return texte


def noter(quoi, objet, octets):
    with VERROU, open(os.path.join(DISQUE, "journal_s3.jsonl"), "a") as f: f.write(json.dumps(dict(heure=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), quoi=quoi, objet=objet, octets=octets)) + "\n")


def client():
    try: import boto3; from botocore.config import Config
    except ImportError: raise Arret("le programme officiel d'Amazon manque : pip install boto3")
    s = boto3.Session()
    if s.get_credentials() is None: raise Arret("aucune cle Amazon trouvee (variables AWS_ACCESS_KEY_ID et AWS_SECRET_ACCESS_KEY). Aucune demande envoyee.")
    if any(os.environ.get(v, "") != os.environ.get(v, "").strip() for v in VARIABLES): raise Arret("une cle contient un espace ou un retour a la ligne en trop. Aucune demande envoyee.")
    return s.client("s3", region_name=REGION, config=Config(retries=dict(max_attempts=5, mode="standard"), connect_timeout=10, read_timeout=60, max_pool_connections=FILS))


def demander(f, quoi, objet, **k):
    """Une demande au depot. Refus (cles, droits) : arret immediat, sans autre essai. Toute autre erreur arrete aussi le programme."""
    from botocore.exceptions import ClientError
    try: return f(Bucket=DEPOT, RequestPayer="requester", **k)
    except ClientError as e:
        c = e.response["Error"].get("Code", "?"); noter("refus " + c, objet, 0); raise Arret(f"{quoi} {objet} : reponse d'Amazon « {c} ». " + ("Verifier la cle et ses droits (s3:ListBucket sur le depot, s3:GetObject sur ses fichiers)." if c in ("AccessDenied", "403", "InvalidAccessKeyId", "SignatureDoesNotMatch", "ExpiredToken", "InvalidToken") else "")) from None


def lister(s3, prefixe, **k):
    """Tous les fichiers sous un prefixe : nom -> (taille, empreinte)."""
    L, suite = {}, {}
    while True:
        r = demander(s3.list_objects_v2, "liste", prefixe, Prefix=prefixe, MaxKeys=1000, **suite, **k); noter("liste", prefixe, 0); L.update({o["Key"]: (int(o["Size"]), o["ETag"].strip('"')) for o in r.get("Contents", [])})
        if not r.get("IsTruncated"): return L
        suite = dict(ContinuationToken=r["NextContinuationToken"])


def voulus(a, b, ticks):
    """Fichiers utiles : cle du depot -> chemin sur le disque. Le mois commence a 00 dans le depot. Pas de samedi : le marche est ferme."""
    F = {}
    for i in range((b - a).days + 1):
        j = a + dt.timedelta(days=i); base = f"{DOSSIER}/{j.year:04d}/{j.month - 1:02d}/{j.day:02d}"
        if j.weekday() == 5: continue
        if ticks: F[base + "_ticks.bi5"] = os.path.join(DISQUE, "ticks", f"{j:%Y}", f"{j:%Y-%m-%d}_ticks.bi5")
        else: F.update({f"{base}/{c}_candles_min_1.bi5": os.path.join(DISQUE, "brut", f"{j:%Y}", f"{j:%Y-%m-%d}_{c}.bi5") for c in COTES})
    return F


def inventaire(s3, F):
    """Ce que le depot contient vraiment, une liste par mois. Un mois termine depuis plus de 35 jours n'est liste qu'une fois."""
    f = os.path.join(DISQUE, "inventaire.json"); I = {}
    if os.path.exists(f):
        with open(f) as g: I = json.load(g)
    for m in sorted({k[:len(DOSSIER) + 9] for k in F}):
        if m in I: continue
        L = lister(s3, m); y, q = int(m[-8:-4]), int(m[-3:-1]) + 1; fin = dt.date(y + q // 12, q % 12 + 1, 1)
        if not L: print("rien dans le depot pour", m)
        I[m] = L
        if (dt.date.today() - fin).days > 35: ecrire(f, json.dumps({k: v for k, v in I.items()}).encode(), False)
    return {k: tuple(v) for m in I.values() for k, v in m.items() if k in F}


def ecrire(f, octets, fige=True):
    os.makedirs(os.path.dirname(f), exist_ok=True); t = f + ".part"
    with open(t, "wb") as g: g.write(octets)
    os.replace(t, f)
    if fige: os.chmod(f, 0o444)


def intact(octets, taille, marque):
    """Taille annoncee, et empreinte MD5 quand le depot la donne (sinon la marque contient un tiret)."""
    return len(octets) == taille and ("-" in marque or hashlib.md5(octets, usedforsecurity=False).hexdigest() == marque)


def devis(s3, F):
    I = inventaire(s3, F); reste = {k: v for k, v in I.items() if not os.path.exists(F[k])}; o = sum(t for t, _ in reste.values()); n = len(reste); cout = lambda go: o / 2 ** 30 * DOLLARS[go] + n * DOLLARS["get"]
    print(f"{len(F)} fichiers voulus : {len(I)} dans le depot, {len(F) - len(I)} absents du depot (jours feries, jours sans cotation), {len(I) - n} deja sur le disque, {n} a telecharger ({o / 2 ** 20:.1f} Mo)"); print(f"cout estime sur le compte Amazon : {cout('go_bas'):.4f} a {cout('go_haut'):.4f} $ (listes comprises : + {len({k[:-7] for k in F}) * DOLLARS['liste']:.4f} $ au plus). C'est une estimation : c'est Amazon qui facture."); return reste, o / 2 ** 20, cout("go_haut")


def telecharger(s3, F, plafond_mo, plafond_dollars):
    reste, mo, dollars = devis(s3, F)
    if mo > plafond_mo or dollars > plafond_dollars: raise Arret(f"plafond depasse ({mo:.1f} Mo pour {plafond_mo}, {dollars:.4f} $ pour {plafond_dollars}). Rien n'a ete telecharge.")
    stop = threading.Event()
    def un(k):
        if stop.is_set(): return 0
        try:
            r = demander(s3.get_object, "fichier", k, Key=k); x = r["Body"].read(); noter("fichier", k, len(x))
            if not intact(x, *reste[k]): raise Arret(f"{k} : le fichier recu n'a pas la taille ou l'empreinte annoncee. Il n'est pas garde.")
            ecrire(F[k], x); return 1
        except BaseException: stop.set(); raise
    t0, n = time.time(), 0
    with cf.ThreadPoolExecutor(FILS) as ex:
        for q in cf.as_completed([ex.submit(un, k) for k in sorted(reste)]):
            n += q.result()
            if n % 500 == 0: print(n, "fichiers", round(time.time() - t0), "s", flush=True)
    print(f"termine : {n} fichiers en {time.time() - t0:.0f} s"); return n


def controler(ticks):
    """Relit le disque : chaque fichier de l'inventaire est-il la, entier, et inchange ?"""
    with open(os.path.join(DISQUE, "inventaire.json")) as g: I = {k: tuple(v) for m in json.load(g).values() for k, v in m.items()}
    n = manque = mauvais = sans_marque = 0
    for k, (t, e) in I.items():
        p = k.split("/"); est_tick = p[-1].endswith("_ticks.bi5"); j = f"{int(p[1]):04d}-{int(p[2]) + 1:02d}-{p[3][:2]}"
        if est_tick != ticks or not (est_tick or p[-1].endswith("_candles_min_1.bi5")) or dt.date.fromisoformat(j).weekday() == 5: continue
        f = os.path.join(DISQUE, "ticks", j[:4], j + "_ticks.bi5") if est_tick else os.path.join(DISQUE, "brut", j[:4], f"{j}_{p[-1][:3]}.bi5"); n += 1
        if not os.path.exists(f): manque += 1; continue
        with open(f, "rb") as g: mauvais += not intact(g.read(), t, e)
        sans_marque += "-" in e
    print(f"{n} fichiers dans l'inventaire : {manque} pas encore telecharges, {mauvais} abimes, {sans_marque} sans empreinte MD5 (taille seule)"); return manque, mauvais


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Cours de nuit du gaz chez Dukascopy, depot Amazon officiel"); q = p.add_subparsers(dest="quoi", required=True); q.add_parser("acces"); q.add_parser("noms").add_argument("texte")
    for nom in ("devis", "telecharger"):
        x = q.add_parser(nom); x.add_argument("debut", type=dt.date.fromisoformat); x.add_argument("fin", type=dt.date.fromisoformat); x.add_argument("--ticks", action="store_true")
        if nom == "telecharger": x.add_argument("--plafond-mo", type=float, required=True); x.add_argument("--plafond-dollars", type=float, required=True)
    q.add_parser("controler").add_argument("--ticks", action="store_true"); a = p.parse_args(); os.makedirs(DISQUE, exist_ok=True)
    if a.quoi == "controler": m, x = controler(a.ticks); sys.exit(bool(x))
    s3 = client()
    try:
        if a.quoi == "acces": r = demander(s3.list_objects_v2, "liste", DOSSIER + "/", Prefix=DOSSIER + "/", Delimiter="/", MaxKeys=50); noter("liste", DOSSIER + "/", 0); an = [x["Prefix"].split("/")[1] for x in r.get("CommonPrefixes", [])]; print("acces ouvert ;", f"annees presentes pour {DOSSIER} : {an[0]} a {an[-1]}" if an else f"mais le dossier {DOSSIER} est vide : chercher son nom avec « noms GAS »")
        elif a.quoi == "noms":
            suite, N = {}, []
            while True:
                r = demander(s3.list_objects_v2, "liste", "(racine)", Prefix="", Delimiter="/", MaxKeys=1000, **suite); noter("liste", "(racine)", 0); N += [x["Prefix"].rstrip("/") for x in r.get("CommonPrefixes", [])]
                if not r.get("IsTruncated"): break
                suite = dict(ContinuationToken=r["NextContinuationToken"])
            print(len(N), "dossiers ;", [n for n in N if a.texte.upper() in n.upper()])
        else:
            if not a.debut <= a.fin <= dt.date.today() - dt.timedelta(days=3): raise Arret("dates : le debut avant la fin, et la fin au moins 3 jours avant aujourd'hui (les fichiers recents peuvent encore changer)")
            F = voulus(a.debut, a.fin, a.ticks)
            if a.quoi == "devis": devis(s3, F)
            else: telecharger(s3, F, a.plafond_mo, a.plafond_dollars)
    except Arret: raise
    except Exception as e: raise Arret(f"{type(e).__name__} : {e}") from None
