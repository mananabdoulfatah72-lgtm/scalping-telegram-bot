"""Retrouver un client dans le registre de l'État et dire pourquoi on y croit.

Une proposition n'est jamais appliquée d'office. Chacune porte ses preuves et ses doutes, écrits en clair,
et un niveau : « sure », « probable » ou « a_choisir ».
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import texte as t
from .identifiants import afficher_siren
from .registre import Annuaire, Entreprise, Etablissement

NOM_EXACT, NOM_PROCHE, NOM_VOISIN = 0.93, 0.75, 0.55


@dataclass(frozen=True)
class Demande:
    """Ce que l'on sait du client. Seuls le numéro, ou le nom et le code postal, partent au registre."""

    nom: str
    siren: str = ""
    siret: str = ""
    adresse: str = ""
    cp: str = ""
    ville: str = ""


@dataclass
class Proposition:
    entreprise: Entreprise
    etablissement: Etablissement
    nom: float  # proximité du nom, de 0 à 1
    lieu: int  # 4 même numéro et même rue, 3 même rue, 2 même code postal, 1 même ville ou département, 0 ailleurs
    preuves: list[str] = field(default_factory=list)
    doutes: list[str] = field(default_factory=list)
    niveau: str = "a_choisir"

    @property
    def ouverte(self) -> bool:
        return self.entreprise.active and self.etablissement.actif

    def en_dict(self) -> dict:
        return {
            "entreprise": self.entreprise.en_dict(), "siret": self.etablissement.siret, "nom": self.nom, "lieu": self.lieu,
            "preuves": self.preuves, "doutes": self.doutes, "niveau": self.niveau,
        }  # fmt: skip


@dataclass
class Resultat:
    """conforme · adresse · etab_ferme · fermee · autre_nom · introuvable · masquee · sure · probable · a_choisir · aucune"""

    niveau: str
    propositions: list[Proposition] = field(default_factory=list)
    message: str = ""

    def en_dict(self) -> dict:
        return {"niveau": self.niveau, "message": self.message, "propositions": [p.en_dict() for p in self.propositions]}


def date_fr(iso: str) -> str:
    morceaux = iso[:10].split("-")
    return "/".join(reversed(morceaux)) if len(morceaux) == 3 else iso


def _lieu(d: Demande, e: Etablissement) -> int:
    meme_cp = bool(d.cp and e.cp and d.cp == e.cp)
    meme_ville = bool(d.ville and e.ville and t.commune(d.ville) == t.commune(e.ville))
    if meme_cp or meme_ville:
        rue, numero = t.meme_voie(d.adresse, e.adresse)
        return 4 if numero else 3 if rue else 2
    return 1 if d.cp and e.cp and t.departement(d.cp) == t.departement(e.cp) else 0


def _choisir_etablissement(d: Demande, e: Entreprise) -> Etablissement:
    """L'établissement qui ressemble le plus à l'adresse du client ; à égalité, un ouvert, puis le siège."""
    if d.siret:
        exact = next((x for x in e.tous() if x.siret == d.siret), None)
        if exact:
            return exact
    ouverts = [x for x in e.tous() if x.actif] or e.tous() or [e.siege]
    return max(ouverts, key=lambda x: (_lieu(d, x), x.siege))


def adresse_courte(e: Etablissement) -> str:
    return ", ".join(p for p in (e.adresse, f"{e.cp} {e.ville}".strip()) if p) or "adresse non diffusée"


