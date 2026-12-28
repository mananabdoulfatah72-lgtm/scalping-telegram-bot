"""Grille du modele economique. Gains THEORIQUES : l'avantage (Sharpe annuel net) est choisi, pas mesure.
Un trade par seance, stop de 150 $ par contrat (75 points sur le micro Nasdaq), frais de 3 $ par aller-retour = 2 % du stop. Nombre de contrats entier."""
import json, math, os, sys, time
import numpy as np
from moteur import *
from offres import OFFRES
P = os.environ["P"]; STOP, FRAIS = 150., .02; AVANTAGES = (0., .5, 1., 1.5, 2., 3.); GARDE = .5; HORIZON = 252
def chance_pour(s, k):
    """chance de gagner qui donne un Sharpe annuel net s (un trade par seance)"""
    a, b = .01, .99
    for _ in range(100):
        m = (a + b) / 2
        if sharpe(Methode(k, m, FRAIS, 1, .1, .1, GARDE)) < s: a = m
        else: b = m
    return (a + b) / 2
def tailles(perte):
    """contrats possibles : au moins 1, au plus 40 % de la perte maximale risques sur un trade"""
    return [n for n in (1, 2, 3, 4, 6, 8, 12) if n == 1 or n * STOP <= .40 * perte]
def bilan(a, n):
    v, c = a[:, 4], a[:, 5]; net = v - c; pr = a[:, 6]
    return dict(tentatives=a[:, 0].mean(), reussites=a[:, 1].mean(), comptes_payes=a[:, 2].mean(), retraits=a[:, 3].mean(), verse=v.mean(), cout=c.mean(), net=net.mean(), roi=(v.mean() - c.mean()) / c.mean(), err_verse=v.std() / n ** .5,
        un_retrait=(pr >= 0).mean(), annee_gagnante=(net > 0).mean(), net_median=float(np.median(net)), net_p10=float(np.quantile(net, .1)), net_p90=float(np.quantile(net, .9)), premier_retrait=float(np.median(pr[pr >= 0])) if (pr >= 0).any() else None, par_tentative=a[:, 1].sum() / a[:, 0].sum())
def calcul(cle, s, k, ne, nf, n, graine):
    o = OFFRES[cle]["regles"]; m = Methode(k, chance_pour(s, k), FRAIS, 1, ne * STOP / o.perte, nf * STOP / o.f_perte, GARDE)
    return dict(offre=cle, sharpe=s, k=k, contrats_eval=ne, contrats_finance=nf, chance=round(m.chance, 4), **bilan(simuler(o, m, HORIZON, n, graine), n))
if __name__ == "__main__":
    part, sur = int(sys.argv[1]), int(sys.argv[2]); n = int(sys.argv[3]); t0 = time.time()
    with open(f"{P}/quantlab/roi/recherche_{part}.jsonl", "w") as h:
        for cle in list(OFFRES)[part::sur]:
            o = OFFRES[cle]["regles"]
            for s in AVANTAGES:
                for k in (1, 2):
                    for ne in tailles(o.perte):
                        for nf in tailles(o.f_perte): h.write(json.dumps(calcul(cle, s, k, ne, nf, n, 1000)) + "\n")
    print("partie", part, "finie en", round(time.time() - t0), "s")
