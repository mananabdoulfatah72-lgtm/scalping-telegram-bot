"""Registre de la mission : suite du registre central du laboratoire, dans un dossier a part. Le registre du laboratoire n'est pas touche ; la premiere ligne de chaque journal cite sa derniere empreinte."""
import hashlib, json, os, sys
from pathlib import Path
ICI = Path(__file__).resolve().parent; sys.path.append(str(ICI.parent / "labo"))
import registre as R
import familles as Fa
DOSSIER = ICI / "registre"; JOUR = "2026-12-27"; DEV = ["2011-01-03", "2018-12-31"]
sha = lambda f: hashlib.sha256((ICI / f).read_bytes()).hexdigest()


def racines():
    for j in ("hypotheses", "experiences", "periodes"):
        if not R.lire(j, DOSSIER): R.ajouter(j, dict(id="RACINE", date=JOUR, suite_de=f"labo/registre/{j}.jsonl", derniere_empreinte_labo=R.verifier(j)), DOSSIER)


def hypotheses():
    vu = {x["id"] for x in R.lire("hypotheses", DOSSIER)}; pr = dict(protocole="PROTOCOLE.md", empreinte_protocole=sha("PROTOCOLE.md"), scelle="2026-12-27 01:01 UTC, avant tout code et tout test"); av = dict(protocole="AVENANT_1.md", empreinte_protocole=sha("AVENANT_1.md"), scelle="2026-12-27, apres le developpement 2011-2018, avant toute ouverture de 2019-2026")
    def h(i, enonce, **k):
        if i not in vu: R.ajouter("hypotheses", dict(id=i, date=JOUR, enonce=enonce, marches=["NQ"], **k), DOSSIER)
    for c, n in Fa.NOMS.items(): h(f"REG-{c}", f"{n} : regle exacte au point 5 ou 6 du protocole. La position moyenne de toutes ses variantes gagne apres frais.", critere="t corrige pour 17 familles (max-T)", **pr)
    for c, n in (("K1", "F1 a F16 et M, poids appris"), ("K2", "F1 a F11 et M, de jour"), ("K3", "continuation, M et nuit a parts de risque egales"), ("K4", "continuation seule")): h(f"REG-{c}", f"{n} : remplit les sept criteres du point 8.", critere="sept criteres du protocole", **pr)
    h("REG-M2", "M avec la position des familles F1 a F5, la tendance de 10, 20 et 40 seances et leur croisement prevoit mieux que M.", critere="lecture sur le developpement seulement", note="idee formulee pendant le developpement, apres avoir vu les familles par regime", **av)
    h("REG-K5", "M2 seul remplit les sept criteres du point 8.", critere="sept criteres du protocole, corriges pour cinq candidates", note="la validation n'est pas aveugle : les gains de la zone de 2019 a 2026 et l'effet de la tendance de 20 seances etaient deja connus", **av)


ESSAIS = [("01:10", "REG-*", 17, "Les 16 familles et M, position moyenne, taille ajustee", "seules F1 (t 2,23), F12 (2,41) et M (2,10) gagnent ; aucune ne passe apres correction (p 0,13 et 0,09)"),
          ("01:12", "REG-K1..K4", 12, "Quatre candidates a 150, 250 et 400 $", "Sharpe 0,47 a 0,86 ; t au plus 2,0"),
          ("01:13", "REG-K1..K4", 26, "Fractions contre contrats entiers, jour contre nuit", "les contrats entiers coutent environ 0,15 a 0,2 de Sharpe a 250 $"),
          ("01:14", "REG-M", 2, "Correlation entre prevision et mouvement", "0,033 a 60 minutes, 0,076 jusqu'a 16 h"),
          ("01:16", "REG-*", 160, "20 series x 8 regimes connus la veille", "les familles de continuation ne gagnent qu'apres une baisse de 20 seances"),
          ("01:22", "REG-F12", 68, "Achat de nuit et de jour selon 17 etats de la veille, NQ et ES", "la nuit paie plus apres une faiblesse ; le jour, rien"),
          ("01:22", "REG-*", 29, "12 sources conditionnees par la tendance, 2 tailles, 5 melanges", "continuation x baisse : t 3,2 ; melanges : Sharpe 0,9 a 1,17"),
          ("01:23", "REG-M2", 6, "M enrichi, premier essai", "Sharpe 1,65 contre 0,95 pour M"),
          ("01:28", "REG-M2", 24, "Groupes de mesures et 18 autres reglages", "Sharpe 1,0 a 1,75 ; chaque groupe ajoute"),
          ("01:31", "REG-M2", 17, "M2 seul ou avec d'autres sources, contrats entiers ; M2 joue sur l'ES", "M2 seul fait mieux que tous les melanges ; 0,27 sur l'ES"),
          ("01:40", "REG-M2", 12, "M2 par annee, regime et sens", "cinq annees sur cinq positives ; achats et ventes gagnent")]


