"""Controles sur prix inventes. `python controles.py <partie>` ; parties : regle, regard, melange, melange_ailleurs, compte, coffre, lancement [entier], hasard. Chaque partie s'arrete a la premiere erreur."""
import json, os, shutil, subprocess, sys, tempfile, time
import numpy as np
import pandas as pd
P = json.load(open("parametres.json")); I = os.environ["INVENTES"]; V = P["paniers"]["validation"]["marches"]
dit = lambda *x: print("ok ", *x)


def regle():
    import mesures as M, regle as R
    rng = np.random.default_rng(1); z = rng.standard_normal((4000, 7)); z[rng.random(z.shape) < .3] = np.nan; W = R.positions(z, 2, 4); n = np.isfinite(z).sum(1)
    assert (W == -R.positions(-z, 2, 4)).all() and (W.sum(1) == 0).all() and (np.abs(W).sum(1) == np.where(n >= 4, 4, 0)).all(); dit("les deux sens sont exactement opposes ; 2 achats et 2 ventes, ou rien si moins de 4 marches")
    for i in range(300):          # contre une ecriture naive
        v = sorted((z[i, j], j) for j in range(7) if np.isfinite(z[i, j])); a = np.zeros(7)
        if len(v) >= 4: a[[j for _, j in v[:2]]] = 1; a[[j for _, j in v[-2:]]] = -1
        assert (a == W[i]).all()
    dit("positions identiques a une ecriture naive")
    X = dict(jour=np.array([[100., -50., 30., 20.]]), s=np.array([[200., 100., 60., 40.]]), frais=np.array([[4., 2., 3., 2.]])); k, b, f = R.gains(np.array([[1., -1., 0., 0.]]), X, True); assert np.allclose([b[0], f[0]], [(100 / 200 + 50 / 100) / 2, (4 / 200 + 2 / 100) / 2]); k, b, f = R.gains(np.array([[1., -1., 0., 0.]]), X, False); assert np.allclose([b[0], f[0]], [75, 3]); dit("gain et frais d'une seance : egaux au calcul a la main")
    c = P["contrats"]["CL"]; assert np.isclose(R.frais_dollars(c, 100., 1.), 2 + 2) and np.isclose(R.frais_dollars(c, 1000., 1.), 2 + 11) and np.isclose(R.frais_dollars(c, 100., 2.), 2 + 4); f = R.frais_futures(P, 1.)("CL", pd.Series([80.]), pd.Series([125.])); assert np.isclose(f[0], 4 / 8000 * 1e4); dit("frais d'un aller-retour : 2 commissions + le plus grand de 2 crans et de la part de volatilite")
    x = rng.standard_normal(450) + .1; e = x - x.mean(); g = lambda k: (e[k:] * e[:len(e) - k]).sum() / len(e); v = g(0) + 2 * sum((1 - k / 6) * g(k) for k in range(1, 6)); assert np.isclose(M.t_newey_west(x, 5), x.mean() / np.sqrt(v / len(x))) and np.isclose(M.t_simple(x), x.mean() / (x.std(ddof=1) / 450 ** .5)); dit("t simple et t de Newey-West : egaux aux formules")
    Q = json.loads(json.dumps(P)); Q["intervalle"]["tirages"] = 1000; l = []
    for _ in range(200): y = rng.standard_normal(450); bas, haut = M.intervalle(y, Q); l.append((haut - bas) / 2 / (1.96 * y.std(ddof=1) / 450 ** .5))
    assert abs(np.mean(l) - 1) < .04; dit(f"intervalle par blocs : en moyenne {np.mean(l):.3f} fois la largeur theorique sur des tirages independants")
    s = pd.Series(np.arange(100.) ** 1.5); p = pd.Series(np.arange(100) % 3 != 0); u = R.sigma_passee(s, p, P); i = 80; q = [j for j in range(i) if j % 3][-60:]; assert np.isclose(u[i], np.std(s[q], ddof=1)) and u[p].iloc[:30].isna().all() and u[~p].isna().all(); dit("ecart-type : 60 seances propres passees, la seance jugee exclue")