def comparer(d: Demande, e: Entreprise, etab: Etablissement | None = None) -> Proposition:
    etab = etab or _choisir_etablissement(d, e)
    noms = [n for n in (e.nom, *e.autres_noms, etab.enseigne) if n]
    proche = max((t.proximite(d.nom, n) for n in noms), default=0.0)
    p = Proposition(e, etab, proche, _lieu(d, etab))
    if proche >= NOM_EXACT:
        p.preuves.append("Même nom")
    elif proche >= NOM_PROCHE:
        p.preuves.append("Nom très proche")
    elif proche >= NOM_VOISIN:
        p.doutes.append("Nom en partie différent")
    elif d.nom:
        p.doutes.append("Nom différent")
    if p.lieu == 4:
        p.preuves.append("Même adresse")
    elif p.lieu == 3:
        p.preuves.append("Même rue")
    elif p.lieu == 2:
        p.preuves.append("Même code postal" if d.cp and d.cp == etab.cp else "Même ville")
        if t.voie(d.adresse)[1] and t.voie(etab.adresse)[1]:
            p.doutes.append("Rue différente")
    elif d.cp or d.ville:
        p.doutes.append("Ville différente" if etab.cp or etab.ville else "Adresse non diffusée")
    a, b = t.forme(d.nom), e.forme
    if a and b:
        if a == b:
            p.preuves.append("Même forme juridique")
        else:
            p.doutes.append(f"Forme juridique différente ({a} dans le fichier, {b} au registre)")
    if not e.active:
        p.doutes.append(f"Entreprise fermée le {date_fr(e.fermee_le)}" if e.fermee_le else "Entreprise fermée")
    elif not etab.actif:
        p.doutes.append(f"Établissement fermé le {date_fr(etab.ferme_le)}" if etab.ferme_le else "Établissement fermé")
    return p


def _distinctif(nom: str) -> bool:
    return any(len(m) >= 4 and m not in t.COURANTS for m in t.mots_du_nom(nom))


def classer(d: Demande, trouvees: list[Entreprise]) -> Resultat:
    """Trie les entreprises trouvées par nom et fixe le niveau de chacune, puis du résultat."""
    ps = [comparer(d, e) for e in trouvees if e.nom]
    ps = [p for p in ps if p.nom >= NOM_VOISIN or (p.lieu == 4 and p.nom >= 0.35)]
    ps.sort(key=lambda p: (p.ouverte, not any("Forme" in x for x in p.doutes), round(p.nom, 1), p.lieu, p.nom), reverse=True)
    if not ps:
        return Resultat("aucune", [], "Aucune entreprise de ce nom trouvée dans le registre.")
    ouvertes = [p for p in ps if p.ouverte]
    if not ouvertes:
        return Resultat("a_choisir", ps[:6], "Les entreprises trouvées sont fermées.")
    tete, rivales = ouvertes[0], ouvertes[1:]
    autre_forme = any("Forme" in x for x in tete.doutes)
    rivale_egale = any(
        r.nom >= NOM_EXACT - 0.08 and r.lieu >= min(tete.lieu, 3) and not (any("Forme" in x for x in r.doutes) and not autre_forme) for r in rivales
    )
    rivale_proche = any(r.nom >= NOM_PROCHE and r.lieu >= 1 for r in rivales)
    if rivale_egale and tete.nom >= NOM_PROCHE:
        niveau = "a_choisir"
    elif tete.nom >= NOM_EXACT and tete.lieu >= 3 and not autre_forme:
        niveau = "sure"
    elif tete.nom >= NOM_EXACT and tete.lieu == 2 and not tete.doutes and not rivale_proche and _distinctif(d.nom):
        niveau = "sure"
    elif (tete.nom >= NOM_EXACT and tete.lieu >= 1) or (tete.nom >= NOM_PROCHE and tete.lieu >= 2):
        niveau = "probable"
    elif tete.nom >= NOM_EXACT and not (d.cp or d.ville) and not rivales and _distinctif(d.nom):
        niveau = "probable"
    else:
        niveau = "a_choisir"
    tete.niveau = niveau
    message = {
        "sure": "Une entreprise correspond nettement.",
        "probable": "Une entreprise correspond, avec un doute à lever.",
        "a_choisir": "Plusieurs entreprises sont possibles." if len(ps) > 1 else "Une entreprise ressemble, sans certitude.",
    }[niveau]
    return Resultat(niveau, ps[:6], message)


