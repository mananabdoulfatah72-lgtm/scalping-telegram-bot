"""Controles de LAB-02 sur prix inventes. `python controles.py <partie>` ; parties : signal, regard, mesures, compte, defauts, coffre. Chaque partie s'arrete a la premiere erreur. INVENTES : dossier des jeux inventes."""
import io, json, os, shutil, subprocess, sys, tempfile, zipfile
import numpy as np
import pandas as pd
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ICI); P = json.load(open(ICI + "/parametres.json")); I = os.environ["INVENTES"]; dit = lambda *x: print("ok ", *x)


def _jeu(s, nom="retour", fin="2023-06-30 23:55"):
    import lecture as L, signaux as S
    D = f"{I}/{nom}/brut"; pos, _ = L.positions(D, s); per, com = L.bougies(D, "perpetuel", s).loc[:fin], L.bougies(D, "comptant", s).loc[:fin]; pos = pos.loc[:fin]; return pos, per, com, S.horaire(pos, per)


def signal():
    import gains as G, signaux as S
    for s in ("BTCUSDT", "CHZUSDT"):
        pos, per, com, T = _jeu(s, fin="2022-12-31 23:55"); M = S.mesures(T, P); C = S.chocs(M, P); a, b = S.evenements(C, P); X = G.grille(com, T.index, (10,)); g, v = G.mouvement(X, P), G.volatilite(X, P); E, manque = G.episodes(s, M["r"], a, b, g, v)
        # ecriture naive, sans pandas, a partir des seules bougies et photos
        px = {t: c for t, c in zip(per.index, per["cloture"])}; oi = dict(zip(pos.index, pos["positions"])); co, cc = dict(zip(com.index, com["ouverture"])), dict(zip(com.index, com["cloture"])); m5, h1 = pd.Timedelta(minutes=5), pd.Timedelta(hours=1); H = list(T.index); lp = np.log([px[h - m5] if h - m5 in px else np.nan for h in H]); lq = np.log([oi.get(h, np.nan) for h in H]); lc = np.log([cc.get(h - m5, np.nan) for h in H]); r, q = np.r_[np.nan, np.diff(lp)], np.r_[np.nan, np.diff(lq)]; m4 = np.r_[[np.nan] * 4, lc[4:] - lc[:-4]]; pu, od, der_p, der_o, lignes = [], [], -99, -99, []
        for i in range(len(H)):
            if i < 1: continue
            w = r[max(0, i - 720):i]; w = w[np.isfinite(w)]; z = q[max(0, i - 2160):i]; z = z[np.isfinite(z)]
            if len(w) < 480 or len(z) < 1440 or not np.isfinite(r[i]) or not np.isfinite(q[i]) or abs(r[i]) < 2 * np.std(w, ddof=1): continue
            if q[i] <= np.percentile(z, 5) and q[i] < 0 and i - der_p >= 4: pu.append(i); der_p = i; genre = True
            elif not (q[i] <= np.percentile(z, 5) and q[i] < 0) and q[i] >= 0 and i - der_p >= 4 and i - der_o >= 4: od.append(i); der_o = i; genre = False
            else: continue
            u = m4[max(0, i - 720):i]; u = u[np.isfinite(u)]; e, x = co.get(H[i] + 2 * m5), co.get(H[i] + 2 * m5 + 4 * h1)
            if len(u) >= 480 and e and x: lignes.append((H[i], genre, -np.sign(r[i]) * (np.log(x) - np.log(e)) / np.std(u, ddof=1)))
        assert list(a) == [H[i] for i in pu] and list(b) == [H[i] for i in od]; L_ = pd.DataFrame(lignes, columns=["h", "purge", "y"]).sort_values(["purge", "h"], ascending=[False, True]); assert len(L_) == len(E) and (L_["h"].to_numpy() == E["h"].to_numpy()).all() and np.allclose(L_["y"], E["retour"], atol=1e-9, rtol=0); dit(s, ":", len(a), "purges,", len(b), "chocs ordinaires et tous les gains identiques a une ecriture naive")


