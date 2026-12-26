"""Registre central : trois journaux en ajout seul, chaines par empreinte. Le statut d'une periode est calcule, jamais saisi."""
import datetime as dt, hashlib, json
from pathlib import Path
VERSION = "1.0"
DOSSIER = Path(__file__).resolve().parent / "registre"
NIVEAUX = ("E0 enregistre", "E1 exploratoire", "E2 significatif", "E3 robuste", "E4 valide hors echantillon", "E5 exploitable")


def _h(x): return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def lire(journal, dossier=None):
    f = Path(dossier or DOSSIER) / f"{journal}.jsonl"; return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []


def verifier(journal, dossier=None):
    p = "0" * 64
    for i, x in enumerate(lire(journal, dossier)):
        y = {k: v for k, v in x.items() if k != "empreinte"}
        if y["precedente"] != p or _h(y) != x["empreinte"]: raise ValueError(f"{journal} : ligne {i + 1} modifiee ou retiree")
        p = x["empreinte"]
    return p


def ajouter(journal, ligne, dossier=None):
    d = Path(dossier or DOSSIER); d.mkdir(parents=True, exist_ok=True); x = dict(ligne, precedente=verifier(journal, d)); x.setdefault("date", dt.date.today().isoformat()); x["empreinte"] = _h(x)
    with open(d / f"{journal}.jsonl", "a") as f: f.write(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n")
    return x


def hypothese(id, enonce, mecanisme, contrepartie, variables, cible, horizon, marches, critere, essais, parent=None, dossier=None, **k):
    """Ecrite avant le calcul. Changer un parametre = nouvel identifiant."""
    if any(x["id"] == id for x in lire("hypotheses", dossier)): raise ValueError(f"{id} existe deja : une hypothese ne se modifie pas")
    return ajouter("hypotheses", dict(id=id, enonce=enonce, mecanisme=mecanisme, contrepartie=contrepartie, variables=variables, cible=cible, horizon=horizon, marches=marches, critere=critere, essais=essais, parent=parent, **k), dossier)


def ouvrir(marches, debut, fin, usage, hypothese="*", dossier=None, **k):
    return ajouter("periodes", dict(marches=marches, debut=debut, fin=fin, usage=usage, hypothese=hypothese, **k), dossier)


def statut_periode(id, marche, debut, fin, dossier=None):
    """'vierge' si toutes les seances suivent l'enregistrement de l'hypothese et n'ont jamais ete ouvertes, ni pour elle ni pour tout le projet."""
    h = [x for x in lire("hypotheses", dossier) if x["id"] == id]
    if not h: raise ValueError(f"{id} : hypothese non enregistree")
    if debut <= h[0]["date"]: return "consommee"
    for x in lire("periodes", dossier):
        if x["hypothese"] in ("*", id) and (marche in x["marches"] or "*" in x["marches"]) and x["debut"] <= fin and x["fin"] >= debut: return "consommee"
    return "vierge"


def experience(id, niveau, periode, marches, dossier=None, **k):
    """Niveau 4 ou 5 refuse si la periode n'est pas vierge pour chaque marche."""
    if not any(x["id"] == id for x in lire("hypotheses", dossier)): raise ValueError(f"{id} : hypothese non enregistree")
    if niveau >= 4 and any(statut_periode(id, m, *periode, dossier) != "vierge" for m in marches): raise ValueError("niveau E4 impossible : periode consommee")
    return ajouter("experiences", dict(id=id, niveau=NIVEAUX[niveau], periode=list(periode), marches=marches, **k), dossier)
