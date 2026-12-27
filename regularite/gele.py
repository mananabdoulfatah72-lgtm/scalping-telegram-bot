"""Relit la chaine gelee sans reapprendre les modeles : previsions de M et M2 gardees en cache a la premiere lecture, familles refaites (1,5 s). Verifie que les gains sont ceux de l'ouverture."""
import numpy as np
import prix, familles as Fa, moteur as M, modele as Mo, modele2 as M2, candidates as Po, chaine as Ch, geler
CACHE = prix.CACHE / "previsions_M.npz"


def charger(controle=True, fin=2026):
    assert not geler.verifier(), "code modifie depuis le gel"; D = prix.lire(); X, Y = Fa.contexte(D.NQ, D.court), Fa.contexte(D.ES, D.court); an = np.array([int(j[:4]) for j in D.J]); z = np.load(prix.CACHE / "ouverture_controle.npz")
    if not CACHE.exists(): np.savez(CACHE, Z=Mo.previsions(D, X, Y, fin))
    P = {c: M.famille(c, D, X, Y)[0] for c in Fa.NOMS if c != "M"}; P["M"] = Mo.positions(X, np.load(CACHE)["Z"]); P["M2"] = M2.positions(X, z["Z"]); P, GS = Po.preparer(D, X, P); K = Ch.candidates(D, X, Y, P, GS, fin)
    if controle:
        for n, k in K.items(): assert np.allclose(k.marche_avant(250), z[f"{n}_250"], atol=1e-6), n
        for c in GS: assert np.allclose(GS[c], z[f"source_{c}"], atol=1e-6), c
    return D, X, Y, an, P, GS, K, z


if __name__ == "__main__": D, X, Y, an, P, GS, K, z = charger(); print("chaine relue, identique a l'ouverture :", list(K))
