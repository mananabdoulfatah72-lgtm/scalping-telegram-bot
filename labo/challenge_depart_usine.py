"""Challenge 50K EOD lance le 28 septembre 2026, suite : les 26 robots de l'usine. Lecture CH-DEPART-USINE, sans verdict. N'envoie aucun ordre.
Usage : KB_MINUTES=<minutes du Nasdaq depuis 2011> python labo/challenge_depart_usine.py <dossier prepare par recherche_supertrend/preparer.sh> <dossier contenant usine/, tire de la branche claude/hopeful-shannon-xkvqo1>"""
import sys
from pathlib import Path
from challenge_depart import *


@njit(cache=False)
def chemins(O, Hi, Lo, C, p, frais, limite, gliss):
    """p : position tenue pendant chaque minute ; tout changement est execute a l'ouverture de la minute ; ce qui reste a la fin est ferme a la cloture. Memes conventions que valeurs() : frais payes a l'entree, coupe a -limite moins le glissement."""
    n, K = p.shape; mi, ma, g, nt = np.zeros((n, K)), np.zeros((n, K)), np.zeros(n), np.zeros(n, np.int64)
    for d in range(n):
        v = 0.0; e = 0.0; q = 0; coupe = False
        for m in range(K):
            if p[d, m] != q:
                if q != 0: v += 2.0 * q * (O[d, m] - e)
                q = p[d, m]; e = O[d, m]
                if q != 0: v -= frais * abs(q); nt[d] += 1
            if q == 0: mi[d, m] = ma[d, m] = v; continue
            x, y = v + 2.0 * q * (Hi[d, m] - e), v + 2.0 * q * (Lo[d, m] - e); ma[d, m], mi[d, m] = max(x, y), min(x, y)
            if mi[d, m] <= -limite:
                g[d] = min(v + 2.0 * q * (O[d, m] - e), -limite) - gliss * abs(q); coupe = True
                for k in range(m + 1, K): mi[d, k] = ma[d, k] = g[d]
                break
        if not coupe: g[d] = v + (2.0 * q * (C[d, K - 1] - e) if q != 0 else 0.0)
    return mi, ma, g, nt


if __name__ == "__main__":
    W, U = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(); sys.path.insert(0, str(U / "usine")); sys.modules.pop("donnees", None); import moteur as Mo, comparaison_mois as CM, agents_st as A; import importlib.util as iu
    sp = iu.spec_from_file_location("donnees_usine", U / "usine/donnees.py"); Dn = iu.module_from_spec(sp); sp.loader.exec_module(Dn); d = Dn.charger(recent=W / "nq_main.csv.gz"); P = Mo.deriver(d); j, ok = d["J"], d["complete"]; O, Hi, Lo, C = P["O"], P["H"], P["L"], P["C"]; cen = CM.centres(); bots = {}
    for nom, fl in (("Supertrend 10-3", (False,) * 3), ("Supertrend, stop ramene a l'entree", (True, False, False)), ("Supertrend, arret apres bougie folle", (False, True, False)), ("Supertrend, sortie quand l'elan s'arrete", (False, False, True))): bots[nom] = (A.k_st_agents(O, Hi, Lo, C, ok, 10, 3.0, *fl)[1], 400.0)
    for cle, v in Mo.STRATEGIES.items():
        for quoi, r in (("reglage du robot", v.get("bot")), ("reglage de l'usine", cen.get(cle))):
            if not r or (cle == "supertrend" and quoi == "reglage du robot") or (quoi == "reglage de l'usine" and r == v.get("bot")): continue
            z = v["f"](P, **r); bots[f"{v['titre']}, {quoi} {r}"] = ((z[1] if isinstance(z, tuple) else z), v["limite"])
    assert len(bots) == 26, len(bots); k = j >= "2026-08-01"; X = tuple(np.ascontiguousarray(x[k]) for x in (O, Hi, Lo, C)); w = Reel(); b = []
    for nom, (p, l) in bots.items():
        v = chemins(*X, np.ascontiguousarray(p[k]).astype(np.int64), 3.0, l, 2.0); b.append(dict(robot=nom, limite=l, **juger(j[k], ok[k], v)))
        for sien, notre, lim in (("Supertrend 10-3", "Supertrend A", 400), ("Zone de bruit (Bot 3 en 1 sans filtres), reglage du robot", "Zone", 1000)):
            if nom.startswith(sien): q = w.jeu(notre, lim); i = np.array([w.pos[x] for x in j[k][ok[k]]]); print(nom, "contre le laboratoire : plus grand ecart sur le gain d'une seance", round(float(np.abs(v[2][ok[k]] - q[2][i]).max()), 3), "$, sur le chemin", round(max(float(np.abs(v[z][ok[k]] - q[z][i]).max()) for z in (0, 1)), 3), "$")
    T = pd.DataFrame(b).sort_values("sans_regles", ascending=False); T.round(3).to_csv(R / "challenge_depart_usine.csv", index=False); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 95); print(T.drop(columns=["finance"]).round(1).to_string())
