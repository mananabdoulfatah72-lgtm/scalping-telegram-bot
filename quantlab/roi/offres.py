"""Offres du 28 decembre 2026, telles que lues par les quatre chercheurs, puis completees par une verification sur les sites officiels (extraits de pages d'aide ; pages non ouvertes en entier).
Regle de lecture : une regle introuvable n'est jamais inventee. Elle est traitee comme absente ET inscrite dans `inconnus` ; une absence confirmee est dans `absents`.
Un champ sans valeur, sans absence confirmee et sans inconnue declaree fait echouer le chargement."""
from dataclasses import fields
from moteur import Offre, STATIQUE, SOIR, INTRA, INFINI
I = INFINI
SANS = dict(arret=I, limite_jour=I, limite_jour_echec=0, jours_min=0, meilleur_jour=I, delai=I, mensuel_finance=0, f_arret=I, f_limite_jour=I, f_limite_jour_echec=0, f_tampon=0, f_seuil=0, f_jours=0, f_gain_jour=0,
            f_meilleur_jour=I, f_part_retirable=1, f_retrait_min=0, f_plafond_1=I, f_plafond_2=I, f_plafond_3=I, f_plafond_suite=I, f_plancher_apres=-I, f_nombre_max=I, f_gain_cycle=-I)
# effets joints : ces champs n'ont de sens que si une autre regle existe
LIES = dict(limite_jour_echec="limite_jour", f_limite_jour_echec="f_limite_jour", f_gain_jour="f_jours", f_seuil="f_tampon")
OFFRES = {}


def offre(cle, firme, nom, taille, robot, inconnus, absents, plafond=None, **v):
    if plafond is not None: v.update(f_plafond_1=plafond, f_plafond_2=plafond, f_plafond_3=plafond, f_plafond_suite=plafond)
    if "f_plafond" in inconnus: inconnus = inconnus + ["f_plafond_1", "f_plafond_2", "f_plafond_3", "f_plafond_suite"]
    if "f_plafond" in absents: absents = absents + ["f_plafond_1", "f_plafond_2", "f_plafond_3", "f_plafond_suite"]
    noms = [f.name for f in fields(Offre)]
    assert not set(v) - set(noms), (cle, set(v) - set(noms))
    manque = [n for n in noms if n not in v]
    for n in manque:
        assert n in SANS, (cle, n, "champ obligatoire")
        lie = LIES.get(n)
        assert n in inconnus or n in absents or (lie and lie in manque), (cle, n, "ni valeur, ni absence confirmee, ni inconnue declaree")
    assert cle not in OFFRES
    OFFRES[cle] = dict(firme=firme, nom=nom, taille=taille, robot=robot, inconnus=[x for x in inconnus if x in manque or x.startswith("f_plafond") or x in v], regles=Offre(**{n: v[n] if n in v else SANS[n] for n in noms}))


# ---------------------------------------------------------------- Topstep : abonnement mensuel, plancher bloque au depart, puis a 0 apres le premier retrait
for t, prix, obj, perte, plaf in ((50, 49, 3000, 2000, 2000), (100, 99, 6000, 3000, 3000), (150, 199, 9000, 4500, 5000)):
    for suffixe, p, act in (("", prix, 149), (" sans activation", {50: 95, 100: 149, 150: 229}[t], 0)):
        offre(f"Topstep {t}K{suffixe}", "Topstep", "Combine standard" + suffixe, t, "oui", ["mensuel_finance", "limite_jour", "f_limite_jour", "delai", "f_nombre_max"], ["f_tampon", "f_meilleur_jour", "f_gain_cycle"], plaf,
              prix=p, prix_suivant=p, mensuel=p, objectif=obj, perte=perte, type_perte=SOIR, arret=0, jours_min=2, meilleur_jour=.55, activation=act, f_perte=perte, f_type=SOIR, f_arret=0,
              f_jours=5, f_gain_jour=150, f_part_retirable=.5, f_retrait_min=125, f_plancher_apres=0, part=.9)
# ---------------------------------------------------------------- Lucid Flex et Pro : paiement unique
for t, prix, reset, obj, perte, gj, plaf in ((25, 76, 45, 1250, 1000, 100, 1000), (50, 130, 80.75, 3000, 2000, 150, 2000), (100, 225, 140, 6000, 3000, 200, 2500), (150, 315, 175, 9000, 4500, 250, 3000)):
    offre(f"Lucid Flex {t}K", "Lucid Trading", "LucidFlex", t, "oui", ["jours_min", "mensuel_finance", "delai"], ["limite_jour", "f_limite_jour", "f_tampon", "f_meilleur_jour", "f_plancher_apres"], plaf,
          prix=prix, prix_suivant=reset, mensuel=0, objectif=obj, perte=perte, type_perte=SOIR, arret=100, meilleur_jour=.40, activation=0, f_perte=perte, f_type=SOIR, f_arret=100,
          f_jours=5, f_gain_jour=gj, f_part_retirable=.5, f_retrait_min=500, f_nombre_max=5, f_gain_cycle=0, part=.9)