def developpement():
    vu = {(x.get("heure"), x.get("quoi")) for x in R.lire("experiences", DOSSIER)}
    for heure, i, n, quoi, r in ESSAIS:
        if (heure, quoi) not in vu: R.ajouter("experiences", dict(id=i, date=JOUR, heure=heure, niveau="E1 exploratoire", periode=DEV, marches=["NQ", "ES"], lectures=n, quoi=quoi, resultat=r), DOSSIER)
    if not any(x.get("usage", "").startswith("developpement") for x in R.lire("periodes", DOSSIER)): R.ajouter("periodes", dict(date=JOUR, debut=DEV[0], fin=DEV[1], marches=["NQ", "ES"], hypothese="REG-*", usage="developpement : ouverte et consommee", note="tout l'historique jusqu'au 26/12/2026 etait deja consomme par le projet"), DOSSIER)


# lectures faites apres l'ouverture, sur le code gele : aucun reglage n'en est sorti
CONTROLES = [("01:52", "REG-K1..K5", 5, "10 000 references au hasard par candidate : memes positions, autres seances de volatilite proche", "p 0,0001 (K5) a 0,0085 (K1)"),
             ("01:50", "REG-K1..K5", 140, "Challenge : trois profils, sept risques fixes, cinq regles de firme par profil, compte finance", "au mieux 21 % de reussites en trois mois (K5 et K2, profil Agressif)"),
             ("01:52", "REG-K1..K5", 35, "Frais 0, 3, 6 et 9 $, retard de 1 et 5 minutes, 6 $ et 1 minute ensemble", "K5 garde t 3,46 a 6 $ ; K1 et K3 tombent sous 1,3"),
             ("01:53", "REG-K1..K5", 23, "Decomposition par source, fractions contre contrats entiers", "le contrat entier coute jusqu'a 0,27 de Sharpe aux candidates melangees"),
             ("02:00", "REG-K1..K5", 5, "Fiches en 12 points : annees, regimes, series, intervalles, essais multiples", "Sharpe degonfle sur 373 lectures : 81 % pour K5, 22 a 37 % pour les autres"),
             ("02:02", "REG-F*", 11, "Familles F1 a F11 jouees sur l'ES", "aucune ne gagne"),
             ("02:04", "REG-M2", 3, "M2 joue sans reapprentissage sur l'ES, le Dow et le Russell", "t 1,95 sur l'ES, -1,04 sur le Dow, -2,79 sur le Russell"),
             ("02:08", "REG-FUTUR", 1, "Seuils du test futur, par simulation", "6,81 ; 4,65 ; 3,19 ; 2,13"),
             ("02:12", "REG-K1..K5", 36, "Gain non explique par les strategies existantes ; huit melanges pour information", "K5 : +10,7 $ par seance (t 2,76), mais +2,8 $ (t 0,42) depuis 2023 ; aucun troisieme tour"),
             ("02:12", "REG-K1..K5", 25, "Critere 7 : Sharpe contre cinq strategies existantes", "aucune candidate ne depasse 1,43"),
             ("02:26", "REG-K1..K5", 10, "Marge d'incertitude des taux de reussite, 400 histoires retirees", "largeur d'environ 15 a 20 points"),
             ("02:32", "REG-K1..K5", 6, "Accord du simulateur des candidates avec celui de l'audit : six cas, 10 000 challenges chacun", "meme issue et meme jour dans 100 % des cas"),
             ("02:40", "REG-K1..K5", 50, "CORRECTION : le simulateur jouait le profil Prudent et les controles a risque fixe a 100 $ au lieu du risque prevu. Cinq candidates refaites", "Prudent change (K5 : 52 % de reussites au total au lieu de 13 %) ; Equilibre, Agressif et verdict inchanges"),
             ("02:44", "REG-FUTUR", 3, "Controle de suivi.py sur le 28/09-23/12/2026, puis correction technique avant la premiere seance : cache de compilation a part, previsions gardees. Plan et seuils inchanges", "gains identiques a la chaine gelee (K5) et a l'audit (deux reperes), ecart 0,00 $ ; passage a 2027 verifie avec de fausses seances"),
             ("02:53", "REG-K1..K5", 17, "Le meme challenge au pur hasard : sens de chaque seance tire a pile ou face, 60 tirages", "hasard : 34 % de reussites au total ; K5 a 400 $ : 41 % en trois mois contre 27 % ; Zone + Q1, Supertrend en secours : 41 % contre 21 %"),
             ("03:04", "REG-K1..K5", 72, "Les six regles de compte a la taille rapide : candidates a 400 $ fixe, strategies existantes a 1 et 2 MNQ. Marges d'incertitude a 400 $ et nombre de contrats par niveau", "Zone + Q1, Supertrend en secours, 1 MNQ : 41 % en trois mois au plancher du soir, 27 % sur un compte a 2 000 $ avec regularite 40 %, 9 % avec 30 jours"),
             ("03:10", "REG-K1..K5", 12, "Le compte finance a la taille rapide : candidates a 400 $ fixe, strategies existantes a 1 et 2 MNQ", "perdu en un an : K5 71 % ; Zone + Q1, Supertrend en secours, 1 MNQ : 44 %, 2 MNQ : 68 % ; Zone + C2 + Q1, 1 MNQ : 20 %"),
             ("03:12", "REG-K1..K5", 10, "Un challenge commence a chaque seance de l'histoire, candidates a 400 $ fixe, 2014-2026 et 2023-2026", "2014-2026 : K5 42 % en trois mois et 45 % perdus, contre 36 % et 38 % pour Zone + Q1, Supertrend en secours ; l'ecart est plus petit que par blocs"),
             ("03:19", "REG-K1..K5", 35, "Semaines et mois gagnants a chaque niveau de risque, avec l'arret du jour a 1 000 $ des simulations de challenge", "aucun niveau n'atteint 55 % des semaines et 70 % des mois ; au mieux K3 a 500 $ : 55 % et 65 %"),
             ("03:24", "REG-FUTUR", 1, "suivi.py lance depuis une copie neuve du depot, cache vide. Correction technique avant la premiere seance : s'il n'y a aucune nouvelle seance, il le dit sans refaire l'apprentissage. Plan et seuils inchanges", "memes gains au dollar pres sur le 28/09-23/12/2026 ; reponse actuelle : aucune seance depuis le 28/12/2026"),
             ("03:38", "REG-K1..K5", 0, "DECISION : les sept criteres scelles, appliques par verdict.py avec les 200 faux marches", "aucune candidate ne remplit les sept criteres. K1, K2, K3 et K4 rejetees ; K5 a surveiller (3 sur 7 ; 0 faux marche sur 200 aussi bon, le meilleur a t 2,11). Aucun challenge avec elles ; seul le test futur peut changer cet avis"),
             ("22:00", "REG-K1..K5", 17, "CORRECTION : le challenge au pur hasard recuperait ses frais sur les seances retournees. 17 lectures refaites, memes tirages", "hasard : 30 % de reussites au total en moyenne, au lieu de 34 % ; en trois mois, K5 a 400 $ : 41 % contre 25 % ; Zone + Q1, Supertrend en secours, 1 MNQ : 41 % contre 20 %. Les taux reels ne changent pas"),
             ("22:02", "REG-K1..K5", 7, "CORRECTION : dans une meme minute, la limite du jour (Bulenox) est lue avant un plancher plus loin et avant la cible. Sept fichiers de resultats refaits", "au plus 0,2 point sur un taux et 4 $ sur un retrait moyen ; verdict inchange"),
             ("22:03", "REG-FUTUR", 1, "Complement au gel avant la premiere seance : les deux reperes, le calcul du t, le plan et ses seuils. Erratum 1 : la sortie de la zone au VWAP n'a pas d'effet entre la limite et le VWAP", "gel.json, seuils et plan inchanges ; code joue inchange")]


