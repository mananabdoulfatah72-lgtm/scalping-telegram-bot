"""Challenge 50K EOD lance le 28 septembre 2026, suite : options des robots deja livres, rejouees par leurs moteurs C# d'origine. Lecture CH-DEPART-ROBOTS, sans verdict.
Usage : python labo/challenge_depart_robots.py <dossier prepare par recherche_supertrend/preparer.sh> <dossier de sortie des rejeux> [long] (dotnet 8 requis ; long, apres un premier passage : taux sur toute l'histoire, lectures CH-DEPART-LONG et CH-DEPART-LONG-Q2). N'envoie aucun ordre."""
import os, re, subprocess, sys
from challenge_depart import *
from challenge import somme
from challenge_melange import plafond
from challenge_suite import exclus, sans
W, S_ = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
BOT = {"zone": {}, "q1": dict(Q1=1), "c2": dict(SANS_RETOUR=1), "q1c2": dict(Q1=1, SANS_RETOUR=1), "q2": dict(Q2=1), "q1q2": dict(Q1=1, Q2=1), "r26": dict(CASSURE=1, VOLUME=1, VOLMULT=1, SANS_TARDIVE=1, COURIR=1), "r27": dict(CASSURE=1, VOLUME=1, VOLMULT=1, SANS_TARDIVE=1, COURIR=1, SANS_SORTIE=1, STOP=70)}
LIGNE = re.compile(r"^(\d{4}-\d\d-\d\d) (achat|vente|sortie|stop) (\d+)h(\d+)(?: (\d+)h(\d+))? a ([0-9.]+)")


def rejouer():
    S_.mkdir(exist_ok=True); f = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, text=True, cwd=W, **k).stdout; dll = lambda d, n: str(next(x for x in Path(d).rglob(n) if "Release/net8.0" in str(x)))
    for r in ("Bot3en1", "Supertrend"): f("dotnet", "build", "-v", "q", "--nologo", "-c", "Release", f"bot3en1/{r}.Replay")
    for n, e in BOT.items(): (S_ / f"bot_{n}.txt").write_text(f("dotnet", dll(W / "bot3en1/Bot3en1.Replay", "Bot3en1.Replay.dll"), "nq.csv.gz", "-", "2026-08-03", "2026-12-24", env=dict(os.environ, CONTRAT_CALENDRIER="1", SANS_FILTRE="1", **{a: str(b) for a, b in e.items()})))
    for n, o in (("base", []), ("renfort", ["--renfort"]), ("folle", ["--bougie-folle"]), ("renfort_folle", ["--renfort", "--bougie-folle"])): f("dotnet", dll(W / "bot3en1/Supertrend.Replay", "Supertrend.Replay.dll"), "nq15.csv.gz", str(S_ / f"st_{n}.csv"), *o)
    for r in ("W1", "XGBoost"): o = S_ / f"rejeu_{r}"; f("cp", "-rT", "bilan_robots/rejeu", str(o)); f("dotnet", "build", "-v", "q", "--nologo", "-c", "Release", f"-p:Robot={r}", f"-p:Moteurs={W}/bot3en1", str(o)); f("dotnet", dll(o, "rejeu.dll"), "nq.csv.gz", str(S_ / f"{r}.csv"))


def bot(nom, J, X, debut="bot"):
    """Trades de zone du rejeu C# : decision a la cloture de la minute ecrite, ordre a l'ouverture de la suivante ; un stop est rempli pendant sa minute."""
    p = {j: i for i, j in enumerate(J)}; o = None; T = []
    for l in (S_ / f"{debut}_{nom}.txt").read_text().splitlines():
        g = LIGNE.match(l)
        if not g or "RSI" in l: continue
        j, quoi, m = g[1], g[2], int(g[3]) * 60 + int(g[4]) - 570
        if quoi in ("achat", "vente"): assert o is None; o = (p[j], 1 if quoi == "achat" else -1, m + 1)
        else:
            s, e, a = o; assert s == p[j]; o = None
            if quoi == "stop": T.append((s, e, a, m, X[0][s, a], float(g[7]), 2, 0))
            elif g[5]: T.append((s, e, a, 390, X[0][s, a], X[3][s, 389], 0, 0))
            else: T.append((s, e, a, m + 1, X[0][s, a], X[0][s, m + 1], 0, 0))
    assert o is None; return np.array(T, float)


