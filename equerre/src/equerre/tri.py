"""Vérifier les prospects un par un, sans tableur : numéro, site actuel, statut.

Pour chaque ligne « a_verifier » de suivi/prospects.csv, la commande ouvre Google Maps sur l'entreprise
(ou affiche le lien), demande le numéro et le site actuel, puis écrit les réponses dans le fichier,
prospect après prospect : rien n'est perdu si on s'arrête en route.

Garanties :
- seules les lignes vérifiées changent, et seulement les colonnes statut, telephone, site_actuel et notes ;
- le séparateur, la marque UTF-8 et l'ordre des lignes et des colonnes sont gardés ;
- une copie du fichier d'avant est faite dans suivi/sauvegardes/ avant la première modification ;
- aucun numéro n'est inventé : sans réponse valable, la ligne reste à vérifier.
"""

from __future__ import annotations

import codecs
import csv
import io
import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .modele import normaliser_telephone
from .pays import Pays, numero_international, pays_de
from .prospects import lien_google_maps

A_VERIFIER = "a_verifier"
COLONNES_ECRITES = ("statut", "telephone", "site_actuel", "notes")
ARRET = {"q", "quitter", "stop"}
OUI = {"o", "oui", "y", "yes"}
NON = {"n", "non", "no"}
SANS_SITE = "aucun"
FERME_EXCEL = "ferme-le dans Excel (ou l'autre programme qui l'a ouvert), puis relance"


class ErreurTri(Exception):
    """Message destiné à l'utilisateur."""


class _Arret(Exception):
    """L'utilisateur arrête (q, Ctrl+C, ou plus personne pour répondre)."""


@dataclass
class Bilan:
    a_verifier: int = 0
    a_contacter: int = 0
    ecartes: int = 0
    passes: int = 0
    sauvegarde: Path | None = None

    @property
    def verifies(self) -> int:
        return self.a_contacter + self.ecartes

    @property
    def restants(self) -> int:
        return self.a_verifier - self.verifies


class FichierProspects:
    """Le CSV tel qu'il est sur le disque, réécrit à l'identique sauf les cases modifiées."""

    def __init__(self, chemin: Path):
        self.chemin = chemin
        try:
            brut = chemin.read_bytes()
        except FileNotFoundError:
            pays = pays_de(chemin.stem.removeprefix("prospects-"))
            conseil = (
                f"Mets-y le fichier reçu, ou crée-le avec « uv run outils/prospects_overture.py --pays {pays.nom.lower()} »"
                if pays
                else "Lance d'abord « uv run equerre prospects »"
            )
            raise ErreurTri(f"fichier introuvable : {chemin}. {conseil}.") from None
        except PermissionError:
            raise ErreurTri(f"impossible de lire {chemin.name} : {FERME_EXCEL}.") from None
        self.bom = brut.startswith(codecs.BOM_UTF8)
        try:
            texte = brut.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ErreurTri(
                f"{chemin.name} n'est plus en UTF-8 (enregistré par Excel ?). Dans Excel : « Enregistrer sous », "
                "type « CSV UTF-8 (délimité par des virgules) », puis relance."
            ) from None
        if not texte.strip():
            raise ErreurTri(f"{chemin.name} est vide. Lance d'abord « uv run equerre prospects ».")
        premiere = texte.splitlines()[0]
        self.separateur = ";" if premiere.count(";") >= premiere.count(",") else ","
        self.lignes = list(csv.reader(io.StringIO(texte, newline=""), delimiter=self.separateur))
        entete = [c.strip() for c in self.lignes[0]]
        for nom in COLONNES_ECRITES:
            if nom not in entete:
                entete.append(nom)  # ancien fichier : la colonne manquante est ajoutée à droite
        self.lignes[0] = entete
        self.index = {nom: i for i, nom in enumerate(entete)}

    def valeur(self, ligne: list[str], colonne: str) -> str:
        i = self.index.get(colonne)
        return ligne[i].strip() if i is not None and i < len(ligne) else ""

    def changer(self, ligne: list[str], colonne: str, valeur: str) -> None:
        i = self.index[colonne]
        if len(ligne) <= i:
            ligne.extend([""] * (i + 1 - len(ligne)))
        ligne[i] = valeur

    def a_verifier(self) -> list[list[str]]:
        return [li for li in self.lignes[1:] if self.valeur(li, "statut").lower() == A_VERIFIER]

    def verifier_ecriture(self) -> None:
        """Avant toute question : refuse tout de suite si le fichier est verrouillé (ouvert dans Excel)."""
        try:
            with self.chemin.open("r+b"):
                pass
        except PermissionError:
            raise ErreurTri(f"impossible d'écrire dans {self.chemin.name} : {FERME_EXCEL}.") from None

    def enregistrer(self) -> None:
        tampon = io.StringIO(newline="")
        csv.writer(tampon, delimiter=self.separateur, lineterminator="\r\n").writerows(self.lignes)
        provisoire = self.chemin.with_name(self.chemin.name + ".tmp")
        provisoire.write_text(tampon.getvalue(), encoding="utf-8-sig" if self.bom else "utf-8", newline="")
        try:
            os.replace(provisoire, self.chemin)  # remplacement d'un coup : jamais de fichier à moitié écrit
        except PermissionError:
            provisoire.unlink(missing_ok=True)
            raise ErreurTri(
                f"impossible d'écrire dans {self.chemin.name} : {FERME_EXCEL}. Les prospects déjà vérifiés sont gardés."
            ) from None


