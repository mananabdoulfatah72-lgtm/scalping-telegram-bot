"""Resultats du challenge 50K EOD lance le 28 septembre 2026, inscrits apres controle : deux simulateurs, moteurs C# des robots, seconde execution identique. Aucun verdict : un seul depart, periode deja consommee."""
import hashlib
import pandas as pd
import registre as G
R = G.DOSSIER.parent / "resultats"; P, TOUT, NQ, SANS = ("2026-09-28", "2026-12-23"), ("2011-01-03", "2026-12-23"), ["NQ"], "aucun : lecture descriptive"; fic = lambda n: R.parents[1] / "recherche_supertrend/resultats/depart_28_septembre.csv" if n == "regles" else R / f"challenge_depart_{n}.csv"; lire = lambda n: pd.read_csv(fic(n)); emp = lambda n: hashlib.sha256(fic(n).read_bytes()).hexdigest()
f = lambda x: None if pd.isna(x) else round(float(x), 4); champs = lambda r: {k: (None if pd.isna(r[k]) else r[k]) if isinstance(r[k], str) or k in ("finance", "finance_date") else f(r[k]) for k in ("issue", "date", "solde", "marge_la_plus_basse", "finance", "finance_date", "finance_solde", "sans_regles", "departs_reussis", "departs_perdus") if k in r}
for r in lire("28_sept").to_dict("records"):
    if r["limite_du_jour"] == "1 000 $ pour toutes": G.experience("CH-DEPART-28-SEPT", 1, P, NQ, configuration=r["configuration"], limite_du_jour=1000, **champs(r), critere=SANS)
g = pd.concat([lire("regles"), lire("labo")], ignore_index=True); c = lire("frais"); s = lire("suites")
for n, x in g.groupby("famille", sort=False):
    z = "labo" if n == "laboratoire" else "regles"; G.experience("CH-DEPART-REGLES", 1, P, NQ, famille=n, regles=len(x), reussis=int((x.issue == "reussi").sum()), perdus=int((x.issue == "perdu").sum()), en_cours=int((x.issue == "en cours").sum()), finances_encore_ouverts=int((x.finance == "en cours").sum()), finances_perdus=int((x.finance == "perdu").sum()), plus_haut_compte_finance=f(x.finance_solde[x.finance == "en cours"].max()), departs_reussis_en_moyenne=f(x.departs_reussis.mean()), fichier=fic(z).name, sha256=emp(z), critere=SANS)
for n, x in c.groupby("frais", sort=False): G.experience("CH-DEPART-REGLES", 1, P, NQ, lecture="frais des 24 configurations", frais=n, reussis=x.configuration[x.issue == "reussi"].tolist(), perdus=x.configuration[x.issue == "perdu"].tolist(), fichier="challenge_depart_frais.csv", sha256=emp("frais"), critere=SANS)
G.experience("CH-DEPART-REGLES", 1, P, NQ, lecture="nouveau challenge apres chaque perte", challenges_payes=dict(zip(s.configuration, s.challenges_ouverts.astype(int))), soldes=dict(zip(s.configuration, s.solde.round(1))), fichier="challenge_depart_suites.csv", sha256=emp("suites"), critere=SANS)
NEUVES = {"Zone + Q2 a 2 MNQ": "ajoutee apres avoir vu Q2 a 1 MNQ", "Zone + C2 + Q1 a 2 MNQ": "ajoutee, non prevue dans l'enonce", "Zone + Q1 a 2 MNQ, sans les jours de la Fed": "ajoutee, non prevue dans l'enonce"}
for r in lire("robots").to_dict("records"): G.experience("CH-DEPART-ROBOTS", 1, ("2026-11-03", P[1]) if "3 novembre" in r["robot"] else P, NQ, configuration=r["robot"], **champs(r), critere=SANS, **({"note": NEUVES[r["robot"]]} if r["robot"] in NEUVES else {}))
for r in lire("usine").to_dict("records"): G.experience("CH-DEPART-USINE", 1, P, NQ, configuration=r["robot"], limite_du_jour=int(r["limite"]), **champs(r), critere=SANS)
for r in lire("veille").to_dict("records"): G.experience("CH-DEPART-USINE", 1, P, NQ, configuration="veille : " + r["strategie"], issue_au_soir=r["issue_au_soir"], date=r["date"], solde=f(r["solde"]), sans_regles=f(r["sans_regles"]), critere=SANS)
for n, x in lire("long").groupby("configuration", sort=False):
    if "controle" in n: continue
    x = x.set_index("periode"); G.experience("CH-DEPART-LONG-Q2" if "Q2" in n else "CH-DEPART-LONG", 1, TOUT, NQ, configuration=n, **{f"{c}_{p.replace(' ', '_').replace('-', '_')}": f(x.loc[p, c]) for c in ("reussi", "jours_reussite") for p in x.index}, critere=SANS, **({"note": "ajoutee, non prevue dans l'enonce"} if n in ("Zone + Q1 a 4 MNQ", "Zone + Q1 a 6 MNQ") else {}))
