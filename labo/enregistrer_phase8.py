"""Hypotheses de la phase 8, inscrites avant tout calcul."""
import registre as G
C = "gain quotidien net de frais, en unites de risque connu, panier a parts egales des marches cites ; bootstrap de blocs, Holm sur 12 < 5 % jusqu'a fin 2022 ; puis E3 : 3 quarts sur 4 positifs, reste positif (t > 1,65) sans les 5 meilleures seances, 2023-2026 positif"
I = ["NQ", "ES", "YM", "RTY"]; T = I + ["GC", "CL", "6E"]
for i, (e, m, q, v, h, M) in enumerate([
    ("Le signe du mouvement cloture de la veille -> 10 h se poursuit de 15 h 30 a la cloture.", "Reequilibrage de fin de seance.", "teneurs d'options et fonds a levier", ["rendement veille-10 h"], "15 h 30 - 15 h 59", I),
    ("Le signe du mouvement veille -> 15 h 30 se poursuit de 15 h 30 a la cloture.", "Couverture des options et des fonds a levier.", "teneurs d'options", ["rendement veille-15 h 30"], "15 h 30 - 15 h 59", I),
    ("Meme regle, seulement si ce mouvement depasse une fois la volatilite quotidienne connue.", "La couverture augmente avec le mouvement.", "teneurs d'options", ["rendement veille-15 h 30", "volatilite"], "15 h 30 - 15 h 59", I),
    ("Cassure de la premiere demi-heure, dans le sens de la cassure, seulement si le volume de cette demi-heure depasse la moyenne des 20 seances ; sortie a la cloture ou de l'autre cote.", "Nouvelle importante digeree dans la journee.", "vendeurs de volatilite", ["bornes 30 min", "volume relatif"], "seance", I),
    ("Un mouvement de 30 minutes de plus de 2,5 fois la volatilite connue se retourne dans les 30 minutes suivantes.", "Pression de liquidite temporaire.", "intervenants forces de vendre", ["rendement 30 min", "volatilite"], "30 minutes", T),
    ("Un ecart NQ-ES sur 60 minutes de plus de 2 ecarts-types connus se referme en 60 minutes.", "Arbitrage entre indices.", "gros ordre sur un seul indice", ["ecart de rendement ajuste du beta"], "60 minutes", ["NQ", "ES"]),
    ("Le mouvement de 10 h 30 - 11 h 00, avant le fixing de Londres, se retourne de 11 h 00 a 11 h 30.", "Pression des ordres au fixing.", "ordres au fixing", ["rendement 10 h 30 - 11 h"], "30 minutes", ["6E", "GC"]),
    ("Achat a l'ouverture des jours de Fed, sortie a 13 h 59.", "Prime d'incertitude avant l'annonce.", "vendeurs prudents", ["date d'annonce"], "ouverture - 13 h 59", I),
    ("Achat en seance le dernier jour et les trois premiers jours du mois.", "Versements de debut de mois.", "fonds investis a date fixe", ["calendrier"], "seance", I),
    ("Les deux dernieres seances du mois, sens inverse de l'avance des actions sur les obligations depuis le debut du mois.", "Reequilibrage des fonds mixtes.", "fonds de pension", ["rendement ES et TLT du mois"], "seance", ["ES"]),
    ("Le signe du rendement des 252 dernieres seances se poursuit le lendemain, position gardee la nuit.", "Diffusion lente et suivi de tendance.", "couvreurs", ["rendement 252 seances, sans les roulements"], "1 jour", T),
    ("Achat en seance seulement quand la volatilite prevue est inferieure a sa mediane d'un an.", "Le risque est mieux paye quand la volatilite est basse.", "vendeurs contraints", ["volatilite prevue"], "seance", I)], 1):
    G.hypothese(f"P8-A{i:02d}", e, m, q, v, "gain net", h, M, C, 1, famille="P8-A")
G.hypothese("P8-B", "Balayage a budget fixe : une variable dans son cinquieme extreme (seuils appris sur le passe) predit le sens du mouvement qui suit.", "Aucun mecanisme suppose : exploration.", "inconnue", ["20 variables : prix passes, position, volatilite, volume, autres marches"], "gain net en unites de risque", "30 minutes ou jusqu'a la cloture, decisions a 10 h, 11 h et 12 h", T,
            "le t de la regle depasse le 95e centile du maximum obtenu par 200 jumeaux de bruit (variables decalees de plusieurs seances) ; jusqu'a fin 2022 ; puis memes conditions E3", 3360, famille="P8-B")
