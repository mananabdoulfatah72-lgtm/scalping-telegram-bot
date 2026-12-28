"""Piste 2, texte des nouvelles : deux tests separes, « continuation » et « retour ». Etapes validation puis final, chacune une seule fois. usage : piste_nouvelles.py continuation|retour validation|final [information]
« information » : apres un arret, pour remplir le rapport ; plus aucun verdict."""
import json, os, sys, numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nouvelles")]; import epreuve as E, coffre
from evaluer_gdelt import rang as rang_semaine
I_ENTREE, I_SORTIE, MATIN = 95, 385, 89          # 11 h 05, 15 h 55, et 10 h 59 (dernier prix avant 11 h), en minutes depuis 9 h 30


def regles(test, H, important, secondaire, lisible, matin):
    """H : toutes les seances depuis fevrier 2015, dans l'ordre. important, secondaire : parts d'articles ; matin : variation du NQ de 9 h 30 a 11 h (vide si seance incomplete). Rend le sens de la regle et de ses deux adversaires, et le sens du matin."""
    w = np.array(H, "datetime64[D]").astype(int) % 7; bon = np.isfinite(matin); a, b, m = rang_semaine(important, lisible, w), rang_semaine(secondaire, lisible, w), rang_semaine(np.abs(np.where(bon, matin, 0)), bon, w); jouable = lisible & bon & ~np.isnan(a); d = np.where(bon, np.sign(np.where(bon, matin, 0)), 0) * (1 if test == "continuation" else -1)
    ok = lambda x: jouable & ~np.isnan(x) & ((x > .5) if test == "continuation" else (x <= .5)); return {k: np.where(ok(x), d, 0).astype(int) for k, x in (("sens", a), ("nouvelles secondaires", b), ("taille du mouvement du matin", m))} | {"direction": np.where(jouable, d, 0).astype(int), "jouable": jouable, "semaine": w}


def preparer(z, test, p=""):
    """Seances jouables de la periode (p = « v_ » pour relire la validation avec le final)."""
    H, J = z["H"].astype(str), z[p + "J"].astype(str); r = regles(test, H, z["important"], z["secondaire"], z["lisible"], z["matin"]); i = {j: k for k, j in enumerate(H)}; q = np.array([i[j] for j in J]); k = np.flatnonzero(r["jouable"][q]); q = q[k]; o = z[p + "o"][k]; c = z[p + "c"][k]; assert np.allclose(c[:, MATIN] / o[:, 0] - 1, z["matin"][q])
    return dict(J=J[k], t=E.trajet("NQ", o, z[p + "h"][k], z[p + "l"][k], I_ENTREE, I_SORTIE, None), an=np.array([int(j[:4]) for j in J[k]]), classe=np.digitize(z["vix"][q], (15, 20)), hausse=z["hausse"][q], fed=z["fed"][q], **{a: b[q] for a, b in r.items()})


def reunir(a, b): return {k: (tuple(np.concatenate(x) for x in zip(a[k][:3], b[k][:3])) + (a[k][3],)) if k == "t" else np.concatenate([a[k], b[k]]) for k in a}


def bilan(d):
    joue = (d["sens"] != 0).astype(np.int8); g = d["an"] * 10 + d["semaine"]; return E.bilan("NQ", False, d["sens"], d["t"], d["J"], lambda rng, n: (E.redistribuer(joue, g, rng, n) * d["direction"]).astype(np.int8), {k: d[k] for k in ("nouvelles secondaires", "taille du mouvement du matin")}, 2015)


def etape(test, periode, information=False):
    z = coffre.ouvrir(test, periode, information); d = preparer(z, test); c = E.frais("NQ", False, 1, 0); r = {"1 MNQ": E.periode("NQ", False, d["sens"], d["t"], d["J"], 2016) | dict(details=E.details(d, c))}; m = r["1 MNQ"]["mesures"]; np.savez(coffre.C(f"{test}_{periode}_MNQ_trades.npz"), J=d["J"], sens=d["sens"], fin=d["t"][2], cout=c)          # liste datee, pour la courbe du rapport ; fichier prive
    if periode == "validation": suite = m["net"] > 0; r["verdict"] = None if suite else E.verdict(m, None, None, None, None, None)
    else: u = reunir(preparer(z, test, "v_"), d); r["ensemble"] = {"1 MNQ": bilan(u) | dict(details=E.details(u, c))}; r["verdict"] = E.juger(coffre.lire(test, "validation")["1 MNQ"]["mesures"], m, r["ensemble"]["1 MNQ"]); suite = True
    if information: r["sans l'arret"] = r.pop("verdict")          # jamais un verdict : ce que les conditions auraient donne
    coffre.conclure(test, periode, "information" if information else "continuer" if suite else "arret", r); return r
if __name__ == "__main__": print(json.dumps(etape(*sys.argv[1:3], sys.argv[3:] == ["information"]), indent=1, ensure_ascii=False, default=str))
