"""Controle de bout en bout sur des prix INVENTES : ordre des ouvertures, sceau, absence de futur, effet absent puis effet plante. usage : controle_piste6040.py DOSSIER_VIDE EFFET GRAINE"""
import sys, os, json, math, shutil, time, numpy as np
base, effet, graine = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]); os.environ["COFFRE"] = base + "/coffre"; os.makedirs(base, exist_ok=True); os.environ["PROTOCOLE"] = base + "/protocole.md"; open(base + "/protocole.md", "w").write("essai")
import coffre, regimes, ranger6040 as R, piste6040 as T, signal6040 as S, donnees6040 as D6, epreuve as E
E.HASARD, E.HASARD_CHALLENGE, E.HISTOIRES, E.ORDRES, E.ORDRES_HASARD = 1000, 40, 100, 300, 50          # tirages reduits pour tenir en une minute
g = np.random.default_rng(graine); t0 = time.time()
def refuse(f, *a):
    try: f(*a)
    except (AssertionError, FileNotFoundError) as e: return True
    return False
def suite(n, minutes):
    """Seances inventees. Si effet > 0, l'ES gagne `effet` dans le sens de la regle, entre 9 h 35 et 15 h 55 ; la regle est recalculee ici jour par jour, sans pandas."""
    w = np.full(26, .6); s, x, es, zn, sens = [], [], [], [], []; o = np.zeros((n, 406)); c = np.zeros((n, 406)); niv = 0.0
    for t in range(n):
        d = 0
        if t == 0: es.append(0.0); zn.append(0.0); sens.append(0); continue          # le premier jour n'a pas de variation
        if len(x) > 251 and not np.isnan(x[-1]):
            q = np.abs(x[-251:-1]); d = int(-np.sign(x[-1])) if not np.isnan(q).any() and abs(x[-1]) > np.median(q) else 0
        pas = g.normal(0, .0005, 406); pas[21:401] += d * effet / 380; p = niv + np.cumsum(pas); o[t] = np.r_[niv, p[:-1]]; c[t] = p; r, b = math.expm1(p[-1] - niv), math.expm1(g.normal(0, .003)); niv = p[-1]; es.append(niv); zn.append(zn[-1] + math.log1p(b)); sens.append(d)
        y = w * (1 + r) / (w * (1 + r) + (1 - w) * (1 + b)); s.append((y - .6).mean()); w = np.where(np.abs(y - .6) >= S.DELTAS, .6, y); x.append(s[-1] - np.median(s[-251:-1]) if len(s) > 250 else np.nan)
    return np.array(es), np.array(zn), np.array(sens), 5000 * np.exp(o), 5000 * np.exp(c)
