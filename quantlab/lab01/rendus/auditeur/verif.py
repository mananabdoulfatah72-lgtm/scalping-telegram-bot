"""Verifie les chiffres du rapport LAB-01 contre resultats.jsonl (agregats seulement, aucun prix lu)."""
import json, os, re

B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
X = {json.loads(l)["etape"]: json.loads(l)["resultat"] for l in open(os.path.join(B, "coffre", "resultats.jsonl"))}
TXT = open(os.path.join(B, "livrable", "RAPPORT_RESULTATS.md")).read()
D, V = X["decouverte"], X["validation"]
F, W = V["futures"], V["micros"]
S = ("retour", "continuation")
n_ok, ecarts = 0, []

def sec(num):
    return re.split(r"\n## ", TXT)[num]  # 0 = en-tete, 1 = six questions, k+1 = partie k

def cells(num, start, occ=0):
    l = [x for x in sec(num).splitlines() if x.startswith("| " + start)][occ]
    return [c.strip().replace("**", "") for c in l.strip("|").split("|")]

def nums(s):
    s = s.replace("\u202f", " ").replace("\xa0", " ").replace("−", "-")
    s = re.sub(r"(?<=\d) (?=\d{3}(\D|$))", "", s)
    return [float(x.replace(",", ".")) for x in re.findall(r"-?\d+(?:,\d+)?", s)]

def chk(label, cell, value, dec=0, i=0):
    global n_ok
    got = nums(cell)[i]
    if abs(got - value) <= 0.5 * 10 ** -dec + 1e-9:
        n_ok += 1
    else:
        ecarts.append(f"{label} : rapport {got}, resultats {value:.4f}")

# Partie 1
for k, s in enumerate(S, 1):
    n, b, c = F[s]["net"], F[s]["brut"], V["compte"]["300"][s]
    row = lambda start, occ=0: cells(2, start, occ)[k]
    chk("trades", row("1. Nombre"), 4 * n["seances"])
    chk("PF", row("2. Facteur"), n["facteur_profit"], 2)
    chk("Sharpe", row("3. Sharpe"), n["sharpe_an"], 2)
    chk("esperance", row("4. Esp"), 100 * n["moyenne"], 1)
    chk("esperance $", row("Espérance nette"), c["dollars"]["moyenne"] / 2)
    chk("baisse $", row("5. Plus"), c["dollars"]["pire_recul"])
    chk("gagnantes", row("6. Séances"), 100 * n["gagnantes"], 1)
    chk("gagnantes n", row("6. Séances"), n["gagnantes"] * n["seances"], 0, 1)
    for off, start, st, occ in (("Bulenox option 2 50K", "7. Challenges", "8. Réussite", 0), ("Lucid Flex 50K", "Challenges à la suite", "Réussite par", 0)):
        o = c["offres"][off]
        chk(off + " reussis", row(start), o["suite_reussies"])
        chk(off + " echoues", row(start), o["suite_echouees"], 0, 1)
        chk(off + " par tentative", row(st), 100 * o["reussite_par_tentative"], 1)
    chk("t brut", row("9. Hors"), b["t_retenu"], 2)
    chk("t net", row("Hors échantillon : t après"), n["t_retenu"], 2)
    chk("frais doubles", row("10. Gain"), 100 * V["ecart_double"][s]["moyenne"], 1)
    chk("hasard", row("11. Tirages"), 100 * F[s]["hasard"]["part_au_moins_aussi_bonne"])
    chk("taille", row("Taille"), 100 * b["moyenne"], 1)
    chk("bas", row("Son intervalle"), 100 * b["bas"], 1, 0)
    chk("haut", row("Son intervalle"), 100 * b["haut"], 1, 1)

# Partie 2
for start, o, fr in (("Or, argent", D["cotations"], True), ("Fonds cotés", D["fonds"], False), ("Les sept", F, True), ("Trois micros", W, True)):
    c, b = cells(3, start), o["retour"]["brut"]
    chk(start + " n", c[1], b["seances"]); chk(start + " gain", c[2], 100 * b["moyenne"], 1)
    chk(start + " bas", c[3], 100 * b["bas"], 1, 0); chk(start + " haut", c[3], 100 * b["haut"], 1, 1)
    chk(start + " t", c[4], b["t_retenu"], 2)
    if fr: chk(start + " frais", c[5], 100 * o["frais_moyens_risque"], 1)
for nom, m in (("Pétrole", "CL"), ("Essence", "RB"), ("Fioul", "HO"), ("Or", "GC"), ("Argent", "SI"), ("Cuivre", "HG"), ("Platine", "PL")):
    c = cells(3, nom + " |")
    for col, res in ((1, D["par_marche"]), (3, V["par_marche"])):
        if m not in res: continue
        chk(nom + " corr", c[col], res[m]["correlation"], 2, 0); chk(nom + " t", c[col], res[m]["t"], 2, 1); chk(nom + " n", c[col + 1], res[m]["seances"])