def apres_ouverture():
    vu = {(x.get("heure"), x.get("quoi")) for x in R.lire("experiences", DOSSIER)}
    for heure, i, n, quoi, r in CONTROLES:
        if (heure, quoi) not in vu: R.ajouter("experiences", dict(id=i, date=JOUR, heure=heure, niveau="E3 controle apres ouverture, code gele", periode=["2014-01-02", "2026-12-23"], marches=["NQ"], controles=n, quoi=quoi, resultat=r), DOSSIER)


def futur():
    vu = {x["id"] for x in R.lire("hypotheses", DOSSIER)}; k = dict(protocole="TEST_FUTUR.md", empreinte_protocole=sha("TEST_FUTUR.md"), scelle="2026-12-27, avant la seance du 28 decembre 2026", critere="t au-dessus de 6,81 a 60 seances, 4,65 a 125, 3,19 a 250 ou 2,13 a 500 (5 % au total pour trois strategies et quatre lectures)")
    for i, e in (("REG-FUTUR-K5", "K5, 250 $ par seance, gagne apres frais sur les seances futures."), ("REG-FUTUR-ZC2Q1", "Zone + C2 + Q1, 1 MNQ, gagne apres frais sur les seances futures."), ("REG-FUTUR-STSECOURS", "Zone + Q1 avec Supertrend en secours, 1 MNQ, gagne apres frais sur les seances futures.")):
        if i not in vu: R.ajouter("hypotheses", dict(id=i, date=JOUR, enonce=e, marches=["NQ"], **k), DOSSIER)
    if not any(x.get("debut") == "2026-12-28" for x in R.lire("periodes", DOSSIER)): R.ajouter("periodes", dict(date=JOUR, debut="2026-12-28", fin="500 seances", marches=["NQ"], hypothese="REG-FUTUR-*", usage="test futur : reservee, pas encore ouverte", note="lectures a 60, 125, 250 et 500 seances seulement"), DOSSIER)


def lectures(): return sum(x.get("lectures", 0) for x in R.lire("experiences", DOSSIER))


if __name__ == "__main__":
    racines(); hypotheses(); developpement(); apres_ouverture(); futur()
    for j in ("hypotheses", "experiences", "periodes"): print(j, len(R.lire(j, DOSSIER)), "lignes, chaine valide", R.verifier(j, DOSSIER)[:12])
    print("lectures sur le developpement :", lectures())
