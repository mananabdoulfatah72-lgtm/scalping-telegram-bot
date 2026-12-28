"""Second programme, ecrit a part a partir du seul texte du protocole : il recalcule tout, puis on compare seance par seance avec le programme de test. Le test est annule si un seul panier differe.
Usage : `python comparer.py <dossier de prix> <dossier de sortie>`. Sur les vrais prix, seulement apres les deux etapes historiques."""
import copy, json, os, subprocess, sys
import numpy as np, pandas as pd
import coffre, donnees as D, regle as R

TOLERANCE = 1e-9          # parts de risque : l'arrondi des nombres a virgule, rien d'autre

if __name__ == "__main__":
    dossier, sortie = sys.argv[1:]; vrais = os.path.realpath(dossier) == os.path.realpath(os.environ["DONNEES"])
    if vrais: coffre.verifier(); assert [x["etape"] for x in coffre.lignes("resultats.jsonl")] == list(coffre.ETAPES), "les deux etapes historiques doivent d'abord etre jugees"
    os.makedirs(sortie, exist_ok=True); subprocess.run([sys.executable, coffre.chemin("../second/second.py"), dossier, sortie], check=True, stdout=subprocess.DEVNULL)
    P = json.load(open(coffre.chemin("parametres.json"))); B = P["paniers"]; T = {m: D.futures(dossier, m, P) for m in B["validation"]["marches"]}; cout = R.frais_futures(P, 1.); mal = 0; N = copy.deepcopy(P); N["nettoyage"]["exclusions_apres_entree"] = False
    cas = {"validation": ("validation", T, cout), "validation_9h": ("validation", {m: D.futures(dossier, m, N) for m in T}, cout), "micros": ("compte", T, cout), "decouverte": ("decouverte", {m: D.cotations(dossier, m, P) for m in B["decouverte"]["marches"]}, R.frais_fixes(P["frais_pb_decouverte"])),
           "fonds": ("fonds", {m: D.fonds(dossier, m, P, "fonds") for m in B["fonds"]["marches"]}, R.frais_fixes({m: 0. for m in B["fonds"]["marches"]}))}
    for nom, (b, t, f) in cas.items():
        X = R.preparer(t, B[b]["marches"], f, P); W = R.positions(X["z"], B[b]["cotes"], B[b]["minimum"]); k, g, c = R.gains(W, X, True); moi = pd.DataFrame(dict(brut_retour=g, frais=c), index=X["index"][k])
        lui = pd.read_csv(f"{sortie}/{nom}.csv", parse_dates=["seance"]).set_index("seance"); commun = moi.index.intersection(lui.index); ecart = {q: float(np.abs(moi[q][commun] - lui[q][commun]).max()) for q in moi}
        positions = int((pd.DataFrame(W[k], index=moi.index, columns=X["marches"]).loc[commun].values != lui.loc[commun, X["marches"]].values).any(axis=1).sum()); bon = len(moi) == len(lui) == len(commun) and max(ecart.values()) < TOLERANCE and positions == 0; mal += not bon
        print(f"{'IDENTIQUE' if bon else 'DIFFERENT'} {nom:13}: {len(moi)} et {len(lui)} seances, {len(commun)} communes ; plus grand ecart de gain {ecart['brut_retour']:.1e}, de frais {ecart['frais']:.1e} ; positions differentes {positions}")
        if not bon: print("   seances d'un seul cote :", [str(x.date()) for x in moi.index.symmetric_difference(lui.index)[:8]])
    sys.exit(mal > 0)