def moteur(nom, J):
    """Trades d'un moteur C# de la famille Supertrend, separes en premier contrat et renfort."""
    d = pd.read_csv(S_ / f"{nom}.csv"); d = d[d.jour >= "2026-08-01"]; p = {j: i for i, j in enumerate(J)}; T = np.array([(p[r.jour], r.sens, r.m_in, r.m_out, r.entree, r.sortie, 0, 0) for r in d.sort_values(["jour", "m_in"], kind="stable").itertuples()], float); fin = (-1, 0); k = []
    for t in T: plus = t[0] == fin[0] and t[2] < fin[1]; k.append(plus); fin = fin if plus else (t[0], t[3])
    k = np.array(k); return T[~k], T[k]


def long_terme():
    """Lectures CH-DEPART-LONG et CH-DEPART-LONG-Q2 : part des challenges EOD reussis sur toute l'histoire, memes tirages que challenge_melange.autour, gains ramenes au prix du 23 decembre 2026."""
    from challenge_melange import lire_; from challenge import _chemins, Monde, tirer, RES, NB, H
    V = Monde(); r = np.random.default_rng(7); SQ = {p: tirer(V.seances(*v), NB, 2 * H, 5, r) for p, v in RES.items()}; SQ["depuis juin 2024"] = tirer(V.seances("2024-06-01", "2026-12-23"), NB, 2 * H, 5, np.random.default_rng(13))

    def legs(nom):
        d = pd.read_csv(S_ / f"{nom}.csv").sort_values(["jour", "m_in"], kind="stable"); d = d[d.jour.isin(V.pos)]; k = []; fin = ("", 0)
        for t in d.itertuples(): plus = t.jour == fin[0] and t.m_in < fin[1]; k.append(plus); fin = fin if plus else (t.jour, t.m_out)
        k = np.array(k); return [_chemins(*V.X, *V.table(x, 385, 384), 2 * V.ref, 3.0, SANS, 2.0) if len(x) else None for x in (d[~k], d[k])]
    b0, vide = legs("st_base"); a = V.jeu("Supertrend A"); u = V.ok; assert vide is None and all(np.allclose(x[u], y[u], atol=1e-6) for x, y in zip(b0, a)), "le moteur C# doit redonner les gains du laboratoire"
    env = lambda e: dict(os.environ, SANS_FILTRE="1", **{a: str(b) for a, b in e.items()}); dll = str(next(x for x in (W / "bot3en1/Bot3en1.Replay").rglob("Bot3en1.Replay.dll") if "Release/net8.0" in str(x))); Z = {}
    q = {n: subprocess.Popen(["dotnet", dll, "nq15.csv.gz", "-", "2011-01-03", "2026-12-24"], cwd=W, env=env(BOT[n]), stdout=open(S_ / f"long_{n}.txt", "w")) for n in ("zone", "q1", "q2", "q1q2")}; assert all(x.wait() == 0 for x in q.values())
    for n, l in (("zone", "Zone"), ("q1", "Zone + Q1"), ("q2", None), ("q1q2", None)):
        t = bot(n, V.J, V.X, "long"); Z[n] = lambda c, t=t: _chemins(*V.X, t[:, 0].astype(int), t[:, 1], t[:, 2].astype(int), np.where(t[:, 3] >= 390, -389, t[:, 3]).astype(int), c * 2 * V.ref, c * 3.0, 1000.0, c * 2.0)
        if l: x, y = Z[n](1), V.jeu(l, 1000); d = np.flatnonzero(u & (np.abs(x[2] - y[2]) > 1e-6)); print(l, ": seances ou le moteur C# et le laboratoire different depuis 2011 :", len(d), "sur", int(u.sum()), [str(V.J[i]) for i in d[:6]], "ecart total", round(float((x[2] - y[2])[d].sum()), 1), "$")
    x, y = legs("st_renfort_folle"); xy = somme(x, y); J_ = {f"Zone + Q1 a {c} MNQ": V.jeu("Zone + Q1", 1000, n=c) for c in (3, 4, 6)} | {"Zone + C2 + Q1 a 2 MNQ": V.jeu("Zone + C2 + Q1", 1000, n=2), "Supertrend, limite 400 $": V.jeu("Supertrend A", 400)} | {f"Supertrend avec renfort et bougie folle, limite {l} $": plafond(xy, l, 4.0) for l in (300, 400, 1000)}; b = []
    for n, P in ({"Zone + Q1 a 2 MNQ (controle)": V.jeu("Zone + Q1", 1000, n=2), "Supertrend, limite 1000 $ (controle)": V.jeu("Supertrend A", 1000)} | J_ | {"Zone + Q2": Z["q2"](1), "Zone + Q2 a 2 MNQ": Z["q2"](2), "Zone + Q1 + Q2": Z["q1q2"](1)}).items():
        for p, q in SQ.items(): b.append(dict(configuration=n, periode=p, **lire_(jouer(pile(P), q[:, :H], EOD)), gain_par_seance=P[2][V.seances(*(RES[p] if p in RES else ("2024-06-01", "2026-12-23")))].mean()))
    L = pd.DataFrame(b); L.round(4).to_csv(R / "challenge_depart_long.csv", index=False); print(L[["configuration", "periode", "reussi", "perdu", "jours_reussite", "jours_perte", "reussi_21", "gain_par_seance"]].round(3).to_string())


