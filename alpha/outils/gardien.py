"""Gardien des fichiers. Variables : DOSSIER_TRAVAIL (copies de travail et rendus), DEPOT (le projet). `python3 gardien.py avant <vague>` photographie l'etat du projet ; `python3 gardien.py apres <vague>` le compare.
Surveille : toutes les branches (locales et distantes connues), l'etat des copies de travail, et tout fichier du dossier de travail modifie hors des dossiers de rendu autorises. Ne modifie rien."""
import hashlib, json, os, subprocess, sys, time
P = os.environ["DOSSIER_TRAVAIL"]; A = P + "/alpha"; D = os.environ["DEPOT"]; C = A + "/orchestre/controles"
sh = lambda *c, cwd=D: subprocess.run(c, cwd=cwd, capture_output=True, text=True, check=True).stdout


def photo():
    copies = [l.split()[1] for l in sh("git", "worktree", "list", "--porcelain").splitlines() if l.startswith("worktree ")]
    etat = {c: dict(tete=sh("git", "rev-parse", "HEAD", cwd=c).strip(), modifs=sh("git", "status", "--porcelain", cwd=c), contenu=hashlib.sha256(sh("git", "diff", cwd=c).encode()).hexdigest()) for c in copies if os.path.isdir(c)}
    return dict(heure=time.time(), branches=dict(l.split()[::-1] for l in sh("git", "for-each-ref", "--format=%(objectname) %(refname)").splitlines()), distantes=sh("git", "ls-remote", "--heads", "origin"), copies=etat)


def fichiers(depuis, permis):
    """Fichiers du dossier de travail ecrits depuis `depuis`, hors dossiers autorises, caches et depot git."""
    out = []
    for r, ds, fs in os.walk(P):
        ds[:] = [d for d in ds if d not in (".git", "__pycache__", "lib", "node_modules", ".pytest_cache")]
        for f in fs:
            c = os.path.join(r, f)
            try:
                if os.stat(c).st_mtime > depuis and not any(c.startswith(x) for x in permis): out.append(c[len(P) + 1:])
            except FileNotFoundError: pass          # fichier temporaire disparu entre la liste et la lecture
    return sorted(out)


if __name__ == "__main__":
    quoi, vague = sys.argv[1:3]; f = f"{C}/{vague}_avant.json"
    if quoi == "avant": json.dump(photo(), open(f, "w"), indent=1); print("photo prise :", f); sys.exit()
    a, b = json.load(open(f)), photo(); permis = [A + "/orchestre/", A + "/avant_correction/", *(P + "/" + x for x in sys.argv[3:])]; pb = []
    for k in ("branches", "distantes", "copies"):
        if a[k] != b[k]: pb.append(f"{k} : " + (str({x for x in set(a[k]) | set(b[k]) if a[k].get(x) != b[k].get(x)}) if isinstance(a[k], dict) else "changees"))
    x = fichiers(a["heure"], permis); pb += [f"fichier ecrit hors des dossiers de rendu : {i}" for i in x]
    json.dump(dict(vague=vague, problemes=pb), open(f"{C}/{vague}_apres.json", "w"), indent=1, ensure_ascii=False); print("AUCUNE MODIFICATION NON PREVUE" if not pb else "\n".join(pb[:40]))
