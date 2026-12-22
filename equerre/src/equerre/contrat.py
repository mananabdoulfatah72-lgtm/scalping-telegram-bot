"""Bon de commande, conditions générales de vente et formulaire de rétractation d'un client.

Le document est prérempli à partir de trois sources :
- clients/<client>/site.toml (identité du client) ;
- vente/identite.toml (ton identité de prestataire, jamais envoyée sur GitHub) ;
- vente/offre.toml (prix et contenu de l'offre).
Les champs inconnus restent en pointillés, à remplir à la main. Tant que ton identité est
incomplète, le document porte le bandeau « MODÈLE — NE PAS FAIRE SIGNER ».
"""

from __future__ import annotations

import re
import tomllib
from datetime import date
from pathlib import Path

from .generateur import environnement
from .modele import MARQUEUR, STATUTS_SOCIETE, normaliser_telephone
from .vente import A_COMPLETER, lire_identite


class ContratImpossible(Exception):
    """Le dossier du client ne permet pas de préparer le bon de commande."""


def formater_siret(valeur: str) -> str:
    chiffres = re.sub(r"\D", "", valeur)
    if len(chiffres) == 14:
        return f"{chiffres[:3]} {chiffres[3:6]} {chiffres[6:9]} {chiffres[9:]}"
    return valeur


def _texte(donnees: dict, section: str, cle: str) -> str:
    bloc = donnees.get(section, {})
    valeur = bloc.get(cle, "") if isinstance(bloc, dict) else ""
    if isinstance(valeur, bool) or not isinstance(valeur, (str, int, float)):
        return ""
    texte = str(valeur).strip()
    return "" if MARQUEUR.search(texte) else texte


def lire_client(dossier: Path) -> dict[str, object]:
    """Identité du client tirée de sa fiche ; une valeur absente ou fictive devient vide."""
    chemin = dossier / "site.toml"
    if not chemin.is_file():
        raise ContratImpossible(f"fiche introuvable : {chemin} (crée-la avec « equerre nouveau »)")
    try:
        donnees = tomllib.loads(chemin.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise ContratImpossible(f"fiche illisible ({e}) : lance « equerre verifier » pour la corriger") from e

    statut = _texte(donnees, "entreprise", "statut").upper()
    siret = re.sub(r"\D", "", _texte(donnees, "entreprise", "siret"))
    siret = formater_siret(siret) if len(siret) == 14 and set(siret) != {"0"} else ""
    telephone = normaliser_telephone(_texte(donnees, "contact", "telephone")) or ""
    if telephone:
        telephone = " ".join(telephone[i : i + 2] for i in range(0, 10, 2))
    rue = _texte(donnees, "contact", "adresse")
    ville = " ".join(x for x in (_texte(donnees, "contact", "code_postal"), _texte(donnees, "contact", "ville")) if x)
    capital = _texte(donnees, "entreprise", "capital")
    if capital and re.fullmatch(r"\d+([.,]\d+)?", capital):
        capital = f"{capital} €"
    return {
        "nom": _texte(donnees, "entreprise", "nom"),
        "statut": statut if statut != "AUTRE" else "",
        "est_societe": statut in STATUTS_SOCIETE,
        "capital": capital,
        "immatriculation": _texte(donnees, "entreprise", "immatriculation"),
        "dirigeant": _texte(donnees, "entreprise", "dirigeant"),
        "siret": siret,
        "adresse": ", ".join(x for x in (rue, ville) if x),
        "telephone": telephone,
        "email": _texte(donnees, "contact", "email"),
        "domaine": _texte(donnees, "site", "domaine"),
    }


def contexte_juridique(racine: Path) -> dict[str, object]:
    """Variables communes aux CGV (bon de commande et page de vente)."""
    offre = tomllib.loads((racine / "vente" / "offre.toml").read_text(encoding="utf-8"))
    identite, manques = lire_identite(racine / "vente")
    statut = identite["statut"]
    return {
        "p": identite,
        "manques": manques,
        "o": offre["offre"],
        "nom_marque": offre["marque"]["nom"],
        "siret_p": formater_siret(identite["siret"]) if identite["siret"] != A_COMPLETER else A_COMPLETER,
        "statut_long": "entrepreneur individuel (EI)" if statut == "EI" else statut,
    }


def generer_contrat(dossier: Path, racine: Path, aujourd_hui: date | None = None) -> tuple[Path, list[str]]:
    """Écrit clients/<client>/contrat-<client>.html. Renvoie (chemin, informations du prestataire manquantes)."""
    aujourd_hui = aujourd_hui or date.today()
    client = lire_client(dossier)
    commun = contexte_juridique(racine)
    numero = f"{aujourd_hui:%Y%m%d}-{dossier.name}"
    env = environnement()
    html = env.get_template("contrat/contrat.html").render(
        **commun,
        c=client,
        numero=numero,
        date_document=aujourd_hui.strftime("%d/%m/%Y"),
        brouillon=bool(commun["manques"]),
        css=env.get_template("contrat/contrat.css").render(),
        prestation=f"Création, hébergement et maintenance d'un site internet (bon de commande n° {numero})",
    )
    chemin = dossier / f"contrat-{dossier.name}.html"
    chemin.write_text(html, encoding="utf-8")
    return chemin, list(commun["manques"])
