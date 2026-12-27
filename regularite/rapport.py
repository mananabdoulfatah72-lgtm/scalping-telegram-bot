"""Ecrit RAPPORT.md a partir des fichiers de resultats. Aucun chiffre n'est tape a la main ; `python rapport.py` le refait a l'identique."""
import json
import geler
RES = geler.ICI / "resultats"; lire = lambda n: json.loads((RES / f"{n}.json").read_text()); T, P1, P2, P3, D19 = "2014-2026", "2014-2018", "2019-2022", "2023-2026", "2019-2026"; KS = ("K1", "K2", "K3", "K4", "K5")
F, V, RE, HA, C7, LE, AM, SE, JU, SF, PO = (lire(n) for n in ("fiches", "verdict", "challenge_reperes", "garde_hasard", "critere7", "lectures_existant", "lectures_autres_marches", "regularite", "jumeaux", "seuils_futur", "poids")); CH = {n: lire(f"challenge_{n}") for n in KS}; G = {(x["candidate"], x["essai"], x["periode"]): x for x in lire("garde_frais")}; DE = {(x["quoi"], x["periode"]): x for x in lire("garde_decomposition")}
d = lambda x, n=2: f"{x:.{n}f}".replace(".", ","); p = lambda x, n=0: f"{100 * x:.{n}f} %".replace(".", ","); u = lambda x: f"{x:+,.0f} $".replace(",", " ").replace("+0 $", "0 $").replace("-0 $", "0 $"); a = lambda x: f"{abs(x):,.0f} $".replace(",", " "); e = lambda x: f"{x:,.0f}".replace(",", " ")
NOM = {"K1": "toutes les idées, poids appris", "K2": "toutes les idées, de jour seulement", "K3": "suivi du mouvement, modèle et nuit à parts égales", "K4": "suivi du mouvement seul", "K5": "modèle qui décide quand suivre le mouvement"}; NL = next(k for k in F["K5"]["preuve"]["degonfle"] if k not in ("5", "29500000")); PROF = ("Prudent", "Équilibré", "Agressif"); ST, ZC = "Zone + Q1, Supertrend en secours", "Zone + C2 + Q1"; L = []; W = L.append


def tab(tete, lignes): W("| " + " | ".join(tete) + " |\n|" + "---|" * len(tete) + "\n" + "\n".join("| " + " | ".join(str(x) for x in l) + " |" for l in lignes) + "\n")
def par(titre, f): return [titre] + [f(n) for n in KS]


t5, r5, st = F["K5"]["periodes"][T], CH["K5"]["profils"]["Agressif"][T], RE[f"{ST}, 1 MNQ"][T]; f5 = CH["K5"]["fixes"]["400"][T]; crit = V["candidates"]; assert V["definitif"], "les 200 faux marches ne sont pas finis"
W(f"""# Résultat : aucune nouvelle stratégie ne remplit les critères

27 décembre 2026. Données : NQ à la minute, du 3 janvier 2011 au 23 décembre 2026 ; ES jusqu'au 28 septembre 2026. Règles et critères scellés avant tout test : `PROTOCOLE.md`, puis `AVENANT_1.md`.

**Décision : ne lancer aucun challenge avec K1 à K5.** Quatre candidates sont rejetées. K5 est « à surveiller » : son avantage passé est réel, mais il faiblit depuis 2019 et elle ne gagne que {p(t5["semaines"])} des semaines. La stratégie existante {ST}, à 1 MNQ, reste devant : {p(st["reussi_63"])} de challenges réussis en trois mois et {p(st["perdu"])} de comptes perdus. Pour aller aussi vite ({p(f5["reussi_63"])}), K5 doit risquer 400 $ par séance et perd {p(f5["perdu"])} des comptes. Les chiffres de l'existante sont flattés : elle a été assemblée après avoir vu ces séances.

Aucun résultat passé, simulé ici, ne garantit un gain futur.

## 1. Les sept critères

250 $ de risque par séance, contrats entiers, frais compris, 2014-2026.
""")
o = lambda n, k: "oui" if crit[n]["criteres"][k]["ok"] else "non"; c = {k: k for k in crit["K1"]["criteres"]}; k1, k2, k3, k4, k5, k6, k7 = c
tab(["Critère", *KS], [par("1. Réelle : t ≥ 3, corrigé < 5 %, faux marchés", lambda n: f"{o(n, k1)} ({d(crit[n]['criteres'][k1]['t'])})"), par("2. Stable : 3 périodes, 10 années sur 13, t ≥ 1,65 en validation", lambda n: f"{o(n, k2)} ({crit[n]['criteres'][k2]['annees']}/13)"), par("3. Régulière : 55 % des semaines, 70 % des mois", lambda n: f"{o(n, k3)} ({p(F[n]['periodes'][T]['semaines'])}, {p(F[n]['periodes'][T]['mois'])})"), par("4. Peu dépendante : 10 meilleures séances ≤ 20 % du gain", lambda n: f"{o(n, k4)} ({p(F[n]['periodes'][T]['part10'])})"),
    par("5. Résistante : t ≥ 2 à 6 $, positive avec 1 minute de retard", lambda n: f"{o(n, k5)} ({d(G[(n, '6 $', T)]['t'])})"), par("6. Utile : 40 % de réussites en 3 mois, 35 % de pertes au plus", lambda n: (lambda x: f"{o(n, k6)} ({p(x['reussi_63'])}, {p(x['perdu'])})")(max((CH[n]["profils"][q][T] for q in PROF), key=lambda x: x["reussi_63"]))), par("7. Meilleure que l'existant : Sharpe > 1,43", lambda n: f"{o(n, k7)} ({d(F[n]['periodes'][T]['sharpe'])})"), par("**Verdict**", lambda n: f"**{crit[n]['remplis']}/7, {crit[n]['verdict']}**")])
