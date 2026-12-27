"""Ouverture unique d'une periode : `python ouvrir.py validation` (2019-2022) puis `python ouvrir.py controle` (2023-2026). Refuse si le code a bouge depuis le gel, ou si la periode a deja ete ouverte. L'ouverture est ecrite au registre avant le calcul."""
import json, os, sys, datetime as dt
import numpy as np, pandas as pd
import prix, chaine as Ch, geler, mesures as Me, enregistrer as En, familles as Fa
R = En.R; ETAPES = {"validation": (2019, 2022), "controle": (2023, 2026)}
CHAMPS = ("seances", "total", "t", "sharpe", "ecart", "jouees", "semaines", "mois", "annees", "n_annees", "pf", "sans10", "part10", "baisse", "attente", "pertes_suite")

if __name__ == "__main__":
    etape = sys.argv[1]; a, b = ETAPES[etape]; x = geler.verifier(); assert not x, f"code modifie depuis le gel : {x}"; P0 = [p for p in R.lire("periodes", En.DOSSIER) if p.get("usage", "").startswith(etape)]; reprise = sys.argv[2:] == ["reprise"] and len(P0) == 1 and not os.path.exists(f"resultats/{etape}_candidates.csv")          # reprise : seulement si le calcul a ete coupe avant tout resultat
    assert not P0 or reprise, f"{etape} deja ouverte : {P0}"
    if etape == "controle": assert any(p.get("usage", "").startswith("validation") for p in R.lire("periodes", En.DOSSIER)), "la validation d'abord"
    h = dt.datetime.now(dt.timezone.utc).strftime("%H:%M UTC"); R.ajouter("periodes", dict(date=dt.date.today().isoformat(), heure=h, debut=f"{a}-01-01", fin=f"{b}-12-31" if b < 2026 else "2026-12-23", marches=["NQ", "ES"], hypothese="REG-K1..K5", usage=f"{etape} : ouverte une seule fois, code gele" if not reprise else f"reprise technique, {etape} : le premier calcul a ete coupe par la limite de temps avant d'ecrire ou d'afficher un resultat ; meme code gele", gel=En.sha("gel.json"), note="periode deja vue par les recherches precedentes du projet : ce n'est pas un test vierge"), En.DOSSIER)
    D = prix.lire(); X, Y, an, P, G, GS, Z = Ch.sources(D, b); K = Ch.candidates(D, X, Y, P, GS, b); i = X.ok & (an >= a) & (an <= b); L = []; g = {}
    for n, k in K.items():
        for q in (150, 250, 400):
            g[n, q] = k.marche_avant(q); r = Me.resume(g[n, q][i], D.J[i]); L.append(dict(candidate=n, risque=q, **{c: float(r[c]) for c in CHAMPS}, t_frais_x2=float(Me.T.t_hac(k.marche_avant(q, frais=2.0)[i])), t_retard=float(Me.T.t_hac(k.marche_avant(q, retard=1)[i])), gain_frais_x2=float(k.marche_avant(q, frais=2.0)[i].sum()), gain_retard=float(k.marche_avant(q, retard=1)[i].sum())))
    S = [dict(source=c, **{k: float(v) for k, v in Me.resume(GS[c][i], D.J[i]).items() if k in ("t", "sharpe", "semaines", "mois", "pf")}) for c in GS]; T = pd.DataFrame(L); T.round(4).to_csv(f"resultats/{etape}_candidates.csv", index=False); pd.DataFrame(S).round(4).to_csv(f"resultats/{etape}_sources.csv", index=False)
    pd.set_option("display.width", 280); pd.set_option("display.max_columns", 40); print(T.round(2).to_string(index=False)); print(pd.DataFrame(S).round(2).to_string(index=False)); an_ = {n: {int(y): round(float(g[n, 250][i & (an == y)].sum())) for y in range(a, b + 1)} for n in K}; print(json.dumps(an_))
    np.savez(prix.CACHE / f"ouverture_{etape}.npz", J=D.J, ok=X.ok, Z=Z, **{f"{n}_{q}": v for (n, q), v in g.items()}, **{f"source_{c}": v for c, v in GS.items()})
    for n in K: r = T[(T.candidate == n) & (T.risque == 250)].iloc[0]; R.ajouter("experiences", dict(id=f"REG-{n}", date=dt.date.today().isoformat(), heure=h, niveau="E1 exploratoire", periode=[f"{a}-01-01", f"{b}-12-31" if b < 2026 else "2026-12-23"], marches=["NQ"], quoi=f"{etape}, risque 250 $, contrats entiers, frais compris", resultat={c: round(float(r[c]), 4) for c in ("total", "t", "sharpe", "semaines", "mois", "pf", "t_frais_x2", "t_retard")}), En.DOSSIER)
