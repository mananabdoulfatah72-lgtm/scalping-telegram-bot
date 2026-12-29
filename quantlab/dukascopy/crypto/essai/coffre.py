"""Coffre de la batterie 1. Rien n'est lu sur les vrais prix si le protocole, les programmes et les donnees ne sont pas identiques a ceux qui ont ete scelles. Chaque etape s'ouvre une seule fois ; une panne se reprend, un resultat obtenu ne se recalcule pas."""
import hashlib, json, os, platform, time
import numpy as np, pandas as pd

ICI = os.path.dirname(os.path.abspath(__file__)); P_ = os.environ["P"]; COFFRE = os.environ["COFFRE_B1"]; PROTOCOLE = P_ + "/crypto/PROTOCOLE_BATTERIE_1.md"
PROGRAMMES = ["parametres.json", "lecture.py", "carnet.py", "donnees.py", "calcul.py", "signaux.py", "mesure.py", "compte.py", "ensemble.py", "base.py", "implicite.py", "coffre.py", "etapes.py", "lancer.py", "../../lab02/essai/calendrier.py", "../../lab02/essai/compte.py", "../../labo/roi/moteur.py", "../../labo/roi/offres.py"]
DONNEES = [f"crypto/donnees/panneau/{x}.pkl" for x in ("BTC", "ETH", "dollar", "carnet", "base", "implicite_BTC", "implicite_ETH")] + [f"labo/donnees/etf5/{s}.csv.gz" for s in ("SPY", "QQQ", "VXX", "GLD", "SLV", "USO", "UNG", "TLT")] + ["crypto/donnees/fomc.txt"]
C = lambda *x: os.path.join(COFFRE, *x); maintenant = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()); versions = lambda: dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__)


def empreinte(f):
    with open(f, "rb") as g: return hashlib.file_digest(g, "sha256").hexdigest()


def noter(x):
    with open(C("journal.jsonl"), "a") as g: g.write(json.dumps(dict(heure=maintenant(), **x), ensure_ascii=False) + "\n")


def etat(): return dict(protocole=empreinte(PROTOCOLE), programmes={f: empreinte(os.path.join(ICI, f)) for f in PROGRAMMES}, donnees={f: empreinte(os.path.join(P_, f)) for f in DONNEES}, versions=versions())


def sceller(mandat):
    os.makedirs(COFFRE, exist_ok=True); s = dict(heure=maintenant(), mandat=mandat, **etat())
    with open(C("sceau.json"), "x") as g: json.dump(s, g, indent=1, ensure_ascii=False)
    noter(dict(quoi="sceau")); return s


def lire(f):
    with open(C(f)) as g: return json.load(g)


def ouvrir(etape):
    s = lire("sceau.json"); e = etat()
    for k in ("protocole", "programmes", "donnees"): assert e[k] == s[k], f"{k} : different de ce qui a ete scelle"
    assert not os.path.exists(C(etape + ".json")), "etape deja faite : son resultat ne se recalcule pas"
    if etape == "validation": assert os.path.exists(C("decouverte.json")) and os.path.exists(C("concordance.json")), "decouverte pas faite, ou deuxieme programme pas encore compare"
    noter(dict(quoi="ouverture", etape=etape))


def conclure(etape, r):
    with open(C(etape + ".json"), "x") as g: json.dump(r, g, indent=1, ensure_ascii=False, default=float)
    os.chmod(C(etape + ".json"), 0o444); noter(dict(quoi="fin", etape=etape, empreinte=empreinte(C(etape + ".json"))))