offre("Lucid Pro 25K", "Lucid Trading", "LucidPro", 25, "oui", ["jours_min", "meilleur_jour", "f_nombre_max", "mensuel_finance", "f_jours", "delai"], ["limite_jour", "f_limite_jour", "f_part_retirable", "f_plancher_apres", "f_seuil"],
      prix=117.43, prix_suivant=82, mensuel=0, objectif=1250, perte=1000, type_perte=SOIR, arret=100, activation=0, f_perte=1000, f_type=SOIR, f_arret=100, f_tampon=1100, f_meilleur_jour=.40, f_retrait_min=500,
      f_plafond_1=1000, f_plafond_2=1500, f_plafond_3=1500, f_plafond_suite=1500, f_gain_cycle=250, part=.9)
# ---------------------------------------------------------------- Tradeify : Select puis Flex, Select puis Daily, Growth Gauntlet
for t, prix, reset, obj, perte, plaf, dl, dt, dp, gj, pd in ((25, 109, 75, 1500, 1000, 1250, 500, 1100, 600, 100, 1000), (50, 174, 119, 3000, 2000, 2500, 1000, 2100, 1250, 150, 2000), (100, 265, 169, 6000, 3000, 3500, 1250, 2600, 1750, 200, 2500), (150, 369, 239, 9000, 4500, 4500, 1750, 3600, 2500, 250, 3500)):
    base = dict(prix=prix, prix_suivant=reset, mensuel=0, objectif=obj, perte=perte, type_perte=SOIR, jours_min=3, meilleur_jour=.40, f_type=SOIR, f_arret=100, f_retrait_min=250, part=.9)
    offre(f"Tradeify Select Flex {t}K", "Tradeify", "Select puis Flex", t, "oui, avec preuve de propriété", ["mensuel_finance", "f_nombre_max", "delai"], ["arret", "limite_jour", "f_limite_jour", "f_tampon", "f_meilleur_jour", "f_plancher_apres"], plaf,
          activation=0, f_perte=perte, f_jours=5, f_gain_jour=gj, f_part_retirable=.5, f_gain_cycle=0, **base)
    offre(f"Tradeify Select Daily {t}K", "Tradeify", "Select puis Daily", t, "oui, avec preuve de propriété", ["f_jours", "mensuel_finance", "f_nombre_max", "delai", "f_part_retirable"], ["arret", "limite_jour", "f_meilleur_jour", "f_plancher_apres", "f_seuil", "f_gain_cycle"], dp,
          activation=0, f_perte=pd, f_limite_jour=dl, f_limite_jour_echec=0, f_tampon=dt, **base)      # simplification : la limite « 2 fois le gain depuis le dernier retrait » n'est pas jouee
for t, prix, obj, perte, fl, mini, plaf in ((25, 89, 1500, 1000, 600, 250, 1000), (50, 136, 3000, 2000, 1250, 500, 1500), (100, 243, 6000, 3500, 2500, 1000, 2000), (150, 384, 9000, 5000, 3750, 1500, 2500)):
    k = dict(f_limite_jour=fl, f_limite_jour_echec=0, f_retrait_min=mini); k.update(dict(limite_jour=fl, limite_jour_echec=0) if t == 25 else {})   # effet lu : pause jusqu'a 18 h, heure de New York
    offre(f"Tradeify Growth {t}K", "Tradeify", "Growth Gauntlet", t, "oui, avec preuve de propriété", ["f_tampon", "mensuel_finance"] + ([] if t == 25 else ["limite_jour"]), ["arret", "delai", "f_jours", "meilleur_jour", "jours_min", "f_part_retirable", "f_seuil", "f_gain_cycle"], plaf,
          prix=prix, prix_suivant=prix, mensuel=0, objectif=obj, perte=perte, type_perte=SOIR, activation=0, f_perte=perte, f_type=SOIR, f_arret=100, f_meilleur_jour=.40, f_plancher_apres=100, f_nombre_max=5, part=.9, **k)
# ---------------------------------------------------------------- MyFundedFutures : Rapid (financé intraday), Rapid EOD, Pro, Signature statique
for t, prix, obj, perte, tamp in ((25, 145, 1500, 1000, 1100), (50, 209, 3000, 2000, 2100), (100, 356, 6000, 3000, 3100), (150, 463, 9000, 4500, 4600)):
    k = dict(f_arret=100) if t in (25, 50) else {}
    offre(f"MFFU Rapid {t}K", "MyFundedFutures", "Rapid (financé : suiveuse en séance)", t, "oui", ["arret", "f_plafond", "f_jours", "f_nombre_max", "mensuel_finance", "delai", "prix_suivant"] + ([] if t in (25, 50) else ["f_arret"]), ["limite_jour", "f_limite_jour", "f_meilleur_jour", "f_part_retirable", "f_plancher_apres", "f_gain_cycle"],
          prix=prix, prix_suivant=prix, mensuel=0, objectif=obj, perte=perte, type_perte=SOIR, jours_min=2, meilleur_jour=.50, activation=0, f_perte=perte, f_type=INTRA, f_tampon=tamp, f_seuil=tamp + 500, f_retrait_min=500, part=.9, **k)
