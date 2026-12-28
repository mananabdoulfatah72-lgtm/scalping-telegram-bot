"""LAB-02, compte : trades du micro bitcoin (MBT), challenge, compte finance, retraits et ROI. Tout resultat est SIMULE ; aucun argent encaisse. Les regles des offres viennent de roi/offres.py, sans copie.
Les fonctions de `jour` a `bilan` sont reprises mot pour mot du premier test ; seule difference : si aucune tentative de l'histoire reelle ne se termine, le taux est absent au lieu d'etre calcule sur rien."""
import os, sys
import numpy as np
import pandas as pd
from numba import njit, prange
sys.path.insert(0, os.environ["ROI"])
from moteur import EPS, INFINI, INTRA, SEANCES_MOIS, SOIR, vecteur          # le modele economique deja controle
from offres import OFFRES
import calendrier as K, compte_seances as N, lecture as L


def frais_pb(P, severe=False): C = P["contrat"]; return (C["commission_aller_retour"] + C["ecart_glissement_severe" if severe else "ecart_glissement"]) / C["valeur_dollars"] * 1e4


def trades(E, periode, P):
    """Les purges du bitcoin jouables dans un compte. `net_*` : gain apres frais, en parts de mouvement habituel de 4 heures."""
    e = E[E["purge"] & (E["symbole"] == P["bitcoin"]) & (E["h"] >= periode[0]) & (E["h"] <= pd.Timestamp(periode[1] + " 23:00"))].copy(); e["seance"] = N.seance(e["h"], P); e = e[e["seance"].notna()].reset_index(drop=True); c = frais_pb(P) / (e["s"] * 1e4); e["frais"] = c; e["net_retour"] = e["retour"] - c; e["net_continuation"] = -e["retour"] - c; return e


def chemins(T, bougies, P):
    """Pour chaque trade : variation en % de l'entree a la sortie, et pire variation pendant le trade pour un achat puis pour une vente (plus bas et plus hauts de 5 minutes)."""
    a, d = pd.Timedelta(minutes=P["trade"]["attente_minutes"]), pd.Timedelta(hours=P["trade"]["duree_heures"]); achat, vente = [], []
    for h in T["h"]: w = bougies.loc[h + a:h + a + d - pd.Timedelta(minutes=5)]; assert w.index[0] == h + a; e = w["ouverture"].iloc[0]; achat.append(min(w["bas"].min() / e - 1, 0.)); vente.append(min(1 - w["haut"].max() / e, 0.))
    return dict(variation=np.exp(T["mouvement"].to_numpy()) - 1, pire_achat=np.array(achat), pire_vente=np.array(vente))


def seances_dollars(T, W, periode, risque, P, direction):
    """Pour chaque seance complete de la periode : gain net et pire niveau atteint, en dollars d'aujourd'hui, avec des contrats entiers qui visent `risque` dollars de mouvement habituel (au moins un). `direction` : +1 achat, -1 vente, un par trade.
    Les trades d'une meme seance se suivent. Les frais sont payes des l'entree."""
    C = P["contrat"]; V = C["valeur_dollars"]; f = frais_pb(P) * V / 1e4; J = K.seances_pleines(*periode); G, B = np.zeros(len(J)), np.zeros(len(J)); k = J.get_indexer(T["seance"]); assert (k >= 0).all(); n = np.maximum(1, np.rint(risque / (T["s"].to_numpy() * V))); pire = np.where(direction > 0, W["pire_achat"], W["pire_vente"])
    for i in np.argsort(T["h"].to_numpy(), kind="stable"): q = k[i]; B[q] = min(B[q], G[q] + n[i] * (V * pire[i] - f)); G[q] += n[i] * (V * direction[i] * W["variation"][i] - f); B[q] = min(B[q], G[q])
    return G, B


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
    return dict(offre=offre, departs=int(fini.sum()), departs_non_finis=int((~fini).sum()), reussite_departs=float((D[fini, 0] == 1).mean()) if fini.any() else None, suite_reussies=S.count(1), suite_echouees=S.count(0), suite_non_finie=S.count(-1),
                tentatives_an=float(A[:, 0].mean()), reussite_par_tentative=float(A[:, 1].sum() / A[:, 0].sum()), annee_avec_retrait=float((A[:, 6] >= 0).mean()), retraits_an=float(A[:, 3].mean()), verse_an=float(A[:, 4].mean()), cout_an=float(cout),
                net_an=float(gain.mean()), net_an_p10=float(np.quantile(gain, .1)), net_an_median=float(np.median(gain)), net_an_p90=float(np.quantile(gain, .9)), annee_gagnante=float((gain > 0).mean()), roi=float(gain.mean() / cout))


def au_hasard(T, W, periode, risque, P):
    """Memes trades, memes tailles, memes frais, mais achat ou vente tire a pile ou face. Rend les bilans de chaque tirage, par offre."""
    C = P["compte"]; rng = np.random.default_rng(C["graine_hasard"]); out = {k: [] for k in C["offres"]}
    for i in range(C["sens_au_hasard"]):
        u = rng.choice([-1, 1], len(T)); net, pire = seances_dollars(T, W, periode, risque, P, u)
        for k in out: out[k].append(bilan(k, net, pire, C["annees_hasard"], C["graine"] + 10_000_000 + i * C["annees_hasard"], P))
    return out
