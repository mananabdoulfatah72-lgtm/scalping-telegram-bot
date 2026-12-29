"""python lancer.py decouverte | validation"""
import json, os, sys
import coffre, gaz

if __name__ == "__main__":
    etape, = sys.argv[1:]; assert etape in ("decouverte", "validation"); coffre.ouvrir(etape); P = coffre.PARAMETRES
    r = gaz.decouverte(P) if etape == "decouverte" else gaz.validation(P, coffre.lire("decouverte.json")); coffre.conclure(etape, r); print(etape, "terminee ;", r["survivantes"] if etape == "decouverte" else [(v["essai"], v["verdict"]) for v in r["verdicts"]])