W("## 2. Les candidates\n\n" + "\n".join(f"- **{n}** : {NOM[n]}." for n in KS) + "\n\nLes règles exactes sont dans `PROTOCOLE.md` (points 5 à 7) et `AVENANT_1.md` (K5). Poids appris pour 2026 : " + " ; ".join(f"{n} " + ", ".join(f"{q} {p(v)}" for q, v in sorted(PO[n]["2026"].items(), key=lambda x: -x[1]) if v >= .005) for n in ("K1", "K2")) + ".\n")
P = lambda n, q=T: F[n]["periodes"][q]; Q = lambda n: F[n]["trades"][T]; S = lambda n: SE[f"{n} | {T}"]
tab(["2014-2026, 250 $", *KS], [par("Trades", lambda n: e(Q(n)["nombre"])), par("Séances avec un trade, sur " + e(P("K1")["seances"]), lambda n: p(P(n)["jouees"])), par("Gain net", lambda n: u(P(n)["total"])), par("Profit factor par trade", lambda n: d(Q(n)["pf"])), par("Profit factor par séance", lambda n: d(P(n)["pf"])), par("Espérance nette par trade", lambda n: u(Q(n)["esperance"])), par("Trades gagnants", lambda n: p(Q(n)["gagnants"])), par("Gain moyen / perte moyenne par trade", lambda n: f"{u(Q(n)['gain_moyen'])} / {u(Q(n)['perte_moyenne'])}"),
    par(f"Semaines gagnantes, sur {e(P('K1')['n_semaines'])}", lambda n: p(P(n)["semaines"])), par("Semaines sans gain ni perte", lambda n: p(S(n)["semaines_zero"])), par(f"Mois gagnants, sur {P('K1')['n_mois']:.0f}", lambda n: p(P(n)["mois"])), par("Plus forte baisse", lambda n: a(P(n)["baisse"])), par("Trades perdants de suite", lambda n: Q(n)["pertes_suite"]), par("Séances perdantes de suite", lambda n: e(P(n)["pertes_suite"])), par("Semaines de suite sans gain", lambda n: S(n)["semaines_sans_gain"]), par("Part des 2 / 5 / 10 meilleures séances", lambda n: f"{p(S(n)['part2'])} / {p(S(n)['part5'])} / {p(S(n)['part10'])}")])
