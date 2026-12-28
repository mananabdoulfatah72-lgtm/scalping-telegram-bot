"""Second programme, ecrit a part a partir du seul texte du protocole : il recalcule tout, puis on compare purge par purge avec le programme de test. Le test est annule si un seul gain differe.
Usage : `python comparer.py <dossier de prix> <dossier de sortie>`. Sur les vrais prix, seulement apres les deux etapes historiques."""
import json, os, subprocess, sys
import numpy as np, pandas as pd
import calendrier as K, coffre, compte as C, marche as F, mesures as M

TOLERANCE = 1e-9          # en mouvement habituel : l'arrondi des nombres a virgule, rien d'autre

if __name__ == "__main__":
    dossier, sortie = sys.argv[1:]
    if os.path.realpath(dossier) == os.path.realpath(os.environ["DONNEES"]): coffre.verifier(); assert [x["etape"] for x in coffre.lignes("resultats.jsonl")] == list(coffre.ETAPES), "les deux etapes historiques doivent d'abord etre jugees"
    os.makedirs(sortie, exist_ok=True); subprocess.run([sys.executable, coffre.chemin("../second/second.py"), dossier, sortie], check=True, stdout=subprocess.DEVNULL); P = json.load(open(coffre.chemin("parametres.json"))); E, _, _ = F.tout(F.charger(dossier + "/brut", P), P); mal = 0
    def juge(nom, bon, detail): global mal; mal += not bon; print("IDENTIQUE" if bon else "DIFFERENT", nom, ":", detail)
    moi = E.assign(genre=np.where(E["purge"], "purge", "ordinaire")).set_index(["symbole", "h", "genre"]).sort_index(); lui = pd.read_csv(f"{sortie}/episodes.csv", parse_dates=["h"]).set_index(["symbole", "h", "genre"]).sort_index(); c = moi.index.intersection(lui.index); e = float((moi.loc[c, "retour"] - lui.loc[c, "retour"]).abs().max()); s = int((moi.loc[c, "sens"] != lui.loc[c, "sens"]).sum())
    juge("episodes", len(moi) == len(lui) == len(c) and e < TOLERANCE and s == 0, f"{len(moi)} et {len(lui)}, {len(c)} communs ; plus grand ecart de gain {e:.1e} ; sens differents {s}")
    if len(c) < max(len(moi), len(lui)): print("   d'un seul cote :", [f"{x[0]} {x[1]} {x[2]}" for x in moi.index.symmetric_difference(lui.index)[:8]])
    T = C.trades(E, P["periodes"]["bitcoin"], P).set_index("h"); u = pd.read_csv(f"{sortie}/micro.csv", parse_dates=["h", "seance"]).set_index("h"); c = T.index.intersection(u.index); e = max(float((T.loc[c, k] - u.loc[c, k]).abs().max()) for k in ("net_retour", "net_continuation")); juge("micro bitcoin", len(T) == len(u) == len(c) and e < TOLERANCE and (T.loc[c, "seance"] == u.loc[c, "seance"]).all(), f"{len(T)} et {len(u)} trades ; plus grand ecart {e:.1e}")
    lu = json.load(open(f"{sortie}/mesures.json")); T = T.reset_index(); J = K.seances_pleines(*P["periodes"]["bitcoin"]); ens = pd.concat([F.periode(E, n, P) for n in ("decouverte", "validation")]); D = M.difference(ens, 1., F.jours(P, "decouverte", "validation"), P); mien = dict(ensemble=dict(difference=D["difference"], t=D["t_retenu"]), micro={})
    for n in ("decouverte", "validation"): p = F.periode(E, n, P); p = p[p["purge"]]; S, N = M.journal(p["h"], p["retour"], F.jours(P, n)); m, a, b, t = M.estimer(S, N, P); mien[n] = dict(heures=int(N.sum()), jours=int((N > 0).sum()), moyenne=float(m), t_simple=float(a), t_nw=float(b), t_retenu=float(t))
    for k in ("retour", "continuation"): m, _, _, t = M.estimer(*M.journal(T["h"], T[f"net_{k}"], J, T["seance"]), P); mien["micro"].update({f"moyenne_{k}": float(m), f"t_{k}": float(t)})
    for n, x in mien.items(): e = max(abs(x[k] - lu[n][k]) for k in x); juge(f"mesures, {n}", e < TOLERANCE, f"{len(x)} nombres ; plus grand ecart {e:.1e}")
    sys.exit(mal > 0)
