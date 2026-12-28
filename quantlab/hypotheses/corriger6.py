"""Fiches LAB-02 a LAB-12 apres la comparaison des prochaines pistes du 28 decembre 2026 : notes sur les six criteres, rang, et preuves relues. LAB-01 ne change pas ; la version precedente du fichier est gardee dans hypotheses_v6.jsonl.
Les notes viennent de comparaison/outils/contenu.py, les nombres de cas et les seuils de parametres.json, l'empreinte du sceau. Aucun resultat de test : rien n'a ete lance."""
import json, os, shutil, sys
P = os.environ["P"]; D = f"{P}/quantlab/hypotheses"; V6 = f"{D}/hypotheses_v6.jsonl"; sys.path.insert(0, f"{P}/comparaison/outils"); import contenu as C
if not os.path.exists(V6): shutil.copyfile(f"{D}/hypotheses.jsonl", V6)
H = [json.loads(x) for x in open(V6)]; F = {h["id"]: h for h in H}; assert len(H) == 12 and F["LAB-01"]["version"] == 6; S = json.load(open(f"{P}/lab02/coffre/sceau.json")); Q = json.load(open(f"{P}/lab02/essai/parametres.json")); A = Q["annonces"]
NOTES = {i: {q: dict(note=n, raison=r) for q, (n, r) in zip(C.QUESTIONS, l)} for i, _, l in C.PISTES}; RAISON = {t.split("(")[-1].rstrip(")"): r for t, r in C.ECARTEES}
RANG = {"LAB-03": "réserve : à reprendre seulement si LAB-02 donne un résultat", "LAB-02": "1 : prochaine expérience, règle scellée, lancement en attente de l'accord de la personne", "LAB-04": "4 : d'abord l'étape zéro (le gaz a-t-il déjà réagi avant 9 h ?), sans test de stratégie", "LAB-05": "5 : après les autres, effet attendu minuscule à 30 minutes",
        "LAB-06": "hors classement : trop peu de cas pour être jugée seule", "LAB-10": "hors classement : trop peu de cas pour être jugée seule", "LAB-07": "hors classement : observation sans argent ; une prévision écrite doit être scellée avant le 8 janvier 2027"}
PREUVE = {"LAB-04": ("contre_preuve", " Relecture du 28 décembre 2026 : aucune étude trouvée ne mesure ce qu'il reste à prendre 10, 30 ou 60 minutes après la publication."),
          "LAB-05": ("contre_preuve", " Relecture du 28 décembre 2026 : l'effet publié vaut pour 1 à 15 minutes. À 30 minutes, la plupart des R² hors échantillon trouvés sont négatifs. Les futures devancent les actions, pas l'inverse."),
          "LAB-02": ("contre_preuve", " Relecture du 28 décembre 2026 : aucune étude trouvée ne mesure le prix dans les heures qui suivent une chute des positions ouvertes, dans aucun sens. Une baisse des positions peut aussi venir de fermetures volontaires.")}
for i, h in F.items():
    if i == "LAB-01": continue
    h["version"] += 1; h["comparaison"] = dict(date="2026-12-28", rang=RANG.get(i, "écartée"), notes=NOTES[i]) if i in NOTES else dict(date="2026-12-28", rang=RANG.get(i, "écartée"), raison=RAISON[i])
    if i in PREUVE: k, t = PREUVE[i]; h[k] += t
    h["modifications"] = [*h.get("modifications", []), f"Version {h['version']} : comparaison des prochaines pistes sur six critères, avec la raison de chaque note."]
h = F["LAB-02"]; d, v = A["decouverte"], A["validation"]
h.update(nom="Purges de positions", etat_donnees="gratuit, copié et figé", vague="prochaine expérience", decision="règle scellée le 28 décembre 2026 ; aucun résultat calculé ; lancement en attente de l'accord de la personne", empreinte=S["protocole"],
    observations=f"Connues d'avance, sans aucun gain : découverte {d['purges']['episodes']} purges en {d['purges']['heures']} heures ; validation {v['purges']['episodes']} purges en {v['purges']['heures']} heures ; 377 trades jouables sur le micro bitcoin.",
    regle_envisagee="Règle scellée, voir lab02/PROTOCOLE_LAB02.md. Trente cryptomonnaies, liste de novembre 2021. Purge : mouvement d'une heure d'au moins 2 écarts-types, avec une chute des positions ouvertes parmi les 5 % les plus fortes des 90 derniers jours. Entrée 10 minutes après l'heure, sortie 4 heures plus tard. Retour et continuation testés à égalité.",
    arret="t avant frais inférieur à 2 sur la validation ; ou, sur la découverte, même la borne haute du gain ne paie pas les frais du micro bitcoin et la validation seule n'apporte pas de preuve forte.",
    suite="t d'au moins 2,72 sur la validation, ou 2,72 sur la découverte puis 2 sur la validation ; sept conditions de solidité ; quatre conditions sur le micro bitcoin. Puis suivi sans argent sur 183 et 365 jours.",
    ce_que_l_echec_apprend="En moyenne sur ces trente cryptomonnaies, le prix ne va nulle part de façon utile dans les quatre heures qui suivent une purge. Le bitcoin seul ne serait pas tranché : il ne pèse que 5 à 7 % de la mesure.",
    compte="Fermé chaque soir. Micro bitcoin (MBT) seulement, chez Topstep ou Phidias. Environ 63 trades par an. Pas adapté à Bulenox : la limite de 30 jours rend la réussite presque impossible.")
h["modifications"][-1] = f"Version {h['version']} : deux sens au lieu d'un ; trente cryptomonnaies au lieu d'une ; purge mesurée sur une heure au lieu de quatre ; chocs ordinaires comme témoin ; frais à 7 $ puis 15 $ ; première mesure (moyenne par jour) abandonnée car faussée, avant tout calcul sur de vrais prix."
open(f"{D}/hypotheses.jsonl", "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in H)); print(*(f"{i} v{x['version']} : {x.get('comparaison', {}).get('rang', '-')}" for i, x in F.items()), sep="\n")
