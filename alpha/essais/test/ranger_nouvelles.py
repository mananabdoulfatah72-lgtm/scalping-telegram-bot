"""Range les donnees de la piste nouvelles dans le coffre : un fichier par test et par periode, chacun arrete a la fin de sa periode. Aucun gain calcule. A lancer une fois, apres l'accord et avant le sceau."""
import os, sys, numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nouvelles")]; import coffre, regimes
PERIODES = {"validation": ("2016-01-01", "2022-12-31"), "final": ("2023-01-01", "2026-12-23")}; DEBUT = "2015-02-19"


def decouper(m, important, secondaire, lisible):
    """m : J, o, h, l, c, complete et regimes vix, hausse, fed (toutes les seances depuis fevrier 2015) ; parts d'articles alignees sur m['J']. Avant 2016 : seulement la variation du matin, pour l'habitude de l'adversaire."""
    J = m["J"]; assert (J >= DEBUT).all() and (np.sort(J) == J).all() and len(J) == len(important) == len(lisible); g = m["complete"]; matin = np.where(g, m["c"][:, 89] / np.where(g, m["o"][:, 0], 1) - 1, np.nan); T = {}
    for n, (d, e) in PERIODES.items():
        q = (J >= d) & (J <= e) & g; T[n] = {k: m[k][q] for k in ("J", "o", "h", "l", "c")}; a = J <= e; base = dict(H=J[a], important=important[a], secondaire=secondaire[a], lisible=lisible[a], matin=matin[a], vix=m["vix"][a], hausse=m["hausse"][a], fed=m["fed"][a]); v = {"v_" + k: x for k, x in T["validation"].items()} if n == "final" else {}
        for test in ("continuation", "retour"): coffre.ranger(test, n, **base, **T[n], **v)


def reel():
    from evaluer_gdelt import tout, FICHIERS_MIN; z = np.load(os.environ["REGULARITE_CACHE"] + "/donnees.npz", allow_pickle=True); q = z["J"].astype(str) >= DEBUT; J = z["J"].astype(str)[q]; R = {r["jour"]: r for r in tout()}; assert all(j in R for j in J), "archive de presse incomplete"; R = [R[j] for j in J]; n = np.array([max(r["articles"], 1) for r in R], float)
    h = regimes.au_dessus_200(regimes.niveau_chaine(z["NQ_o"], z["NQ_c"], z["NQ_contrat"], z["NQ_complete"].astype(bool))); return dict(J=J, complete=z["NQ_complete"].astype(bool)[q], vix=regimes.vix_veille(J), hausse=h[q], fed=z["fed"].astype(bool)[q], **{k: z["NQ_" + k][q] for k in "ohlc"}), np.array([r["important"] for r in R]) / n, np.array([r["secondaire"] for r in R]) / n, np.array([r["bons"] >= FICHIERS_MIN for r in R])
def compter():
    """Seances jouables, matins charges et calmes, sans aucun gain. Doivent etre ceux annonces dans le protocole (gdelt.json)."""
    import json, piste_nouvelles as T; A = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nouvelles", "gdelt.json")))["periodes"]
    for n in PERIODES: z = np.load(coffre.C(f"continuation_{n}.npz")); H = z["H"].astype(str); k = np.isin(H, z["J"].astype(str)); a, b = (T.regles(t, H, z["important"], z["secondaire"], z["lisible"], z["matin"]) for t in ("continuation", "retour")); g = k & a["jouable"]; plat = int((g & (z["matin"] == 0)).sum()); r = (int(g.sum()), int((k & (a["sens"] != 0)).sum()), int((k & (b["sens"] != 0)).sum())); assert r[0] == A[n]["utilisables"] and r[1] + r[2] + plat == r[0] and 0 <= A[n]["charges"] - r[1] <= plat and np.isfinite(z["hausse"][g]).all(), (n, r, plat); print(n, "jouables, charges, calmes :", r, "| matins sans aucun mouvement :", plat)
if __name__ == "__main__": decouper(*reel()); compter(); print("range :", sorted(os.listdir(os.environ["COFFRE"])))