W("### Par période\n"); tab(["Période", *KS], [par(f"{q} : gain", lambda n: u(P(n, q)["total"])) if i == 0 else par(f"{q} : t / Sharpe", lambda n: f"{d(P(n, q)['t'])} / {d(P(n, q)['sharpe'])}") if i == 1 else par(f"{q} : sans les 10 meilleures", lambda n: u(P(n, q)["sans10"])) for q in (P1, P2, P3) for i in range(3)] + [par("2019-2026 : t / Sharpe", lambda n: f"{d(P(n, D19)['t'])} / {d(P(n, D19)['sharpe'])}")])
W("2014-2018 a servi au développement. 2019-2022 (validation) et 2023-2026 (contrôle) ont été ouvertes une fois chacune, sur le code gelé.\n\n### Par année et par régime\n"); tab(["Année", *KS], [par(str(y), lambda n: u(F[n]["annees"][str(y)]["total"])) for y in range(2014, 2027)]); tab(["Régime, gain par séance (t)", *KS], [par(x[0].upper() + x[1:], lambda n: f"{u(F[n]['regimes'][x]['par_seance'])} ({d(F[n]['regimes'][x]['t'], 1)})") for x in F["K1"]["regimes"]])
W("## 3. Challenge de 50 000 $\n\nObjectif +3 000 $, plancher 2 500 $ sous le plus haut du soir, bloqué à +100 $. 10 000 trajectoires faites de blocs de 20 séances de 2014-2026. En trois mois / au total / perdu ; puis le délai médian des réussites.\n"); m = lambda x: f"{p(x['reussi_63'])} / {p(x['reussi'])} / {p(x['perdu'])}" + (f" ; {e(x['delai_median'])} séances" if x["reussi"] >= .05 else "")
tab(["Profil", *KS], [par(q, lambda n: m(CH[n]["profils"][q][T])) for q in PROF] + [par(f"{q} : compte financé perdu en un an", lambda n: p(CH[n]["finance"][q][T]["perdu_252"])) for q in PROF]); W("Contrôles à risque fixe, arrêt du jour à 1 000 $ :\n"); tab(["Risque par séance", *KS], [par(f"{q} $", lambda n: m(CH[n]["fixes"][q][T])) for q in CH["K1"]["fixes"]]); W("Aucune taille ne donne à la fois 40 % de réussites en trois mois et 35 % de pertes au plus.\n"); assert not any(CH[n]["fixes"][q][T]["reussi_63"] >= .4 and CH[n]["fixes"][q][T]["perdu"] <= .35 for n in KS for q in CH[n]["fixes"])
W("Le même challenge au pur hasard : mêmes séances, même taille, mais le sens de chaque séance est tiré à pile ou face (`lectures/hasard_challenge.py`). En trois mois / au total / perdu :\n"); HC = lire("hasard_challenge"); h_ = lambda x: f"{p(x['reussi_63'])} / {p(x['reussi'])} / {p(x['perdu'])}"; tab(["Stratégie", "Réel", "Pur hasard"], [[q, h_(x["vrai"]), h_(x["hasard"])] for q, x in HC.items()])
W("Marge d'incertitude à 95 % (l'histoire entière est retirée par blocs, 400 fois) :\n"); IC = lire("incertitude_challenge"); z_ = lambda x: f"{p(x['bas'])} à {p(x['haut'])}"; tab(["Stratégie", "3 mois", "Total", "Perdu"], [[q, z_(x["reussi_63"]), z_(x["reussi"]), z_(x["perdu"])] for q, x in IC.items()]); W("Règles des firmes notées dans le projet, **à confirmer auprès de chacune**, profil Agressif :\n"); tab(["Règle", *KS], [par(q, lambda n: m(CH[n]["firmes"]["Agressif"][q][T])) for q in CH["K1"]["firmes"]["Agressif"]])
W("Les mêmes règles à la taille rapide : 400 $ de risque fixe pour les candidates, 1 ou 2 MNQ pour les stratégies existantes (`lectures/firmes.py`). Bulenox : 30 jours civils, soit 21 séances.\n"); RA = lire("firmes_rapide"); g_ = list(RA["K5, 400 $ fixe"]); tab(["Stratégie", *g_], [[q, *(h_(x[g]) for g in g_)] for q, x in RA.items()])
W("Stratégies existantes, mêmes tirages. Elles ont été choisies après avoir vu ces séances : leurs chiffres sont flattés.\n"); R7 = {x: SE.get(f"{x.rsplit(',', 1)[0]} | {T}") for x in RE}; R7 |= {"Supertrend 10-3, 1 MNQ": SE[f"Supertrend | {T}"], "C inverse, 1 MNQ": SE[f"C inverse | {T}"]}
tab(["Stratégie", "3 mois / total / perdu", "Vrais départs", "Semaines", "Mois", "Sharpe"], [[x, m(r[T]), m(r[T]["reels"]), *((p(R7[x]["semaines_plus"]), p(R7[x]["mois_plus"]), d(R7[x]["sharpe"])) if R7.get(x) and x.endswith("1 MNQ") else ("", "", ""))] for x, r in RE.items()])
W("## 4. Frais, retard, taille\n"); tab(["t sur 2014-2026", *KS], [par(q, lambda n: d(G[(n, z, T)]["t"])) for z, q in (("3 $ (reference)", "3 $ l'aller-retour"), ("6 $", "6 $"), ("9 $", "9 $"), ("retard 1 min", "1 minute de retard"), ("retard 5 min", "5 minutes de retard"), ("6 $ et retard 1 min", "6 $ et 1 minute"))]); tab(["Sharpe selon le risque par séance", *KS], [par(f"{q} $", lambda n: d(F[n]["tailles"][q]["sharpe"])) for q in F["K1"]["tailles"]])
W(f"En fractions de contrat, K1 aurait un Sharpe de {d(DE[('K1, fractions', T)]['sharpe'])} et K3 de {d(DE[('K3, fractions', T)]['sharpe'])}. Le contrat entier coûte cher aux candidates qui mélangent plusieurs idées.\n\n## 5. Confiance statistique\n")
tab(["", *KS], [par("t", lambda n: d(P(n)["t"])), par("p corrigé, cinq candidates", lambda n: d(F[n]["preuve"]["p_corrige_5"], 4)), par(f"Faux marchés aussi bons, sur {JU['nombre']}", lambda n: JU[T][n]["aussi_bien"]), par("Meilleur t des faux marchés", lambda n: d(JU[T][n]["t_max"])), par("Mêmes positions sur d'autres séances : p", lambda n: d(HA[n]["p"], 4)), par("Sharpe dégonflé, 5 essais", lambda n: p(F[n]["preuve"]["degonfle"]["5"], 1)), par(f"Sharpe dégonflé, {NL} lectures", lambda n: p(F[n]["preuve"]["degonfle"][NL], 1)), par("Sharpe dégonflé, 29,5 millions d'essais du projet", lambda n: p(F[n]["preuve"]["degonfle"]["29500000"], 1)),
    par("Sharpe depuis 2019, intervalle à 95 %", lambda n: f"{d(F[n]['intervalles'][D19]['sharpe'][0])} à {d(F[n]['intervalles'][D19]['sharpe'][1])}"), par("Séances neuves pour confirmer, à cette force", lambda n: e(round(F[n]["preuve"]["seances_pour_confirmer"], -2)))])
