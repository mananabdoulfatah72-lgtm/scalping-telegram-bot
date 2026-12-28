"""Classeur du laboratoire : choix d'une offre, ROI, scenarios, suivi reel, cartographie, hypotheses, budget d'erreur, puissance.
Tout ce qui se calcule est en formule. Les seuls nombres poses viennent du simulateur (feuille Simulation) et des regles lues (feuille Offres)."""
import datetime, json, os, sys
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as K
from openpyxl.worksheet.datavalidation import DataValidation
P = os.environ["P"]; sys.path[:0] = [f"{P}/quantlab/roi", f"{P}/quantlab/livrable", f"{P}/quantlab/carte"]
from lire_offres import INFINI, INTRA, OFFRES, SOIR, STATIQUE; from sources import AUTRES, source; from classement import FAMILLES, HORIZONS, MARCHES, SOURCES; from manques import lire_manques
SIM = [json.loads(l) for l in open(f"{P}/quantlab/roi/final.jsonl")]; CARTE = json.load(open(f"{P}/quantlab/carte/carte.json")); HYP = [json.loads(l) for l in open(f"{P}/quantlab/hypotheses/hypotheses.jsonl")]
assert len(SIM) == 532 and len(OFFRES) == 38 and len(CARTE) == 177 and len(HYP) == 12
N_ = "Arial"; F = lambda **k: Font(name=N_, size=k.pop("size", 10), **k); FOND = PatternFill("solid", fgColor="1B64BE"); JAUNE = PatternFill("solid", fgColor="FFFF99"); CLAIR = PatternFill("solid", fgColor="EEF5FD"); TRAIT = Border(bottom=Side(style="thin", color="E0E0E0"))
EUR, PC, NB, D2 = '#,##0" $";[Red]-#,##0" $";"0 $"', '0%', '#,##0', '0.00'; W = Workbook(); W.remove(W.active)
AV = {"hasard": "Hasard", 0.0: "Sharpe 0", .5: "Sharpe 0,5", 1.0: "Sharpe 1", 1.5: "Sharpe 1,5", 2.0: "Sharpe 2", 3.0: "Sharpe 3"}; LEC = {"lues": "Règles lues", "severe": "Lecture sévère"}


def poser(s, r, c, v, fmt=None, style="norm", saisie=False, lien=False):
    x = s.cell(r, c, v); f = isinstance(v, str) and v.startswith("=")
    x.font = F(bold=style == "gras", italic=style == "note", color="0000FF" if saisie else "007A33" if lien else "5F5F5F" if style == "note" else "000000"); x.alignment = Alignment(vertical="top", wrap_text=style != "note", horizontal="right" if (f and fmt) or isinstance(v, (int, float)) else "left")
    if fmt: x.number_format = fmt
    if saisie: x.fill = JAUNE
    return x


def entete(s, r, noms, largeurs=None, c0=1):
    for j, t in enumerate(noms, c0):
        x = s.cell(r, j, t); x.font = F(bold=True, color="FFFFFF"); x.fill = FOND; x.alignment = Alignment(vertical="center", wrap_text=True)
        if largeurs: s.column_dimensions[K(j)].width = largeurs[j - c0]


def feuille(nom, titre, sous=None):
    s = W.create_sheet(nom); s.sheet_view.showGridLines = False; poser(s, 1, 1, titre, style="gras").font = F(bold=True, size=14); s.cell(1, 1).alignment = Alignment(wrap_text=False)
    if sous: poser(s, 2, 1, sous, style="note")
    return s