def regard():
    import donnees as D, regle as R
    src = f"{I}/rien"; frais = R.frais_futures(P, 1.); T = {m: D.futures(src, m, P) for m in V}; X = R.preparer(T, V, frais, P); W = R.positions(X["z"], 2, 4); coupe = X["index"][300]; S = json.loads(json.dumps(P)); S["nettoyage"]["exclusions_apres_entree"] = False; Y = R.preparer({m: D.futures(src, m, S) for m in V}, V, frais, P)
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(f"{tmp}/heure"); rng = np.random.default_rng(5)
        for m in V:
            d = pd.read_csv(f"{src}/heure/{m}.csv.gz", parse_dates=["t"]); apres = d.t >= coupe + pd.Timedelta(hours=9); d.loc[apres, list("ohlc")] = d.loc[apres, list("ohlc")].mul(np.exp(np.cumsum(rng.standard_normal(apres.sum())) * .004), axis=0); d.to_csv(f"{tmp}/heure/{m}.csv.gz", index=False)
        T2 = {m: D.futures(tmp, m, P) for m in V}; X2 = R.preparer(T2, V, frais, P); Y2 = R.preparer({m: D.futures(tmp, m, S) for m in V}, V, frais, P)
    i = 299; egal = lambda a, b: np.array_equal(a, b, equal_nan=True); assert all(egal(X[c][:i], X2[c][:i]) for c in ("ok", "z", "s", "jour", "frais")) and egal(W[:i], R.positions(X2["z"], 2, 4)[:i]); assert not egal(X["jour"][301:400], X2["jour"][301:400])
    dit(f"changer tous les prix a partir de 9 h le {coupe.date()} ne change ni signal, ni volatilite, ni position, ni gain des seances d'avant ; seule la derniere peut etre ecartee, si un melange apparait le lendemain")
    assert all(egal(Y[c][:301], Y2[c][:301]) for c in ("ok", "z", "s")) and egal(R.positions(Y["z"], 2, 4)[:301], R.positions(Y2["z"], 2, 4)[:301]) and Y["ok"][300].any(); dit("avec les seules exclusions connues a 9 h : aucun regard vers le futur, seance du jour comprise")


def melange():
    import donnees as D, inventes as F, mesures as M, regle as R
    B = P["paniers"]["validation"]
    with tempfile.TemporaryDirectory() as tmp:
        rng = np.random.default_rng(1); T = {m: pd.DatetimeIndex(F.heures(f"{os.environ['DONNEES']}/heure/{m}.csv.gz")) for m in V}; Q = F.marches(T, 0., rng, 60)          # memes tirages que le jeu « rien », avant le defaut
        for m in V: F.ecrire(Q[m], T[m], f"{tmp}/heure/{m}.csv.gz", v=1)
        A = {m: D.futures(f"{I}/rien", m, P) for m in V}; S = {m: D.futures(tmp, m, P) for m in V}
    touche = 0
    for m in V: diff = ~np.isclose(A[m].nuit - S[m].nuit, 0, atol=1e-6) | ~np.isclose(A[m].jour - S[m].jour, 0, atol=1e-6); touche += int((diff & A[m].nuit.notna() & A[m].jour.notna()).sum()); assert not (diff & A[m].propre).any(), m
    dit(f"{touche} seances-marches abimees autour des changements d'echeance : aucune ne reste parmi les seances propres")
    N = json.loads(json.dumps(P)); N["nettoyage"].update(avant=0, apres=-1, seuil_saut=1e9); G = {m: D.futures(f"{I}/rien", m, N) for m in V}; X = R.preparer(G, V, R.frais_futures(P, 1.), P); r = M.panier(X, B["cotes"], B["minimum"], P, False); assert r["retour"]["brut"]["t_retenu"] > 3
    dit(f"sans ce nettoyage, le meme jeu sans aucun effet montrerait un FAUX retour a la moyenne : t brut {r['retour']['brut']['t_retenu']:.1f} ; avec le nettoyage : {M.panier(R.preparer(A, V, R.frais_futures(P, 1.), P), B['cotes'], B['minimum'], P, False)['retour']['brut']['t_retenu']:.1f}")


