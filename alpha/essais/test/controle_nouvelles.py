"""Controle de bout en bout des deux tests des nouvelles sur des prix et des parts d'articles INVENTES. usage : controle_nouvelles.py DOSSIER_VIDE EFFET GRAINE. Tirages reduits pour tenir en une minute."""
import sys, os, time, numpy as np
base, effet, graine = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]); os.environ["COFFRE"] = base + "/coffre"; os.makedirs(base, exist_ok=True); os.environ["PROTOCOLE"] = base + "/protocole.md"; open(base + "/protocole.md", "w").write("essai")
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]; import coffre, ranger_nouvelles as R, piste_nouvelles as T, donnees6040 as D6, epreuve as E
E.HASARD, E.HASARD_CHALLENGE, E.HISTOIRES, E.TIRAGES = 1000, 60, 100, 3000; g = np.random.default_rng(graine); t0 = time.time()
def refuse(f, *a):
    try: f(*a)
    except (AssertionError, FileNotFoundError): return True
    return False
J = np.array(D6.seances("2015-02-19", "2026-12-23")).astype("U10"); n = len(J); imp, sec = g.gamma(3, 1, n) * np.where(np.array(J, "datetime64[D]").astype(int) % 7 == 0, 2, 1), g.gamma(3, 1, n); lis = g.random(n) > .02; comp = g.random(n) > .01; w = np.array(J, "datetime64[D]").astype(int) % 7
def charge(v, valide):          # second calcul du « matin charge », ecrit autrement que dans evaluer_gdelt
    o = np.zeros(n, int)
    for i in range(n):
        q = [v[k] for k in range(i) if w[k] == w[i] and valide[k]][-12:]
        if valide[i] and len(q) >= 8: o[i] = 1 if sum(x < v[i] for x in q) + .5 * sum(x == v[i] for x in q) > len(q) / 2 else -1
    return o
c1 = charge(imp, lis); pas = g.normal(0, .0005, (n, 390)); m = np.sign(pas[:, :90].sum(1)); pas[:, 95:385] += (np.where((c1 == 1) & comp, m, 0) * effet / 290)[:, None]; f = 15000 * np.exp(np.cumsum(pas, 1)); o = np.c_[np.full(n, 15000.0), f[:, :-1]]; b = np.abs(g.normal(0, .0002, f.shape)); d = dict(J=J, o=o, h=np.maximum(o, f) * (1 + b), l=np.minimum(o, f) * (1 - b), c=f, complete=comp, vix=g.choice([12., 17., 25.], n), hausse=(g.random(n) < .6).astype(float), fed=g.random(n) < .03); mat = np.where(comp, f[:, 89] / o[:, 0] - 1, np.nan)
A, B = (T.regles(x, J, imp, sec, lis, mat) for x in ("continuation", "retour")); s = np.nan_to_num(np.sign(mat)); assert (A["sens"] == np.where((c1 == 1) & comp, s, 0)).all() and (B["sens"] == np.where((c1 == -1) & comp, -s, 0)).all() and not ((A["sens"] != 0) & (B["sens"] != 0)).any(); c3 = charge(np.abs(np.nan_to_num(mat)), comp); assert (A["taille du mouvement du matin"] == np.where((c3 == 1) & (c1 != 0) & comp, s, 0)).all(); print("regles identiques a un second calcul ;", int((A["sens"] != 0).sum()), "matins charges,", int((B["sens"] != 0).sum()), "calmes, jamais les deux")
i = 1500; q = imp.copy(); q[i + 1:] = g.gamma(3, 1, n - i - 1); u = T.regles("continuation", J, q, sec, lis, mat)["sens"]; assert (u[:i + 1] == A["sens"][:i + 1]).all() and (u[i + 1:] != A["sens"][i + 1:]).any(); print("articles changes apres", J[i], ": aucune decision d'avant ne bouge")
R.decouper(d, imp, sec, lis); assert refuse(coffre.ouvrir, "continuation", "validation"); coffre.sceller("essai sur des prix inventes"); assert refuse(coffre.ouvrir, "continuation", "final") and refuse(coffre.ouvrir, "retour", "final"); print("coffre : ferme sans sceau, final ferme avant la validation")
for test in ("continuation", "retour"):
    for p in ("validation", "final"):
        r = T.etape(test, p); x = coffre.lignes("resultats.jsonl")[-1]["decision"]; y = r["mesures"]; print(test, p, "->", x, "|", y["trades"], "trades, net", round(y["net"]), "$, t", round(y["t"], 2), "|", r["verdict"]); assert refuse(coffre.ouvrir, test, p)
        if x == "arret": assert refuse(coffre.ouvrir, test, "final"); print("arret : le final de ce test reste ferme"); break
    else: q = r["ensemble"]; print("   rangs", q["rangs"], "| adversaires", {k: round(v["net"]) for k, v in q["adversaires"].items()}, "| challenge", round(q["challenge"]["reussi"], 2), round(q["challenge"]["bas"], 2), q["challenge_rangs"])
print("duree", round(time.time() - t0), "s")