def regard():
    import gains as G, signaux as S
    for s in ("BTCUSDT", "ETHUSDT"):
        pos, per, com, T = _jeu(s); coupe = pd.Timestamp("2022-11-15 07:00"); rng = np.random.default_rng(4); f = lambda d, t: d * np.where(d.index >= t, np.exp(np.cumsum(rng.standard_normal(len(d)) * .003)), 1.)[:, None]
        per2, com2 = f(per, coupe), f(com, coupe); pos2 = pos.copy(); pos2["positions"] = pos["positions"] * np.where(pos.index > coupe, np.exp(np.cumsum(rng.standard_normal(len(pos)) * .002)), 1.); T2 = S.horaire(pos2, per2); M, M2 = S.mesures(T, P), S.mesures(T2, P); (a, b), (a2, b2) = (S.evenements(S.chocs(m, P), P) for m in (M, M2)); X, X2 = G.grille(com, T.index, (10,)), G.grille(com2, T2.index, (10,)); v, v2 = G.volatilite(X, P), G.volatilite(X2, P)
        assert M.loc[:coupe].equals(M2.loc[:coupe]) and list(a[a <= coupe]) == list(a2[a2 <= coupe]) and list(b[b <= coupe]) == list(b2[b2 <= coupe]) and v.loc[:coupe].equals(v2.loc[:coupe]); assert list(a[a > coupe]) != list(a2[a2 > coupe]); g, g2 = G.mouvement(X, P), G.mouvement(X2, P); fin = coupe - pd.Timedelta(hours=5); assert g.loc[:fin].equals(g2.loc[:fin]) and not g.loc[coupe:].equals(g2.loc[coupe:])
        dit(s, ": changer tous les prix a partir du", coupe, "et toutes les positions d'apres ne change ni signal, ni liste de purges, ni volatilite jusqu'a cette heure ; seuls les gains qui sortent apres changent")


def mesures():
    import mesures as M
    rng = np.random.default_rng(2); J = pd.date_range("2024-01-01", periods=400, freq="D"); h = pd.DatetimeIndex([j + pd.Timedelta(hours=9) for j in J]); y = rng.standard_normal(400) + .1; r = M.resume(h, y, J, P); assert np.isclose(r["t"], y.mean() / (y.std(ddof=1) / 20)) and np.isclose(r["moyenne"], y.mean()); dit("une heure de purge par jour : t egal au t classique")
    e = y - y.mean(); g = lambda k: (e[k:] * e[:400 - k]).sum(); v = g(0) + 2 * sum((1 - k / 6) * g(k) for k in range(1, 6)); assert np.isclose(r["t_nw"], y.mean() * 400 / np.sqrt(v * 400 / 399)); dit("t de Newey-West : egal a la formule")
    h2 = pd.DatetimeIndex(np.repeat(h, 3)); y2 = np.repeat(y, 3) + np.tile([-1., 0., 1.], 400); r2 = M.resume(h2, y2, J, P); assert np.isclose(r2["t"], r["t"]) and r2["heures"] == 400; dit("trois cryptomonnaies purgees a la meme heure comptent pour une seule observation"); o = M.resume(h, -y, J, P); assert np.isclose(o["t_retenu"], -r["t_retenu"]) and np.isclose(o["bas"], -r["haut"]); dit("les deux sens sont exactement opposes")
    dedans, t_ = 0, []
    for k in range(300):          # jours tres inegaux, gains du meme jour lies, aucun effet
        n = rng.poisson(rng.gamma(.8, 3.2, 500)); jour = np.repeat(np.arange(500), n); x = .6 * rng.standard_normal(500)[jour] * np.sqrt(1) + rng.standard_t(5, len(jour)); S, N = np.bincount(jour, weights=x, minlength=500), n.astype(float); Q = json.loads(json.dumps(P)); Q["intervalle"]["tirages"] = 600; bas, haut = M.intervalle(S, N, Q); dedans += bas <= 0 <= haut; t_.append(M.estimer(S, N, P)[3])
    t_ = np.array(t_); assert .90 <= dedans / 300 <= .98 and .8 < t_.std() < 1.1; dit(f"sans effet, jours inegaux et gains lies : l'intervalle a 95 % contient zero {100 * dedans / 300:.0f} % du temps ; le t a un ecart-type de {t_.std():.2f}")