def _reponse(demander: Callable[[str], str | None], question: str) -> str:
    texte = demander(question)
    if texte is None or texte.strip().lower() in ARRET:
        raise _Arret
    return texte.strip()


def numero_lisible(texte: str, pays: Pays | None = None) -> str:
    """Le numéro au format lisible, ou « » s'il n'est pas valable (en France sans pays précisé)."""
    if pays is not None:
        return numero_international(texte, pays)
    numero = normaliser_telephone(texte)
    return " ".join(numero[i : i + 2] for i in range(0, 10, 2)) if numero else ""


def _numero(demander: Callable[[str], str | None], connu: str = "", pays: Pays | None = None) -> str | None:
    """Le numéro retenu, « » s'il n'y en a pas, None après trois réponses illisibles.

    Sans numéro connu, Entrée seule veut dire « aucun numéro ». Avec un numéro déjà connu (données
    ouvertes), Entrée seule le garde et 0 veut dire « aucun ».
    """
    longueur = f"{pays.chiffres} chiffres" if pays else "10 chiffres"
    if connu:
        question = f"Numéro (Entrée = garder {connu} · 0 = aucun · q pour arrêter) : "
        encore = f"Réessaie, Entrée pour garder {connu}, ou 0 s'il n'y en a pas : "
    else:
        question = "Numéro de téléphone vu sur Google Maps (Entrée s'il n'y en a pas · q pour arrêter) : "
        encore = "Réessaie, ou Entrée s'il n'y en a pas : "
    for _ in range(3):
        texte = _reponse(demander, question)
        if not texte:
            return connu
        if texte == "0":
            return ""
        if numero := numero_lisible(texte, pays):
            return numero
        question = f"Ce n'est pas un numéro{' de ' + pays.nom if pays else ''} : il faut ses {longueur}. {encore}"
    return None


def _oui_non(demander: Callable[[str], str | None], question: str) -> bool | None:
    for _ in range(3):
        texte = _reponse(demander, question).lower()
        if texte in OUI:
            return True
        if texte in NON:
            return False
        question = "Réponds o (oui) ou n (non) : "
    return None


def _mode_emploi(nombre: int, navigateur: bool, numeros_connus: bool = False, facebook: bool = False) -> list[str]:
    ouverture = (
        "Google Maps s'ouvre tout seul dans ton navigateur (sinon : Ctrl+clic sur le lien affiché)."
        if navigateur
        else "Ctrl+clic sur le lien affiché : Google Maps s'ouvre dans ton navigateur."
    )
    return [
        f"{nombre} entreprise(s) à vérifier. Compte 1 à 2 minutes chacune : fais-en 10 à 20 par jour.",
        "",
        "Pour chaque entreprise :",
        f"  1. {ouverture}",
        "     Plusieurs résultats : clique sur celui qui a le même nom, dans la même ville.",
        "  2. Sur sa fiche Google, regarde son numéro de téléphone, et s'il a un site (« Site Web »).",
        "  3. Reviens dans cette fenêtre (clique dedans), tape le numéro, puis la touche Entrée.",
        "     Pas de fiche, ou pas de numéro : appuie seulement sur Entrée.",
        *(
            ["     Numéro déjà connu (affiché dans la question) : Entrée le garde, 0 = aucun numéro."]
            if numeros_connus
            else []
        ),
        *(["     Pas de fiche Google ? Ctrl+clic sur sa page Facebook, si elle est affichée."] if facebook else []),
        "  4. S'il a un site, ouvre-le et dis s'il est correct :",
        "     o = récent et lisible · n = vieux, cassé, ou simple page Facebook ou PagesJaunes.",
        "Chaque réponse est enregistrée tout de suite. Pour arrêter : tape q, puis Entrée.",
    ]


def _ouvrir(ouvrir: Callable[[str], bool] | None, lien: str) -> bool:
    if ouvrir is None:
        return False
    try:
        return bool(ouvrir(lien))
    except Exception:  # un navigateur qui refuse de s'ouvrir n'arrête pas la vérification
        return False


def _ajouter_note(fichier: FichierProspects, ligne: list[str], note: str) -> None:
    avant = fichier.valeur(ligne, "notes")
    fichier.changer(ligne, "notes", f"{avant} ; {note}" if avant else note)


