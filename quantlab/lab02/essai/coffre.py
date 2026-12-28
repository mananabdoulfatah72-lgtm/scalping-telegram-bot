"""Coffre de LAB-02. Les prix ne sont lus par le programme de test que si le protocole, les programmes et les donnees sont identiques a ceux qui ont ete scelles, et si la personne a donne son accord de lancement, mot pour mot.
Variables : COFFRE (dossier prive : sceau, accords, journal des ouvertures, resultats), DONNEES (les fichiers de prix), PROTOCOLE (le texte), ROI (le modele economique). Repris du premier test ; seules les listes de fichiers changent."""
import hashlib, json, os, platform, time
import numba, numpy as np, pandas as pd

ICI = os.path.dirname(os.path.abspath(__file__)); ETAPES = ("decouverte", "validation")
PROGRAMMES = ("parametres.json", "lecture.py", "signaux.py", "gains.py", "marche.py", "mesures.py", "calendrier.py", "compte_seances.py", "contexte.py", "compte.py", "etapes.py", "coffre.py", "lancer.py", "comparer.py", "../second/second.py", "ROI/moteur.py", "ROI/offres.py")
chemin = lambda f: os.path.join(os.environ["ROI"], f[4:]) if f.startswith("ROI/") else os.path.join(ICI, f)
C = lambda *x: os.path.join(os.environ["COFFRE"], *x)
versions = lambda: dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, numba=numba.__version__)
maintenant = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def empreinte(f):
    with open(f, "rb") as g: return hashlib.file_digest(g, "sha256").hexdigest()


def lignes(f): return [json.loads(l) for l in open(C(f))] if os.path.exists(C(f)) else []


def noter(f, x):
    with open(C(f), "a") as g: g.write(json.dumps(dict(heure=maintenant(), **x), ensure_ascii=False) + "\n")


def fichiers_de_prix():
    P = json.load(open(chemin("parametres.json"))); au_comptant = {"1000SHIBUSDT": "SHIBUSDT"}; return sorted([f"brut/{n}_{au_comptant.get(s, s) if n == 'comptant' else s}.zip" for s in P["univers"] for n in ("positions", "perpetuel", "comptant")] + ["etf5/QQQ.csv.gz", "etf5/SPY.csv.gz", "heure/NQ.csv.gz", "heure/ES.csv.gz", "heure/BTC.csv.gz"])


def sceller(demande):
    """Une seule fois. `demande` : le message exact par lequel la personne a demande de presenter la regle avant tout test."""
    assert demande.strip() and not os.path.exists(C("sceau.json")), "demande vide, ou deja scelle"; os.makedirs(C(), exist_ok=True)
    s = dict(heure=maintenant(), demande=demande, protocole=empreinte(os.environ["PROTOCOLE"]), programmes={f: empreinte(chemin(f)) for f in PROGRAMMES}, donnees={f: empreinte(os.path.join(os.environ["DONNEES"], f)) for f in fichiers_de_prix()}, versions=versions())
    json.dump(s, open(C("sceau.json"), "x"), indent=1, ensure_ascii=False); return s


def verifier():
    s = json.load(open(C("sceau.json"))); assert empreinte(os.environ["PROTOCOLE"]) == s["protocole"], "protocole modifie depuis le sceau"          # pas de sceau, pas de lecture
    for f, v in s["programmes"].items(): assert empreinte(chemin(f)) == v, f"programme modifie depuis le sceau : {f}"
    assert set(fichiers_de_prix()) == set(s["donnees"]), "fichiers de prix ajoutes ou retires depuis le sceau"
    for f, v in s["donnees"].items(): assert empreinte(os.path.join(os.environ["DONNEES"], f)) == v, f"donnees modifiees depuis le sceau : {f}"
    assert versions() == s["versions"], "versions des logiciels differentes de celles du sceau"; return s


def autoriser(accord):
    """L'accord de lancement de la personne, mot pour mot. Le sceau ne suffit pas."""
    verifier(); assert accord.strip(), "accord vide"; noter("accords.jsonl", dict(accord=accord))


def ouvrir(etape):
    """Rend le dossier des prix, apres tous les controles. Une etape deja jugee ne se rejoue pas ; la validation attend la decouverte."""
    verifier(); assert lignes("accords.jsonl"), "lancement pas encore autorise par la personne"; faites = [x["etape"] for x in lignes("resultats.jsonl")]; assert etape in ETAPES and etape not in faites, "etape inconnue, ou deja jugee"
    assert all(e in faites for e in ETAPES[:ETAPES.index(etape)]), "l'etape precedente n'est pas encore jugee"; noter("ouvertures.jsonl", dict(etape=etape)); return os.environ["DONNEES"]


def conclure(etape, resultat): noter("resultats.jsonl", dict(etape=etape, resultat=resultat))
def lire(etape): return next(x["resultat"] for x in lignes("resultats.jsonl") if x["etape"] == etape)
