"""Phase 12 : aide a la decision manuelle. Prevoit la volatilite de la seance, en deduit une taille maximale, et refuse toute strategie sous le niveau E4. N'envoie aucun ordre.
Validation : python labo/decision.py valider        Fiche : python labo/decision.py fiche <capital> <perte acceptee par seance en %>"""
import datetime as dt, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import donnees as D, phase6 as F, phase7 as P7, registre as G, stats as S
VERSION = "1.0"; R = Path(__file__).parent / "resultats"; I = ("NQ", "ES", "YM", "RTY")


def tableau(recent=False):
    """recent : NQ prolonge avec le fichier du robot (Yahoo depuis le 30 sept. 2026), pour la fiche seulement."""
    b = {n: P7.base(n) for n in F.M7}
    if recent:
        import benchmarks as B
        m = B.nq_complet(); c = dict(zip(b["NQ"][5].J, b["NQ"][5].contrat)); m.contrat = np.array([c.get(j, max(c.values())) for j in m.J]); b["NQ"] = P7.base("NQ", m)
    v = pd.DataFrame({n: pd.Series(np.log(np.sqrt((x[1] ** 2).sum(1))), x[0]) for n, x in b.items()}).sort_index(); return b, v


def variables(n, b, v, fed):
    J, r, lc, lo, ec, m = b[n]; y = v[n].reindex(J); q = y.shift(1); h5, h22 = q.rolling(5).mean(), q.rolling(22).mean(); e = np.abs(np.nan_to_num(ec)) / np.exp(h22); z = v - v.rolling(60, min_periods=30).mean(); au = z.drop(columns=n).mean(axis=1).shift(1).reindex(J).fillna(0)
    X = np.c_[q, h5, h22, np.log1p(e), au, *([np.array([j in fed for j in J], float)] if n in I else [])]; naif = .5 * np.log((np.exp(2 * y)).rolling(20).mean().shift(1)); return J, y.to_numpy(), X, naif.to_numpy()


def prevision(J, y, X, depart=500, pas=125):
    """Reapprise tous les 125 jours sur le passe seul. Renvoie log-volatilite prevue, corrigee pour viser la variance."""
    k = ~np.isnan(X).any(1); f = np.full(len(y), np.nan)
    for a in range(depart, len(y), pas): i = k.copy(); i[a - 1:] = False; g = S._ridge(X[i], y[i], 1e-3); e = y[i] - g(X[i]); z = np.flatnonzero(k[a:a + pas]) + a; f[z] = g(X[z]) + .5 * np.log(np.mean(np.exp(2 * e)))
    return f


def valider():
    b, v = tableau(); fed = set(D.octets(*D.FED).decode().split()); l = []
    for n in F.M7:
        J, y, X, nf = variables(n, b, v, fed); f = prevision(J, y, X); k = ~np.isnan(f) & ~np.isnan(nf); a = k & (J <= F.FIN); z = k & (J > F.FIN); q = lambda p, i: S.qlike(np.exp(2 * y[i]), np.exp(2 * p[i])); da, dz = q(nf, a) - q(f, a), q(nf, z) - q(f, z); mv = np.abs(b[n][2][:, -1] - b[n][3][:, 0])
        l.append(dict(marche=n, seances=int(a.sum()), qlike_naif=q(nf, a).mean(), qlike_modele=q(f, a).mean(), t=S.t_hac(da), p=S.p_hac(da), quarts_positifs=sum(x.sum() > 0 for x in np.array_split(da, 4)), t_sans_5=S.t_hac(np.sort(da)[:-5]), gain_2023=100 * (1 - q(f, z).mean() / q(nf, z).mean()), t_2023=S.t_hac(dz), erreur_typique_naif=np.exp(np.abs(y - nf)[k].mean()) - 1, erreur_typique_modele=np.exp(np.abs(y - f)[k].mean()) - 1, seances_plus_de_2_fois_naif=(mv[k] > 2 * np.exp(nf[k])).mean(), seances_plus_de_2_fois=(mv[k] > 2 * np.exp(f[k])).mean()))
    d = pd.DataFrame(l); d["gain_pc"] = 100 * (1 - d.qlike_modele / d.qlike_naif); d["p_holm"] = S.holm(d.p); d["niveau"] = np.where(d.p_holm < .05, np.where((d.quarts_positifs >= 3) & (d.t_sans_5 > 1.65) & (d.gain_2023 > 0), 3, 2), 1); return d