def compte():
    import calendrier as K, compte as C, compte_seances as N
    h = pd.DatetimeIndex(["2024-07-09 22:00", "2024-07-10 14:00", "2024-07-13 03:00", "2024-07-10 16:00", "2024-01-10 23:00", "2024-07-04 10:00"]); s = pd.Series(N.seance(h, P)); assert str(s[0].date()) == "2024-07-10" and str(s[1].date()) == "2024-07-10" and s[2:4].isna().all() and str(s[4].date()) == "2024-01-11" and s[5] is pd.NaT; dit("seances : 18 h a New York ouvre la seance du lendemain ; samedi, midi passe et jour ferie sont refuses ; heure d'ete et heure d'hiver justes")
    T = pd.DataFrame(dict(h=h[:2], seance=s[:2], s=[.01, .02], mouvement=np.log([1.01, .97]))); W = dict(variation=np.array([.01, -.03]), pire_achat=np.array([-.005, -.04]), pire_vente=np.array([-.012, -.001])); V, f = 8500., 7.; J = K.seances_pleines(*P["periodes"]["bitcoin"]); i = J.get_loc(pd.Timestamp("2024-07-10")); G, B = C.seances_dollars(T, W, P["periodes"]["bitcoin"], 300., P, np.array([1, -1])); n1, n2 = round(300 / 85), round(300 / 170); g1 = n1 * (V * .01 - f); assert (n1, n2) == (4, 2) and np.isclose(G[i], g1 + n2 * (V * .03 - f)) and np.isclose(B[i], min(n1 * (V * -.005 - f), g1 + n2 * (V * -.001 - f))) and (np.delete(G, i) == 0).all(); dit("deux trades dans la meme seance : contrats, gain net et pire niveau egaux au calcul a la main")
    t = pd.date_range("2024-07-09 22:00", periods=70, freq="5min"); o = 100 + np.arange(70) * .1; b = pd.DataFrame(dict(ouverture=o, haut=o + .3, bas=o - .5, cloture=o + .1), index=t); c = C.chemins(T.iloc[:1], b, P); e = o[2]; assert np.isclose(c["pire_achat"][0], (e - .5) / e - 1) and np.isclose(c["pire_vente"][0], 1 - (o[49] + .3) / e); dit("pire niveau pendant le trade : lu de l'entree a la derniere bougie avant la sortie"); assert np.isclose(C.frais_pb(P), 7 / 8500 * 1e4) and np.isclose(C.frais_pb(P, True), 15 / 8500 * 1e4); dit("frais : 7 $ par contrat aller-retour, 15 $ dans le cas tres defavorable")


def defauts():
    import lecture as L
    s = "ETHUSDT"
    with tempfile.TemporaryDirectory() as tmp:
        def refaire(nature, change):
            with zipfile.ZipFile(f"{I}/rien/brut/{nature}_{s}.zip") as z, zipfile.ZipFile(f"{tmp}/{nature}_{s}.zip", "w") as w:
                for n in z.namelist():
                    with zipfile.ZipFile(io.BytesIO(z.read(n))) as zz: m = zz.namelist()[0]; brut = zz.read(m)
                    b = io.BytesIO(); a = zipfile.ZipFile(b, "w"); a.writestr(m, change(n, brut)); a.close(); w.writestr(n, b.getvalue())
        def abimer(n, b):
            if "2023" not in n: return b
            l = b.decode().split("\n"); e, x = l[0], l[1:]; x = [y for y in x if y]; x[100] = x[100].replace(x[100].split(",")[2], "0"); x += [x[200], x[300].replace(x[300].split(",")[2], "123456.0")]; y = x[400].split(","); y[0] = y[0][:-2] + "17"; x.append(",".join(y)); del x[500:512]; return "\n".join([e] + x).encode()
        def micro(n, b):
            if "2025" not in n: return b
            l = [y.split(",") for y in b.decode().split("\n") if y]; return ("open_time,open,high,low,close\n" + "\n".join(",".join([y[0] + "000"] + y[1:]) for y in l)).encode()
        refaire("positions", abimer); refaire("perpetuel", micro); a, _ = L.positions(f"{I}/rien/brut", s); b, k = L.positions(tmp, s); c, d = L.bougies(f"{I}/rien/brut", "perpetuel", s), L.bougies(tmp, "perpetuel", s)
    perdues = a.index.difference(b.index); assert len(b.index.difference(a.index)) == 0 and b["positions"].equals(a["positions"].reindex(b.index)) and len(perdues) == 1 + 1 + 12; dit("positions : zero, ligne contradictoire et lignes manquantes retirees, jamais remplacees ; doublon identique et ligne hors grille sans effet", {x: k[x] for x in ("hors_grille", "gardees") if x in k}); assert c.equals(d); dit("prix en microsecondes, avec en-tete : lus comme les prix en millisecondes sans en-tete")


