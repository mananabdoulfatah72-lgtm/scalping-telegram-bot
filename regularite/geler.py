"""Empreintes du code, du protocole et des donnees au moment ou le developpement s'arrete. `python geler.py` ecrit gel.json une seule fois ; `python geler.py verifier` compare."""
import hashlib, json, sys, datetime as dt
from pathlib import Path
ICI = Path(__file__).resolve().parent; FICHIERS = ["PROTOCOLE.md", "AVENANT_1.md", "prix.py", "familles.py", "moteur.py", "modele.py", "modele2.py", "candidates.py", "mesures.py", "chaine.py", "jumeaux.py"]
sha = lambda f: hashlib.sha256((ICI / f).read_bytes()).hexdigest()


def verifier():
    g = json.loads((ICI / "gel.json").read_text()); return [f for f, h in g["fichiers"].items() if sha(f) != h]


if __name__ == "__main__":
    if sys.argv[1:] == ["verifier"]: x = verifier(); print("code gele intact" if not x else f"MODIFIES : {x}"); sys.exit(bool(x))
    assert not (ICI / "gel.json").exists(), "deja gele"
    import prix; D = prix.lire(); (ICI / "gel.json").write_text(json.dumps(dict(date=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), usage="fin du developpement ; 2019-2026 pas encore ouvert dans cette recherche", fichiers={f: sha(f) for f in FICHIERS}, donnees=D.empreintes), indent=1, ensure_ascii=False)); print((ICI / "gel.json").read_text())