def autorisee(id, dossier=None): return any(x["id"] == id and x["niveau"][:2] in ("E4", "E5") for x in G.lire("experiences", dossier))


def taille(capital, perte_pc, vol_bps, prix, dollar, pertes=2.0):
    """Contrats micro au plus, pour qu'une seance adverse de 'pertes' fois la volatilite prevue reste sous la perte acceptee. Arrondi vers le bas."""
    return int(np.floor(capital * perte_pc / 100 / (pertes * vol_bps / 1e4 * prix * dollar) + 1e-9))


def prochaine(n, b, v, fed, jour, ecart_pc=None):
    """Volatilite prevue (en points de base) de la seance suivante, non encore ouverte. Ecart d'ouverture inconnu : ecart median recent."""
    J, r, lc, lo, ec, m = b[n]; e = np.nanmedian(np.abs(ec[-60:])) if ecart_pc is None else abs(ecart_pc) * 100; x = lambda z, q: np.concatenate([z, np.full((1, *z.shape[1:]), q)]); c = dict(b); c[n] = (np.append(J, jour), x(r, np.nan), x(lc, np.nan), x(lo, np.nan), np.r_[ec, e], m); w = v.copy(); w.loc[jour] = np.nan; J2, y, X, _ = variables(n, c, w.sort_index(), fed); k = ~np.isnan(X).any(1) & ~np.isnan(y); g = S._ridge(X[k], y[k], 1e-3); u = y[k] - g(X[k]); return float(np.exp(g(X[-1:])[0] + .5 * np.log(np.mean(np.exp(2 * u)))))


def fiche(capital, perte_pc, aujourdhui=None):
    b, v = tableau(True); fed = set(D.octets(*D.FED).decode().split()); auj = aujourdhui or dt.date.today().isoformat(); o = [f"# Fiche de décision", "", f"Capital {capital:.0f} $, perte acceptée {perte_pc} % par séance, soit {capital * perte_pc / 100:.0f} $. Prévision pour la prochaine séance, écart d'ouverture supposé habituel.", "", "| Marché | Dernière séance connue | Volatilité prévue | 1 micro, séance adverse | Micros au plus |", "|---|---|---|---|---|"]; vieux = []
    for n in F.M7:
        J = b[n][0]; f = prochaine(n, b, v, fed, max(auj, J[-1] + "+")); px = np.exp(b[n][2][-1, -1] / 1e4); d = D.MINUTES[n][6]; o.append(f"| {n} | {J[-1]} | {f / 100:.2f} % | {2 * f / 1e4 * px * d:,.0f} $ | {taille(capital, perte_pc, f, px, d)} |".replace(",", " "))
        if (dt.date.fromisoformat(auj) - dt.date.fromisoformat(J[-1])).days > 5: vieux.append(n)
    h = sorted({x["id"] for x in G.lire("hypotheses") if x["id"].startswith(("P8", "P5-R", "P6-R", "P7-E"))}); ok = [i for i in h if autorisee(i)]; o += ["", "## Stratégies autorisées", "", ", ".join(ok) if ok else f"**Aucune.** Les {len(h)} hypothèses de direction du registre sont sous le niveau E4. La fiche ne propose donc aucun sens d'achat ou de vente."]
    if vieux: o += ["", f"**FICHE PÉRIMÉE, à ne pas utiliser :** données de plus de 5 jours pour {', '.join(vieux)}."]
    return "\n".join(o)


if __name__ == "__main__":
    if sys.argv[1:2] == ["valider"]: d = valider(); d.round(4).to_csv(R / "phase12_volatilite.csv", index=False); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 30); print(d.round(3).to_string())
    else: print(fiche(float(sys.argv[2]), float(sys.argv[3])))
