"""Challenge, compte finance, retraits et ROI sur les seances reelles : un micro contre un micro, chaque jour. Tout resultat est SIMULE ; aucun argent encaisse.
Les regles des offres viennent de roi/offres.py, sans copie. Une seance non jouable compte comme un jour sans trade."""
import os, sys
import numpy as np
from numba import njit, prange
sys.path.insert(0, os.environ["ROI"])
from moteur import EPS, INFINI, INTRA, SEANCES_MOIS, SOIR, vecteur          # le modele economique deja controle
from offres import OFFRES
import regle as R


def seances_dollars(T, X, W, risque, P):
    """Pour chaque seance de la periode : gain net et pire niveau atteint, en dollars, avec des contrats entiers : chaque jambe vise un ecart-type de `risque` dollars, au moins un contrat. Le pire niveau suppose que les deux jambes sont au plus mal pendant la meme heure (prudent) et que les frais sont payes des l'entree."""
    n = len(X["index"]); H = P["heures"]; heures = range(H["entree"], H["sortie"]); gain, frais, pire = np.zeros(n), np.zeros(n), np.zeros((n, len(heures)))
    for j, m in enumerate(X["marches"]):
        c = P["contrats"][m]; t = T[m]; w = W[:, j]; i = w != 0; e = t.entree.values; q = np.zeros(n); sd = X["s"][i, j] / 1e4 * e[i] * c["multiplicateur"]; q[i] = np.maximum(1, np.rint(risque / sd))
        v = q * c["multiplicateur"]; gain[i] += (w * v * (t.sortie.values - e))[i]; frais[i] += q[i] * R.frais_dollars(c, sd, 1.)
        for a, k in enumerate(heures): pire[i, a] += np.where(w[i] > 0, v[i] * (t[f"bas{k}"].values[i] - e[i]), v[i] * (e[i] - t[f"haut{k}"].values[i]))
    net = gain - frais; bas = np.minimum(np.minimum(pire.min(axis=1), 0.) - frais, net); assert np.isfinite(net).all() and np.isfinite(bas).all(); return net, bas


@njit(cache=True)
def jour(solde, plancher, gain, pire, limite, limite_echec):
    """Une seance. Rend (solde du soir, compte perdu). Le niveau le plus haut des deux, limite du jour ou plancher, est touche le premier."""
    if pire <= -limite + EPS and solde - limite > plancher + EPS: return solde - limite, limite_echec > 0
    if solde + pire <= plancher + EPS: return plancher, True
    return solde + gain, False


@njit(cache=True)
def evaluation(o, G, B, i, fin):
    """Une tentative a partir de la seance i. Rend (1 reussie, 0 echouee, -1 pas finie faute de seances ; seances)."""
    solde = 0.; plancher = -o[4]; pic = 0.; meilleur = 0.; j = 0; joues = 0
    while i + j < fin:
        avant = solde; solde, perdu = jour(solde, plancher, G[i + j], B[i + j], o[7], o[8]); joues += B[i + j] != 0; j += 1
        if perdu: return 0, j
        meilleur = max(meilleur, solde - avant); pic = max(pic, solde)
        if o[5] == SOIR: plancher = max(plancher, min(pic - o[4], o[6]))
        if solde >= o[3] - EPS and joues >= o[9] and (o[10] >= INFINI or meilleur <= o[10] * solde + EPS): return 1, j
        if j >= o[11]: return 0, j
    return -1, j


@njit(cache=True)
def finance(o, G, B, i, fin, garde):
    """Un compte finance a partir de la seance i. Rend (verse a la personne, retraits, seances, seance du premier retrait ou -1). Memes regles de retrait que le modele economique."""
    solde = 0.; plancher = -o[14]; pic = 0.; n = 0; verse = 0.; j = 0; premier = -1; base = 0.; jours = 0; meilleur = 0.
    while i + j < fin:
        avant = solde; solde, perdu = jour(solde, plancher, G[i + j], B[i + j], o[17], o[18]); j += 1
        if perdu: return verse, n, j, premier
        gain = solde - avant; meilleur = max(meilleur, gain); jours += gain >= o[22] - EPS and gain > EPS; pic = max(pic, solde)
        if o[15] == SOIR: plancher = max(plancher, min(pic - o[14], o[16]))
        if jours >= o[21] and solde >= o[20] - EPS and solde - base >= o[33] - EPS and (o[23] >= INFINI or meilleur <= o[23] * (solde - base) + EPS):
            plafond = o[26] if n == 0 else o[27] if n == 1 else o[28] if n == 2 else o[29]; nouveau = max(plancher, o[30]); m = min(plafond, o[24] * solde, solde - o[19], solde - nouveau - garde * o[14])
            if m >= o[25] - EPS and m > EPS:
                solde -= m; plancher = nouveau; verse += o[32] * m; n += 1; base = solde; jours = 0; meilleur = 0.
                if premier < 0: premier = j
                if n >= o[31]: return verse, n, j, premier
    return verse, n, j, premier