# ---------------------------------------------------------------- Lisez-moi
s = feuille("Lisez-moi", "Laboratoire FLUXES : prop firms, ROI et programme de recherche", "28 décembre 2026. Gains théoriques seulement : aucun prix réel, aucune stratégie, aucun ordre."); s.column_dimensions["A"].width = 24; s.column_dimensions["B"].width = 125
L = [("À remplir", "Les cases jaunes à texte bleu sont les seules à changer. Tout le reste se recalcule."), ("Couleurs", "Bleu : valeur à saisir. Noir : formule ou texte. Vert : valeur reprise d'une autre feuille."), None,
     ("ROI", "Choisissez une offre, un avantage supposé et une lecture des règles : coûts, retraits, ROI et risques d'une année."), ("Classement", "Les 37 offres, plus une ligne Bulenox avec ses frais de données et de logiciel, selon vos choix de la feuille ROI."), ("Scénarios", "Échec total, challenge réussi sans retrait, un retrait, plusieurs retraits, et votre propre cas."),
     ("Suivi réel", "Le journal des vraies dépenses et des vrais retraits. C'est le seul endroit où un « payout réellement encaissé » peut apparaître."), ("Offres", "Les règles de chaque offre, avec la source, la date et ce qui n'a pas été trouvé."), ("Autres firmes", "Offres non calculées : robot interdit, prix ou règle manquants."),
     ("Familles, Cartographie", "Les 177 idées et 453 expériences déjà faites, classées par famille, source d'information, marché et durée."), ("Hypothèses", "Les 12 nouvelles fiches. Le verdict se calcule quand un résultat est saisi."), ("Budget d'erreur", "Le seuil à passer pour chaque nouvel essai. Il monte à chaque essai et ne revient jamais à zéro."),
     ("Puissance", "Ce que nos données peuvent voir ou non : à consulter avant de lancer un test."), ("Simulation", "Les 532 cas calculés par le simulateur. Ne pas modifier."), None,
     ("Cinq étapes à ne pas confondre", "1. Backtest rentable. 2. Challenge réussi. 3. Compte financé. 4. Payout simulé. 5. Payout réellement encaissé. Ce classeur calcule l'étape 4 sur des gains théoriques. L'étape 5 est à zéro."),
     ("Avantage supposé", "Hasard : autant de chances de gagner que de perdre, frais payés. Sharpe 0 : les gains couvrent juste les frais. Sharpe 1 : un bon avantage. Sharpe 2 : exceptionnel. Le Sharpe est le gain moyen d'une année divisé par ses secousses."),
     ("Règles lues", "Une règle introuvable est traitée comme absente. C'est la lecture favorable."), ("Lecture sévère", "Un seul retrait par compte financé, puis il faut recommencer. C'est la lecture prudente, qui limite l'effet des règles non trouvées."),
     ("Méthode simulée", "Un trade par séance, perte R ou gain de 1 ou 2 fois R, frais de 2 % de R. 252 séances. Un seul compte à la fois. L'argent resté sur le compte en fin d'année est compté comme perdu."),
     ("Pourquoi le hasard gagne parfois", "Une évaluation peu chère donne accès à un compte dont la perte est limitée. Sur le papier, même un joueur sans avantage peut y gagner un peu en moyenne. Cela montre que le modèle est encore trop gentil (refus, contrôles et règles non trouvées). Ce n'est pas une raison d'acheter."),
     ("Limite", "Aucun de ces chiffres n'est une promesse. Aucune stratégie du projet n'a aujourd'hui un avantage prouvé : la bonne ligne à regarder est « Hasard » ou « Sharpe 0 ».")]
for i, l in enumerate(L, 4):
    if l: poser(s, i, 1, l[0], style="gras"); poser(s, i, 2, l[1])

# ---------------------------------------------------------------- ROI
s = feuille("ROI", "ROI d'une année sur une offre", "ROI = (payouts nets - coûts totaux) / coûts totaux. Un compte à la fois, 252 séances, moyenne de 40 000 années simulées."); [s.column_dimensions.__setitem__(c, s.column_dimensions[c]) for c in "A"]
for c, w in zip("ABCDEFGHI", (54, 30, 4, 20, 16, 16, 16, 16, 16)): s.column_dimensions[c].width = w
entete(s, 4, ["Vos choix", "Valeur"]); CH = [("Offre", "Lucid Flex 50K"), ("Avantage supposé", "Sharpe 0"), ("Lecture des règles", "Lecture sévère"), ("Part des retraits réellement reçue", 1.0), ("Autres frais de l'année (données, logiciel, serveur)", 0)]
for i, (a, v) in enumerate(CH, 5): poser(s, i, 1, a); poser(s, i, 2, v, {8: PC, 9: EUR}.get(i), saisie=True)
for ref, f in (("B5", f"=Offres!$A$5:$A${4 + len(OFFRES)}"), ("B6", '"' + "|".join(AV.values()) + '"'), ("B7", '"' + "|".join(LEC.values()) + '"')):
    dv = DataValidation(type="list", formula1="=Listes!$A$2:$A$8" if ref == "B6" else "=Listes!$B$2:$B$3" if ref == "B7" else f, allow_blank=False); s.add_data_validation(dv); dv.add(ref)