offre("MFFU Rapid EOD 50K", "MyFundedFutures", "Rapid EOD", 50, "oui", ["arret", "f_arret", "f_plafond", "f_jours", "f_nombre_max", "mensuel_finance", "delai", "prix_suivant", "f_retrait_min"], ["limite_jour", "f_limite_jour", "f_meilleur_jour", "f_part_retirable", "f_plancher_apres", "f_seuil"],
      prix=225, prix_suivant=225, mensuel=0, objectif=3000, perte=2000, type_perte=SOIR, jours_min=4, meilleur_jour=.30, activation=0, f_perte=2000, f_type=SOIR, f_tampon=2100, f_gain_cycle=500, part=.9)
offre("MFFU Pro 50K", "MyFundedFutures", "Pro (refonte)", 50, "oui", ["arret", "f_arret", "meilleur_jour", "f_jours", "mensuel_finance", "delai", "prix_suivant", "f_meilleur_jour"], ["limite_jour", "f_limite_jour", "f_plafond", "f_part_retirable", "f_seuil", "f_gain_cycle"],
      prix=265, prix_suivant=265, mensuel=0, objectif=3000, perte=2000, type_perte=SOIR, jours_min=2, activation=0, f_perte=2000, f_type=SOIR, f_tampon=2100, f_retrait_min=1000, f_plancher_apres=100, f_nombre_max=3, part=.8)
for t, prix, obj, perte, mini in ((5, 75, 500, 250, 100), (10, 140, 1000, 500, 250), (20, 280, 2000, 1000, 250)):
    offre(f"MFFU Signature {t}K", "MyFundedFutures", "Signature (perte statique)", t, "oui", ["f_plafond", "f_nombre_max", "mensuel_finance", "delai", "prix_suivant"], ["f_tampon", "f_jours", "arret", "f_arret", "limite_jour", "f_limite_jour", "jours_min", "meilleur_jour", "f_meilleur_jour", "f_part_retirable", "f_plancher_apres", "f_gain_cycle"],
          prix=prix, prix_suivant=prix, mensuel=0, objectif=obj, perte=perte, type_perte=STATIQUE, activation=0, f_perte=perte, f_type=STATIQUE, f_retrait_min=mini, part=.8)
# ---------------------------------------------------------------- Bulenox option 2 : 30 jours, activation, 10 jours, reserve
for t, prix, act, obj, perte, lj, res, plaf in ((25, 145, 143, 1500, 1500, 500, 1600, 1000), (50, 175, 148, 3000, 2500, 1100, 2600, 1500), (100, 215, 248, 6000, 3000, 2200, 3100, 1750), (150, 325, 498, 9000, 4500, 3300, 4600, 2000)):
    for suffixe, mens in (("", 0), (" avec données et logiciel", 216)):
        if suffixe and t != 50: continue
        offre(f"Bulenox option 2 {t}K{suffixe}", "Bulenox", "Qualification option 2" + suffixe, t, "oui", ["arret", "f_gain_jour", "f_plafond_suite", "f_limite_jour", "f_nombre_max", "mensuel_finance", "meilleur_jour"], ["jours_min", "f_seuil", "f_part_retirable", "f_plancher_apres", "f_gain_cycle"],
              prix=prix, prix_suivant=78, mensuel=0, objectif=obj, perte=perte, type_perte=SOIR, limite_jour=lj, limite_jour_echec=0, delai=21, activation=act, mensuel_finance=mens, f_perte=perte, f_type=SOIR, f_arret=100,
              f_tampon=res, f_jours=10, f_gain_jour=0, f_meilleur_jour=.40, f_retrait_min=1000, f_plafond_1=plaf, f_plafond_2=plaf, f_plafond_3=plaf, part=.9)
# ---------------------------------------------------------------- Phidias Fundamental (robot automatique interdit ; prix avec code promotionnel, 580 $ au catalogue)
offre("Phidias Fundamental 50K", "Phidias", "Fundamental", 50, "non : semi-automatique surveillé seulement", ["arret", "f_retrait_min", "f_nombre_max", "mensuel_finance", "delai", "prix_suivant"], ["f_tampon", "f_limite_jour", "limite_jour", "meilleur_jour", "f_part_retirable", "f_plancher_apres", "f_gain_cycle"], 2000,
      prix=116, prix_suivant=116, mensuel=0, objectif=4000, perte=2500, type_perte=SOIR, jours_min=3, activation=149, f_perte=2500, f_type=SOIR, f_arret=100, f_seuil=2600, f_jours=10, f_gain_jour=150, f_meilleur_jour=.30, part=.8)

if __name__ == "__main__":
    print(len(OFFRES), "offres chargees ;", sum(len(o["inconnus"]) for o in OFFRES.values()), "regles inconnues declarees")
    for k, o in OFFRES.items(): print(f"{k:42} {o['taille']:4}K objectif/perte {o['regles'].objectif / o['regles'].perte:4.2f}  prix {o['regles'].prix:5.0f}  inconnues : {', '.join(o['inconnus'])}")