if __name__ == "__main__":
    if len(sys.argv) > 3: long_terme(); sys.exit()
    rejouer(); w = Reel(); J, X, ok = w.J, w.X, w.ok; b = []
    for n, l in (("zone", "Zone"), ("q1", "Zone + Q1"), ("c2", "Zone + C2"), ("q1c2", "Zone + C2 + Q1")):     # les trades relus doivent etre ceux du laboratoire
        T = bot(n, J, X); T = T[J[T[:, 0].astype(int)] <= FIN]; j, o, v = depuis_aout(J, X, ok, T); q = w.jeu(l, 1000); i = np.array([w.pos[x] for x in j[o]]); assert all(np.allclose(v[z][o], q[z][i], atol=1e-6) for z in range(4)), (n, [np.abs(v[z][o] - q[z][i]).max() for z in range(4)])
    T = moteur("st_base", J)[0]; T = T[J[T[:, 0].astype(int)] <= FIN]
    for l in (400, SANS): j, o, v = depuis_aout(J, X, ok, T, l); q = w.jeu("Supertrend A", l); i = np.array([w.pos[x] for x in j[o]]); assert all(np.allclose(v[z][o], q[z][i], atol=1e-6) for z in range(4)), "Supertrend"
    print("zone, Q1, C2, Q1 + C2 et Supertrend : trades des moteurs C# identiques a ceux du laboratoire")
    for n, nom in (("q2", "Zone + Q2"), ("q1q2", "Zone + Q1 + Q2"), ("r26", "Bot 3 en 1, regle du 26 octobre"), ("r27", "Bot 3 en 1, regle du 27 octobre")): b.append(dict(robot=nom, **juger(*depuis_aout(J, X, ok, bot(n, J, X)))))
    j, o, v = depuis_aout(J, X, ok, bot("q2", J, X), 500.0); b.append(dict(robot="Zone + Q2 a 2 MNQ", **juger(j, o, (*(2 * x for x in v[:3]), v[3]))))      # ajoute apres CH-DEPART-LONG-Q2 : 2 contrats, limite 1 000 $ sur le compte
    fed = exclus(w)[1]; q = lambda v: (w.J, w.ok, v)
    b.append(dict(robot="Zone + Q1 a 3 MNQ", **juger(*q(w.jeu("Zone + Q1", 1000, 3)))))
    for nom, l, n in (("Zone d'origine, sans les jours de la Fed", "Zone", 1), ("Zone + Q1 a 2 MNQ, sans les jours de la Fed", "Zone + Q1", 2), ("Zone + C2 + Q1 a 2 MNQ", "Zone + C2 + Q1", 2)): b.append(dict(robot=nom, **juger(*q(w.jeu(l, 1000, n) if "Fed" not in nom else sans(w, l, fed, 1000.0, n=n)))))
    for nom, f, ls in (("Supertrend", "st_base", (300, 400, 1000)), ("Supertrend, arret apres bougie folle", "st_folle", (400, 1000)), ("Supertrend avec renfort", "st_renfort", (400, 1000)), ("Supertrend avec renfort et bougie folle", "st_renfort_folle", (300, 400, 1000))):
        T1, T2 = moteur(f, J)
        for l in ls:
            j, o, v = depuis_aout(J, X, ok, T1, SANS if len(T2) else l)
            if len(T2): v = plafond(somme(v, depuis_aout(J, X, ok, T2, SANS)[2]), l, 4.0)
            b.append(dict(robot=f"{nom}, limite {l} $", **juger(j, o, v)))
    for r in ("W1", "XGBoost"):
        for l in (400, 1000): b.append(dict(robot=f"{r}, limite {l} $, depart le 3 novembre", **juger(*depuis_aout(J, X, ok, moteur(r, J)[0], l), depart="2026-11-03")))
    A = pd.DataFrame(b); A.round(3).to_csv(R / "challenge_depart_robots.csv", index=False); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 70); print(A.round(2).to_string())
