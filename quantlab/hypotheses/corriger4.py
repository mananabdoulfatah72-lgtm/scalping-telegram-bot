"""Version 5 de la fiche LAB-01, ecrite avant le sceau de son protocole et avant tout resultat. Les onze autres fiches ne changent pas. La version 4 est gardee dans hypotheses_v4.jsonl.
Source : le protocole scelle le 28 decembre 2026 (lab01/PROTOCOLE_LAB01.md), qui seul fait foi."""
import json, os, shutil
P = os.environ["P"]; D = f"{P}/quantlab/hypotheses"
if not os.path.exists(f"{D}/hypotheses_v4.jsonl"): shutil.copyfile(f"{D}/hypotheses.jsonl", f"{D}/hypotheses_v4.jsonl")
H = [json.loads(x) for x in open(f"{D}/hypotheses_v4.jsonl")]; assert len(H) == 12 and all(h["version"] <= 4 for h in H); h = next(x for x in H if x["id"] == "LAB-01")
neuf = dict(
    mecanisme="La nuit, peu de monde échange. Deux suites possibles, testées à égalité. Retour : un ordre pressé a trop déplacé le prix, et le mouvement se corrige à la séance américaine. Continuation : la nuit apporte de vraies nouvelles, que la séance américaine finit d'intégrer. On compare les marchés entre eux, donc le mouvement commun s'annule.",
    preuve="Della Corte, Kosowski et Wang, version de novembre 2015, lue en entier. Onze contrats de l'agriculture ou de la forêt (maïs, soja, blé, bétail, bois…), 1982 à 2014 : retour de 0,17 % par jour avant frais, dont 0,29 % de 2007 à 2014. Aucun de nos sept contrats n'y figure.",
    contre_preuve="Leur signal et leur entrée utilisent le même prix d'ouverture. Sur les grandes actions américaines, leur gain tombe de 0,36 % à 0,11 % en entrant une minute plus tard. Notre entrée vient une heure après le signal. Dans le projet, la machine 5 n'a rien trouvé après frais sur l'or ni sur le pétrole pris seuls. Un mélange d'échéances dans le fichier fabrique un faux retour.",
    essais_voisins=[30, 46, 78, 110, 131],
    difference="Le plus proche est COO-10-D6 (machine 5, or et pétrole, chacun contre lui-même, 2012 à 2022) : il manquait dans cette fiche. Ici : les matières premières comparées entre elles, jamais essayé.",
    donnees="Découverte : cotations d'or, d'argent et de pétrole en 5 minutes, 2012 à novembre 2023. Contre-épreuve : fonds d'or, d'argent, de pétrole et de platine, 2016 à mai 2024. Validation : vraies barres d'une heure des sept futures, 30 mai 2024 au 21 octobre 2026.",
    observations="Séances jouables, connues d'avance : 451 en validation (et non 596), 514 pour les trois micros, 2 786 en découverte, 2 052 pour les fonds.",
    regle_envisagee="Règle scellée, voir lab01/PROTOCOLE_LAB01.md. Mouvement de 18 h la veille à 8 h (New York), divisé par son écart-type des 60 séances passées. Entrée à 9 h, sortie à 15 h. Retour : acheter les 2 marchés les plus baissés, vendre les 2 plus montés. Continuation : l'inverse. Même risque pour chaque marché. Marchés : pétrole (CL), essence (RB), fioul (HO), or (GC), argent (SI), cuivre (HG), platine (PL). Séances proches d'un changement d'échéance exclues.",
    arret="t avant frais inférieur à 2 sur la validation ; ou, sur 2012-2023, même la borne haute du gain ne paie pas les frais et la validation seule n'apporte pas de preuve forte.",
    suite="t net d'au moins 2,5 sur la validation, ou 2,5 sur la découverte puis 2 sur la validation ; et huit conditions de solidité. Puis suivi sans argent sur 125 et 250 séances.",
    ce_que_l_echec_apprend="Sur ces 7 marchés et à ces heures, le classement de la nuit ne paie pas les frais du jour. Un effet moyen serait souvent manqué : l'échec ne fermerait donc pas toute la famille.",
    compte="Fermé chaque soir. En 50K : seulement les micros pétrole, or et cuivre (MCL, MGC, MHG). Le micro de l'argent bouge d'environ 490 $ entre 9 h et 15 h, plus que les 300 $ visés par position.",
    decision="règle scellée le 28 décembre 2026, lancement en attente de l'accord de la personne", version=5)
for k, v in neuf.items(): assert k in h and h[k] != v, k; h[k] = v
h["modifications"] = [*h["modifications"], "Version 5, avant tout résultat : les deux sens sont testés à égalité (essais 1 et 2) ; risque égal au lieu de montants égaux ; découverte 2012-2023 ajoutée ; frais de RB, HO et PL relevés ; nettoyage des échéances élargi ; aucun seuil de t sous 2, à la demande de la personne.",
    "Version 5 : l'étude a été lue en entier. Elle ne porte sur aucun de nos sept contrats. La version 4 laissait croire le contraire.", "Version 5 : un essai voisin oublié est ajouté (COO-10-D6). Les 8 % de chances du statisticien datent d'avant cette lecture : j'attends moins."]
open(f"{D}/hypotheses.jsonl", "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in H)); print("LAB-01 version", h["version"])