nS = len(SIM); COL = ["cle", "offre", "lecture", "avantage", "chance", "k", "risque_eval", "risque_finance", "premier_achat", "nouvelles_tentatives", "activations", "abonnements", "cout", "tentatives", "reussites", "comptes_payes", "retraits", "verse", "net", "roi", "un_retrait", "annee_gagnante", "net_median", "net_p10", "net_p90", "premier_retrait"]
sim = lambda champ, cle: f"INDEX(Simulation!${K(COL.index(champ) + 1)}$5:${K(COL.index(champ) + 1)}${4 + nS},MATCH({cle},Simulation!$A$5:$A${4 + nS},0))"; ICI = '$B$5&"|"&$B$7&"|"&$B$6'
entete(s, 11, ["Coûts de l'année", "Montant"]); r = 12
for t, c in (("Premier achat", "premier_achat"), ("Nouvelles tentatives (reset ou nouvel achat)", "nouvelles_tentatives"), ("Activations", "activations"), ("Abonnements", "abonnements")): poser(s, r, 1, t); poser(s, r, 2, "=" + sim(c, ICI), EUR, lien=True); r += 1
poser(s, 16, 1, "Autres frais"); poser(s, 16, 2, "=B9", EUR); poser(s, 17, 1, "Coûts totaux", style="gras"); poser(s, 17, 2, "=SUM(B12:B16)", EUR, "gras")
entete(s, 19, ["Résultat de l'année", "Montant"]); poser(s, 20, 1, "Payouts simulés, part de la firme déjà retirée"); poser(s, 20, 2, "=" + sim("verse", ICI), EUR, lien=True); poser(s, 21, 1, "Payouts nets après votre hypothèse de réception"); poser(s, 21, 2, "=B20*B8", EUR); poser(s, 22, 1, "Gain ou perte net", style="gras"); poser(s, 22, 2, "=B21-B17", EUR, "gras"); poser(s, 23, 1, "ROI", style="gras"); poser(s, 23, 2, "=(B21-B17)/B17", PC, "gras")
entete(s, 25, ["Les cinq étapes", "Nombre ou montant"]); E = [("1. Backtest rentable", "aucun avantage prouvé à ce jour", None), ("2. Challenges tentés", "=" + sim("tentatives", ICI), "0.0"), ("    dont réussis", "=" + sim("reussites", ICI), "0.0"), ("3. Comptes financés ayant versé au moins un retrait", "=" + sim("comptes_payes", ICI), "0.0"), ("    nombre de retraits", "=" + sim("retraits", ICI), "0.0"), ("4. Payout simulé", "=B20", EUR), ("5. Payout réellement encaissé (Suivi réel)", "='Suivi réel'!B10", EUR)]
for i, (a, v, f) in enumerate(E, 26): poser(s, i, 1, a); poser(s, i, 2, v, f, lien=isinstance(v, str) and ("Simulation" in v or "Suivi" in v))
entete(s, 34, ["Risques (retraits reçus en entier, sans autres frais)", "Valeur"])
for i, (a, c, f) in enumerate([("Chance d'au moins un retrait dans l'année", "un_retrait", PC), ("Chance de finir l'année en gain", "annee_gagnante", PC), ("Année du milieu (une sur deux fait mieux)", "net_median", EUR), ("Mauvaise année (une sur dix fait pire)", "net_p10", EUR), ("Bonne année (une sur dix fait mieux)", "net_p90", EUR), ("Premier retrait : séance du milieu, quand il y en a un", "premier_retrait", NB)], 35): poser(s, i, 1, a); poser(s, i, 2, "=" + sim(c, ICI), f, lien=True)
entete(s, 4, ["Même offre, autres avantages", "Coûts", "Payouts nets", "Gain net", "ROI", "Au moins un retrait"], c0=4); s.row_dimensions[4].height = 30
for i, a in enumerate(AV.values(), 5):
    cle = f'$B$5&"|"&$B$7&"|"&$D{i}'; poser(s, i, 4, a); poser(s, i, 5, f"={sim('cout', cle)}+$B$9", EUR); poser(s, i, 6, f"={sim('verse', cle)}*$B$8", EUR); poser(s, i, 7, f"=F{i}-E{i}", EUR); poser(s, i, 8, f"=(F{i}-E{i})/E{i}", PC); poser(s, i, 9, "=" + sim("un_retrait", cle), PC, lien=True)
poser(s, 13, 4, "Risque par trade en évaluation"); s.merge_cells("D13:F13"); poser(s, 13, 7, "=" + sim("risque_eval", ICI), EUR, lien=True); poser(s, 14, 4, "Risque par trade sur le compte financé"); s.merge_cells("D14:F14"); poser(s, 14, 7, "=" + sim("risque_finance", ICI), EUR, lien=True)
poser(s, 15, 4, "Objectif de gain, en multiple du risque"); s.merge_cells("D15:F15"); poser(s, 15, 7, "=" + sim("k", ICI), "0", lien=True); poser(s, 16, 4, "Part de trades gagnants supposée"); s.merge_cells("D16:F16"); poser(s, 16, 7, "=" + sim("chance", ICI), "0.0%", lien=True); poser(s, 17, 4, "Réussite par tentative de challenge"); s.merge_cells("D17:F17"); poser(s, 17, 7, "=B28/B27", PC)
rouge = Font(name=N_, color="B3261E"); s.conditional_formatting.add("G5:H11", CellIsRule(operator="lessThan", formula=["0"], font=rouge)); s.freeze_panes = "A5"

