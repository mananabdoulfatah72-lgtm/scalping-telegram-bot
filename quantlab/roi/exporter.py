"""Ecrit les offres dans offres.json, pour le classeur et le rapport (qui tournent sans le moteur de calcul)."""
import dataclasses, json, os
from offres import OFFRES
from moteur import INFINI, INTRA, SOIR, STATIQUE
json.dump(dict(constantes=dict(INFINI=INFINI, STATIQUE=STATIQUE, SOIR=SOIR, INTRA=INTRA), offres={k: {**{c: v for c, v in d.items() if c != "regles"}, "regles": dataclasses.asdict(d["regles"])} for k, d in OFFRES.items()}), open(f"{os.environ['P']}/quantlab/roi/offres.json", "w"), ensure_ascii=False, indent=1)
print(len(OFFRES), "offres exportees")