def chercher_par_nom(d: Demande, annuaire: Annuaire) -> Resultat:
    """Autour du code postal d'abord, puis dans le département, puis dans toute la France."""
    q = t.pour_recherche(d.nom)
    dernier = Resultat("aucune", [], "Aucune entreprise de ce nom trouvée dans le registre.")
    etapes: list[dict[str, str]] = []
    if d.cp:
        etapes += [{"cp": d.cp}, {"departement": t.departement(d.cp)}]
    if not d.cp or _distinctif(d.nom):
        etapes.append({})
    for etape in etapes:
        r = classer(d, annuaire.par_nom(q, **etape))
        if r.niveau in ("sure", "probable") or (r.propositions and any(p.ouverte and p.lieu >= 2 for p in r.propositions)):
            return r
        if r.propositions and not dernier.propositions:
            dernier = r
    return dernier


def _avec_recherche(d: Demande, annuaire: Annuaire, niveau: str, message: str, actuelle: Proposition | None) -> Resultat:
    """Le numéro du fichier pose problème : on cherche aussi par le nom une entreprise ouverte."""
    autres = [
        p for p in chercher_par_nom(d, annuaire).propositions
        if p.ouverte and (actuelle is None or p.entreprise.siren != actuelle.entreprise.siren) and p.nom >= NOM_PROCHE
    ]  # fmt: skip
    return Resultat(niveau, [*([actuelle] if actuelle else []), *autres[:4]], message)


def verifier(d: Demande, annuaire: Annuaire) -> Resultat:
    """Contrôle un client au registre. Lève ErreurRegistre si le registre ne répond pas."""
    numero = d.siret or d.siren
    if not numero:
        return chercher_par_nom(d, annuaire)
    e = annuaire.par_numero(numero, "" if d.siret else d.cp)
    if e is None and d.cp and not d.siret:
        e = annuaire.par_numero(numero)
    if e is None and d.siret:
        e = annuaire.par_numero(d.siret[:9], d.cp) or annuaire.par_numero(d.siret[:9])
    if e is None:
        return _avec_recherche(d, annuaire, "introuvable", f"Le Siren {afficher_siren(numero[:9])} est introuvable dans le registre public.", None)
    p = comparer(d, e)
    if e.masquee:
        return Resultat("masquee", [p], "Cette entreprise a demandé que ses données ne soient pas publiées : son nom et son adresse sont à confirmer avec elle.")
    if not e.active:
        quand = f" depuis le {date_fr(e.fermee_le)}" if e.fermee_le else ""
        return _avec_recherche(d, annuaire, "fermee", f"L'entreprise {e.nom} est fermée{quand}.", p)
    if p.nom < NOM_VOISIN and d.nom:
        return _avec_recherche(d, annuaire, "autre_nom", f"Ce numéro appartient à {e.nom}.", p)
    if d.siret and p.etablissement.siret != d.siret:
        return Resultat("etab_ferme", [p], "Ce numéro SIRET est introuvable, mais l'entreprise existe bien.")
    if not p.etablissement.actif:
        complet = annuaire.par_numero(d.siren or d.siret[:9], d.cp) if d.cp else None
        ouvert = comparer(Demande(d.nom, d.siren, "", d.adresse, d.cp, d.ville), complet or e)
        quand = f" depuis le {date_fr(p.etablissement.ferme_le)}" if p.etablissement.ferme_le else ""
        return Resultat("etab_ferme", [ouvert, p], f"Cet établissement est fermé{quand}. L'entreprise a une autre adresse.")
    if p.lieu < 2 and (d.cp or d.ville) and (p.etablissement.cp or p.etablissement.ville):
        return Resultat("adresse", [p], "Le numéro est bon, mais l'adresse du fichier n'est pas celle du registre.")
    p.niveau = "sure"
    return Resultat("conforme", [p], "Numéro, nom et adresse correspondent au registre." if p.lieu >= 2 else "Numéro et nom correspondent au registre.")