def coffre():
    import coffre as C
    with tempfile.TemporaryDirectory() as tmp:
        prog, don = f"{tmp}/p", f"{tmp}/d"; shutil.copytree(ICI, prog, ignore=shutil.ignore_patterns("__pycache__")); os.makedirs(f"{tmp}/second"); shutil.copy(f"{ICI}/../second/second.py", f"{tmp}/second/second.py") if os.path.exists(f"{ICI}/../second/second.py") else open(f"{tmp}/second/second.py", "w").write("# absent\n"); shutil.copytree(os.environ["ROI"], f"{tmp}/roi", ignore=shutil.ignore_patterns("*.json*", "*.log", "__pycache__")); open(f"{tmp}/protocole.md", "w").write("texte")
        for f in C.fichiers_de_prix(): os.makedirs(os.path.dirname(f"{don}/{f}"), exist_ok=True); open(f"{don}/{f}", "w").write(f)
        env = dict(os.environ, COFFRE=f"{tmp}/coffre", DONNEES=don, PROTOCOLE=f"{tmp}/protocole.md", ROI=f"{tmp}/roi", PYTHONDONTWRITEBYTECODE="1"); py = lambda c: subprocess.run([sys.executable, "-c", c], cwd=prog, env=env, capture_output=True, text=True)
        refuse = lambda c, mot: (lambda r: (r.returncode != 0 and mot in r.stderr) or (_ for _ in ()).throw(AssertionError((c, r.stdout, r.stderr[-400:]))))(py(c)); passe = lambda c: (lambda r: r.returncode == 0 or (_ for _ in ()).throw(AssertionError((c, r.stderr[-400:]))))(py(c)); ouvre = "import coffre; coffre.ouvrir('decouverte')"
        refuse(ouvre, "sceau.json"); passe("import coffre; coffre.sceller('demande')"); refuse("import coffre; coffre.sceller('demande')", "deja scelle"); refuse(ouvre, "pas encore autorise"); refuse("import coffre; coffre.autoriser(' ')", "accord vide"); passe("import coffre; coffre.autoriser('oui')"); refuse("import coffre; coffre.ouvrir('validation')", "pas encore jugee"); dit("rien ne s'ouvre sans sceau, sans accord ecrit, ni dans le desordre")
        for f, mot in ((f"{prog}/signaux.py", "programme modifie"), (f"{prog}/parametres.json", "programme modifie"), (f"{tmp}/second/second.py", "programme modifie"), (f"{tmp}/roi/offres.py", "programme modifie"), (f"{tmp}/protocole.md", "protocole modifie"), (f"{don}/brut/positions_BTCUSDT.zip", "donnees modifiees")): avant = open(f).read(); open(f, "a").write("\n"); refuse(ouvre, mot); open(f, "w").write(avant)
        passe(ouvre); passe("import coffre; coffre.conclure('decouverte', dict(x=1)); assert coffre.lire('decouverte') == dict(x=1)"); refuse(ouvre, "deja jugee"); passe("import coffre; coffre.ouvrir('validation')"); dit("un seul caractere change dans un programme, une donnee, un reglage ou le texte bloque tout ; une etape jugee ne se rejoue pas")


if __name__ == "__main__":
    for p in sys.argv[1:]: globals()[p]()