# ---------------------------------------------------------------- Classement
s = feuille("Classement", "Les 37 offres avec vos choix de la feuille ROI", "Une ligne en plus : Bulenox avec ses frais de données et de logiciel. Avantage, part reçue et autres frais viennent de la feuille ROI. La lecture sévère est montrée à côté de la lecture favorable.")
C = ["Offre", "Firme", "Taille (K$)", "Robot", "Coûts", "Payouts nets", "Gain net, règles lues", "ROI, règles lues", "Rang", "Gain net, lecture sévère", "ROI, lecture sévère", "Rang sévère", "Au moins un retrait", "Année en gain", "Règles non trouvées", "Réussite par tentative de challenge"]; entete(s, 4, C, [40, 18, 9, 28, 11, 12, 13, 11, 7, 13, 11, 8, 12, 10, 10, 13]); s.row_dimensions[4].height = 44; n = len(OFFRES); fin = 4 + n
for i, (c, d) in enumerate(OFFRES.items(), 5):
    a, b = (f'$A{i}&"|{LEC[x]}|"&ROI!$B$6' for x in ("lues", "severe")); poser(s, i, 1, f"=Offres!A{i}", style="gras", lien=False); poser(s, i, 2, f"=Offres!B{i}"); poser(s, i, 3, f"=Offres!D{i}", NB); poser(s, i, 4, f"=Offres!E{i}")
    poser(s, i, 5, f"={sim('cout', a)}+ROI!$B$9", EUR); poser(s, i, 6, f"={sim('verse', a)}*ROI!$B$8", EUR); poser(s, i, 7, f"=F{i}-E{i}", EUR); poser(s, i, 8, f"=(F{i}-E{i})/E{i}", PC); poser(s, i, 9, f"=RANK(G{i},G$5:G${fin})", "0")
    poser(s, i, 10, f"={sim('verse', b)}*ROI!$B$8-{sim('cout', b)}-ROI!$B$9", EUR); poser(s, i, 11, f"=J{i}/({sim('cout', b)}+ROI!$B$9)", PC); poser(s, i, 12, f"=RANK(J{i},J$5:J${fin})", "0"); poser(s, i, 13, "=" + sim("un_retrait", a), PC, lien=True); poser(s, i, 14, "=" + sim("annee_gagnante", a), PC, lien=True); poser(s, i, 15, f"=Offres!AG{i}", "0"); poser(s, i, 16, f"={sim('reussites', a)}/{sim('tentatives', a)}", PC)
s.freeze_panes = "B5"; s.auto_filter.ref = f"A4:{K(len(C))}{fin}"; s.conditional_formatting.add(f"G5:H{fin}", CellIsRule(operator="lessThan", formula=["0"], font=rouge)); s.conditional_formatting.add(f"J5:K{fin}", CellIsRule(operator="lessThan", formula=["0"], font=rouge))

# ---------------------------------------------------------------- Scenarios
s = feuille("Scénarios", "Scénarios d'échec et de réussite", "Changez les cases jaunes. Les quatre premiers cas partent de l'offre Lucid Flex 50K ; le dernier est à vous."); entete(s, 4, ["", "Échec total", "Challenge réussi, aucun retrait", "Un seul retrait", "Plusieurs retraits", "Votre cas"], [46, 18, 18, 18, 18, 18]); s.row_dimensions[4].height = 30
SC = [("Prix du premier achat", (130, 130, 130, 130, 174), EUR), ("Prix d'une nouvelle tentative", (80.75, 80.75, 80.75, 80.75, 119), '#,##0.00" $"'), ("Nombre de challenges tentés", (8, 6, 4, 3, 5), NB), ("Challenges réussis", (0, 1, 1, 2, 1), NB), ("Activation par compte réussi", (0, 0, 0, 0, 0), EUR), ("Abonnement par mois", (0, 0, 0, 0, 0), EUR), ("Mois payés", (0, 0, 0, 0, 0), NB), ("Données, logiciel, serveur sur la période", (0, 0, 0, 0, 0), EUR), ("Nombre de retraits", (0, 0, 1, 4, 1), NB), ("Montant moyen demandé par retrait", (0, 0, 800, 1000, 1000), EUR), ("Part gardée par vous", (.9, .9, .9, .9, .9), PC), ("Part des retraits réellement reçue", (1, 1, 1, 1, 1), PC)]
for i, (t, v, f) in enumerate(SC, 5):
    poser(s, i, 1, t); [poser(s, i, j, x, f, saisie=True) for j, x in enumerate(v, 2)]
for i, (t, f, fm) in enumerate([("Coûts totaux", "={c}5+({c}7-1)*{c}6+{c}8*{c}9+{c}10*{c}11+{c}12", EUR), ("Payouts nets", "={c}13*{c}14*{c}15*{c}16", EUR), ("Gain ou perte net", "={c}19-{c}18", EUR), ("ROI", "=({c}19-{c}18)/{c}18", PC), ("Taux de réussite par tentative", "=IF({c}7>0,{c}8/{c}7,0)", PC), ("Retraits nécessaires pour rembourser les coûts", "=IF({c}14*{c}15*{c}16>0,{c}18/({c}14*{c}15*{c}16),\"aucun retrait\")", '0.0')], 18):
    poser(s, i, 1, t, style="gras"); [poser(s, i, j, f.format(c=K(j)), fm, "gras") for j in range(2, 7)]
s.conditional_formatting.add("B20:F21", CellIsRule(operator="lessThan", formula=["0"], font=rouge)); s.freeze_panes = "B5"
poser(s, 25, 1, "À lire : les commissions et le glissement sont déjà dans les gains et pertes des trades. Un taux de réussite se lit toujours avec le nombre de tentatives.", style="note")

