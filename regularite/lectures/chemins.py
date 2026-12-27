"""Chemins communs aux lectures : a importer en premier. AUD : moteur de l'audit (copie) ; REG : dossier de la recherche ; REGULARITE_CACHE : prix et gains par seance, jamais dans le depot. Cache de compilation a part : les memes fichiers y sont charges sous un autre nom que dans suivi.py."""
import os
from pathlib import Path
REG = Path(__file__).resolve().parent.parent
os.environ.setdefault("REGULARITE_CACHE", str(Path.home() / ".cache/regularite")); os.environ["NUMBA_CACHE_DIR"] = os.environ["REGULARITE_CACHE"] + "/numba_lectures"; os.environ["REG"] = str(REG); os.environ["AUD"] = str(REG / "existant"); os.environ.setdefault("DEPOT", str(REG.parent))
