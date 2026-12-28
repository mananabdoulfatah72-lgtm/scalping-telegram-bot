"""Lancement historique : `python lancer.py decouverte`, puis `python lancer.py validation`. Refuse tout sans sceau intact et sans accord ecrit de la personne, et s'arrete avant tout calcul de gain si le nombre de purges n'est pas celui annonce."""
import json, sys
import coffre, etapes, marche

if __name__ == "__main__":
    etape, = sys.argv[1:]; P = json.load(open(coffre.chemin("parametres.json"))); dossier = coffre.ouvrir(etape); vu = marche.compter(marche.charger(dossier + "/brut", P), P)[etape]; prevu = P["annonces"][etape]; assert vu == prevu, f"nombre de purges different de celui annonce : {vu} au lieu de {prevu}. Aucun gain calcule."
    r = etapes.decouverte(dossier, P) if etape == "decouverte" else etapes.validation(dossier, P)
    if etape == "validation": r["verdict"] = etapes.juger(coffre.lire("decouverte"), r, P)
    coffre.conclure(etape, r); print(json.dumps(r.get("verdict", "etape terminee"), indent=1, ensure_ascii=False))
