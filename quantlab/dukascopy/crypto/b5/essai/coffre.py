"""Coffre commun aux batteries 2 et 3 : la partie « coffre » de parametres.json dit ce qui est scelle. Rien n'est lu sur les vrais prix si le protocole, les programmes et les donnees ne sont pas identiques a ceux qui ont ete scelles. Chaque etape s'ouvre une seule fois ; une panne se reprend, un resultat obtenu ne se recalcule pas."""
import glob, hashlib, json, os, platform, time
import numpy as np, pandas as pd

ICI = os.path.dirname(os.path.abspath(__file__)); P_ = os.environ["P"]
with open(os.path.join(ICI, "parametres.json")) as _f: PARAMETRES = json.load(_f)
Q = PARAMETRES["coffre"]; COFFRE = os.environ[Q["variable"]]; C = lambda *x: os.path.join(COFFRE, *x); maintenant = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def empreinte(f):
    with open(f, "rb") as g: return hashlib.file_digest(g, "sha256").hexdigest()


def noter(x):
    with open(C("journal.jsonl"), "a") as g: g.write(json.dumps(dict(heure=maintenant(), **x), ensure_ascii=False) + "\n")


def etat(etape):
    """Empreintes de tout ce qui sert a l'etape. `dossiers` : fichiers mensuels AAAA-MM ; seuls ceux d'avant la fin de la decouverte sont scelles au depart, les suivants le sont avant la validation."""
    fin = PARAMETRES["periodes"]; d = {f: empreinte(os.path.join(P_, f)) for f in Q["donnees"] + Q["empruntes"]}
    for x in Q["dossiers"]:
        for f in sorted(glob.glob(os.path.join(P_, x, "*"))):
            if os.path.basename(f)[:7] <= fin[etape][1][:7]: d[os.path.relpath(f, P_)] = empreinte(f)
    return dict(protocole=empreinte(os.path.join(P_, Q["protocole"])), programmes={f: empreinte(os.path.join(ICI, f)) for f in Q["programmes"]}, donnees=d)


def sceller(mandat):
    os.makedirs(COFFRE, exist_ok=True); s = dict(heure=maintenant(), mandat=mandat, **etat("decouverte"), versions=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__))
    with open(C("sceau.json"), "x") as g: json.dump(s, g, indent=1, ensure_ascii=False)
    noter(dict(quoi="sceau", empreinte=empreinte(C("sceau.json")))); return s


def completer():
    """Scelle les donnees de la validation, telechargees seulement si la decouverte passe. Aucun prix n'est lu."""
    e = etat("validation"); s = lire("sceau.json"); assert e["protocole"] == s["protocole"] and e["programmes"] == s["programmes"] and all(e["donnees"][k] == v for k, v in s["donnees"].items())
    with open(C("sceau_validation.json"), "x") as g: json.dump(dict(heure=maintenant(), donnees=e["donnees"]), g, indent=1, ensure_ascii=False)
    noter(dict(quoi="sceau des donnees de validation", empreinte=empreinte(C("sceau_validation.json"))))


def lire(f):
    with open(C(f)) as g: return json.load(g)


def ouvrir(etape):
    s = lire("sceau.json"); e = etat("decouverte")
    for k in ("protocole", "programmes", "donnees"): assert e[k] == s[k], f"{k} : different de ce qui a ete scelle"
    assert not os.path.exists(C(etape + ".json")), "etape deja faite : son resultat ne se recalcule pas"
    if etape == "validation":
        assert os.path.exists(C("decouverte.json")) and os.path.exists(C("concordance.json")), "decouverte pas faite, ou deuxieme programme pas encore compare"
        if Q["dossiers"]: assert etat("validation")["donnees"] == lire("sceau_validation.json")["donnees"], "donnees de validation differentes de celles scellees"
    noter(dict(quoi="ouverture", etape=etape))


def conclure(etape, r):
    with open(C(etape + ".json"), "x") as g: json.dump(r, g, indent=1, ensure_ascii=False, default=float)
    os.chmod(C(etape + ".json"), 0o444); noter(dict(quoi="fin", etape=etape, empreinte=empreinte(C(etape + ".json"))))
