"""Ecrit labo/DEPART_28_SEPTEMBRE.md a partir des resultats deja calcules (labo/challenge_depart*.py et recherche_supertrend/depart_28_septembre.py). Aucun calcul de strategie ici. Usage : python labo/page_depart.py"""
from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).parent / "resultats"; lire = lambda n: pd.read_csv(R / f"challenge_{n}.csv"); n0 = lambda x: f"{x:,.0f}".replace(",", " "); jj = lambda d: f"{d[8:]}/{d[5:7]}"
MOTS = [(" a l'", " à l'"), (" a 2 MNQ", " à 2 MNQ"), (" a 3 MNQ", " à 3 MNQ"), (" a 4 MNQ", " à 4 MNQ"), (" a 6 MNQ", " à 6 MNQ"), ("apres", "après"), ("reglages", "réglages"), ("reglage", "réglage"), ("regle ", "règle "), ("ramene ", "ramené "), ("arret ", "arrêt "), ("elan s'arrete", "élan s'arrête"), ("depart le", "départ le"), ("ratee", "ratée"), ("premieres", "premières"), ("premiere", "première"), ("meme", "même"), ("extreme", "extrême"), ("prevue", "prévue"), ("seance", "séance"), ("moitie", "moitié"), ("regime", "régime"), ("entree", "entrée"), ("volatilite", "volatilité"), ("derniere ", "dernière "), ("duree ", "durée "), ("duree'", "durée'"), ("debut ", "début "), ("debut'", "début'"), ("reference", "référence"), ("regle,", "règle,"), ("theorique", "théorique"), ("combinee", "combinée")]


def joli(t):
    t = t.replace("_", " ")
    for a, b in MOTS: t = t.replace(a, b)
    return t.replace("{", "(").replace("}", ")").replace("'", "’").replace("(’", "(").replace("’:", " :").replace(", ’", ", ")


def ligne(r, nom, taux=None):
    f = r.get("finance"); ouvert = f in ("ouvert", "en cours"); jour = jj(r["date"])
    if r["issue"] == "en cours": etat, rang, solde = "pas fini", (1, r["solde"]), f"{n0(r['solde'])} $ (challenge en cours)"
    elif r["issue"] == "perdu": etat, rang, solde = f"**perdu le {jour}**", (3, r["date"]), "0 : challenge perdu"
    elif ouvert: etat, rang, solde = f"réussi le {jour}", (0, r["finance_solde"]), f"**{n0(r['finance_solde'])} $**"
    elif f == "perdu": etat, rang, solde = f"réussi le {jour}", (2, r["finance_date"]), f"0 : compte financé perdu le {jj(r['finance_date'])}"
    else: assert f == "arrete"; etat, rang, solde = f"réussi le {jour}", (0, r["finance_solde"]), f"{n0(r['finance_solde'])} $, robot arrêté le {jj(r['finance_date'])} : marge trop petite"
    m = lambda x: "" if pd.isna(x) else n0(x); marge = "–" if r["issue"] == "perdu" else f"{m(r['marge_la_plus_basse'])} $" if not (ouvert and r.get("finance_marge") == r.get("finance_marge")) else f"{m(r['marge_la_plus_basse'])} $ puis {m(r['finance_marge'])} $"
    marge = "–" if marge.strip() == "$" else marge; dep = "–" if pd.isna(r["departs_reussis"]) else f"{100 * r['departs_reussis']:.0f} / {100 * r['departs_perdus']:.0f}"; t = "" if taux is None else f" {taux.get(nom, '–')} |"
    return (-rang[0], rang[1]), f"| {joli(nom)} | {etat} | {solde} | {marge} | {dep} |{t}"


def table(l, taux=True):
    o = [x for _, x in sorted(l, key=lambda z: (z[0][0], str(z[0][1]) if isinstance(z[0][1], str) else f"{z[0][1]:012.1f}"), reverse=True)]; q = " Réussite sur l’histoire |" if taux else ""
    return "\n".join([f"| Configuration | Challenge | Compte au 23 décembre | Plus petite marge, challenge puis compte financé | Autres départs, réussis / perdus en % |{q}", "|---|---|---|---|---|" + ("---|" if taux else ""), *o])