@njit(cache=True, parallel=True)
def annees(o, G, B, horizon, bloc, n, graine, garde):
    """`n` annees fabriquees en collant des blocs de seances reelles consecutives : tentatives a la suite, compte finance, puis on recommence. Colonnes : tentatives, reussites, comptes payes, retraits, verse, cout, premier retrait."""
    N = len(G); out = np.zeros((n, 7))
    for a in prange(n):
        np.random.seed(graine + a); g = np.empty(horizon); b = np.empty(horizon)
        for j in range(0, horizon, bloc):
            d = np.random.randint(0, N)
            for x in range(min(bloc, horizon - j)): g[j + x] = G[(d + x) % N]; b[j + x] = B[(d + x) % N]
        j = 0; cout = 0.; verse = 0.; ess = 0; ok = 0; pay = 0; nb = 0; prem = -1.
        while j < horizon:
            cout += o[0] if ess == 0 else o[1]; ess += 1; r, s = evaluation(o, g, b, j, horizon); cout += o[2] * ((s - 1) // SEANCES_MOIS); j += s
            if j >= horizon: break          # comme le modele economique : une reussite au dernier jour de l'annee n'est pas comptee
            if r == 0: continue
            ok += 1; cout += o[12]; v, k, s, p = finance(o, g, b, j, horizon, garde); cout += o[13] * ((s - 1) // SEANCES_MOIS + 1); verse += v; nb += k; pay += k > 0
            if p >= 0 and prem < 0: prem = j + p
            j += s
        out[a, 0] = ess; out[a, 1] = ok; out[a, 2] = pay; out[a, 3] = nb; out[a, 4] = verse; out[a, 5] = cout; out[a, 6] = prem
    return out


@njit(cache=True)
def departs(o, G, B):
    """Une tentative lancee a chacune des seances reelles, dans l'ordre reel."""
    N = len(G); out = np.zeros((N, 2))
    for i in range(N): r, s = evaluation(o, G, B, i, N); out[i, 0] = r; out[i, 1] = s
    return out


def a_la_suite(D):
    """Tentatives successives, sans chevauchement, depuis la premiere seance."""
    i, out = 0, []
    while i < len(D): out.append(int(D[i, 0])); i += int(D[i, 1])
    return out


def bilan(offre, net, bas, n, graine, P):
    """Les chiffres d'une offre : tentatives sur l'histoire reelle, puis annees fabriquees par blocs."""
    C = P["compte"]; o = OFFRES[offre]["regles"]; assert o.type_perte != INTRA and o.f_type != INTRA; v = vecteur(o); D = departs(v, net, bas); fini = D[:, 0] >= 0; S = a_la_suite(D); A = annees(v, net, bas, C["horizon"], C["bloc"], n, graine, C["garde"]); gain = A[:, 4] - A[:, 5]; cout = A[:, 5].mean()
    return dict(offre=offre, departs=int(fini.sum()), departs_non_finis=int((~fini).sum()), reussite_departs=float((D[fini, 0] == 1).mean()), suite_reussies=S.count(1), suite_echouees=S.count(0), suite_non_finie=S.count(-1),
                tentatives_an=float(A[:, 0].mean()), reussite_par_tentative=float(A[:, 1].sum() / A[:, 0].sum()), annee_avec_retrait=float((A[:, 6] >= 0).mean()), retraits_an=float(A[:, 3].mean()), verse_an=float(A[:, 4].mean()), cout_an=float(cout),
                net_an=float(gain.mean()), net_an_p10=float(np.quantile(gain, .1)), net_an_median=float(np.median(gain)), net_an_p90=float(np.quantile(gain, .9)), annee_gagnante=float((gain > 0).mean()), roi=float(gain.mean() / cout))


def au_hasard(T, X, cotes, minimum, risque, P):
    """Les memes seances, les memes tailles, les memes frais, mais des marches tires au hasard. Rend les bilans de chaque tirage, par offre."""
    C = P["compte"]; rng = np.random.default_rng(C["graine_hasard"]); out = {k: [] for k in C["offres"]}
    for i in range(C["sens_au_hasard"]):
        net, bas = seances_dollars(T, X, R.positions(np.where(X["ok"], rng.random(X["ok"].shape), np.nan), cotes, minimum), risque, P)
        for k in out: out[k].append(bilan(k, net, bas, C["annees_hasard"], C["graine"] + 10_000_000 + i * C["annees_hasard"], P))
    return out
