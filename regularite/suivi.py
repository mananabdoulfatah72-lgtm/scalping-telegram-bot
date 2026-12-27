"""Test futur (TEST_FUTUR.md) : K5 gelee, et deux strategies existantes comme reperes, sur les seances a partir du 28 decembre 2026. Aucun ordre, aucun reglage.
`python suivi.py` lit les minutes que le robot de la zone enregistre deja sur la branche main. `python suivi.py --essai 2026-09-28` rejoue une periode connue, pour controler le calcul (ce n'est pas une preuve)."""
import json, os, subprocess, sys
import numpy as np, pandas as pd
import prix, geler
os.environ["NUMBA_CACHE_DIR"] = str(prix.CACHE / "numba_suivi")          # cache de compilation a part, avant tout import de numba
from existant import prix as Pa, strategies as St
GEL = "2026-12-23"; DEBUT = "2026-12-28"; CHEMIN = "zone/robot/nq_1min.csv.gz"; SEUILS = json.load(open(geler.ICI / "resultats/seuils_futur.json"))
git = lambda *a: subprocess.run(["git", "-C", str(prix.RACINE), *a], capture_output=True, text=True, check=True).stdout.strip()


def brancher(commit, fin):
    """Les prix d'avant le gel viennent des memes fichiers qu'avant ; ceux d'apres, du fichier du robot au commit donne. Rien n'est modifie dans le code gele : seuls la source et la date de fin changent, en memoire."""
    neuf = Pa.fichier(commit, CHEMIN)[0]; t0, f0 = prix._table, Pa.fichier; Pa.DEPOT = prix.RACINE; joindre = lambda d: pd.concat([d[d.t.str[:10] <= GEL], neuf[neuf.t.str[:10] > GEL]], ignore_index=True)
    prix._table = lambda c: (joindre(t0(c)[0]), t0(c)[1]) if c == "NQ_robot" else t0(c); Pa.fichier = lambda c, x: (joindre(f0(c, x)[0]), f0(c, x)[1]) if x == CHEMIN else f0(c, x)
    prix.DERNIERE = fin = fin or neuf.t.str[:10].max(); prix.CACHE = prix.CACHE / "suivi" / f"{commit[:12]}_{fin}"; return fin


def k5(D):
    """La chaine gelee, reduite a ce dont K5 a besoin. Le modele est reappris chaque 1er janvier sur le seul passe, comme ecrit dans le protocole."""
    import familles as Fa, moteur as M, modele2 as M2, candidates as Po, chaine as Ch
    X, Y = Fa.contexte(D.NQ, D.court), Fa.contexte(D.ES, D.court); an = np.array([int(j[:4]) for j in D.J]); fin = int(an.max()); P = {c: M.famille(c, D, X, Y)[0] for c in M2.CONT}; f = prix.CACHE / "previsions_K5.npz"
    if not f.exists(): np.savez(f, Z=M2.previsions(an, X, Y, M2.mesures(D, X, P), M2.mesures(D, Y), fin))
    P["M2"] = M2.positions(X, np.load(f)["Z"]); P, GS = Po.preparer(D, X, P)
    return X.ok, Ch.candidates(D, X, Y, P, GS, fin, ["K5"])["K5"].marche_avant(250)


def existant(fin):
    """1 MNQ, 3 $ l'aller-retour, au prix d'aujourd'hui. Supertrend ne joue qu'apres deux seances sans trade."""
    S = Pa.lire(fin); z, q = St.zone(S, q1=True, c2=True), St.zone(S, q1=True); t, _ = St.supertrend(S); a, b, c = St.journees(S, z), St.journees(S, q), St.journees(S, q, t); g = np.zeros(len(S.jours)); vides = 0
    for d in np.flatnonzero(S.complete): x = c if vides >= 2 else b; g[d] = x[2][d]; vides = 0 if x[3][d] else vides + 1
    return S.jours, {"Zone + C2 + Q1, 1 MNQ": np.where(S.complete, a[2], 0.0), "Zone + Q1, Supertrend en secours, 1 MNQ": g}


def lire_test(G, J):
    """Lectures prevues seulement : chacune porte sur les N premieres seances, meme si le script est lance plus tard."""
    import mesures as Me; R = {}
    for n, g in G.items():
        R[n] = dict(seances=len(g), total=float(g.sum()), lectures=[])
        for N, haut, bas in zip(SEUILS["seances"], SEUILS["seuils"], SEUILS["echec"]):
            if len(g) >= N: t = float(Me.T.t_hac(g[:N])) if g[:N].std() > 0 else 0.0; v = "confirmée" if t >= haut else "abandonnée" if t < bas else "à poursuivre"; R[n]["lectures"].append(dict(seances=N, fin=str(J[N - 1]), total=float(g[:N].sum()), t=t, seuil=haut, echec=bas, resultat=v))
    return R


if __name__ == "__main__":
    assert not geler.verifier(), "code modifie depuis le gel : le test futur ne vaut plus rien"; essai = "--essai" in sys.argv; debut = sys.argv[sys.argv.index("--essai") + 1] if essai else DEBUT
    if essai: commit, fin = prix.ROBOT, GEL
    else: git("fetch", "--quiet", "origin", "main"); commit, fin = git("rev-parse", "FETCH_HEAD"), None
    fin = brancher(commit, fin); D = prix.lire(); print("prix jusqu'au", D.J[-1], "| commit", commit[:12], "| essai sur une periode deja connue" if essai else "", flush=True)
    if not (D.J >= debut).any(): print("aucune seance depuis le", debut); sys.exit()
    ok, g = k5(D); J, E = existant(fin); assert (J == D.J).all(); i = ok & (D.J >= debut); G = {"K5, 250 $ par séance": g[i], **{n: x[i] for n, x in E.items()}}; J = D.J[i]
    if not i.sum(): print("aucune seance complete depuis le", debut); sys.exit()
    R = lire_test(G, J); prochaine = next((N for N in SEUILS["seances"] if N > i.sum()), None); print(f"{i.sum()} seances du {J[0]} au {J[-1]}" + (f" ; prochaine lecture dans {prochaine - i.sum()} seances" if prochaine else ""))
    for n, r in R.items(): print(f"  {n:45s} {r['total']:+9.0f} $ (hors lecture : aucune decision)"); [print(f"      lecture a {l['seances']} seances : {l['total']:+.0f} $, t {l['t']:.2f} (seuil {l['seuil']:.2f}, echec {l['echec']:.2f}) -> {l['resultat']}") for l in r["lectures"]]
    if essai: np.savez(prix.CACHE / "essai.npz", J=J, **{f"g{k}": x for k, x in enumerate(G.values())})
