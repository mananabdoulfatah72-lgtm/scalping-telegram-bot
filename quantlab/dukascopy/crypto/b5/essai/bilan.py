"""Batterie 5 : chiffres de chaque variante, correction pour essais multiples, vitesse de reaction, choix des candidates et decision. Aucun fichier n'est lu ici."""
import itertools
import numpy as np, pandas as pd
from scipy.stats import norm
import nuit as X                          # en premier : il donne acces aux programmes de la batterie 1
import mesure as M
from ensemble import sharpe_corrige


def periode(D, a, b): return np.flatnonzero((D["jours"] >= pd.Timestamp(a)) & (D["jours"] <= pd.Timestamp(b)) & D["pleine"])


def regime(N, P):
    """Volatilite deja connue avant la nuit : mouvement habituel de la fenetre 0 h UTC -> prochaine seance, compare a sa mediane des 250 seances precedentes."""
    c, j = N.D["cours"], N.D["jours"].to_numpy().astype("datetime64[m]").astype(np.int64).astype(float); u = pd.Series(X.taille(N._r(c.indice(j, P["tolerance"]), c.indice(N.D["seance"], P["tolerance"])), P["mouvement_habituel"])); m = u.shift(1).rolling(P["regime"]["seances"], min_periods=P["regime"]["minimum"]).median(); return np.where(u.isna() | m.isna(), 0, np.where(u > m, 1, -1))


def chiffres(g, k, P, D, vol):
    """Tous les chiffres d'une variante sur les seances k. `brut` et `cout` portent deja le sens joue."""
    r = M.resume(g["brut"], g["cout"], g["joue"], k, 1, P); r["trades"] = int(g["joue"][k].sum())
    if r["t"] is None: return r
    x = (g["brut"] - g["cout"])[k]; j = g["joue"][k] > 0; y = x[j]; u = g["u"][k][j]; an, mois = D["jours"][k].year.to_numpy(), D["jours"][k].month.to_numpy(); f = lambda m: dict(trades=int((j & m).sum()), net=float(x[j & m].mean()) if (j & m).any() else None, total=float(x[j & m].sum()))
    dollars = lambda c, x: float((x[k][j] * u * g["prix"][k][j]).mean() * P["contrats"][c]["taille"]); mng = g["brut"] - g["mng"]
    r.update(gain_moyen=float(y[y > 0].mean()) if (y > 0).any() else None, perte_moyenne=float(y[y < 0].mean()) if (y < 0).any() else None, net_severe=float((g["brut"] - g["severe"])[k][j].mean()), net_mng=float(mng[k][j].mean()), net_mng_severe=float((g["brut"] - P["frais_severes"] * g["mng"])[k][j].mean()), t_mng=float(M.t_(mng[k], g["joue"][k], P["statistique"]["retards_nw"])[1]), net_cfd=float(g["cfd"][k][j].mean()), brut_pb=float((g["brut"][k][j] * u).mean() * 1e4), net_pb=float((y * u).mean() * 1e4), cout_pb=float((g["cout"][k][j] * u).mean() * 1e4), usuel_pb=float(u.mean() * 1e4), dollars_ng=dollars("NG", g["brut"] - g["cout"]), dollars_mng=dollars("MNG", mng))
    r["annees"] = {int(a): f(an == a) for a in np.unique(an)}; r["saisons"] = {s: f(np.isin(mois, m)) for s, m in P["saisons"].items()}; r["volatilite"] = {"forte": f(vol[k] > 0), "calme": f(vol[k] < 0)}; r["surprise"] = {"position longue": f(g["position"][k] > 0), "position courte": f(g["position"][k] < 0)}; r["apres_pause"], r["lendemain"] = f(D["pause"][k]), f(~D["pause"][k]); v = D["jours"][k] >= pd.Timestamp(P["heures_verifiees_depuis"]); r["heures"] = {"vérifiées": f(v), "prudentes": f(~v)}; return r