def taux():
    """Reussite EOD deja calculee, en %, 2011-2022 / 2023-2026 / depuis juin 2024."""
    t = {}
    def ajoute(d, cle, col, noms):
        d = d[d.plancher == "EOD"] if "plancher" in d else d
        for a, b in noms.items(): x = d[d[cle] == a].set_index(col).reussi; t[b] = " / ".join(f"{100 * x[p]:.0f}" for p in ("2011-2022", "2023-2026", "depuis juin 2024") if p in x)
    ajoute(lire("taux"), "candidat", "periode", {"Zone": "Zone d'origine", "C2 zone": "Zone + C2", "Zone + C2 + Q1 (choisie apres coup)": "Zone + C2 + Q1", "Q1 zone": "Zone + Q1", "S1 zone + Supertrend A en secours": "Zone d'origine, Supertrend en secours", "S2 zone + C inverse en secours": "Zone d'origine, C inverse en secours"})
    ajoute(lire("reglages_taux"), "candidat", "periode", {"N sans jours de la Fed": "Zone d'origine, sans les jours de la Fed"})
    ajoute(lire("melange_taux"), "candidat", "periode", {"MU un seul contrat": "Un seul contrat : zone + Q1, sinon C inverse", "Supertrend A seul": "Supertrend A, sans limite du jour", "MS zone + Supertrend ensemble": "Zone + Q1 et Supertrend ensemble, sans limite du jour"})
    ajoute(lire("melange_autour"), "lecture", "periode", {"a zone d'origine a 2 MNQ": "Zone d'origine a 2 MNQ", "b C inverse a 2 MNQ": "C inverse a 2 MNQ", "b Supertrend A a 2 MNQ": "Supertrend A a 2 MNQ", "c C inverse, limite du jour": "C inverse", "c Supertrend A, limite du jour": "Supertrend A", "c zone + C inverse ensemble, limite du jour": "Zone + Q1 et C inverse ensemble", "c zone + Supertrend ensemble, limite du jour": "Zone + Q1 et Supertrend ensemble", "a zone d'origine + C inverse ensemble": "Zone d'origine et C inverse ensemble", "a zone d'origine + Supertrend ensemble": "Zone d'origine et Supertrend ensemble", "c relais C inverse / zone, limite du jour": "Relais C inverse, puis zone + Q1 sous 1 750 $ de marge", "c relais Supertrend / zone, limite du jour": "Relais Supertrend, puis zone + Q1 sous 1 750 $ de marge", "d zone + Q1, C inverse en secours": "Zone + Q1, C inverse en secours", "d zone + Q1, Supertrend en secours": "Zone + Q1, Supertrend en secours"})
    ajoute(lire("depart_long"), "configuration", "periode", {"Zone + Q1 a 2 MNQ (controle)": "Zone + Q1 a 2 MNQ", "Supertrend, limite 400 $": "Supertrend A, limite du jour 400 $", **{x: x for x in ("Zone + Q1 a 3 MNQ", "Zone + Q1 a 4 MNQ", "Zone + Q1 a 6 MNQ", "Zone + Q2", "Zone + Q2 a 2 MNQ", "Zone + Q1 + Q2", "Zone + C2 + Q1 a 2 MNQ")}, **{f"Supertrend avec renfort et bougie folle, limite {l} $": f"Supertrend avec renfort et bougie folle, limite {l} $" for l in (300, 400, 1000)}}); return t