# Partie 3
noms = (("NQ contre ES", "indice contre indice"), ("Nuit de l'ES", "nuit de ES -> jour de ES"), ("Nuit du NQ", "nuit de NQ -> jour de NQ"),
        ("Nuit des matières premières, jour de l'ES", "nuit des matieres premieres -> jour de ES"), ("Nuit des matières premières, jour du NQ", "nuit des matieres premieres -> jour de NQ"))
for start, key in noms:
    c = cells(4, start)
    for col, res in ((1, D["indices"]), (3, V["indices"])):
        chk(start + " brut", c[col], res[key]["continuation"]["brut"]["t_retenu"], 2)
        chk(start + " net", c[col + 1], res[key]["continuation"]["net"]["t_retenu"], 2)

# Partie 4
for start, dim, k in (("Volatilité basse", "volatilite", "basse"), ("Volatilité haute", "volatilite", "haute"), ("Matières premières en baisse", "tendance", "matieres en baisse"),
                      ("Matières premières en hausse", "tendance", "matieres en hausse"), ("Petit écart", "ecart entre marches la nuit", "petit"), ("Grand écart", "ecart entre marches la nuit", "grand")):
    c = cells(5, start)
    for col, res in ((1, D["regimes"]), (4, V["regimes"])):
        z = res[dim][k]
        chk(start + " gain", c[col], 100 * z["brut_retour"], 1); chk(start + " t", c[col + 1], z["t_brut_retour"], 2); chk(start + " n", c[col + 2], z["seances"])

# Partie 5
for k, s in enumerate(S, 2):
    for start, v in (("Avant frais", F[s]["brut"]["moyenne"]), ("Règle scellée", F[s]["net"]["moyenne"]), ("Écart et glissement", V["ecart_double"][s]["moyenne"]),
                     ("Sans les 5", F[s]["sans_meilleures"]), ("Séances écartées", V["connu_a_l_entree"][s]["net"]["moyenne"]), ("Trois micros", W[s]["net"]["moyenne"]),
                     ("Année 2024", F[s]["annees_net"]["2024"]["moyenne"]), ("Année 2025", F[s]["annees_net"]["2025"]["moyenne"]), ("Année 2026", F[s]["annees_net"]["2026"]["moyenne"])):
        chk(start + " " + s, cells(6, start)[k], 100 * v, 1)
    vals = [100 * z["net_" + s] for z in V["voisins"].values()]
    chk("variantes pire " + s, cells(6, "Neuf")[k], min(vals), 1, 0); chk("variantes meilleure " + s, cells(6, "Neuf")[k], max(vals), 1, 1)

# Partie 6
for occ, off in enumerate(("Bulenox option 2 50K", "Lucid Flex 50K")):
    for k, s in enumerate(S, 1):
        o = V["compte"]["300"][s]["offres"][off]
        g = lambda start: cells(7, start, occ)[k]
        chk("suite ok", g("Challenges"), o["suite_reussies"]); chk("suite ko", g("Challenges"), o["suite_echouees"], 0, 1)
        chk("departs %", g("Réussite, une"), 100 * o["reussite_departs"], 1); chk("departs n", g("Réussite, une"), o["departs"], 0, 1)
        chk("tentative", g("Réussite par"), 100 * o["reussite_par_tentative"], 1); chk("annee payout", g("Années"), 100 * o["annee_avec_retrait"])
        for start, key in (("Payouts", "verse_an"), ("Coûts", "cout_an"), ("Résultat", "net_an")):
            chk(off + " " + key, g(start), o[key])
        chk(off + " ROI", g("ROI"), 100 * o["roi"])
    h = V["compte"]["300"]["retour"]["offres"][off]["hasard"]
    for start, key, m, d in (("Réussite, une", "reussite_departs", 100, 1), ("Réussite par", "reussite_par_tentative", 100, 1), ("Années", "annee_avec_retrait", 100, 0), ("Résultat", "net_an", 1, 0), ("ROI", "roi", 100, 0)):
        chk(off + " hasard " + key, cells(7, start, occ)[3], m * h[key]["moyenne"], d)

print(n_ok + len(ecarts), "chiffres verifies ;", len(ecarts), "ecart(s)")
for e in ecarts: print("  ECART", e)

print("\n--- Points de fond ---")
et = F and V["futures"]["etude"]["retour_brut_pb"]
print("poids de l'etude, 2024-2026 (retour, pb) : moyenne %.1f, intervalle %.1f a %.1f, t %.2f" % (et["moyenne"], et["bas"], et["haut"], et["t_retenu"]))
for off in ("Bulenox option 2 50K", "Lucid Flex 50K"):
    for s in S:
        a, b = V["compte"]["300"][s]["offres"][off], V["compte"]["150"][s]["offres"][off]
        print(off, s, "reussite 300$ %.1f %% / 150$ %.1f %% ; ROI 150$ %.0f %%" % (100 * a["reussite_par_tentative"], 100 * b["reussite_par_tentative"], 100 * b["roi"]))
print("sans essence ni fioul :", {k: round(v, 4) for k, v in V["voisins"]["sans essence ni fioul"].items()})
print("ES/NQ t net du retour, 2024-2026 :", {k: round(v["retour"]["net"]["t_retenu"], 2) for k, v in V["indices"].items()})