# ---------------------------------------------------------------- Suivi reel
s = feuille("Suivi réel", "Journal des vraies dépenses et des vrais retraits", "Une ligne par mouvement d'argent réel. Mettez « non » dans « Compter » pour ignorer une ligne."); TY = ["Achat d'évaluation", "Nouvelle tentative", "Activation", "Abonnement", "Données ou logiciel", "Payout demandé", "Payout encaissé"]
entete(s, 4, ["Total des lignes comptées", "Montant"], [34, 20, 24, 20, 16, 12, 44]); fin = 220
for i, t in enumerate(TY, 5): j = i if i < 10 else i - 1; poser(s, i if i < 10 else (11 if t == TY[5] else 10), 1, t); poser(s, i if i < 10 else (11 if t == TY[5] else 10), 2, f'=SUMIFS($E$18:$E${fin},$D$18:$D${fin},"{t}",$F$18:$F${fin},"oui")', EUR)
poser(s, 12, 1, "Coûts réels", style="gras"); poser(s, 12, 2, "=SUM(B5:B9)", EUR, "gras"); poser(s, 13, 1, "Gain ou perte réel", style="gras"); poser(s, 13, 2, "=B10-B12", EUR, "gras"); poser(s, 14, 1, "ROI réel", style="gras"); poser(s, 14, 2, '=IF(B12>0,(B10-B12)/B12,"aucune dépense")', PC, "gras"); poser(s, 15, 1, "Payouts demandés, non reçus"); poser(s, 15, 2, "=B11-B10", EUR)
entete(s, 17, ["Date", "Firme", "Offre", "Type", "Montant en $", "Compter", "Note"], [34, 20, 24, 24, 14, 12, 44]); [poser(s, 18, j, v, {1: "dd/mm/yyyy", 5: EUR}.get(j), saisie=True) for j, v in enumerate([datetime.date(2027, 1, 4), "Exemple", "Exemple 50K", TY[0], 130, "non", "Ligne d'exemple, à remplacer"], 1)]
for i in range(19, 60): [poser(s, i, j, None, {1: "dd/mm/yyyy", 5: EUR}.get(j), saisie=True) for j in range(1, 8)]
for col, f in (("D", "=Listes!$C$2:$C$8"), ("F", "=Listes!$D$2:$D$3")): dv = DataValidation(type="list", formula1=f, allow_blank=True); s.add_data_validation(dv); dv.add(f"{col}18:{col}{fin}")
s.freeze_panes = "A18"

# ---------------------------------------------------------------- Offres
s = feuille("Offres", "Règles des 37 offres calculées, et de Bulenox avec ses frais de données", "Relevées le 28 décembre 2026 dans des extraits de pages d'aide. « non trouvé » : la règle existe peut-être. À relire sur le site avant tout achat.")
R = lambda o: o["regles"]; TYPE = {STATIQUE: "fixe", SOIR: "suiveuse, calculée le soir", INTRA: "suiveuse, en séance"}
def val(d, ch, absent="aucune", fmt=lambda x: x):
    x = getattr(d["regles"], ch); vide = abs(x) >= INFINI or (ch in ("f_tampon", "f_jours", "f_gain_jour", "f_retrait_min", "jours_min", "mensuel_finance", "limite_jour_echec", "f_limite_jour_echec") and x == 0)
    return ("non trouvé" if ch in d["inconnus"] else absent) if vide else fmt(x)
CO = [("Offre", 40, lambda c, d: c), ("Firme", 18, lambda c, d: d["firme"]), ("Modèle", 30, lambda c, d: d["nom"]), ("Taille (K$)", 9, lambda c, d: d["taille"]), ("Robot", 30, lambda c, d: d["robot"]), ("Prix", 10, lambda c, d: R(d).prix), ("Nouvelle tentative", 11, lambda c, d: R(d).prix_suivant), ("Abonnement par mois", 12, lambda c, d: R(d).mensuel), ("Activation", 11, lambda c, d: R(d).activation), ("Objectif", 10, lambda c, d: R(d).objectif), ("Perte maximale", 10, lambda c, d: R(d).perte), ("Objectif / perte", 9, None), ("Type de perte", 22, lambda c, d: TYPE[R(d).type_perte]), ("Limite du jour", 11, lambda c, d: val(d, "limite_jour")), ("Jours minimum", 10, lambda c, d: val(d, "jours_min", "aucun")), ("Meilleur jour, au plus", 11, lambda c, d: val(d, "meilleur_jour")),
      ("Compte financé : perte maximale", 12, lambda c, d: R(d).f_perte), ("Compte financé : type", 22, lambda c, d: TYPE[R(d).f_type]), ("Compte financé : limite du jour", 12, lambda c, d: val(d, "f_limite_jour")), ("Réserve à garder", 11, lambda c, d: val(d, "f_tampon")), ("Jours gagnants avant retrait", 11, lambda c, d: val(d, "f_jours", "aucun")), ("Gain minimal d'un jour gagnant", 11, lambda c, d: val(d, "f_gain_jour", "sans objet")), ("Meilleur jour financé, au plus", 11, lambda c, d: val(d, "f_meilleur_jour")), ("Part du gain retirable", 10, lambda c, d: R(d).f_part_retirable if "f_part_retirable" not in d["inconnus"] else "non trouvé"), ("Retrait minimal", 10, lambda c, d: val(d, "f_retrait_min", "aucun")), ("Plafond du 1er retrait", 10, lambda c, d: val(d, "f_plafond_1", "aucun")), ("Plafond du 4e retrait et après", 11, lambda c, d: val(d, "f_plafond_suite", "aucun")), ("Retraits au plus par compte", 10, lambda c, d: val(d, "f_nombre_max", "aucun")), ("Votre part", 8, lambda c, d: R(d).part),
      ("Niveau de preuve", 34, lambda c, d: source(c)["niveau"]), ("Date des règles", 40, lambda c, d: source(c)["date"]), ("Pages", 60, lambda c, d: "\n".join(f"{a} : {u}" for a, u in source(c)["liens"])), ("Règles non trouvées (nombre)", 11, lambda c, d: len({"f_plafond" if x.startswith("f_plafond") else x for x in d["inconnus"]})), ("Lesquelles", 60, None)]
