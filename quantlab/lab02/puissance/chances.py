"""Chances de chaque verdict selon la vraie taille de l'effet (gain brut moyen par heure de purge, en mouvement habituel de 4 h). Bruit : jours de 2020-2021, hors du test, tires par blocs de 10. Micro bitcoin : 377 trades, bruit 1,45, frais 0,085. Simplifications : le bitcoin est tire independamment des autres, l'entree a 20 minutes n'est pas simulee, l'effet est le meme partout. Le retour apres un choc ordinaire est nul, sauf dans les six dernieres lignes."""
import json, os, sys
import numpy as np
P = os.environ["P"]; sys.path.insert(0, P + "/lab02/essai"); import mesures as M
Q = json.load(open(P + "/lab02/essai/parametres.json")); S = Q["seuils"]; X = np.load(P + "/lab02/puissance/jours_bruit.npy"); K, T, _ = X.shape; rng = np.random.default_rng(9); R = 4000; FR = .085; SEV = FR * 15 / 7


def tirer(n, essais):
    b = -(-n // 10); k = rng.integers(0, K, (essais, b)); d = rng.integers(0, T, (essais, b)); j = (d[:, :, None] + np.arange(10)) % T; x = X[k[:, :, None], j].reshape(essais, -1, 2)[:, :n]; return x[..., 0], x[..., 1]


e1, n1 = tirer(879, R); e2, n2 = tirer(909, R); eo, no = [np.concatenate(z, axis=1) for z in zip(tirer(879, R), tirer(909, R))]; signe = rng.random(n1.shape[1] + n2.shape[1]) < .5; bruit = rng.standard_t(5, (R, 377)) / np.sqrt(5 / 3) * 1.45; av = np.arange(377) < 229; an = np.r_[np.full(184, 0), np.full(365, 1), np.full(360, 2)]; out = []
LIGNES = [(g, 0.) for g in (0., .05, .10, .15, .20, .27, .35, .50)] + [(g, q) for g in (.20, .27, .35) for q in (.5, .8)]          # q : part de l'effet que l'on retrouve aussi apres un choc ordinaire (0 : la purge seule compte)
for g, q in LIGNES:
    f = lambda e, n: (e + g * n, n); a, b = f(e1, n1), f(e2, n2); ta, tb = M.estimer(*a, Q)[3], M.estimer(*b, Q)[3]; ma, mb = a[0].sum(1) / a[1].sum(1), b[0].sum(1) / b[1].sum(1); sa = ma / ta; haut = ma + 1.96 * np.abs(sa); seule = tb >= S["t_preuve"]; rejet = (tb < S["t_arret"]) | ((haut < .07) & ~seule); preuve = seule | ((ta >= S["t_preuve"]) & (tb >= S["t_confirmation"]))
    s, n = np.concatenate([a[0], b[0]], 1), np.concatenate([a[1], b[1]], 1); mo = eo.sum(1) / no.sum(1); mp = s.sum(1) / n.sum(1); d = (s - mp[:, None] * n) / n.sum(1)[:, None] - (eo - mo[:, None] * no) / no.sum(1)[:, None] / np.sqrt(2); td = (mp - mo / np.sqrt(2) - q * g) / np.sqrt((d ** 2).sum(1))          # chocs ordinaires : environ deux fois plus d'heures
    solide = (td >= S["t_controle"]) & (ma > 0) & np.all([b[0][:, an == k].sum(1) > 0 for k in range(3)], axis=0) & ((b[0].sum(1) - np.sort(b[0], axis=1)[:, -5:].sum(1)) > 0) & (s[:, signe].sum(1) > 0) & (s[:, ~signe].sum(1) > 0)
    y = bruit + g - FR; tn = y.mean(1) / (y.std(1, ddof=1) / np.sqrt(377)); contrat = (tn >= S["t_net_contrat"]) & (y[:, av].mean(1) > 0) & (y[:, ~av].mean(1) > 0) & (y.mean(1) + FR - SEV > 0) & (y.mean(1) > .137); v = np.where(rejet, 0, np.where(~(preuve & solide), 1, np.where(contrat, 3, 2))); sh = (g - FR) / 1.45 * np.sqrt(62.9)
    out.append(dict(effet=g, part_du_choc_ordinaire=q, points_de_base=round(g * 100), sharpe_net=round(sh, 2), t_validation=round(float(tb.mean()), 1), rejetee=float((v == 0).mean()), non_tranchee=float((v == 1).mean()), reelle_non_prouvee_jouable=float((v == 2).mean()), a_suivre=float((v == 3).mean()), preuve=float(preuve.mean()), contrat=float(contrat.mean()))); print({k: round(x, 3) for k, x in out[-1].items()})
json.dump(out, open(P + "/lab02/puissance/chances.json", "w"), indent=1)
