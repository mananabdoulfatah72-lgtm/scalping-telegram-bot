"""Le moteur contre des formules exactes. Marche au hasard sans frais ni avantage, puis avec avantage."""
import dataclasses, math, time
import numpy as np
from moteur import *
t0 = time.time()
base = Offre(prix=100, prix_suivant=100, mensuel=0, objectif=3000, perte=2000, type_perte=STATIQUE, arret=INFINI, limite_jour=INFINI, limite_jour_echec=0, jours_min=0, meilleur_jour=1, delai=INFINI, activation=0, mensuel_finance=0, f_perte=2000, f_type=STATIQUE, f_arret=INFINI,
             f_limite_jour=INFINI, f_limite_jour_echec=0, f_tampon=0, f_seuil=0, f_jours=0, f_gain_jour=0, f_meilleur_jour=INFINI, f_part_retirable=1, f_retrait_min=0, f_plafond_1=INFINI, f_plafond_2=INFINI, f_plafond_3=INFINI, f_plafond_suite=INFINI, f_plancher_apres=-INFINI, f_nombre_max=1, part=1, f_gain_cycle=-INFINI)
r = lambda **k: dataclasses.replace(base, **k); N = 60000; pb = 0
def taux(o, R, frais=0., gain_r=1, chance=None, trades=1):
    ok, s = reussites(vecteur(o), float(R), float(frais), int(M_PAS * gain_r), pas_montant(gain_r, chance or chance_neutre(gain_r)), chance or chance_neutre(gain_r), trades, N, 1); return ok.mean(), s.mean()
def juge(nom, vu, exact, tol=None):
    global pb
    se = math.sqrt(exact * (1 - exact) / N); z = (vu - exact) / se; bon = abs(z) < 4 if tol is None else abs(vu - exact) < tol; pb += not bon
    print(f"{'ok ' if bon else 'NON'} {nom:74s} vu {vu:.4f}  exact {exact:.4f}  ecart {z:+.1f} erreurs-types")
# 1. statique, sans avantage : D / (D + T)
juge("statique 2000/3000, sans avantage", taux(base, 100)[0], 2000 / 5000)
juge("statique 2500/3000, objectif double du stop", taux(r(perte=2500), 100, gain_r=2)[0], .4545, tol=.012)   # depassement possible de l'objectif (100 $)
# 2. statique avec avantage : ruine du joueur, pas de 100 $
p = .55; q = (1 - p) / p; juge("statique 2000/3000, 55 % de trades gagnants", taux(base, 100, chance=p)[0], (1 - q ** 20) / (1 - q ** 50))
# 3. suiveuse intraday sans arret : exp(-T/D) quand le pas tend vers zero ; formule discrete exacte : (1 - 1/(m+1))^n, m = D/pas, n = T/pas
pas = 100 / M_PAS; m = 2000 / pas; n = 3000 / pas
juge("suiveuse intraday sans arret, pas de 12,5 $", taux(r(type_perte=INTRA), 100)[0], None or (m / (m + 1)) ** n, tol=.02)
# 4. suiveuse intraday arretee a zero : (m/(m+1))^m puis D/T
juge("suiveuse intraday arretee au depart", taux(r(type_perte=INTRA, arret=0), 100)[0], (m / (m + 1)) ** m * 2000 / 3000, tol=.02)
# 5. suiveuse du soir : le plancher ne monte que de trade en trade (1 par seance), pas de 100 $ : (20/21)^30
juge("suiveuse du soir sans arret, 1 trade par seance", taux(r(type_perte=SOIR), 100)[0], (20 / 21) ** 30)
juge("suiveuse du soir arretee au depart", taux(r(type_perte=SOIR, arret=0), 100)[0], (20 / 21) ** 20 * 20 / 30)
# 6. duree moyenne sans avantage, statique : D*T/R^2 seances
_, s = taux(base, 100); print(f"{'ok ' if abs(s / 600 - 1) < .02 else 'NON'} duree moyenne statique : {s:.1f} seances, exact 600"); pb += abs(s / 600 - 1) >= .02
# 7. compte finance, jeu equitable : esperance du retrait + solde final = 0. Un seul retrait de tout le gain au-dela de 2000 $, statique : P = D/(D+S), verse S
o = r(f_seuil=2000, f_nombre_max=1); c = comptes(vecteur(o), 100., 0., M_PAS, .5, .5, 1, 0., 10 ** 7, N, 5); juge("finance : retrait a +2000 $, statique 2000 $", (c[:, 1] > 0).mean(), .5); print(f"    verse en moyenne {c[:, 0].mean():.0f} $ (exact 1000)"); pb += abs(c[:, 0].mean() - 1000) > 12
# 8. martingale generale avec regles compliquees : E[retraits bruts] = E[perte finale]. Compte perdu : solde final = plancher
o = r(f_type=SOIR, f_arret=0, f_jours=5, f_gain_jour=150, f_part_retirable=.5, f_plafond_1=2000, f_plafond_2=2000, f_plafond_3=2000, f_plafond_suite=2000, f_nombre_max=INFINI, f_retrait_min=125, f_plancher_apres=0)
c = comptes(vecteur(o), 200., 0., M_PAS, .5, .5, 1, 0., 10 ** 7, N, 6); print(f"    regles completes, sans avantage ni frais : verse {c[:, 0].mean():.0f} $ par compte finance ; borne exacte : au plus 2000 $ ; tous perdus {c[:, 4].mean():.3f}"); pb += not (0 < c[:, 0].mean() < 2000)
# 9. limite du jour : jamais franchie
o = r(limite_jour=150, type_perte=SOIR, arret=0); a, s = taux(o, 100, trades=5); print(f"    limite du jour 150 $, 5 trades de 100 $ : {a:.3f} de reussite, {s:.0f} seances")
print(f"\n{pb} controle(s) en echec ; {time.time() - t0:.0f} s"); raise SystemExit(int(pb > 0))