assert [K(j) for j, x in enumerate(CO, 1) if x[0].startswith("Règles non")] == ["AG"]; NOMS = dict(mensuel_finance="frais mensuels du compte financé", limite_jour="limite du jour en évaluation", f_limite_jour="limite du jour en compte financé", delai="durée maximale de l'évaluation", f_nombre_max="nombre maximal de retraits", jours_min="jours minimum", meilleur_jour="règle du meilleur jour", f_jours="jours gagnants avant retrait", f_part_retirable="part du gain retirable", f_tampon="réserve à garder", arret="arrêt de la perte suiveuse en évaluation", f_arret="arrêt de la perte suiveuse en compte financé", f_plafond="plafond par retrait", prix_suivant="prix d'une nouvelle tentative (compté au prix plein)", f_retrait_min="retrait minimal", f_meilleur_jour="meilleur jour en compte financé", f_gain_jour="gain minimal d'un jour gagnant", f_plafond_suite="plafond après le troisième retrait")
entete(s, 4, [c[0] for c in CO], [c[1] for c in CO]); s.row_dimensions[4].height = 58; money = {6, 7, 8, 9, 10, 11, 14, 17, 19, 20, 22, 25, 26, 27}
for i, (c, d) in enumerate(OFFRES.items(), 5):
    for j, (t, w, f) in enumerate(CO, 1):
        v = f"=J{i}/K{i}" if t == "Objectif / perte" else ", ".join(NOMS[x] for x in dict.fromkeys(d["inconnus"]) if x in NOMS) if t == "Lesquelles" else f(c, d); poser(s, i, j, v, EUR if j in money and not isinstance(v, str) else PC if j in (16, 23, 24, 29) and not isinstance(v, str) else D2 if t == "Objectif / perte" else None, "gras" if j == 1 else "norm")
for d in OFFRES.values(): assert all(x in NOMS or x.startswith("f_plafond_") for x in d["inconnus"]), d["inconnus"]
s.freeze_panes = "B5"; s.auto_filter.ref = f"A4:{K(len(CO))}{4 + len(OFFRES)}"
s = feuille("Autres firmes", "Offres non calculées", "Robot interdit, ou prix et règles incomplets. Elles restent visibles pour ne pas les oublier."); entete(s, 4, ["Firme", "Offre", "Robot", "Prix", "Objectif / perte maximale", "À savoir", "Page", "Type de source"], [24, 38, 36, 38, 34, 60, 60, 12])
for i, l in enumerate(AUTRES, 5): [poser(s, i, j, v, style="gras" if j == 1 else "norm") for j, v in enumerate(l, 1)]
s.freeze_panes = "B5"

# ---------------------------------------------------------------- Familles et cartographie
nC = len(CARTE); ref = lambda c: f"Cartographie!${c}$5:${c}${4 + nC}"; s = feuille("Familles", "Les 22 familles explorées ou vides", "Totaux calculés depuis la feuille Cartographie."); ET = ["invalidée", "incertaine", "jamais jugée", "référence", "outil"]; entete(s, 4, ["Code", "Famille", "Idées", "Expériences", *[f"Idées : {x}" for x in ET]], [8, 40, 10, 13, 12, 12, 12, 12, 12]); s.row_dimensions[4].height = 30
for i, (c, n) in enumerate(FAMILLES.items(), 5): poser(s, i, 1, c, style="gras"); poser(s, i, 2, n); poser(s, i, 3, f"=COUNTIF({ref('C')},A{i})", NB); poser(s, i, 4, f"=SUMIFS({ref('H')},{ref('C')},A{i})", NB); [poser(s, i, 5 + j, f'=COUNTIFS({ref("C")},A{i},{ref("I")},"{x}")', NB) for j, x in enumerate(ET)]
r = 5 + len(FAMILLES); poser(s, r, 2, "Total", style="gras"); [poser(s, r, j, f"=SUM({K(j)}5:{K(j)}{r - 1})", NB, "gras") for j in range(3, 10)]; s.freeze_panes = "C5"
s = feuille("Cartographie", "Les 177 idées déjà explorées", "Une ligne par idée. Avant de proposer un essai, chercher ici : la même idée sous un autre nom ne compte pas comme nouvelle."); entete(s, 4, ["N°", "Idée", "Code famille", "Famille", "Source d'information", "Marché principal", "Durée du pari", "Expériences", "État", "Ce qui manque au dossier (expériences)"], [7, 64, 9, 34, 36, 26, 20, 12, 14, 44]); MQ, _, _ = lire_manques()
for i, x in enumerate(CARTE, 5):
    for j, v in enumerate([x["n"], x["idee"], x["famille"], FAMILLES[x["famille"]], SOURCES[x["source"]], MARCHES[x["marche"]], HORIZONS[x["horizon"]], len(x["exp"]), x["etat"], ", ".join(f"{c} ({v})" for c, v in MQ[x["n"]][1].most_common()) if x["n"] in MQ else None], 1): poser(s, i, j, v, style="gras" if j == 2 else "norm")
