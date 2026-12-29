"""python lancer.py decouverte | validation"""
import json, sys
import coffre, etapes

if __name__ == "__main__":
    etape, = sys.argv[1:]; assert etape in ("decouverte", "validation"); coffre.ouvrir(etape)
    with open(coffre.os.path.join(coffre.ICI, "parametres.json")) as f: P = json.load(f)
    r = etapes.decouverte(P) if etape == "decouverte" else etapes.validation(P, coffre.lire("decouverte.json")); coffre.conclure(etape, r); print(etape, "terminee ;", len(r.get("survivantes", r.get("verdicts", []))), "hypotheses" , r.get("survivantes", r.get("verdicts")))