al = LE["regressions"]; am = {(x["marche"], x["periode"]): x for x in AM}
W(f"""Ce que les trois stratégies existantes n'expliquent pas dans le gain de K5 : {d(al[f'K5, 250 $ | {T}']['alpha'], 1)} $ par séance (t {d(al[f'K5, 250 $ | {T}']['t_alpha'])}) sur 2014-2026, mais {d(al[f'K5, 250 $ | {P3}']['alpha'], 1)} $ (t {d(al[f'K5, 250 $ | {P3}']['t_alpha'])}) depuis 2023.

## 6. Les idées

t de la position moyenne de toutes les variantes, frais compris. M2 est le signal de K5.
"""); fa = F["familles"]; import familles as Fa; tab(["Idée", P1, P2, P3, T, "p corrigé"], [[f"{Fa.NOMS.get(q, 'Modèle enrichi')} ({q})", d(x[P1]), d(x[P2]), d(x[P3]), d(x["t"]), d(x["p_corrige"], 3)] for q, x in sorted(fa.items(), key=lambda z: -z[1]["t"])])
W("""## 7. Limites

- Tout le passé avait déjà servi dans ce projet. Les gains de la zone de 2019 à 2026 étaient connus, et K5 utilise la zone : sa validation n'est pas aveugle.
- K5 vient d'un second tour de recherche, fait sur 2011-2018 seulement après la faiblesse des quatre premières. Elle est comptée dans les corrections.
- Le premier calcul du contrôle 2023-2026 a été interrompu avant tout résultat, puis relancé sur le même code gelé (`registre/periodes.jsonl`).
- Le flux d'ordres n'a pas été testé : 131 séances seulement, et aucun carnet profond.
- Le glissement est une hypothèse : 1 tick par ordre. Aucun ordre réel n'a été passé.
- Les règles des firmes viennent des notes du projet. Elles changent souvent.
- Erreur corrigée le 27 décembre : le simulateur jouait le profil Prudent et les contrôles à risque fixe à 100 $ au lieu du risque prévu. Les fichiers `challenge_K*.json` publiés avant cette correction sont faux sur ces deux points. Les profils Équilibré et Agressif n'ont pas changé. Le contrôle est dans `tests/test_challenge.py`.

## 8. La suite

Les séances à partir du 28 décembre 2026 sont le seul vrai test indépendant. Le plan et ses seuils sont dans `TEST_FUTUR.md`.
"""); (geler.ICI / "RAPPORT.md").write_text("\n".join(L), encoding="utf-8"); print("RAPPORT.md", sum(len(x) for x in L) // 1024, "Ko")
