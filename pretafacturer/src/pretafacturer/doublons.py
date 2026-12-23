"""Doublons : lignes qui désignent le même client. L'outil propose, la personne décide."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from . import texte as t

UTILES = ("siret", "siren", "tva", "adresse", "adresse2", "cp", "ville", "email", "telephone", "contact", "code", "pays")


def _lieu_compatible(a: dict, b: dict) -> bool:
    """Même endroit, ou endroit inconnu d'un côté."""
    if a["cp"] and b["cp"] and a["cp"] != b["cp"]:
        return False
    if t.voie(a["adresse"])[1] and t.voie(b["adresse"])[1]:
        rue, _ = t.meme_voie(a["adresse"], b["adresse"])
        return rue
    return True


def _paires(clients: list[dict]) -> Iterable[tuple[int, int, str]]:
    par_siret, par_siren = defaultdict(list), defaultdict(list)
    for i, c in enumerate(clients):
        if c["siret"]:
            par_siret[c["siret"]].append(i)
        if c["siren"]:
            par_siren[c["siren"]].append(i)
    for groupe in par_siret.values():
        for j in groupe[1:]:
            yield groupe[0], j, "Même SIRET"
    for groupe in par_siren.values():
        for x, i in enumerate(groupe):
            for j in groupe[x + 1 :]:
                a, b = clients[i], clients[j]
                if (not a["siret"] or not b["siret"] or a["siret"] == b["siret"]) and _lieu_compatible(a, b):
                    yield i, j, "Même entreprise, même adresse"
    # Même nom au même endroit : on ne compare que les lignes qui partagent un mot rare et une ville.
    seaux = defaultdict(list)
    for i, c in enumerate(clients):
        mots = [m for m in t.mots_du_nom(c["nom"]) if len(m) >= 3]
        rares = [m for m in mots if m not in t.COURANTS] or mots
        for m in {m[:5] for m in rares}:
            seaux[(c["cp"] or t.commune(c["ville"]), m)].append(i)
    for groupe in seaux.values():
        if len(groupe) > 60:  # un mot si courant ne prouve rien
            continue
        for x, i in enumerate(groupe):
            for j in groupe[x + 1 :]:
                a, b = clients[i], clients[j]
                if a["siren"] and b["siren"] and a["siren"] != b["siren"]:
                    continue
                if a["siret"] and b["siret"] and a["siret"] != b["siret"]:
                    continue
                if _lieu_compatible(a, b) and t.proximite(a["nom"], b["nom"]) >= 0.9:
                    yield i, j, "Même nom, même ville"


def cle(ids: Iterable[int]) -> str:
    return "-".join(map(str, sorted(ids)))


def completude(c: dict) -> tuple[int, int, int]:
    """La fiche à garder : prête d'abord, puis la mieux remplie, puis la plus ancienne dans le fichier."""
    return (1 if c.get("statut") == "pret" else 0, sum(1 for k in UTILES if c.get(k)), -c["ligne"])


def chercher(clients: list[dict], ignores: set[str] = frozenset()) -> list[dict]:
    """Groupes de lignes en double, chacun avec sa raison et la fiche conseillée."""
    actifs = [c for c in clients if not c.get("fusion_dans") and not c.get("retire")]
    parent = list(range(len(actifs)))
    raisons: dict[int, str] = {}

    def racine(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j, raison in _paires(actifs):
        if cle((actifs[i]["id"], actifs[j]["id"])) in ignores:
            continue
        a, b = racine(i), racine(j)
        if a != b:
            parent[b] = a
        raisons.setdefault(i, raison)
        raisons.setdefault(j, raison)
    groupes = defaultdict(list)
    for i in range(len(actifs)):
        groupes[racine(i)].append(i)
    sorties = []
    for membres in groupes.values():
        if len(membres) < 2:
            continue
        fiches = sorted((actifs[i] for i in membres), key=lambda c: c["ligne"])
        garde = max(fiches, key=completude)
        ordre = ["Même SIRET", "Même entreprise, même adresse", "Même nom, même ville"]
        raison = min((raisons[i] for i in membres if i in raisons), key=ordre.index)
        sorties.append({"cle": cle(c["id"] for c in fiches), "raison": raison, "fiches": fiches, "garde": garde["id"]})
    return sorted(sorties, key=lambda g: g["fiches"][0]["ligne"])


def a_reprendre(garde: dict, autres: list[dict]) -> dict[str, str]:
    """Champs vides de la fiche gardée que les autres lignes remplissent."""
    n: dict[str, str] = {}
    for champ in UTILES:
        if garde[champ]:
            continue
        for a in autres:
            if a[champ] and not (champ in ("cp", "ville", "adresse") and garde["cp"] and a["cp"] and garde["cp"] != a["cp"]):
                n[champ] = a[champ]
                break
    return n


def plusieurs_adresses(clients: list[dict]) -> dict[str, int]:
    """SIREN présents à plusieurs adresses : même entreprise, établissements différents. À garder séparés."""
    vus = defaultdict(set)
    for c in clients:
        if c["siren"] and not c.get("fusion_dans") and not c.get("retire"):
            vus[c["siren"]].add(c["siret"] or c["id"])
    return {s: len(v) for s, v in vus.items() if len(v) > 1}