def melange_ailleurs():
    """Le calendrier ne suffit pas : des melanges plantes loin des dates pivots doivent etre vus par le detecteur de sauts. Fin de nuit et entree sur l'autre echeance : c'est le cas qui fabrique un faux retour."""
    import calendrier as K, donnees as D, inventes as F, mesures as M, regle as R
    B = P["paniers"]["validation"]; T = {m: pd.DatetimeIndex(F.heures(f"{os.environ['DONNEES']}/heure/{m}.csv.gz")) for m in V}; N = json.loads(json.dumps(P)); N["nettoyage"]["seuil_saut"] = 1e9
    for taille in (.5, 1.5, 3.):
        avec, sans, reste, total = [], [], 0, 0
        for g in range(3):
            rng = np.random.default_rng(100 + g); Q = F.marches(T, 0., rng, 60); abime = {}
            with tempfile.TemporaryDirectory() as tmp:
                for m in V:
                    d = Q[m]; j = pd.DatetimeIndex((d.index + pd.Timedelta(hours=6)).normalize()); h = d.index.hour; loin = K.seances_pleines(j[0], j[-1]).difference(K.fenetre(m, j[0], j[-1], 3, 1)); x = rng.choice(loin, round(.25 * len(loin)), replace=False); w = np.asarray(j.isin(x)) & (h >= 5) & (h < 12); d.loc[w, list("ohlc")] *= np.exp(taille * np.median(np.log(d.h / d.l))); abime[m] = pd.DatetimeIndex(x); F.ecrire(d, d.index, f"{tmp}/heure/{m}.csv.gz", v=1)
                for q, liste in ((P, avec), (N, sans)):
                    A = {m: D.futures(tmp, m, q) for m in V}; liste.append(M.panier(R.preparer(A, V, R.frais_futures(P, 1.), P), B["cotes"], B["minimum"], P, False)["retour"]["brut"]["t_retenu"])
                    if q is P: reste += sum(int(A[m].propre.reindex(abime[m]).fillna(False).sum()) for m in V); total += sum(int(A[m].entree.reindex(abime[m]).notna().sum()) for m in V)
        assert taille < 1 or reste <= .02 * total, (taille, reste, total); dit(f"melanges loin des pivots, ecart de {taille} amplitude : {reste} seances abimees sur {total} restent ; faux t moyen du retour {np.mean(sans):+.1f} sans detection, {np.mean(avec):+.1f} avec")


def simulateur():
    import compte as C, moteur as E
    rng = np.random.default_rng(3); n = 400_000; pas = 37.5; frais = 6.
    for offre, k, chance in (("Bulenox option 2 50K", 2, .36), ("Lucid Flex 50K", 2, .36), ("Lucid Flex 50K", 1, .53), ("Topstep 50K", 2, .40)):
        q = E.pas_montant(k, chance); x = np.zeros(3 * n, int); bas = np.zeros(3 * n, int); vivant = np.ones(3 * n, bool)          # un trade par seance, stop 300 $, objectif k fois plus loin
        while vivant.any(): x[vivant] += np.where(rng.random(vivant.sum()) < q, 1, -1); bas = np.minimum(bas, x); vivant &= (x > -8) & (x < 8 * k)
        i = np.concatenate([np.flatnonzero(x > 0)[:round(n * chance)], np.flatnonzero(x < 0)[:n - round(n * chance)]]); assert len(i) == n; G = x[i] * pas - frais; B = bas[i] * pas - frais          # part de trades gagnants exacte, sinon l'ecart mesure est celui du tirage
        o = C.OFFRES[offre]["regles"]; A = C.annees(C.vecteur(o), G, B, 252, 1, 40_000, 77, .5); Z = E.simuler(o, E.Methode(k, chance, frais / 300, 1, 300 / o.perte, 300 / o.f_perte, .5), 252, 40_000, 99)
        for nom, a, b in (("tentatives", A[:, 0], Z[:, 0]), ("reussites", A[:, 1], Z[:, 1]), ("retraits", A[:, 3], Z[:, 3]), ("verse", A[:, 4], Z[:, 4]), ("cout", A[:, 5], Z[:, 5])):
            e = (a.var() / len(a) + b.var() / len(b)) ** .5; assert abs(a.mean() - b.mean()) < max(4 * e, .012 * abs(b.mean())), (offre, nom, a.mean(), b.mean(), e)
        dit(f"{offre}, objectif {k} fois le stop : simulateur par seances = modele economique (reussite {A[:, 1].sum() / A[:, 0].sum():.3f} contre {Z[:, 1].sum() / Z[:, 0].sum():.3f} ; verse {A[:, 4].mean():.0f} $ contre {Z[:, 4].mean():.0f} $)")
    o = C.vecteur(C.OFFRES["Lucid Flex 50K"]["regles"]); f = lambda g, b=None: C.evaluation(o, np.array(g, float), np.array(b if b is not None else np.minimum(g, 0), float), 0, len(g))
    assert f([1000, 1000, 1000]) == (1, 3) and f([3000]) == (-1, 1) and f([1500, 500, 1000, 800]) == (1, 4) and f([-2000]) == (0, 1) and f([1000, -100], [0, -2000]) == (0, 2) and f([1000, -100], [0, -1999]) == (-1, 2) and f([2500, -500, -1900], [0, -500, -1900]) == (0, 3); dit("cas a la main, Lucid Flex 50K : objectif, meilleur jour a 40 %, perte de 2 000 $ suivie le soir puis arretee, seuil touche en seance")
    o = C.vecteur(C.OFFRES["Bulenox option 2 50K"]["regles"]); assert C.jour(0., -2500., 500., -1200., 1100., 0.) == (-1100., False) and f([-1500, -1500, 100], [-1500, -1500, -10]) == (-1, 3) and f([0] * 21) == (0, 21) and f([1000, 1000, 1000]) == (1, 3); dit("cas a la main, Bulenox option 2 : pause a -1 100 $ dans la journee, delai de 21 seances")
    T = {"CL": pd.DataFrame(dict(entree=[80.], sortie=[81.], **{f"haut{k}": [81.5] for k in range(9, 15)}, **{f"bas{k}": [79.]*1 for k in range(9, 15)})), "GC": pd.DataFrame(dict(entree=[4000.], sortie=[4010.], **{f"haut{k}": [4030.] for k in range(9, 15)}, **{f"bas{k}": [3995.] for k in range(9, 15)}))}
    X = dict(index=[0], marches=["CL", "GC"], s=np.array([[187.5, 75.]])); net, bas = C.seances_dollars(T, X, np.array([[1., -1.]]), 300., P); assert np.isclose(net[0], 200 - 100 - (2 * (2 + 2) + 1 * (2 + 3))) and np.isclose(bas[0], 2 * -100 - 300 - 13); dit("une seance en dollars : 2 MCL achetes, 1 MGC vendu, frais et pire niveau egaux au calcul a la main")