def trier(
    chemin: Path,
    demander: Callable[[str], str | None],
    afficher: Callable[[str], None] = print,
    maintenant: datetime | None = None,
    dossier_sauvegardes: Path | None = None,
    ouvrir: Callable[[str], bool] | None = None,
) -> Bilan:
    """Pose les questions pour chaque prospect « a_verifier » et enregistre après chacun.

    `ouvrir` ouvre un lien dans le navigateur et renvoie False s'il n'y arrive pas. Quand il est
    donné, un « Entrée pour commencer » suit le mode d'emploi : le navigateur passera devant la
    fenêtre, il faut d'abord avoir le temps de lire.
    """
    maintenant = maintenant or datetime.now()
    jour = maintenant.strftime("%d/%m/%Y")
    fichier = FichierProspects(chemin)
    a_voir = fichier.a_verifier()
    bilan = Bilan(a_verifier=len(a_voir))
    if not a_voir:
        return bilan
    fichier.verifier_ecriture()
    connus = any(fichier.valeur(li, "telephone") for li in a_voir)
    avec_facebook = any(fichier.valeur(li, "facebook") for li in a_voir)
    for texte in _mode_emploi(len(a_voir), ouvrir is not None, connus, avec_facebook):
        afficher(texte)
    if ouvrir is not None:
        try:
            _reponse(demander, "Appuie sur Entrée pour commencer (q pour arrêter) : ")
        except _Arret:
            return bilan
    for rang, ligne in enumerate(a_voir, 1):
        entreprise = fichier.valeur(ligne, "entreprise")
        metier = fichier.valeur(ligne, "metier")
        ville = fichier.valeur(ligne, "ville")
        nom_pays = fichier.valeur(ligne, "pays")
        pays = pays_de(nom_pays)
        en_plus = nom_pays if nom_pays and nom_pays.lower() != ville.lower() else ""  # Google cherche dans ce pays
        details = " · ".join(x for x in (entreprise or "(nom absent)", metier, ville, en_plus) if x)
        afficher("")
        afficher(f"[{rang}/{len(a_voir)}] {details}")
        if adresse := fichier.valeur(ligne, "adresse"):
            nature = "déclarée " if fichier.valeur(ligne, "source").lower() == "annuaire" else ""
            afficher(f"  Adresse {nature}: {adresse}")
        if facebook := fichier.valeur(ligne, "facebook"):
            afficher(f"  Page Facebook : {facebook}")
        # En France, le métier aide Google à trouver une entreprise au nom de son dirigeant. Ailleurs, les
        # noms viennent des pages des commerces et le métier traduit brouillerait la recherche.
        lien = lien_google_maps(entreprise, "" if nom_pays else metier, ville, en_plus)
        if _ouvrir(ouvrir, lien):
            afficher("  Google Maps est ouvert dans ton navigateur. Sinon, Ctrl+clic sur ce lien :")
        else:
            afficher("  Ctrl+clic pour l'ouvrir dans Google Maps :")
        afficher("  " + lien)
        try:
            connu = fichier.valeur(ligne, "telephone")
            numero = _numero(demander, connu, pays)
            if numero is None:
                bilan.passes += 1
                afficher("  → passé : il reste à vérifier.")
                continue
            if not numero:
                raison = "numéro des données ouvertes non retenu" if connu else "pas de numéro sur Google Maps"
                statut, site, note = "ecarte", "", f"Écarté le {jour} : {raison}"
            else:
                site = _reponse(
                    demander, "Son site, s'il en a un sur sa fiche (tape ou colle son adresse, sinon Entrée) : "
                )
                correct = (
                    _oui_non(demander, "Ce site est-il récent et facile à lire ? (o = oui · n = non) : ")
                    if site
                    else False
                )
                if correct is None:
                    bilan.passes += 1
                    afficher("  → passé : il reste à vérifier.")
                    continue
                if correct:
                    statut, note = "ecarte", f"Écarté le {jour} : a déjà un site correct"
                else:
                    statut, note = "a_contacter", f"Vérifié sur Google Maps le {jour}"
        except _Arret:
            break
        if bilan.sauvegarde is None:  # copie du fichier d'avant, juste avant la première modification
            dossier = dossier_sauvegardes or chemin.parent / "sauvegardes"
            dossier.mkdir(parents=True, exist_ok=True)
            bilan.sauvegarde = dossier / f"{chemin.stem}-avant-tri-{maintenant:%Y-%m-%d-%H%M%S}.csv"
            shutil.copy2(chemin, bilan.sauvegarde)
        fichier.changer(ligne, "statut", statut)
        if numero:
            fichier.changer(ligne, "telephone", numero)
            fichier.changer(ligne, "site_actuel", site or SANS_SITE)
        _ajouter_note(fichier, ligne, note)
        fichier.enregistrer()
        if statut == "a_contacter":
            bilan.a_contacter += 1
            afficher("  → à contacter" + ("" if site else " (pas de site : ton meilleur type de prospect)"))
        else:
            bilan.ecartes += 1
            afficher("  → écarté : " + note.split(" : ", 1)[1])
    return bilan