s.freeze_panes = "C5"; s.auto_filter.ref = f"A4:J{4 + nC}"

# ---------------------------------------------------------------- Hypotheses, budget d'erreur, puissance
s = feuille("Hypothèses", "Les 12 nouvelles fiches", "Aucune n'a encore été testée. Le numéro d'essai fixe le seuil (feuille Budget d'erreur). Le verdict apparaît quand le t net est saisi."); H_ = ["Code", "Nom", "Famille", "Décision", "Mécanisme", "Qui paie", "Preuve publiée", "Contre-preuve", "Ce qui la distingue de nos essais", "Données", "État des données", "Observations", "Règle envisagée", "Référence au hasard", "Arrêt", "Suite", "Ce que l'échec apprend", "Compte", "Chance selon le statisticien", "Essai n°", "Seuil t", "t net observé", "Verdict"]
entete(s, 4, H_, [9, 32, 26, 28, 46, 34, 46, 44, 44, 44, 26, 30, 56, 40, 40, 44, 44, 36, 12, 9, 9, 11, 26]); s.row_dimensions[4].height = 30; ESSAI = {"LAB-01": 1, "LAB-05": 2, "LAB-02": 3, "LAB-04": 4}
for i, h in enumerate(HYP, 5):
    for j, v in enumerate([h["id"], h["nom"], h["famille"], h["decision"], h["mecanisme"], h["qui_paie"], h["preuve"], h["contre_preuve"], h["difference"], h["donnees"], h["etat_donnees"], h["observations"], h["regle_envisagee"], h["reference_au_hasard"], h["arret"], h["suite"], h["ce_que_l_echec_apprend"], h["compte"], "sans objet" if h["vague"] == "observation" else h["chance_selon_statisticien_pct"] / 100], 1): poser(s, i, j, v, PC if j == 19 else None, "gras" if j < 3 else "norm")
    poser(s, i, 20, ESSAI.get(h["id"]), "0", saisie=True); poser(s, i, 21, f"=IF(T{i}=\"\",\"\",INDEX('Budget d''erreur'!$C$5:$C$44,T{i}))", D2); poser(s, i, 22, None, D2, saisie=True); poser(s, i, 23, f'=IF(V{i}="","pas encore testée",IF(V{i}>=3.7,"à suivre en priorité",IF(V{i}>=U{i},"à suivre sans argent","rejetée")))', style="gras")
