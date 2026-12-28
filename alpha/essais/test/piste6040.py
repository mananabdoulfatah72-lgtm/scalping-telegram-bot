"""Piste 1, reequilibrage 60/40. Etapes 0 a 3 du protocole, chacune dans l'ordre et une seule fois. usage : piste6040.py publie | entrainement | validation | final [information]
L'effet et le verdict se lisent sur l'ES (1 MES). Le challenge se joue avec 1 MNQ : memes signaux, memes heures, prix du NQ. « information » : apres un arret, pour remplir le rapport ; plus aucun verdict."""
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


CONTRATS = {"1 MES": "ES", "1 MNQ": "NQ"}
def preparer(z, horaire, marche="ES"):
    """Seances jouables de la periode : seance complete, signal de la veille present (et nuit complete pour l'horaire B). marche : contrat joue ; le signal vient toujours de l'ES et du ZN."""
    P, _ = signaux(z["jours"].astype(str), z["es"], z["zn"]); J = z["J"].astype(str); P = P.reindex(J); g = P.sens.notna().to_numpy() & P.suite.eq(True).to_numpy() & z["complete"]; p = "" if marche == "ES" else "nq_"; n = z[p + "nuit"] if horaire == "B" else np.ones(len(J), bool); s = np.where(g & n, P.sens.fillna(0), 0).astype(int); q = np.where(g & n, P.retour.fillna(0), 0).astype(int); k = np.flatnonzero(g)
    o, h, l = (z[p + x][k] for x in "ohl"); t = E.trajet(marche, o, h, l, I_ENTREE, I_SORTIE, None if horaire == "A" else tuple(np.where(z[p + "nuit"][k][:, None], z[p + x][k], o[:, :1]) for x in ("no", "nh", "nl")))
    vix = z["vix"][k]; return dict(J=J[k], sens=s[k], retour=q[k], t=t, classe=np.digitize(vix, (15, 20)), nuit=n[k].astype(int), hausse=z["hausse"][k], fed=z["fed"][k], an=np.array([int(j[:4]) for j in J[k]]), cout=E.frais(marche, horaire == "B", 1, 0), horaire=horaire, marche=marche)


def reunir(a, b): return {k: (tuple(np.concatenate(x) for x in zip(a[k][:3], b[k][:3])) + (a[k][3],)) if k == "t" else a[k] if k in ("cout", "horaire", "marche") else np.concatenate([a[k], b[k]]) for k in a}


def groupes(d): return d["an"] * 100 + d["classe"] * 10 + d["nuit"]          # seances comparables : annee, volatilite, et nuit jouable pour l'horaire B
def bilan(d): return E.bilan(d["marche"], d["horaire"] == "B", d["sens"], d["t"], d["J"], lambda rng, n: E.redistribuer(d["sens"], groupes(d), rng, n), {"simple retour d'un jour": d["retour"]}, 6040)


def garder(nom, d): np.savez(coffre.C(f"{nom}_trades.npz"), J=d["J"], sens=d["sens"], fin=d["t"][2], cout=d["cout"])          # liste datee, pour la courbe du rapport ; fichier prive
def seule(z, h, nom):
    for c, m in CONTRATS.items(): garder(f"6040_{nom}_{h}_{c[2:]}", preparer(z, h, m))
    return {c: E.periode(m, h == "B", d["sens"], d["t"], d["J"], 6041) | dict(details=E.details(d, d["cout"])) for c, m in CONTRATS.items() for d in [preparer(z, h, m)]}


def etape(periode, information=False):
    z = coffre.ouvrir("6040", periode, information)
    if periode == "publie":
        x = S.signal_seuil(z["spy"], z["ief"], "soir"); b, t = pente((z["spy"] - z["ief"])[1:], x[:-1]); P, R = signaux(z["jours"].astype(str), z["es"], z["zn"]); s = S.signal_seuil(R.es.to_numpy(), R.zn.to_numpy(), "soir"); b2, t2 = pente((R.es - R.zn).to_numpy()[1:], s[:-1]); r = dict(fonds=dict(pente=b, t=t, jours=len(x) - 1), contrats=dict(pente=b2, t=t2, jours=len(s) - 1)); suite = b < 0 and t <= -2 and b2 < 0; r["verdict"] = None if suite else "non transposable"
    elif periode == "entrainement": r = {h: seule(z, h, periode) for h in "AB"}; r["horaire"] = next((h for h in "AB" if r[h]["1 MES"]["mesures"]["t"] >= 2), None); suite = r["horaire"] is not None; r["verdict"] = None if suite else "non transposable"
    else:
        h = coffre.lire("6040", "entrainement")["horaire"] or "A"; r = dict(horaire=h, **seule(z, h, periode)); u = {}          # aucun horaire retenu : A, le premier du protocole, seulement pour information
        if information: r["autre horaire"] = {c: E.mesures(d["sens"], d["t"][2], d["cout"]) for c, m in CONTRATS.items() for d in [preparer(z, "AB".replace(h, ""), m)]}
        if periode == "validation": suite = r["1 MES"]["mesures"]["net"] > 0; r["verdict"] = None if suite else E.verdict(r["1 MES"]["mesures"], None, None, None, None, None)
        else:
            zv = {k: z["v_" + k] if "v_" + k in z else z[k] for k in z if not k.startswith("v_")}; r["ensemble"] = {}
            for c, m in CONTRATS.items(): u[c] = reunir(preparer(zv, h, m), preparer(z, h, m)); r["ensemble"][c] = bilan(u[c]) | dict(details=E.details(u[c], u[c]["cout"]))
            r["verdict"] = E.juger(coffre.lire("6040", "validation")["1 MES"]["mesures"], r["1 MES"]["mesures"], r["ensemble"]["1 MES"], r["ensemble"]["1 MNQ"]); suite = True
    if information: r["sans l'arret"] = r.pop("verdict")          # jamais un verdict : ce que les conditions auraient donne
    coffre.conclure("6040", periode, "information" if information else "continuer" if suite else "arret", r); return r
if __name__ == "__main__": print(json.dumps(etape(sys.argv[1], sys.argv[2:] == ["information"]), indent=1, ensure_ascii=False, default=str))
