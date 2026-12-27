"""Le test futur passe le nouvel an sans erreur, et les seances ajoutees ne changent rien au passe. Les seances de 2027 sont inventees ici (copies d'anciennes seances, dates decalees) : elles ne servent a aucune mesure.
Pour aller vite, seul le modele de 2027 est appris ; les previsions d'avant sont relues si `python suivi.py --essai 2026-09-28` a deja tourne."""
import datetime as dt, sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _faux_futur(vrai, n):
    """n seances apres le gel : copies des dernieres seances completes, jours ouvres decales."""
    import prix, suivi
    j = vrai.t.str[:10]; c = vrai[j <= suivi.GEL].groupby(j).size(); bons = [x for x in c.index[c == 390]][-n:]; d = dt.date.fromisoformat(suivi.DEBUT); F = prix.feries(2026) | prix.feries(2027); jours = []
    while len(jours) < n:
        if d.weekday() < 5 and d not in F: jours.append(d.isoformat())
        d += dt.timedelta(1)
    return pd.concat([vrai[j <= suivi.GEL]] + [vrai[j == a].assign(t=lambda x, b=b: b + x.t.str[10:]) for a, b in zip(bons, jours)], ignore_index=True), jours


def test_nouvel_an(tmp_path, monkeypatch):
    import prix, suivi, modele2 as M2, mesures as Me
    anciennes = sorted((prix.CACHE / "suivi").glob("*/previsions_K5.npz"))
    if not anciennes: pytest.skip("lancer d'abord python suivi.py --essai 2026-09-28")
    Z0 = np.load(anciennes[-1])["Z"]; lire0 = suivi.Pa.fichier; suivi.Pa.DEPOT = prix.RACINE; vrai, h = lire0(prix.ROBOT, suivi.CHEMIN); faux, jours = _faux_futur(vrai, 12); assert jours[-1] > "2027-01-10"
    monkeypatch.setattr(suivi.Pa, "fichier", lambda c, x: (faux.copy(), h) if x == suivi.CHEMIN else lire0(c, x)); monkeypatch.setattr(prix, "CACHE", tmp_path); monkeypatch.setattr(prix, "_table", prix._table); monkeypatch.setattr(prix, "DERNIERE", prix.DERNIERE)
    fin = suivi.brancher(prix.ROBOT, None); assert fin == jours[-1]; prix.CACHE.mkdir(parents=True, exist_ok=True); D = prix.lire(); assert list(D.J[-12:]) == jours and D.NQ.complete[-12:].all() and len(D.J) == len(Z0) + 12
    vraie = M2.previsions
    def rapide(an, X, Y, FX, FY, fin, **k):
        monkeypatch.setattr(M2, "PREMIERE", 2027); Z = vraie(an, X, Y, FX, FY, fin, **k); monkeypatch.setattr(M2, "PREMIERE", 2014); Z[: len(Z0)] = Z0; f = an == 2026; f[: len(Z0)] = False; assert np.isfinite(Z[an == 2027]).any(); return Z          # les jours de decembre 2026 ajoutes gardent le modele de 2027 : seul le passage de l'annee est controle ici
    monkeypatch.setattr(M2, "previsions", rapide); ok, g = suivi.k5(D); J, E = suivi.existant(fin); assert (J == D.J).all() and np.isfinite(g).all()
    G = {"K5": g[ok & (D.J >= suivi.DEBUT)], **{n: x[ok & (D.J >= suivi.DEBUT)] for n, x in E.items()}}; assert all(len(x) == 12 for x in G.values()); print({n: round(float(x.sum())) for n, x in G.items()}, "contrats joues en 2027 :", bool(np.abs(g[D.J >= "2027"]).sum() > 0)); R = suivi.lire_test(G, D.J[-12:]); assert all(r["seances"] == 12 and not r["lectures"] for r in R.values())
    essai = sorted((anciennes[-1].parent).glob("essai.npz"))
    if essai: e = np.load(essai[-1]); i = np.searchsorted(D.J, e["J"]); assert np.allclose(g[i], e["g0"]) and np.allclose(E["Zone + C2 + Q1, 1 MNQ"][i], e["g1"]) and np.allclose(E["Zone + Q1, Supertrend en secours, 1 MNQ"][i], e["g2"])


def test_lectures_aux_dates_prevues():
    import suivi
    g = np.random.default_rng(1).standard_normal(130) * 250 + 300; J = np.array([f"{k:04d}" for k in range(130)]); R = suivi.lire_test({"x": g}, J)["x"]; assert [l["seances"] for l in R["lectures"]] == [60, 125] and R["lectures"][0]["fin"] == "0059" and R["lectures"][0]["total"] == pytest.approx(g[:60].sum()); assert suivi.lire_test({"x": -g}, J)["x"]["lectures"][0]["resultat"] == "abandonnée"