def bac(t, nom):
    """Copie complete dans un dossier temporaire : programmes, second programme, prix inventes, faux protocole. Rend les variables qui y menent."""
    ici = os.path.dirname(os.path.abspath(__file__)); shutil.copytree(ici, f"{t}/essai", ignore=shutil.ignore_patterns("__pycache__")); shutil.copytree(f"{ici}/../second", f"{t}/second", ignore=shutil.ignore_patterns("*.csv")); shutil.copytree(f"{I}/{nom}", f"{t}/donnees")
    shutil.copytree(os.environ["ROI"], f"{t}/roi", ignore=shutil.ignore_patterns("*.jsonl", "__pycache__")); open(f"{t}/p.md", "w").write("protocole"); return dict(os.environ, COFFRE=f"{t}/coffre", DONNEES=f"{t}/donnees", ROI=f"{t}/roi", PROTOCOLE=f"{t}/p.md")


def lancement():
    """Repetition generale sur prix inventes, avec les commandes du jour du test : sceau, accord, deux etapes, comparaison des deux programmes. D'abord avec les nombres de seances annonces pour les vrais prix (refus attendu), puis avec ceux des prix inventes."""
    import etapes
    entier = len(sys.argv) > 2 and sys.argv[2] == "entier"; nom = "retour"
    for juste in (False, True):
        with tempfile.TemporaryDirectory() as t:
            env = bac(t, nom); Q = json.load(open(f"{t}/essai/parametres.json"))
            if not entier: Q["compte"].update(sens_au_hasard=60, annees=4000); Q["hasard"]["tirages"] = 500
            if juste: Q["seances_annoncees"] = {e: etapes.compter(f"{t}/donnees", e, Q) for e in Q["seances_annoncees"]}
            json.dump(Q, open(f"{t}/essai/parametres.json", "w")); go = lambda *c: subprocess.run([sys.executable, *c], cwd=f"{t}/essai", env=env, capture_output=True, text=True); r = go("-c", "import coffre; coffre.sceller('essai'); coffre.autoriser('essai')"); assert r.returncode == 0, r.stderr[-500:]
            t0 = time.time(); r = go("lancer.py", "decouverte"); assert r.returncode == 0, r.stderr[-500:]; x = go("comparer.py", f"{t}/donnees", f"{t}/sortie"); assert x.returncode and "les deux etapes" in x.stderr; v = go("lancer.py", "validation"); faites = [json.loads(l)["etape"] for l in open(f"{t}/coffre/resultats.jsonl")]
            if not juste: assert v.returncode and "nombre de seances different" in v.stderr and faites == ["decouverte"] and not v.stdout, v.stderr[-500:]; dit("nombre de seances different de l'annonce : arret avant tout calcul de gain, rien d'affiche, rien d'enregistre"); continue
            assert v.returncode == 0, v.stderr[-900:]; j = json.loads(v.stdout); assert faites == ["decouverte", "validation"] and j["retour"]["issue"] == "a suivre sans argent" and j["continuation"]["issue"] == "rejetee"; d = time.time() - t0
            dit(f"repetition generale sur un retour invente, tirages {'entiers' if entier else 'reduits'} : retour a suivre, continuation rejetee ({d:.0f} s)"); x = go("comparer.py", f"{t}/donnees", f"{t}/sortie"); assert x.returncode == 0 and x.stdout.count("IDENTIQUE") == 5, x.stdout + x.stderr[-500:]; dit("comparaison refusee avant la fin des deux etapes, puis cinq paniers identiques dans les deux programmes")


