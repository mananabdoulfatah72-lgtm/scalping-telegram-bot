"""Signaux de l'etude Harvey, Mazzoleni, Melone (14 janvier 2026), annexe B, equations B.1 et B.2.
Un portefeuille 60 % actions / 40 % obligations derive chaque jour avec les rendements. Le signal du soir t est l'ecart de la part d'actions a 60 %. Il predit la seance t + 1.
Seuil : le portefeuille revient a 60 % le lendemain d'un ecart d'au moins delta. Signal retenu : moyenne pour delta = 0 ; 0,1 ; ... ; 2,5 % (equation 2)."""
import numpy as np
CIBLE = .60; DELTAS = np.round(np.arange(0, 26) * .001, 4)          # 0 % a 2,5 % par pas de 0,1 point


def derive(w, rs, rb):
    """Part d'actions apres une journee : rs, rb = rendements du jour des actions et des obligations."""
    a = w * (1 + rs); return a / (a + (1 - w) * (1 + rb))


def seuil(rs, rb, delta, reprise="lendemain"):
    """Signal d'un delta. `lendemain` : lecture litterale de l'annexe B (le retour a 60 % suit d'un jour l'ecart). `soir` : retour a 60 % le soir meme de l'ecart."""
    assert len(rs) == len(rb) and np.isfinite(rs).all() and np.isfinite(rb).all()
    w = CIBLE; S = np.empty(len(rs))
    for t in range(len(rs)):
        x = derive(w, rs[t], rb[t]); S[t] = x - CIBLE
        if reprise == "lendemain": w = CIBLE if abs(w - CIBLE) >= delta else x
        elif reprise == "soir": w = CIBLE if abs(x - CIBLE) >= delta else x
        else: raise ValueError(reprise)
    return S


def signal_seuil(rs, rb, reprise="lendemain"): return np.mean([seuil(rs, rb, d, reprise) for d in DELTAS], 0)


def signal_calendrier(rs, rb, dernier, reprise="lendemain"):
    """dernier[t] : vrai si t est la derniere seance du mois."""
    w = CIBLE; S = np.empty(len(rs)); hier = False
    for t in range(len(rs)):
        x = derive(w, rs[t], rb[t]); S[t] = x - CIBLE
        if reprise == "lendemain": w = CIBLE if hier else x
        else: w = CIBLE if dernier[t] else x
        hier = bool(dernier[t])
    return S
