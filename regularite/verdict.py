"""Applique les sept criteres scelles (PROTOCOLE.md, point 8) aux fichiers de resultats, sans aucun jugement a la main. `python verdict.py` ecrit resultats/verdict.json."""
import json, sys
import pandas as pd
PER = ("2014-2018", "2019-2022", "2023-2026"); T = "2014-2026"; REPERE = "Zone + Q1, Supertrend en secours"; NB_JUMEAUX = 200
lire = lambda n: json.load(open(f"resultats/{n}.json"))


def juger():
    F, G, C7, J = lire("fiches"), pd.DataFrame(lire("garde_frais")).set_index(["candidate", "essai", "periode"]), lire("critere7")[T], lire("jumeaux"); S = {}
    for n in ("K1", "K2", "K3", "K4", "K5"):
        f = F[n]; p = f["periodes"]; t = p[T]; g = lambda e, q, c: float(G.loc[(n, e, q), c]); C = lire(f"challenge_{n}")["profils"]; an = sum(a["total"] > 0 for a in f["annees"].values()); j = J[T][n]["aussi_bien"]; nj = J["nombre"]; c7 = C7["ecarts"][n][REPERE]; meilleur = max(C7["reperes"], key=C7["reperes"].get); assert meilleur == REPERE
        R = {"1. Réelle": dict(t=t["t"], p_corrige=f["preuve"]["p_corrige_5"], jumeaux=j, sur=nj, ok=t["t"] >= 3 and f["preuve"]["p_corrige_5"] < .05 and j / nj <= .01),
             "2. Stable": dict(gains={q: p[q]["total"] for q in PER}, annees=an, t_validation=p["2019-2022"]["t"], ok=all(p[q]["total"] > 0 for q in PER) and an >= 10 and p["2019-2022"]["t"] >= 1.65),
             "3. Régulière": dict(semaines=t["semaines"], mois=t["mois"], par_periode={q: (p[q]["semaines"], p[q]["mois"]) for q in PER}, ok=t["semaines"] >= .55 and t["mois"] >= .70 and all(p[q]["semaines"] >= .50 and p[q]["mois"] >= .62 for q in PER)),
             "4. Peu dépendante": dict(sans10={q: p[q]["sans10"] for q in PER}, part10=t["part10"], ok=all(p[q]["sans10"] > 0 for q in PER) and t["part10"] <= .20),
             "5. Résistante": dict(a_6={q: g("6 $", q, "total") for q in PER}, retard={q: g("retard 1 min", q, "total") for q in PER}, t_a_6=g("6 $", T, "t"), ok=all(g("6 $", q, "total") > 0 and g("retard 1 min", q, "total") > 0 for q in PER) and g("6 $", T, "t") >= 2),
             "6. Utile": dict(profils={k: dict(trois_mois=v[T]["reussi_63"], perdu=v[T]["perdu"], trois_mois_2023=v["2023-2026"]["reussi_63"]) for k, v in C.items()}, ok=any(v[T]["reussi_63"] >= .40 and v[T]["perdu"] <= .35 and v["2023-2026"]["reussi_63"] >= .30 for v in C.values())),
             "7. Meilleure que l'existant": dict(sharpe=t["sharpe"], repere=C7["reperes"][REPERE], ecart=c7["ecart"], bas=c7["bas"], haut=c7["haut"], ok=t["sharpe"] > C7["reperes"][REPERE])}
        ok = [v["ok"] for v in R.values()]; S[n] = dict(criteres=R, remplis=int(sum(ok)), verdict="candidate au test futur" if all(ok) else "à surveiller" if ok[0] and ok[1] and ok[4] else "rejetée")
    return dict(jumeaux=J["nombre"], definitif=J["nombre"] >= NB_JUMEAUX, candidates=S)


if __name__ == "__main__":
    V = juger(); json.dump(V, open("resultats/verdict.json", "w"), ensure_ascii=False, indent=1); print("jumeaux :", V["jumeaux"], "| definitif :", V["definitif"])
    for n, v in V["candidates"].items(): print(n, v["verdict"], v["remplis"], "sur 7 |", " ".join(("oui" if c["ok"] else "NON") for c in v["criteres"].values()))