def coffre():
    with tempfile.TemporaryDirectory() as t:
        env = bac(t, "rien"); go = lambda c: subprocess.run([sys.executable, "-c", c], cwd=f"{t}/essai", env=env, capture_output=True, text=True); ouvrir = "import coffre; coffre.ouvrir('%s')"
        refuse = lambda c, mot: (lambda r: (r.returncode != 0 and mot in r.stderr) or sys.exit(f"NON REFUSE : {c} | {r.stderr[-300:]}"))(go(c)); accepte = lambda c: (lambda r: r.returncode == 0 or sys.exit(r.stderr[-600:]))(go(c))
        refuse(ouvrir % "decouverte", "sceau.json"); accepte("import coffre; coffre.sceller('essai')"); refuse("import coffre; coffre.sceller('encore')", "deja scelle"); refuse(ouvrir % "decouverte", "pas encore autorise"); accepte("import coffre; coffre.autoriser('essai')"); refuse(ouvrir % "validation", "precedente"); dit("refus sans sceau, sans accord, dans le desordre ; un seul sceau possible")
        for f, mot in ((f"{t}/p.md", "protocole modifie"), (f"{t}/essai/regle.py", "programme modifie"), (f"{t}/second/second.py", "programme modifie"), (f"{t}/essai/parametres.json", "programme modifie"), (f"{t}/roi/offres.py", "programme modifie"), (f"{t}/donnees/heure/CL.csv.gz", "donnees modifiees")): a = open(f, "rb").read(); open(f, "ab").write(b"\n"); refuse(ouvrir % "decouverte", mot); open(f, "wb").write(a)
        dit("refus si le protocole, un programme, les parametres, les regles des offres ou un fichier de prix changent"); accepte("import coffre; coffre.ouvrir('decouverte'); coffre.conclure('decouverte', dict(x=1))"); refuse(ouvrir % "decouverte", "deja jugee"); accepte(ouvrir % "validation"); dit("une etape jugee ne se rejoue pas ; la validation s'ouvre apres la decouverte")


def hasard():
    import mesures as M, regle as R
    Q = json.loads(json.dumps(P)); Q["hasard"]["tirages"] = 400; rng = np.random.default_rng(11); p = []
    for i in range(300):
        n = 200; X = dict(ok=rng.random((n, 7)) < .8, jour=rng.standard_normal((n, 7)) * 100, s=np.full((n, 7), 100.), frais=np.full((n, 7), 3.)); z = np.where(X["ok"], rng.standard_normal((n, 7)), np.nan); k, b, f = R.gains(R.positions(z, 2, 4), X, True); obs = {s: M.t_prudent(e * b - f, Q) for s, e in R.SENS.items()}; h = M.hasard(X, 2, 4, obs, Q); p.append([h[s]["part_au_moins_aussi_bonne"] for s in R.SENS])
    p = np.array(p); t = (p <= .05).mean(0); assert (np.abs(t - .05) < 4 * (.05 * .95 / 300) ** .5).all() and (np.abs(p.mean(0) - .5) < .07).all(); dit(f"sans aucun effet, la reference au hasard se trompe dans {t[0]:.1%} et {t[1]:.1%} des cas (attendu : 5 %)")


if __name__ == "__main__": {"regle": regle, "regard": regard, "melange": melange, "melange_ailleurs": melange_ailleurs, "compte": simulateur, "coffre": coffre, "lancement": lancement, "hasard": hasard}[sys.argv[1]]()
