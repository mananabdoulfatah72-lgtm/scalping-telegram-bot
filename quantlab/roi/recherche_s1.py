"""Recherche de la meilleure methode pour un Sharpe net de 1 (10 000 annees par case) : c'est elle qui fixe la taille de chaque offre."""
from grille import *
if __name__ == "__main__":
    t0 = time.time()
    with open(f"{P}/quantlab/roi/recherche_s1.jsonl", "w") as h:
        for cle in OFFRES:
            o = OFFRES[cle]["regles"]
            for k in (1, 2):
                for ne in tailles(o.perte):
                    for nf in tailles(o.f_perte): h.write(json.dumps(calcul(cle, 1., k, ne, nf, 10000, 2_000_000)) + "\n")
    print("finie en", round(time.time() - t0), "s")
