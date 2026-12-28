"""Range les donnees de la piste 60/40 dans le coffre, un fichier par periode. Aucun gain calcule. A lancer une fois, apres l'accord et avant le sceau."""
import io, gzip, os, subprocess, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import coffre, regimes
FIN_AUTEURS = "2023-03-17"; PERIODES = {"entrainement": ("2012-06-01", FIN_AUTEURS), "validation": ("2023-03-20", "2025-12-31"), "final": ("2026-01-02", "2026-09-25")}; PRIX = ("o", "h", "l", "no", "nh", "nl", "complete", "nuit"); MINUTES = ("J", *PRIX, *("nq_" + k for k in PRIX), "vix", "hausse", "fed")          # nq_ : memes seances en NQ, pour jouer 1 MNQ


def decouper(q, m, f):
    """q : jours, es, zn (niveaux log a 16 h) ; m : tableaux MINUTES ; f : jours, spy, ief (variations du jour). Chaque fichier s'arrete a la fin de sa periode."""
    assert m["nq_complete"][m["complete"]].all(), "seance complete en ES mais pas en NQ"; a = q["jours"] <= FIN_AUTEURS; b = f["jours"] <= FIN_AUTEURS; coffre.ranger("6040", "publie", spy=f["spy"][b], ief=f["ief"][b], jours=q["jours"][a], es=q["es"][a], zn=q["zn"][a]); coupe = {n: {k: m[k][(m["J"] >= d) & (m["J"] <= e)] for k in MINUTES} for n, (d, e) in PERIODES.items()}
    for n, (d, e) in PERIODES.items(): g = q["jours"] <= e; coffre.ranger("6040", n, jours=q["jours"][g], es=q["es"][g], zn=q["zn"][g], **coupe[n], **({"v_" + k: v for k, v in coupe["validation"].items()} if n == "final" else {}))


def reel():
    import donnees6040 as D6; T = D6.tableau(); z = np.load(os.environ["REGULARITE_CACHE"] + "/donnees.npz", allow_pickle=True); J = z["J"].astype(str); h = pd.Series(regimes.au_dessus_200(np.exp(T.ES.to_numpy(float))), index=T.index).reindex(J).to_numpy()
    lot = lambda x: {k: z[f"{x}_{k}"] for k in PRIX[:6]} | dict(complete=z[x + "_complete"].astype(bool), nuit=(z[x + "_complete"] & z[x + "_nuit"]).astype(bool)); m = dict(J=J, **lot("ES"), **{"nq_" + k: v for k, v in lot("NQ").items()}, vix=regimes.vix_veille(J), hausse=h, fed=z["fed"].astype(bool)); a = pd.read_csv(io.BytesIO(gzip.decompress(subprocess.run(["git", "-C", D6.G, "show", "origin/main:tendance/donnees/prix.csv.gz"], capture_output=True, check=True).stdout))).pivot(index="date", columns="ticker", values="adjclose")[["SPY", "IEF"]].dropna().pct_change().iloc[1:]
    return dict(jours=T.index.to_numpy().astype("U10"), es=T.ES.to_numpy(float), zn=T.ZN.to_numpy(float)), m, dict(jours=a.index.to_numpy().astype("U10"), spy=a.SPY.to_numpy(), ief=a.IEF.to_numpy())
def compter():
    """Seances et trades de chaque periode, sans aucun gain. Doivent etre ceux annonces dans le protocole (preparation.json)."""
    import json, piste6040 as T; A = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "preparation.json")))
    for n, a in (("entrainement", "choix"), ("validation", "validation"), ("final", "final")): z = np.load(coffre.C(f"6040_{n}.npz")); S, _ = T.signaux(z["jours"].astype(str), z["es"], z["zn"]); S = S.reindex(z["J"].astype(str)); g = S.sens.notna().to_numpy() & S.suite.eq(True).to_numpy() & z["complete"]; s = S.sens.to_numpy()[g]; r = dict(seances=int(g.sum()), trades=int((s != 0).sum()), ventes=int((s < 0).sum()), achats=int((s > 0).sum()), avec_nuit=int(((s != 0) & z["nuit"][g]).sum())); assert r == {k: A[a][k] for k in r}, (n, r); assert np.isfinite(z["hausse"][g]).all(); print(n, r)
if __name__ == "__main__": decouper(*reel()); compter(); print("range :", sorted(os.listdir(os.environ["COFFRE"])))
