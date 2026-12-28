"""Coffre des deux pistes. Les prix sont ranges dans un fichier par periode. Le programme n'ouvre une periode que si le protocole et le code sont scelles, si l'etape precedente dit « continuer », et le final une seule fois.
Apres un arret, le verdict est ecrit. Le reste ne s'ouvre alors qu'en mode « information », pour remplir le rapport : la decision notee est « information », jamais un verdict.
Variables : COFFRE (dossier prive des fichiers ranges et du journal), PROTOCOLE (le texte approuve). Rien ici ne calcule un gain."""
import hashlib, json, os, platform, time, numpy as np, pandas as pd, numba
ICI = os.path.dirname(os.path.abspath(__file__)); ORDRE = {"6040": ("publie", "entrainement", "validation", "final"), "continuation": ("validation", "final"), "retour": ("validation", "final")}
CODE = ("epreuve.py", "bulenox.py", "coffre.py", "regimes.py", "ranger6040.py", "ranger_nouvelles.py", "piste6040.py", "piste_nouvelles.py", "../signal6040.py", "../donnees6040.py", "../nouvelles/evaluer_gdelt.py", "REG/challenge.py", "REG/prix.py", "REG/moteur.py")          # REG : le simulateur deja audite
AVANT = {"continuation": "6040", "retour": "continuation"}          # un test ne s'ouvre qu'une fois le rapport du precedent remis
chemin = lambda f: os.path.join(os.environ["REG"], f[4:]) if f.startswith("REG/") else os.path.join(ICI, f)
C = lambda *x: os.path.join(os.environ["COFFRE"], *x)
empreinte = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()
def lignes(f): return [json.loads(l) for l in open(C(f))] if os.path.exists(C(f)) else []
def noter(f, x):
    with open(C(f), "a") as g: g.write(json.dumps(dict(heure=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **x), ensure_ascii=False) + "\n")


def ranger(piste, periode, **tableaux): os.makedirs(C(), exist_ok=True); np.savez(C(f"{piste}_{periode}.npz"), **tableaux)


def sceller(accord):
    """Une seule fois. `accord` : le message exact de la personne. Empreintes du protocole, du code et des fichiers ranges."""
    assert accord.strip() and not os.path.exists(C("sceau.json")), "accord vide, ou deja scelle"
    s = dict(versions=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, numba=numba.__version__), heure=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), accord=accord, protocole=empreinte(os.environ["PROTOCOLE"]), code={f: empreinte(chemin(f)) for f in CODE}, donnees={f: empreinte(C(f)) for f in sorted(os.listdir(C())) if f.endswith(".npz")}); json.dump(s, open(C("sceau.json"), "w"), indent=1, ensure_ascii=False); return s


def ouvrir(piste, periode, information=False):
    s = json.load(open(C("sceau.json"))); f = f"{piste}_{periode}.npz"          # pas de sceau, pas d'ouverture
    assert lignes("accords.jsonl"), "lancement pas encore autorise"
    assert empreinte(os.environ["PROTOCOLE"]) == s["protocole"], "protocole modifie depuis le sceau"
    for k, v in s["code"].items(): assert empreinte(chemin(k)) == v, f"code modifie depuis le sceau : {k}"
    assert empreinte(C(f)) == s["donnees"][f], "donnees modifiees depuis le sceau"
    if piste in AVANT: assert any(x["piste"] == AVANT[piste] for x in lignes("rapports.jsonl")), f"le rapport du test {AVANT[piste]} n'est pas encore remis"
    i = ORDRE[piste].index(periode); faits = {x["periode"]: x["decision"] for x in lignes("resultats.jsonl") if x["piste"] == piste}; assert information == ("arret" in faits.values()), "mode information : seulement apres un arret, et toujours apres un arret"
    if i: assert faits.get(ORDRE[piste][i - 1]) in (("arret", "information") if information else ("continuer",)), f"{periode} reste ferme : l'etape d'avant ne dit pas « continuer »"
    assert periode not in faits, f"{periode} deja juge, il ne se rejoue pas"
    if periode == "final": assert not any(x["piste"] == piste and x["periode"] == "final" for x in lignes("ouvertures.jsonl")), "le final a deja ete ouvert"
    noter("ouvertures.jsonl", dict(piste=piste, periode=periode, information=information)); z = np.load(C(f)); return {k: z[k] for k in z.files}


def autoriser(accord):
    """L'accord de lancement de la personne, mot pour mot. Le sceau ne suffit pas : sans cet accord, aucune periode ne s'ouvre."""
    assert accord.strip() and os.path.exists(C("sceau.json")), "accord vide, ou protocole pas encore scelle"; noter("accords.jsonl", dict(accord=accord))
def conclure(piste, periode, decision, resultat):
    assert decision in ("continuer", "arret", "information"); noter("resultats.jsonl", dict(piste=piste, periode=periode, decision=decision, resultat=resultat))
def remettre(piste, fichier):
    """Note que le rapport de ce test est remis a la personne ; ouvre la voie au test suivant."""
    assert {x["periode"] for x in lignes("resultats.jsonl") if x["piste"] == piste} == set(ORDRE[piste]), "rapport incomplet"; noter("rapports.jsonl", dict(piste=piste, rapport=empreinte(fichier)))
def jugement(piste):
    """(periode, resultat) de l'etape qui a donne le verdict."""
    return next((x["periode"], x["resultat"]) for x in lignes("resultats.jsonl") if x["piste"] == piste and (x["decision"] == "arret" or x["periode"] == "final"))
def lire(piste, periode): return next(x for x in lignes("resultats.jsonl") if x["piste"] == piste and x["periode"] == periode)["resultat"]