def familles(G, J, P, tirages=None):
    """Correction pour essais multiples (Romano et Wolf) : seances tirees par blocs, les memes pour toutes les variantes ; probabilite que la meilleure des variantes restantes fasse aussi bien par chance. G : gains nets, J : 1 si jouee ; [variante, seance]."""
    Z = P["statistique"]; L, T = Z["bloc"], G.shape[1]; n = J.sum(1); assert (n > 30).all(); m, t = M.t_(G, J, Z["retards_nw"]); E = (G - m[:, None]) * J; rng = np.random.default_rng(Z["graine"] + 7); ordre = np.argsort(-t); B = tirages or Z["tirages_familles"]; Q = np.empty((B, len(t)))
    for b in range(B):
        i = ((rng.integers(0, T, -(-T // L))[:, None] + np.arange(L)) % T).ravel()[:T]; Jb = J[:, i]; assez = Jb.sum(1) > 10; s = np.full(len(t), -9.); s[assez] = M.t_(E[assez][:, i], Jb[assez], Z["retards_nw"])[1]; Q[b] = np.maximum.accumulate(s[ordre][::-1])[::-1]
    p = np.maximum.accumulate((1 + (Q >= t[ordre]).sum(0)) / (B + 1)); r = np.empty(len(t)); r[ordre] = p; return t, r, float(np.quantile(Q[:, 0], .95))


def surapprentissage(G, P):
    """Probabilite de surapprentissage (Bailey et coll.) : la meilleure variante sur la moitie des blocs est-elle sous la mediane sur l'autre moitie ?"""
    S = P["statistique"]["blocs_pbo"]; B = np.array_split(np.arange(G.shape[1]), S); s1 = np.stack([G[:, b].sum(1) for b in B]); s2 = np.stack([(G[:, b] ** 2).sum(1) for b in B]); nb = np.array([len(b) for b in B]); C = np.array(list(itertools.combinations(range(S), S // 2))); dedans = np.zeros((len(C), S)); np.put_along_axis(dedans, C, 1., 1)
    f = lambda w: (lambda a, b, n: a / n / np.sqrt(np.maximum(b / n - (a / n) ** 2, 1e-300)))(w @ s1, w @ s2, (w @ nb)[:, None]); a, b = f(dedans), f(1 - dedans); q = a.argmax(1); rang = (b < b[np.arange(len(C)), q][:, None]).sum(1) / (G.shape[0] - 1); return float((rang < .5).mean())


def hasard(N, v, k, P, t):
    """Meme variante, avec les signaux d'autres nuits : tout le calcul est refait apres un decalage en rond des z dans la periode."""
    import copy
    Z = P["statistique"]; rng = np.random.default_rng(Z["graine"] + 3); d = np.sort(rng.choice(np.arange(Z["decalage_minimum"], len(k) - Z["decalage_minimum"] + 1), min(Z["decalages"], len(k) - 2 * Z["decalage_minimum"]), replace=False)); s = v["signal"]; R = []; F = copy.copy(N)
    for q in d:
        z, m = N.S[s]["z"].copy(), N.S[s]["morceaux"].copy(); z[k], m[k] = np.roll(z[k], q), np.roll(m[k], q, 0); F.S = {**N.S, s: {**N.S[s], "z": z, "morceaux": m}}; g = F.jouer(v)
        if g["joue"][k].sum() > 30: R.append(M.t_((g["brut"] - g["cout"])[k], g["joue"][k], Z["retards_nw"])[1])
    R = np.array(R, float); return dict(tirages=len(R), rang=float((R < t).mean()), t_median=float(np.median(R)))


def pentes(Y, z, P):
    """Pente de chaque ligne de Y sur z (moindres carres, constante comprise), sur les seances ou les deux existent ; intervalle a 95 % en tirant les seances par blocs."""
    Z = P["statistique"]; bon = np.isfinite(z) & np.isfinite(Y); zz = np.where(bon, z, 0.); yy = np.where(bon, Y, 0.); n = bon.astype(float); L, T = Z["bloc"], Y.shape[1]; rng = np.random.default_rng(Z["graine"] + 11)
    def pente(i): sn, sz, sy, szz, szy = (q[:, i].sum(1) for q in (n, zz, yy, zz * zz, zz * yy)); return (szy - sz * sy / sn) / (szz - sz ** 2 / sn)
    with np.errstate(invalid="ignore", divide="ignore"): e = pente(np.arange(T)); R = np.stack([pente(((rng.integers(0, T, -(-T // L))[:, None] + np.arange(L)) % T).ravel()[:T]) for _ in range(Z["tirages_pentes"])])
    return dict(pente=e.tolist(), bas=np.nanquantile(R, .025, 0).tolist(), haut=np.nanquantile(R, .975, 0).tolist(), seances=n.sum(1).astype(int).tolist())


def reste(N, s, k, P):
    """Ce qui reste apres la publication, toutes seances confondues, sans seuil : pente sur z de la premiere reaction (avant E0), puis de la variation de E0 a chaque sortie. En mouvements habituels de chaque fenetre, et en points de base compares aux frais d'un aller-retour divises par le |z| moyen des seances jouees : au-dessous, une surprise moyenne ne paie pas ses frais."""
    H = P["grille"]["horizons"]; F = [N.reaction(s)] + [N.fenetre(s, 0, h) for h in H]; z = N.S[s]["z"][k]; y = np.stack([f["r"][k] for f in F]); u = np.stack([f["u"][k] for f in F]); joue = np.abs(z) >= N.seuil; prix = N.D["cours"].prix(F[1]["a"])[k]; prix = prix[joue & np.isfinite(prix)]
    return dict(fenetres=["première réaction"] + [str(h) for h in H], habituels=pentes(y / u, z, P), points_de_base=pentes(y * 1e4, z, P), z_moyen=float(np.mean(np.abs(z[joue]))), frais_pb={c: float((x["frais_dollars"] / (x["taille"] * prix)).mean() * 1e4) for c, x in P["contrats"].items()})


def profil(N, s, k, P):
    """Vitesse de reaction : pente, sur z, de la variation du prix entre le debut de la passe et chaque instant, toutes seances confondues ; en mouvements habituels de la fenetre entiere. Avant la publication, la pente doit etre nulle. Intervalle a 95 % par blocs de seances."""
    c, Z = N.D["cours"], P["statistique"]; debut = N.D["jours"].to_numpy().astype("datetime64[m]").astype(np.int64) + 60. * X.W.PASSES[X.W.SIGNAUX[s][1]]; a = c.indice(debut, 1e9); f = c.indice(N.D["seance"], P["tolerance"]); u = X.taille(N._r(a, f), P["mouvement_habituel"]); z = N.S[s]["z"]; dur = int(np.nanmedian(N.D["seance"] - debut)); M_ = np.arange(0, dur + 1, P["profil"]["pas"]); Y = np.full((len(M_), len(k)), np.nan)
    for i, m in enumerate(M_):
        b = c.indice(debut + m, P["tolerance"]); Y[i] = np.where((b >= a) & (a >= 0) & (debut + m <= N.D["seance"]), c.prix(b) / c.prix(a) - 1, np.nan)[k] / u[k]
    x = pentes(Y, z[k], P); connu = N.S[s]["connu"][k] - debut[k]; connu = connu[np.isfinite(connu)]; return dict(minutes=M_.tolist(), **x, lisible=[float(np.quantile(connu, q)) for q in (.05, .5, .95)], entree_mediane=float(np.nanmedian(N.E0[s][k] - debut[k])))


def voisines(V, v, P):
    """Cases voisines de la grille : meme signal, famille et sens ; delai ou horizon d'a cote."""
    D, H = P["grille"]["delais"], P["grille"]["horizons_correction" if v["famille"] == "sur correction" else "horizons"]; i, h = D.index(v["delai"]), H.index(v["horizon"]); c = {(D[a], H[b]) for a, b in ((i - 1, h), (i + 1, h), (i, h - 1), (i, h + 1)) if 0 <= a < len(D) and 0 <= b < len(H)}
    return [q for q, w in enumerate(V) if all(w[x] == v[x] for x in ("signal", "famille", "sens")) and (w["delai"], w["horizon"]) in c]


def choisir(V, R, retard, P):
    """Candidates a la confirmation, selon une regle ecrite d'avance. `retard` : gain net de chaque variante quand l'entree a 5 minutes de retard."""
    c = P["choix"]; L = []
    for i, (v, r) in enumerate(zip(V, R)):
        if r["t"] is None: continue
        w = voisines(V, v, P); pos = sum((R[q].get("net") or -1) > 0 for q in w); q = dict(trades=r["trades"] >= c["trades"], t=r["t"] >= c["t"], voisines=c["voisines_positives"][1] * pos >= c["voisines_positives"][0] * len(w), meilleurs=r["sans_meilleurs"] > 0, annees=sum(a["total"] > 0 for a in r["annees"].values()) >= c["annees_positives"], retard=retard[i] is not None and retard[i] > 0); r["choix"] = {a: bool(b) for a, b in q.items()}
        if all(q.values()): L.append(i)
    L.sort(key=lambda i: -R[i]["t"]); garde = []
    for i in L:
        if len(garde) < c["maximum"] and not any(V[i]["signal"] == V[q]["signal"] and V[i]["famille"] == V[q]["famille"] and V[i]["sens"] == V[q]["sens"] for q in garde): garde.append(i)
    return garde


def grille(N, V): return [N.jouer(v) for v in V]


def tableau(J, k, quoi="net"): return np.stack([((g["brut"] - g["cout"]) if quoi == "net" else g[quoi])[k] for g in J])


def decouverte(P, **monde):
    """Toutes les variantes sur la decouverte, corrections, choix des candidates. Rend les chiffres et, a part, les gains par seance (prives)."""
    D = X.charger(P, "decouverte", **monde); N, V, k = X.Nuit(D, P), X.variantes(P), periode(D, *P["periodes"]["decouverte"]); J = grille(N, V); vol = regime(N, P); R = [chiffres(g, k, P, D, vol) for g in J]; retard = X.Nuit(D, P, retard=P["voisins"]["retard"][0]); tard = [M.t_((g["brut"] - g["cout"])[k], g["joue"][k], P["statistique"]["retards_nw"])[0] if g["joue"][k].sum() > 30 else None for g in grille(retard, V)]
    ok = [i for i, r in enumerate(R) if r["t"] is not None]; joue = tableau(J, k, "joue")[ok]; net, brut = tableau(J, k)[ok], tableau(J, k, "brut")[ok]; tn, pn, qn = familles(net, joue, P); tb, pb, qb = familles(brut, joue, P); choix = choisir(V, R, tard, P)
    for a, i in enumerate(ok): R[i].update(p_corrige=float(pn[a]), p_corrige_brut=float(pb[a]), retard_5=float(tard[i]) if tard[i] is not None else None, hasard=hasard(N, V[i], k, P, R[i]["t"]))
    r = dict(essais=[dict(v, **x) for v, x in zip(V, R)], seuil_familles=dict(net=qn, brut=qb), surapprentissage=surapprentissage(net, P), profils={s: profil(N, s, k, P) for s in X.W.SIGNAUX}, restes={s: reste(N, s, k, P) for s in X.W.SIGNAUX}, sharpe_corrige=sharpe_corrige(net.T, [V[i]["cle"] for i in ok], P["premier_essai"] - 1 + len(V)), candidates=[V[i]["cle"] for i in choix], seances=len(k))
    return r, dict(jours=D["jours"][k].strftime("%Y-%m-%d").to_numpy().astype(str), brut=tableau(J, k, "brut"), cout=tableau(J, k, "cout"), joue=tableau(J, k, "joue"), **{q: np.stack([g[q][k] for g in J]) for q in ("entree", "sortie")})


def holm(t):
    """Probabilites corrigees (Holm) des t de la confirmation, un seul cote ; une candidate sans t compte pour 1."""
    p = np.array([1. if x is None else norm.sf(x) for x in t]); o = np.argsort(p); r = np.empty(len(p)); r[o] = np.minimum(1, np.maximum.accumulate((len(p) - np.arange(len(p))) * p[o])); return r.tolist()


def vrai_contrat(N, v, P):
    """Memes trades, rejoues sur le contrat NG du CME (bougies d'une heure) : entree et sortie repoussees a l'heure pleine suivante, sur le CFD comme sur le contrat. Possible seulement pour les sorties assez lointaines."""
    p, c = P["vrai_contrat"], N.D["cours"]
    if str(v["horizon"]) not in p["sorties"]: return dict(possible=False, accepte=False)
    x = pd.read_csv(X.P_ + "/" + p["fichier"], usecols=["t", "o"]); t = pd.DatetimeIndex(x.t).tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT").tz_convert("UTC").tz_localize(None); ok = ~t.isna(); ng = pd.Series(x.o.to_numpy(float)[ok], t[ok].to_numpy().astype("datetime64[m]").astype(np.int64)); ng = ng[~ng.index.duplicated()]
    g = N.jouer(v); k = periode(N.D, *p["periode"]); k = k[g["joue"][k] > 0]; a, b = (60 * np.ceil((g[q][k] + c.t0) / 60).astype(np.int64) for q in ("entree", "sortie")); r = ng.reindex(b).to_numpy() / ng.reindex(a).to_numpy() - 1; w = c.prix(c.indice(b, P["tolerance"])) / c.prix(c.indice(a, P["tolerance"])) - 1; bon = np.isfinite(r) & np.isfinite(w) & (b > a); ecarte = bon & (np.abs(r - w) > p["ecart_maximal"]); bon &= ~ecarte; s = g["position"][k][bon]; r, w = s * r[bon], s * w[bon]; n = int(bon.sum())
    d = dict(possible=True, trades=n, ecartes=int(ecarte.sum())); d.update(brut_pb=float(r.mean() * 1e4), brut_cfd_pb=float(w.mean() * 1e4), correlation=float(np.corrcoef(r, w)[0, 1])) if n > 2 else None; d["accepte"] = bool(n >= p["trades_minimum"] and d["brut_pb"] > 0 and d["correlation"] >= p["correlation"]); return d


def validation(P, dec, **monde):
    """Ouverte une seule fois, pour les candidates seulement. La decouverte est refaite avec toutes les donnees : si elle change, une position lit le futur."""
    D = X.charger(P, "validation", **monde); per, c = P["periodes"], P["decision"]; V = {v["cle"]: v for v in X.variantes(P)}; avant = {e["cle"]: e for e in dec["essais"]}; N = X.Nuit(D, P); vol = regime(N, P); k1, k2 = periode(D, *per["decouverte"]), periode(D, *per["validation"]); k = np.r_[k1, k2]; S = []
    for cle in dec["candidates"]:
        v = V[cle]; g = N.jouer(v); r1 = chiffres(g, k1, P, D, vol); assert r1["trades"] == avant[cle]["trades"] and abs(r1["t"] - avant[cle]["t"]) < 1e-9, "la decouverte refaite avec toutes les donnees change : une position lit le futur"
        r2, r = chiffres(g, k2, P, D, vol), chiffres(g, k, P, D, vol); h = hasard(N, v, k, P, r["t"]); vo = {}
        for q, L in P["voisins"].items():
            for x in L: w = X.Nuit(D, P, **{q: x}).jouer(v); vo[f"{q} {'/'.join(map(str, x.values())) if isinstance(x, dict) else x}"] = M.t_((w["brut"] - w["cout"])[k], w["joue"][k], P["statistique"]["retards_nw"])[0] if w["joue"][k].sum() > 30 else None
        an = [a["total"] for a in r["annees"].values() if a["trades"]]; m = r2["t"] is not None; so = dict(hasard=h["rang"] >= c["rang_hasard"], annees=c["annees_positives"][1] * sum(z > 0 for z in an) >= c["annees_positives"][0] * len(an), meilleurs=m and r2["sans_meilleurs"] > 0, voisins=None not in vo.values() and min(vo.values()) > 0 and np.mean(list(vo.values())) >= c["voisins_part"] * r["net"], severe=r["net_severe"] > 0); so = {a: bool(b) for a, b in so.items()}
        S.append(dict(essai=cle, numero=v["numero"], validation=r2, ensemble=r, hasard=h, voisins=vo, solidite=so, vrai_contrat=vrai_contrat(N, v, P)))
    for x, h in zip(S, holm([x["validation"]["t"] for x in S])):
        a, b = x["validation"], x["ensemble"]; x["p_holm"] = h; x["verdict"] = "non conclue" if a["t"] is None or a["trades"] < c["trades_minimum"] else "rejetée à la validation" if a["net"] <= 0 else "non conclue" if a["t"] < c["t_validation"] or h > c["erreur_holm"] else "retenue" if b["t"] >= c["t_ensemble"] and all(x["solidite"].values()) and x["vrai_contrat"]["accepte"] else "indice"
    return dict(verdicts=S, profils={s: profil(N, s, k2, P) for s in X.W.SIGNAUX}, restes={s: reste(N, s, k2, P) for s in X.W.SIGNAUX})
