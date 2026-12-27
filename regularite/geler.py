"""Empreintes du code, du protocole et des donnees au moment ou le developpement s'arrete. `python geler.py` ecrit gel.json une seule fois ; `python geler.py verifier` compare. `python geler.py suivi` a ajoute une seule fois, avant la premiere seance du test futur, les fichiers que ce test lit et que le premier gel ne couvrait pas (gel_suivi.json)."""
import hashlib, json, sys, datetime as dt
from pathlib import Path
ICI = Path(__file__).resolve().parent; FICHIERS = ["PROTOCOLE.md", "AVENANT_1.md", "prix.py", "familles.py", "moteur.py", "modele.py", "modele2.py", "candidates.py", "mesures.py", "chaine.py", "jumeaux.py"]
SUIVI = ["existant/__init__.py", "existant/base.py", "existant/prix.py", "existant/profils.json", "existant/propfirm.py", "existant/strategies.py", "../labo/stats.py"]
sha = lambda f: hashlib.sha256((ICI / f).read_bytes()).hexdigest()


def verifier():
    """Fichiers modifies depuis l'un des trois scelles : gel.json, gel_suivi.json, test_futur.sha256."""
    lire = lambda n: json.loads((ICI / n).read_text())["fichiers"]; futur = {f: h for h, f in (x.split() for x in (ICI / "test_futur.sha256").read_text().splitlines())}
    return [f for f, h in [*lire("gel.json").items(), *lire("gel_suivi.json").items(), *futur.items()] if sha(f) != h]


if __name__ == "__main__":
    if sys.argv[1:] == ["verifier"]: x = verifier(); print("code gele intact" if not x else f"MODIFIES : {x}"); sys.exit(bool(x))
    if sys.argv[1:] == ["suivi"]: assert not (ICI / "gel_suivi.json").exists(), "deja gele"; (ICI / "gel_suivi.json").write_text(json.dumps(dict(date=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), usage="complement au gel, avant la premiere seance du test futur (2026-12-28) ; gel.json n'est pas modifie", fichiers={f: sha(f) for f in SUIVI}), indent=1, ensure_ascii=False)); sys.exit()
    assert not (ICI / "gel.json").exists(), "deja gele"
    import prix; D = prix.lire(); (ICI / "gel.json").write_text(json.dumps(dict(date=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), usage="fin du developpement ; 2019-2026 pas encore ouvert dans cette recherche", fichiers={f: sha(f) for f in FICHIERS}, donnees=D.empreintes), indent=1, ensure_ascii=False)); print((ICI / "gel.json").read_text())
