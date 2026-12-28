"""Recherches mal documentees : pour chaque idee, les experiences jugees (invalidees ou incertaines) dont une case de l'inventaire est vide ou « non disponible »."""
import collections, json, os
P = os.environ["P"]; CHAMPS = (("resultat_corrige", "résultat corrigé"), ("periode", "période"), ("donnees", "données"), ("motif", "raison du verdict"))
def vide(v): return v.strip() in ("", "—") or v.strip().lower().startswith("non disponible")
def lire_manques():
    """{numero d'idee: (nombre d'experiences touchees, {nom du champ: nombre})}, plus le nombre d'experiences jugees et le total par champ."""
    E = [json.loads(x) for x in open(f"{P}/alpha/inventaire.jsonl")]; idee = {i: r["n"] for r in json.load(open(f"{P}/quantlab/carte/carte.json")) for i in r["ids"]}; assert len(idee) == len(E) == 453
    J = [e for e in E if e["statut"] in ("invalidée", "incertaine")]; M = {}
    for e in J:
        c = [t for k, t in CHAMPS if vide(e[k])]
        if c: n, d = M.setdefault(idee[e["id"]], [0, collections.Counter()]); M[idee[e["id"]]][0] = n + 1; d.update(c)
    return M, len(J), {t: sum(vide(e[k]) for e in J) for k, t in CHAMPS}
if __name__ == "__main__":
    M, n, T = lire_manques(); print(len(M), "idees,", sum(a for a, _ in M.values()), "experiences sur", n, T)