s.freeze_panes = "C5"; poser(s, 19, 1, "Passer le seuil ne suffit pas : les autres contrôles restent obligatoires. « En priorité » : t d'au moins 3,7, la barre qui tient compte des 453 expériences passées. Le mot « solide » n'apparaît jamais ici : il faut d'abord réussir le suivi futur sans argent.", style="note")
s = feuille("Budget d'erreur", "Le seuil à passer pour chaque nouvel essai", "Chaque variante compte comme un essai. Le compteur ne revient jamais à zéro. Somme des risques d'erreur : toujours sous 5 %."); entete(s, 4, ["Essai n°", "Risque accordé", "Seuil t", "Risque cumulé", "Fiche"], [10, 16, 12, 16, 44]); poser(s, 4, 7, "Risque total", style="gras"); poser(s, 4, 8, .05, PC, saisie=True); poser(s, 5, 7, "Seuil minimal", style="gras"); poser(s, 5, 8, 2.5, D2, saisie=True); s.column_dimensions["G"].width = 16
NE = {v: k for k, v in ESSAI.items()}
for i in range(5, 45): k = i - 4; poser(s, i, 1, k, "0", "gras"); poser(s, i, 2, f"=$H$4/(A{i}*(A{i}+1))", "0.000%"); poser(s, i, 3, f"=MAX($H$5,-NORMSINV(B{i}))", D2); poser(s, i, 4, f"=SUM(B$5:B{i})", "0.00%"); poser(s, i, 5, f"{NE[k]} : {next(h['nom'] for h in HYP if h['id'] == NE[k])}" if k in NE else None)
s.freeze_panes = "A5"
s = feuille("Puissance", "Ce que nos données peuvent voir", "t attendu = Sharpe net × racine du nombre d'années. Un test qui n'a presque aucune chance de voir l'effet n'apprend rien."); entete(s, 4, ["Vos valeurs", "Valeur"], [52, 16, 4, 22, 14, 14, 14, 14])
for i, (t, v, f, sa) in enumerate([("Sharpe net supposé", 1, D2, True), ("Années de données neuves", 2.4, "0.0", True), ("Seuil t à passer", 2.5, D2, True), ("t attendu", "=B5*SQRT(B6)", D2, False), ("Chance de voir l'effet s'il est vrai", "=1-NORMSDIST(B7-B8)", PC, False), ("Années nécessaires pour le voir 8 fois sur 10", "=((B7+NORMSINV(0.8))/B5)^2", "0.0", False)], 5): poser(s, i, 1, t, style="norm" if sa else "gras"); poser(s, i, 2, v, f, "norm" if sa else "gras", saisie=sa)
entete(s, 4, ["Chance de voir l'effet", "2,4 ans", "6,3 ans", "10,75 ans", "16 ans"], c0=4)
for j, a in enumerate((2.4, 6.3, 10.75, 16), 5): poser(s, 5, j, a, "0.00", saisie=True)
poser(s, 5, 4, "Années"); 
for i, sh in enumerate((.5, 1, 1.5, 2, 3), 6): poser(s, i, 4, sh, '"Sharpe net "0.0', "gras"); [poser(s, i, j, f"=1-NORMSDIST($B$7-$D{i}*SQRT({K(j)}$5))", PC) for j in range(5, 9)]
entete(s, 13, ["Un résultat positif est-il vrai ?", "Valeur"])
for i, (t, v, f, sa) in enumerate([("Part d'idées vraies dans la famille", .05, PC, True), ("Chance de voir un effet vrai", .5, PC, True), ("t observé", 2.5, D2, True), ("Chance que le résultat soit vrai", "=B14*B15/(B14*B15+(1-B14)*(1-NORMSDIST(B16)))", PC, False)], 14): poser(s, i, 1, t, style="norm" if sa else "gras"); poser(s, i, 2, v, f, "norm" if sa else "gras", saisie=sa)

# ---------------------------------------------------------------- Simulation et listes
s = feuille("Simulation", "Sorties du simulateur (532 cas)", "37 offres et une variante × 2 lectures × 7 avantages, 40 000 années par cas. Gains théoriques. Ne pas modifier : les autres feuilles lisent ici.")
TI = dict(cle="Clé", offre="Offre", lecture="Lecture", avantage="Avantage", chance="Part de trades gagnants", k="Objectif (× risque)", risque_eval="Risque par trade, évaluation", risque_finance="Risque par trade, financé", premier_achat="Premier achat", nouvelles_tentatives="Nouvelles tentatives", activations="Activations", abonnements="Abonnements", cout="Coûts totaux", tentatives="Challenges tentés", reussites="Challenges réussis", comptes_payes="Comptes ayant payé", retraits="Retraits", verse="Payouts simulés", net="Gain net", roi="ROI", un_retrait="Au moins un retrait", annee_gagnante="Année en gain", net_median="Net médian", net_p10="Net, 1 sur 10 pire", net_p90="Net, 1 sur 10 mieux", premier_retrait="Séance du 1er retrait")
entete(s, 4, [TI[c] for c in COL], [58, 40, 15, 12] + [13] * (len(COL) - 4)); s.row_dimensions[4].height = 44
for i, x in enumerate(SIM, 5):
    for j, c in enumerate(COL, 1):
        v = f'=B{i}&"|"&C{i}&"|"&D{i}' if c == "cle" else LEC[x["lecture"]] if c == "lecture" else AV[x["avantage"]] if c == "avantage" else x[c]
        if isinstance(v, float): v = round(v, 4)
        poser(s, i, j, v, "0.0%" if c == "chance" else PC if c in ("un_retrait", "annee_gagnante", "roi") else EUR if c in ("risque_eval", "risque_finance", "premier_achat", "nouvelles_tentatives", "activations", "abonnements", "cout", "verse", "net", "net_median", "net_p10", "net_p90") else "0.00" if c in ("tentatives", "reussites", "comptes_payes", "retraits") else None)
s.freeze_panes = "E5"
s = W.create_sheet("Listes"); entete(s, 1, ["Avantages", "Lectures", "Types", "Compter"], [16, 18, 24, 10])
for j, l in enumerate((list(AV.values()), list(LEC.values()), TY, ["oui", "non"]), 1): [poser(s, i, j, v) for i, v in enumerate(l, 2)]
s.sheet_state = "hidden"
for s in W: s.page_setup.orientation = "landscape"; s.page_setup.fitToWidth = 1; s.page_setup.fitToHeight = 0; s.sheet_properties.pageSetUpPr.fitToPage = True
W.active = 0; W.save(f"{P}/quantlab/livrable/laboratoire-fluxes.xlsx"); print([s.title for s in W])
