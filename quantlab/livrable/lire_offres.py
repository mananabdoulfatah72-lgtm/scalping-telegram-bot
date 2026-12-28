"""Relit offres.json avec la meme forme que le module offres."""
import json, os
from types import SimpleNamespace
D = json.load(open(f"{os.environ['P']}/quantlab/roi/offres.json")); INFINI, STATIQUE, SOIR, INTRA = (D["constantes"][c] for c in ("INFINI", "STATIQUE", "SOIR", "INTRA"))
OFFRES = {k: {**d, "regles": SimpleNamespace(**d["regles"])} for k, d in D["offres"].items()}