J = np.array(D6.seances("2010-06-07", "2026-09-25")).astype("U10"); es, zn, sens, o, c = suite(len(J), True); br = np.abs(g.normal(0, .0002, o.shape)); h, l = np.maximum(o, c) * (1 + br), np.minimum(o, c) * (1 - br)
lot = lambda o, h, l: dict(o=o[:, 16:], h=h[:, 16:], l=l[:, 16:], no=np.c_[o[:, :16], o[:, 16]], nh=h[:, :15], nl=l[:, :15]); q = np.cumsum(g.normal(0, .0002, o.shape), 1); on, cn = 15000 * np.exp(1.3 * np.log(o / 5000) + np.c_[np.zeros(len(J)), q[:, :-1]]), 15000 * np.exp(1.3 * np.log(c / 5000) + q)          # NQ invente : 1,3 fois l'ES, plus un bruit a lui
m = dict(J=J, **lot(o, h, l), complete=g.random(len(J)) > .01, **{"nq_" + k: v for k, v in lot(on, np.maximum(on, cn) * (1 + br), np.minimum(on, cn) * (1 - br)).items()}, vix=g.choice([12., 17., 25.], len(J)), hausse=np.nan_to_num(regimes.au_dessus_200(np.exp(es))), fed=g.random(len(J)) < .03); m["nuit"] = m["complete"] & (g.random(len(J)) > .05); m["nq_complete"] = m["complete"]; m["nq_nuit"] = m["complete"] & (g.random(len(J)) > .05)
e2, z2, *_ = suite(5190, False); f = dict(jours=np.array(["2002-08-01"] * 5190), spy=np.expm1(np.diff(np.r_[0, e2])), ief=np.expm1(np.diff(np.r_[0, z2])))
P, _ = T.signaux(J, es, zn); k = P.sens.notna().to_numpy(); assert (P.sens.to_numpy()[k] == sens[2:][k]).all(); print("regle identique a un second calcul ecrit a part :", int(k.sum()), "seances")
i = 3000; e3, z3 = es.copy(), zn.copy(); e3[i:] += g.normal(0, .05, len(J) - i); z3[i:] += g.normal(0, .05, len(J) - i); Q, _ = T.signaux(J, e3, z3); u = P.index <= J[i]; assert u.sum() == i - 1 and Q[u][["sens", "retour"]].equals(P[u][["sens", "retour"]]) and not Q[~u].sens.equals(P[~u].sens); print("prix changes a partir du jour", J[i], ": aucun signal d'avant, ni celui du jour, ne bouge")
R.decouper(dict(jours=J, es=es, zn=zn), m, f); assert refuse(coffre.ouvrir, "6040", "publie"); coffre.sceller("essai sur des prix inventes"); assert refuse(coffre.sceller, "encore") and refuse(coffre.ouvrir, "6040", "publie") and refuse(coffre.autoriser, " "); coffre.autoriser("essai"); assert all(refuse(coffre.ouvrir, "6040", p) for p in ("entrainement", "validation", "final")); print("sans sceau : ferme ; scelle mais sans accord de lancement : ferme ; ensuite, seule la premiere etape s'ouvre")
open(base + "/protocole.md", "a").write("."); assert refuse(coffre.ouvrir, "6040", "publie"); open(base + "/protocole.md", "w").write("essai"); print("protocole modifie : ferme")
v = coffre.CODE; assert all(os.path.exists(coffre.chemin(f)) for f in v) and {"REG/challenge.py", "REG/prix.py", "REG/moteur.py"} <= set(v); s_ = json.load(open(coffre.C("sceau.json"))); y = dict(s_, code=dict(s_["code"], **{"REG/challenge.py": "autre"})); json.dump(y, open(coffre.C("sceau.json"), "w")); assert refuse(coffre.ouvrir, "6040", "publie"); json.dump(s_, open(coffre.C("sceau.json"), "w")); print("simulateur de compte modifie : ferme")
zb = {k: x for k, x in np.load(coffre.C("6040_entrainement.npz")).items()}
for marche, p in (("ES", ""), ("NQ", "nq_")): db = T.preparer(zb, "B", marche); hb = E.redistribuer(db["sens"], T.groupes(db), np.random.default_rng(1), 200); sans = db["nuit"] == 0; assert sans.sum() > 50 and (db["sens"][sans] == 0).all() and (hb[:, sans] == 0).all() and (np.abs(hb).sum(1) == np.abs(db["sens"]).sum()).all(); a = T.preparer(zb, "A", marche); i = {j: k for k, j in enumerate(zb["J"].astype(str))}; k = np.array([i[j] for j in a["J"]]); assert np.allclose(a["t"][2], E.prix.NOTIONNEL[marche] * (zb[p + "o"][k, 385] / zb[p + "o"][k, 5] - 1)) and a["cout"] == {"ES": 4.5, "NQ": 3.0}[marche]
assert (T.preparer(zb, "A", "NQ")["sens"] == T.preparer(zb, "A")["sens"]).all(); print("horaire B : seances sans nuit jamais jouees, ni par la piste ni par le hasard ; 1 MNQ : memes signaux que 1 MES, prix et frais du NQ")
arrete = False
for p in coffre.ORDRE["6040"]:
    assert refuse(coffre.ouvrir, "6040", p, not arrete); r = T.etape(p, arrete); x = coffre.lignes("resultats.jsonl")[-1]["decision"]; assert x == "information" if arrete else x in ("continuer", "arret"); assert ("verdict" in r) != arrete; m_ = r.get("1 MES", {}).get("mesures", {}); print(p, "->", x, "|", {"publie": lambda: (round(r["fonds"]["t"], 2), round(r["contrats"]["t"], 2)), "entrainement": lambda: (r["horaire"], round(r["A"]["1 MES"]["mesures"]["t"], 2), round(r["B"]["1 MES"]["mesures"]["t"], 2))}.get(p, lambda: (m_["trades"], round(m_["net"]), round(m_["t"], 2)))(), "|", r.get("verdict") or r.get("sans l'arret"))
    if x == "arret": arrete = True; ou = p; assert all(refuse(coffre.ouvrir, "6040", q) for q in coffre.ORDRE["6040"][coffre.ORDRE["6040"].index(p) + 1:]) and refuse(coffre.remettre, "6040", base + "/protocole.md"); print("arret : le verdict est ecrit, le reste ne s'ouvre plus que pour information")
    assert refuse(coffre.ouvrir, "6040", p) and refuse(coffre.ouvrir, "6040", p, True)
assert coffre.jugement("6040")[0] == (ou if arrete else "final") and "verdict" in coffre.jugement("6040")[1]; assert refuse(coffre.ouvrir, "continuation", "validation"); coffre.remettre("6040", base + "/protocole.md"); print("verdict garde :", coffre.jugement("6040")[1]["verdict"], "| rapport remis")
for c, q in r["ensemble"].items():
    h = q["challenge"]; print(c, {a: round(b, 2) for a, b in q["mesures"].items() if isinstance(b, (int, float))}, "| rangs", q["rangs"], "| pire", {a: b for a, b in q["pire"].items()})
    for v in h: w = h[v]["melangees"]; T_ = h[v]["reelles"]; assert T_[0]["debut"] == 0 and all(a["fin"] + 1 == b["debut"] for a, b in zip(T_, T_[1:])) and T_[-1]["fin"] == q["mesures"]["seances"] - 1; print("  ", v, "| vraies tentatives", {k: sum(t["issue"] == k for t in T_) for k in ("réussie", "échouée", "hors délai", "inachevée")}, "| taux", round(w["taux"], 3), "| apres", w["apres"], "|", h[v].get("fourchette"), [z["rang"] for z in h[v].get("hasard", [])])
print("duree", round(time.time() - t0), "s")
