"""Piste 1, reequilibrage 60/40. Etapes 0 a 3 du protocole, chacune dans l'ordre et une seule fois. usage : piste6040.py publie | entrainement | validation | final"""
import json, math, os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import epreuve as E, coffre, signal6040 as S
HABITUDE, I_ENTREE, I_SORTIE = 250, 5, 385          # seances ; 9 h 35 et 15 h 55, en minutes depuis 9 h 30


def pente(y, x):
    """Regression y = a + b x, ecart-type robuste (White, HC1). Rend b et son t."""
    X = np.c_[np.ones(len(x)), x]; A = np.linalg.inv(X.T @ X); b = A @ X.T @ y; e = y - X @ b; V = A @ (X * e[:, None] ** 2).T @ X @ A * len(y) / (len(y) - 2); return float(b[1]), float(b[1] / math.sqrt(V[1, 1]))


def signaux(jours, es, zn):
    """jours : toutes les seances de Bourse ; es, zn : niveaux (log) a 16 h, vides si manquants. La ligne du jour j ne porte que ce qui etait connu la veille a 16 h."""
    V = pd.DataFrame({"es": es, "zn": zn}, index=jours).dropna(); R = np.expm1(V.diff()).iloc[1:]; brut = pd.Series(S.signal_seuil(R.es.to_numpy(), R.zn.to_numpy(), "soir"), index=R.index)
    def regle(s): x = s - s.rolling(HABITUDE).median().shift(1); q = x.abs().rolling(HABITUDE).median().shift(1); return pd.Series(np.where(x.abs() > q, -np.sign(x), 0.0), index=s.index).where(q.notna())
    r = {j: i for i, j in enumerate(jours)}; a, b = regle(brut), regle(np.log1p(R.es)); suite = [r[j] - r[h] == 1 for h, j in zip(R.index[:-1], R.index[1:])]
    return pd.DataFrame({"brut": brut.to_numpy()[:-1], "sens": a.to_numpy()[:-1], "retour": b.to_numpy()[:-1], "suite": suite}, index=R.index[1:]), R


def preparer(z, horaire):
    """Seances jouables de la periode : seance complete, signal de la veille present (et nuit complete pour l'horaire B)."""
    P, _ = signaux(z["jours"].astype(str), z["es"], z["zn"]); J = z["J"].astype(str); P = P.reindex(J); g = P.sens.notna().to_numpy() & P.suite.eq(True).to_numpy() & z["complete"]; n = z["nuit"] if horaire == "B" else np.ones(len(J), bool); s = np.where(g & n, P.sens.fillna(0), 0).astype(int); q = np.where(g & n, P.retour.fillna(0), 0).astype(int); k = np.flatnonzero(g)
    t = E.trajet("ES", z["o"][k], z["h"][k], z["l"][k], I_ENTREE, I_SORTIE, None if horaire == "A" else (np.where(z["nuit"][k][:, None], z["no"][k], z["o"][k, :1]), np.where(z["nuit"][k][:, None], z["nh"][k], z["o"][k, :1]), np.where(z["nuit"][k][:, None], z["nl"][k], z["o"][k, :1])))
    vix = z["vix"][k]; return dict(J=J[k], sens=s[k], retour=q[k], t=t, classe=np.digitize(vix, (15, 20)), nuit=n[k].astype(int), hausse=z["hausse"][k], fed=z["fed"][k], an=np.array([int(j[:4]) for j in J[k]]), cout=E.frais("ES", horaire == "B", 1, 0), horaire=horaire)


def reunir(a, b): return {k: (tuple(np.concatenate(x) for x in zip(a[k][:3], b[k][:3])) + (a[k][3],)) if k == "t" else a[k] if k in ("cout", "horaire") else np.concatenate([a[k], b[k]]) for k in a}


def groupes(d): return d["an"] * 100 + d["classe"] * 10 + d["nuit"]          # seances comparables : annee, volatilite, et nuit jouable pour l'horaire B
def bilan(d): return E.bilan("ES", d["horaire"] == "B", d["sens"], d["t"], d["J"], lambda rng, n: E.redistribuer(d["sens"], groupes(d), rng, n), {"simple retour d'un jour": d["retour"]}, 6040)


def etape(periode):
    z = coffre.ouvrir("6040", periode)
    if periode == "publie":
        x = S.signal_seuil(z["spy"], z["ief"], "soir"); b, t = pente((z["spy"] - z["ief"])[1:], x[:-1]); P, R = signaux(z["jours"].astype(str), z["es"], z["zn"]); s = S.signal_seuil(R.es.to_numpy(), R.zn.to_numpy(), "soir"); b2, t2 = pente((R.es - R.zn).to_numpy()[1:], s[:-1]); r = dict(fonds=dict(pente=b, t=t, jours=len(x) - 1), contrats=dict(pente=b2, t=t2, jours=len(s) - 1)); suite = b < 0 and t <= -2 and b2 < 0
    elif periode == "entrainement":
        r = {}
        for h in "AB": d = preparer(z, h); r[h] = E.mesures(d["sens"], d["t"][2], d["cout"]); r[h]["details"] = E.details(d, d["cout"])
        r["horaire"] = next((h for h in "AB" if r[h]["t"] >= 2), None); suite = r["horaire"] is not None
    else:
        h = coffre.lire("6040", "entrainement")["horaire"]; d = preparer(z, h); r = dict(horaire=h, mesures=E.mesures(d["sens"], d["t"][2], d["cout"]), details=E.details(d, d["cout"])); np.savez(coffre.C(f"6040_{periode}_trades.npz"), J=d["J"], sens=d["sens"], fin=d["t"][2])
        if periode == "validation": suite = r["mesures"]["net"] > 0; r["verdict"] = None if suite else E.verdict(r["mesures"], None, None, None, None, None)
        else:
            v = preparer({k: z["v_" + k] if "v_" + k in z else z[k] for k in z if not k.startswith("v_")}, h); u = reunir(v, d); r["ensemble"] = bilan(u); r["ensemble"]["details"] = E.details(u, u["cout"]); r["verdict"] = E.juger(coffre.lire("6040", "validation")["mesures"], r["mesures"], r["ensemble"]); suite = True
    coffre.conclure("6040", periode, "continuer" if suite else "arret", r); return r
if __name__ == "__main__": print(json.dumps(etape(sys.argv[1]), indent=1, ensure_ascii=False, default=str))