if __name__ == "__main__":
    d = lire("depart_28_sept"); a, b = d[d.limite_du_jour == "1 000 $ pour toutes"], d[d.limite_du_jour != "1 000 $ pour toutes"].set_index("configuration"); r, u, g, v, T = lire("depart_robots"), lire("depart_usine"), pd.concat([pd.read_csv(R.parents[1] / "recherche_supertrend/resultats/depart_28_septembre.csv"), lire("depart_labo")], ignore_index=True), lire("depart_veille"), taux(); deja = {"Supertrend, limite 400 $", "Supertrend, limite 1000 $"}
    A = [ligne(x, x["configuration"], T) for x in a.to_dict("records")] + [ligne(x, x["robot"], T) for x in r.to_dict("records") if x["robot"] not in deja and "3 novembre" not in x["robot"]]
    for n in ("Supertrend A", "Zone + Q1 et Supertrend ensemble"): A.append(ligne(b.loc[n].to_dict(), n + ", sans limite du jour", T))
    nov = [ligne(x | dict(departs_reussis=np.nan), x["robot"].replace(", depart le 3 novembre", "")) for x in r.to_dict("records") if "3 novembre" in x["robot"]]; us = [ligne(x, x["robot"]) for x in u.to_dict("records") if x["robot"] != "Supertrend 10-3" and "réglage" not in x["robot"] and "Zone de bruit (Bot 3 en 1 sans filtres), reglage du robot" not in x["robot"] and x["robot"] != "Supertrend, arret apres bougie folle"]
    F = g[~g.famille.isin(["reference", "complement", "laboratoire"])]; gen = lambda x: table([ligne(y, y["regle"]) for y in x.to_dict("records")], False); ci = g[(g.famille == "complement") & g.regle.str.contains("sur C inverse")]; ouvert = F[F.finance == "en cours"]
    z = lire("depart_suites"); z = z[(z.challenges_perdus + z.comptes_finances_perdus) > 0].assign(o=lambda q: (q.dernier_compte == "finance") * 1e6 + q.solde).sort_values("o", ascending=False); encore = "\n".join(f"| {joli(x.configuration)} | {x.challenges_ouverts} | {x.challenges_reussis} | {x.comptes_finances_perdus} | {n0(x.solde)} $ ({dict(finance='compte financé', challenge='challenge en cours')[x.dernier_compte]}) |" for x in z.itertuples()); assert (z.etat == "en cours").all()
    total = len(a) + len(r) - len(deja) + len(us) + len(v) + len(F) + len(ci) + 1 + 8
    P = f"""# Challenge 50K EOD lancé le 28 septembre 2026 : où en serait chaque configuration ?

26 décembre 2026. Dernière séance complète : 23 décembre. {total} configurations, plus celles qu’on ne peut pas rejouer (en bas).

**À lire avant les tableaux.** C’est un seul départ : il mesure surtout la chance. Sauf la zone d’origine à 1 MNQ, dont les règles étaient fixées avant le 28 septembre, ces configurations ont été choisies ou réglées plus tard, en regardant aussi ces séances. Rien ici n’est une validation. Pour comparer deux lignes, regardez la dernière colonne : la part de challenges réussis sur l’histoire.

## Règles du calcul

- Compte de 50 000 $, 1 MNQ sauf mention. Objectif : +3 000 $. Plancher : 2 500 $ sous le plus haut solde du soir, bloqué à 50 100 $. Toucher le plancher en séance, même une minute, fait perdre le compte.
- Limite de perte du jour : 1 000 $ sur tout le compte, sauf mention.
- Dollars du jour : 2 $ par point et par MNQ, 3 $ de frais par aller-retour, ordre à l’ouverture de la minute suivante.
- Après une réussite, un compte financé neuf de 50 000 $ s’ouvre à la séance suivante, avec le même plancher et sans retrait.
- « Marge » : la distance au plancher au pire moment. « Autres départs » : 64 dates de départ, du 3 août au 30 octobre 2026 ; le reste n’était pas fini le 23 décembre.
- « Réussite sur l’histoire » : part des challenges réussis en 2011-2022 / 2023-2026 / depuis juin 2024, sans limite de temps.

## Les robots et leurs mélanges

{table(A)}

« En secours » : la seconde stratégie ne joue que la séance qui suit deux séances sans trade. « Relais » : la première joue tant que le compte est à plus de 1 750 $ du plancher. Q1 : acheter seulement si la séance ouvre au niveau de la clôture de la veille ou au-dessus, vendre seulement si elle ouvre au niveau ou en dessous. Q2 : acheter seulement si la dernière séance a clôturé au-dessus de la moyenne des 20 dernières clôtures, vendre seulement en dessous. C2 : pas de nouvelle entrée dans un sens qui a déjà perdu dans la séance.

« Zone + Q2 à 2 MNQ » et « Zone + C2 + Q1 à 2 MNQ » n’avaient jamais été essayées : elles ont été ajoutées le 26 décembre, la première après avoir vu le résultat de Q2 à 1 MNQ. Ne la prenez pas pour une découverte.

Pour les deux robots « ensemble » avec la zone d’origine, « Un seul contrat », les versions « en secours », et C inverse ou Supertrend à 2 MNQ, la dernière colonne a été calculée sans limite du jour sur C inverse et le Supertrend.

## Zone + Q1 à 2 MNQ, de plus près

- Réussi le 20 novembre, après 40 séances dont 21 avec un trade. **Le 4 novembre, il ne restait que 48 $ avant le plancher.** Le lendemain a rapporté 3 114 $.
- Avec 5 $ de frais au lieu de 3 $, ou avec 7 $ et une minute de retard, le challenge est perdu le 4 novembre. Sans Q1, ou avec C2 en plus, aussi.
- La case C2 est cochée d’office dans le Bot 3 en 1. Sur l’histoire, elle change peu à 2 MNQ : 67 / 60 / 55 % de réussites avec, 62 / 59 / 53 % sans, et environ une semaine de plus pour réussir.
- Une firme qui ferme le compte après 5 séances sans trade l’aurait fermé le 7 octobre.
- À 3 MNQ, le compte financé est descendu à 19 $ du plancher. À 4 MNQ, il est perdu le 2 novembre. À 6 MNQ, le challenge est perdu le 12 octobre.

## Le robot mélange (zone + Q1 et C inverse ensemble)

- Son vrai code, rejoué sur les mêmes séances, perd aussi le challenge le 14 octobre : il lui a manqué 24 $, un jour où les deux stratégies ont fini à +1 042 $.
- Avec 1,50 $ de frais par aller-retour, il perd le 18 novembre, pour 7 $.

## Et en recommençant après chaque perte ?

Un nouveau challenge s’ouvre dès la séance suivante. Seules les configurations qui ont perdu au moins un compte figurent ici.

| Configuration | Challenges payés | Réussis | Comptes financés perdus | Dernier compte au 23 décembre |
|---|---|---|---|---|
{encore}

## Les robots de l’usine (comparaison du 20 novembre)

Limite du jour : 400 $ pour le Supertrend et les indicateurs TradingView, 1 000 $ pour les autres.

{table(us, False)}

## W1 et XGBoost, départ le 3 novembre

Ils ont appris les prix jusqu’au 2 novembre : un départ le 28 septembre serait faussé.

{table(nov, False)}

## La machine de veille

Résultat du soir seulement, le plancher n’est pas vérifié à la minute.

| Stratégie | Séances avec trade | Résultat au soir | Solde si on la laisse tourner |
|---|---|---|---|
""" + "\n".join(f"| {joli(x['strategie'])} | {x['seances_avec_trade']} | {dict(reussi='réussi le ' + jj(x['date']), perdu='perdu le ' + jj(x['date'])).get(x['issue_au_soir'], 'pas fini')} | {n0(x['sans_regles'])} $ |" for x in v.to_dict("records")) + f"""

## Les anciennes règles du projet Supertrend

{len(F)} des 224 règles se jouent à 1 MNQ ; les 4 sorties partielles demandent 2 contrats. **{(F.issue == 'reussi').sum()} réussissent, dont {((F.issue == 'reussi') & (F.date == '2026-11-05')).sum()} le seul 5 novembre ; {(F.issue == 'perdu').sum()} perdent ; {(F.issue == 'en cours').sum()} ne sont pas finies.** Des {(F.issue == 'reussi').sum()} réussites, {(F.finance == 'perdu').sum()} ont ensuite perdu le compte financé. Aucune n’avait été validée. En moyenne, {100 * F.departs_reussis.mean():.0f} % des 64 départs réussissent.

La plus haute, ATR 10 × 2.0 en 10 minutes, finit à {n0(ouvert.finance_solde.max())} $. C’est la première de {len(F)} essais : surtout de la chance.

<details><summary>Les {len(F)} règles</summary>

{gen(F)}

</details>

<details><summary>Les {len(ci)} autres sorties de C inverse, et la règle « quart de la marge par jour »</summary>

{gen(g[g.famille == 'complement'])}

</details>

**Les 8 règles simples du laboratoire**

{gen(g[g.famille == 'laboratoire'])}

## Ce qui n’a pas pu être rejoué

- **Filtre delta, FLUXES et FluxNQ** : il manque les données acheteurs / vendeurs.
- **Filtre VIX et frein MES** : le VIX s’arrête au 30 octobre, le S&P 500 au 25 septembre.
- **Murs d’options, gamma et bitcoin du week-end** (machine de veille) : données absentes ici.
- **Robots virtuels, solde de leur journal au 24 décembre** : zone + RSI(2), objectif 4 000 $, lancé le 28 septembre : premier challenge perdu le 5 novembre, deuxième réussi le 10 décembre, compte financé à 51 096 $. Mélange tendance et achat : 47 797 $. Tendance seule : 50 491 $. Version 7 : 41 127 $. Ils gardent des positions la nuit.

## Contrôles

- Deux simulateurs de compte écrits séparément : même issue pour chaque configuration et chaque date de départ.
- Zone, Q1, C2 et Supertrend rejoués par les moteurs C# des robots : mêmes trades. Depuis 2011, la zone et Q1 : 0 différence sur 3 978 séances.
- Zone d’origine : +3 644,5 $ ici, +3 640 $ dans son journal écrit en temps réel.
- Anciennes règles : chacune redonne d’abord le résultat publié de son étape.
- Usine : le Supertrend diffère de 12,5 $ au plus par séance (sortie à l’ouverture de 15 h 55 au lieu de la clôture de 15 h 54), la zone de 12 $ (sortie et nouvelle entrée au même contrôle, sans frais).
- Le renfort et la bougie folle : le code d’origine redonne ses chiffres du 20 novembre. Ils diffèrent d’ici parce qu’il ramène les prix à 26 675 points et que la limite du jour tombe alors à un autre moment.

Calculs : `challenge_depart*.py` et `../recherche_supertrend/depart_28_septembre.py`. Résultats : `resultats/challenge_depart_*.csv` et `../recherche_supertrend/resultats/depart_28_septembre.csv`. Registre : `CH-DEPART-*`.
"""
    (R.parent / "DEPART_28_SEPTEMBRE.md").write_text(P); print(total, "configurations ;", len(P), "caracteres")
