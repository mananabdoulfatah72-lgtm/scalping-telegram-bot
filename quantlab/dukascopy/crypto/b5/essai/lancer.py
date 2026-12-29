"""python lancer.py decouverte | validation"""
import sys
import numpy as np
import coffre, bilan

if __name__ == "__main__":
    etape, = sys.argv[1:]; assert etape in ("decouverte", "validation"); coffre.ouvrir(etape); P = coffre.PARAMETRES
    if etape == "decouverte": r, suite = bilan.decouverte(P); np.savez_compressed(coffre.C("suite.npz"), **suite); r["suite"] = coffre.empreinte(coffre.C("suite.npz"))
    else: r = bilan.validation(P, coffre.lire("decouverte.json"))
    coffre.conclure(etape, r); print(etape, "terminee ;", r["candidates"] if etape == "decouverte" else [(v["essai"], v["verdict"]) for v in r["verdicts"]])
