"""Version 4 des fiches : formulations corrigees apres les deux audits du 28 decembre 2026.
Aucun test n'a ete lance entre les versions. Les regles (signal, entree, sortie, seuils) ne changent pas : seulement ce que les fiches affirment.
La redaction d'avant est conservee dans hypotheses_v3.jsonl ; les versions 1 et 2 aussi."""
import json, os
P = os.environ["P"]; D = f"{P}/quantlab/hypotheses"; H = [json.loads(x) for x in open(f"{D}/hypotheses_v3.jsonl")]; G = {h["id"]: h for h in H}; REGLES = ("regle_envisagee", "reference_au_hasard", "suite", "donnees", "observations", "vague", "decision", "chance_selon_statisticien_pct")
avant = {h["id"]: {k: h[k] for k in REGLES} for h in H}
def change(id, note, **c):
    h = G[id]
    for k, v in c.items(): assert k in h and k not in REGLES and h[k] != v, (id, k); h[k] = v
    h["modifications"] = [*h["modifications"], note]; h["version"] = 4
change("LAB-01", "Après l'audit : la source est décrite telle que je l'ai lue (extraits seulement), et un échec ne « ferme » plus toute la famille. La règle n'a pas changé.",
    preuve="Della Corte, Kosowski et Wang : sur les matières premières, 0,284 % par jour avant frais, Sharpe 3,54 ; plus faible sur taux et devises. Chiffres lus dans un extrait de la version de 2016. Période et résultat après frais non trouvés.",
    contre_preuve="Aucun chiffre net de frais ni résultat récent trouvé. Une ouverture mal cotée fabrique un faux retour. L'étude trie les marchés à l'ouverture et, selon un résumé tiers, pèse chacun selon son écart à la moyenne : notre règle fait autrement.",
    arret="t avant frais inférieur à 1 sur les vrais futures : on arrête cette piste.",
    ce_que_l_echec_apprend="Sur ces 7 marchés et à ces heures, la prime d'ouverture a disparu ou ne paie pas les frais. Un effet réduit de moitié passerait souvent inaperçu : l'échec ne fermerait donc pas toute la famille.",
    raison_decision="Données en main, test bon marché, plusieurs marchés à la fois. C'est l'une des deux fiches où un effet aussi fort que prévu serait probablement vu.",
    sources=["https://www.mcgill.ca/desautels/files/desautels/dkw_2016.pdf", *G["LAB-01"]["sources"]])
change("LAB-05", "Après l'audit : la chance de réussite tient compte des deux conditions à la fois (t et corrélation). Un échec ne ferme que ce test-là, pas tout l'apprentissage automatique. La règle n'a pas changé.",
    ce_que_l_echec_apprend="Une régression sur ces 10 valeurs, à la demi-heure, n'annonce rien d'assez fort pour payer les frais. Cela ne ferme pas l'apprentissage automatique : 50 actions ou d'autres durées resteraient possibles, chacune comptée comme un nouvel essai.",
    raison_decision="Le statisticien la mettait en réserve, faute de clé d'accès aux données. Or le projet possède déjà les prix par demi-heure des 10 plus grosses valeurs (2016 à septembre 2026). L'étape 0 est donc gratuite, et c'est le test qui a le plus d'observations : environ 29 000 demi-heures.")
change("LAB-02", "Après l'audit : le nombre de cas de l'étude du vendeur est signalé comme introuvable. La règle n'a pas changé.",
    preuve="Étude d'un vendeur sur 67 paires : retour à 2 h dans 61 % des cas contre 43 %, tests non concordants, nombre de cas non trouvé. Une prépublication de 2026 mesure des chutes de positions ouvertes de l'ordre de 25 % pendant une cascade.",
    contre_preuve="Un article sur 1 033 heures de chute rapide, dans 20 cryptomonnaies, ne détaille que deux cas sur le bitcoin : le prix a continué de baisser dans les deux. Le détail des liquidations n'est plus publié.",
    ce_que_l_echec_apprend="Le retour après une purge n'est pas plus fort qu'après un choc ordinaire, ou il est trop petit pour être vu avec quelques centaines d'épisodes.")
change("LAB-04", "Après l'audit : un échec ne ferme que la météo du gaz, pas toute l'information physique. La règle n'a pas changé.",
    ce_que_l_echec_apprend="Le gaz a déjà intégré la météo avant 9 h, ou ce qui reste ne paie pas les frais. Les autres informations physiques (stocks, électricité) resteraient ouvertes.")
change("LAB-03", "Après l'audit : conclusion limitée à cette mesure.", ce_que_l_echec_apprend="Mesurée ainsi, la prime n'ajoute rien au mouvement du matin.")
change("LAB-09", "Après l'audit : les machines 10 à 12 ne contenaient pas le bitcoin. Phrase corrigée.",
    difference="L'élan de clôture est déjà testé sur l'argent, le pétrole, l'or et le gaz (machines 10 à 12) : réel avant frais, nul après, et l'argent a échoué au contrôle. Le bitcoin n'a été vu que dans notre étude à 27 marchés. Seul le calcul du flux serait nouveau.")
change("LAB-10", "Après l'audit : le seuil utilisé pour ce calcul est écrit.", raison_decision="Les auteurs eux-mêmes trouvent un Sharpe de 0,5 sur la période récente : 9 % de chances de le voir avec nos données, à t 3.")
assert {h["id"]: {k: h[k] for k in REGLES} for h in H} == avant and [h["id"] for h in H] == sorted(G)
with open(f"{D}/hypotheses.jsonl", "w") as f:
    for h in H: f.write(json.dumps(h, ensure_ascii=False) + "\n")
print({h["id"]: h["version"] for h in H})
