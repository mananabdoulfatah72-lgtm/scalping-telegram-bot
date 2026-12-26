"""Hypotheses de la phase 5, inscrites avant tout calcul."""
import registre as G
C = "p de Clark-West par seance, signes tires au hasard, corrige par Holm sur 19 essais < 5 % ; puis comparaison du meilleur decile aux frais"
G.hypothese("P5-RENDEMENT", "Le flux et le premier niveau du carnet du NQ ajoutent de l'information sur le mouvement du prix milieu des 1, 5, 15 et 30 minutes suivantes, au-dela de l'heure, des rendements passes et de la volatilite.",
            "Les gros ordres sont decoupes et les teneurs de marche ajustent leurs prix avec retard.", "teneurs de marche lents, ordres presses", ["flux signe 1/5/15/30 min", "carnet niveau 1 et ecart", "OFI de Cont 1/5 min", "intensite et volume relatifs"], "mouvement du milieu divise par la volatilite connue", "1, 5, 15, 30 minutes", ["NQ"], C, 16, famille="P5", debut_du_prix="premiere seconde de la minute suivante")
G.hypothese("P5-VOLATILITE", "Le flux, le carnet et l'intensite ajoutent de l'information sur la volatilite des 15 minutes suivantes, au-dela de l'heure et de la volatilite passee.",
            "L'activite et la perte de liquidite precedent les mouvements.", "vendeurs de volatilite", ["flux absolu", "carnet niveau 1 et ecart", "intensite et volume relatifs"], "log de la volatilite realisee", "15 minutes", ["NQ"], C, 3, famille="P5")
