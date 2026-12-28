"""Repetition generale : les programmes scelles, le vrai calendrier, les vrais trous de donnees et le coffre, mais des PRIX INVENTES. Aucun gain reel n'est calcule. But : prouver qu'aucune etape ne s'arrete en route, car le final ne s'ouvre qu'une fois.
usage : repetition.py <dossier> 6040|nouvelles <graine> [effet]. Dans le coffre range : chaque prix est remplace, chaque case vide reste vide."""
import os, sys, time, json, numpy as np
X, quoi, graine = sys.argv[1], sys.argv[2], int(sys.argv[3]); effet = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0; os.environ["COFFRE"] = X + "/coffre"; os.makedirs(X, exist_ok=True); open(X + "/protocole.md", "w").write("texte d'essai"); os.environ["PROTOCOLE"] = X + "/protocole.md"; import coffre
g = np.random.default_rng(graine); t0 = time.time(); trou = lambda faux, vrai: np.where(np.isfinite(vrai), faux, np.nan)
def chemin(S, M, sd): return 100 * np.exp(np.cumsum(g.normal(0, sd, (S, M)), 1))
def seance(o, sd=.0005):          # o : vraie grille, seulement pour sa forme et ses cases vides
    S, M = o.shape; p = chemin(S, M + 1, sd); a, b = p[:, :-1], p[:, 1:]; e = np.abs(g.normal(0, sd, (2, S, M))); return a, np.maximum(a, b) * (1 + e[0]), np.minimum(a, b) * (1 - e[1]), b
if quoi == "6040":
    import ranger6040 as R, piste6040 as T; q, m, f = R.reel(); S = len(m["J"])
    for k in ("es", "zn"): q[k] = trou(np.cumsum(g.normal(0, .011 if k == "es" else .004, len(q[k]))), q[k])
    for k, s in (("spy", .012), ("ief", .004)): f[k] = g.normal(0, s, len(f[k]))
    for p in ("", "nq_"):
        o, h, l, _ = seance(m[p + "o"]); no, nh, nl, _ = seance(m[p + "no"], .001); no[:, 16] = o[:, 0]; nh, nl = nh[:, :15], nl[:, :15]
        for k, v in dict(o=o, h=h, l=l, no=no, nh=nh, nl=nl).items(): m[p + k] = trou(v, m[p + k])
    R.decouper(q, m, f); tests = [("6040", ("publie", "entrainement", "validation", "final"), lambda e, i: T.etape(e, i))]
else:
    import ranger_nouvelles as R, piste_nouvelles as T; m, a, b, c = R.reel(); o, h, l, cc = seance(m["o"])
    for k, v in dict(o=o, h=h, l=l, c=cc).items(): m[k] = trou(v, m[k])
    R.decouper(m, a, b, c); tests = [(t, ("validation", "final"), lambda e, i, t=t: T.etape(t, e, i)) for t in ("continuation", "retour")]
coffre.sceller("essai"); coffre.autoriser("essai"); print("range et scelle :", round(time.time() - t0, 1), "s", flush=True)
if quoi != "6040": coffre.noter("rapports.jsonl", dict(piste="6040", rapport="essai"))
def coupees(x): return sum(v if k == "histoires_coupees" else coupees(v) for k, v in x.items()) if isinstance(x, dict) else sum(map(coupees, x)) if isinstance(x, (list, tuple)) else 0
for nom, etapes, jouer in tests:
    arret = False
    for e in etapes:
        t1 = time.time(); r = jouer(e, arret); d = coffre.lignes("resultats.jsonl")[-1]["decision"]; arret = arret or d == "arret"; assert coupees(r) == 0; print(nom, e, ":", d, round(time.time() - t1, 1), "s", flush=True)
    print(nom, "| verdict garde :", (lambda v: v if isinstance(v, str) else v[0])(coffre.jugement(nom)[1]["verdict"]), flush=True); open(X + "/rapport", "w").write(nom); coffre.remettre(nom, X + "/rapport")
