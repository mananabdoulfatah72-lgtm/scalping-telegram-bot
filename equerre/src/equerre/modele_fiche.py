"""Fiche commentée d'un site : vierge (« equerre nouveau ») ou pré-remplie (« equerre maquette »)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .metiers import Metier

A_COMPLETER = "[À COMPLÉTER]"

ENTETE = '''# =====================================================================
#  FICHE DU SITE — à remplir avec le client (enregistrer en UTF-8)
#  Les lignes qui commencent par # sont des explications : elles sont ignorées.
#  Gardez les guillemets autour des textes. Remplacez chaque [À COMPLÉTER].
#  Vérification : uv run equerre verifier <dossier>
# =====================================================================
'''

PRESENTATION_VIERGE = (
    "[À COMPLÉTER] Présentez l'entreprise en 3 à 5 phrases : qui, depuis quand, quels clients, quelle façon de travailler.\n"
    "\n"
    "Laissez une ligne vide pour commencer un nouveau paragraphe."
)
ATOUTS_VIERGES = (
    ("Devis clair et gratuit", "Un prix détaillé avant le début des travaux."),
    ("Artisan local", "[À COMPLÉTER] Une phrase sur la proximité."),
    ("Chantier propre", "[À COMPLÉTER] Une phrase vraie sur la façon de travailler."),
)
LISEZMOI_PHOTOS = (
    "Mettez ici les photos du client (JPG, PNG ou WEBP) : chantiers, logo.\n"
    "Uniquement des photos qui appartiennent au client ou dont il a les droits.\n"
    "Les informations cachées des photos (position GPS, appareil) sont supprimées à la génération.\n"
)


@dataclass
class Remplissage:
    """Valeurs écrites dans la fiche. Par défaut : des repères [À COMPLÉTER]."""

    nom: str = "[À COMPLÉTER] Nom de l'entreprise"
    metier_libelle: str = ""
    slogan: str = "[À COMPLÉTER] Une phrase courte, 90 caractères au plus"
    presentation: str = PRESENTATION_VIERGE
    annee_creation: int | None = None
    statut: str = "EI"
    dirigeant: str = "[À COMPLÉTER] Prénom Nom"
    siret: str = A_COMPLETER
    immatriculation: str = ""
    capital: str = ""
    telephone: str = A_COMPLETER
    email: str = A_COMPLETER
    adresse: str = "[À COMPLÉTER] numéro et rue"
    code_postal: str = A_COMPLETER
    ville: str = A_COMPLETER
    villes: tuple[str, ...] = ("[À COMPLÉTER] Ville principale", "Commune voisine")
    rayon_km: int | None = 25
    atouts: tuple[tuple[str, str], ...] = ATOUTS_VIERGES
    domaine: str = "[À COMPLÉTER].fr"
    remarques: tuple[str, ...] = ()  # lignes de commentaire ajoutées sous l'en-tête


def _q(texte: str) -> str:
    """Chaîne TOML entre guillemets (barres obliques, guillemets et caractères de contrôle échappés)."""
    t = texte.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + re.sub(r"[\x00-\x08\x0a-\x1f\x7f]", lambda m: f"\\u{ord(m.group()):04X}", t) + '"'


def _multiligne(texte: str) -> str:
    return texte.strip().replace("\\", "\\\\").replace('"', '\\"')


def fiche_vierge(m: Metier, domaine: str | None = None, r: Remplissage | None = None) -> str:
    r = r or Remplissage()
    domaine = domaine or r.domaine
    services = m.services_types or (("[À COMPLÉTER] premier service", "[À COMPLÉTER] description"),)
    blocs_services = "\n".join(
        f"[[services]]\ntitre = {_q(t)}\ndescription = {_q(d)}\n" for t, d in services
    )
    blocs_atouts = "\n".join(f"[[atouts]]\ntitre = {_q(t)}\ntexte = {_q(x)}\n" for t, x in r.atouts)
    remarques = "".join(f"# {ligne}\n" for ligne in r.remarques)
    libelle = (
        f"metier_libelle = {_q(r.metier_libelle)}"
        if r.metier_libelle
        else '# metier_libelle = "Plombier chauffagiste"   # facultatif : remplace le libellé du métier'
    )
    annee = f"annee_creation = {r.annee_creation}" if r.annee_creation else "# annee_creation = 2015"
    immatriculation = (
        f"immatriculation = {_q(r.immatriculation)}"
        if r.immatriculation
        else '# immatriculation = "RCS Rennes 123 456 789"   # obligatoire pour une société'
    )
    capital = (
        f"capital = {_q(r.capital)}"
        if r.capital
        else '# capital = "5 000 €"                          # obligatoire pour une société'
    )
    villes = "[" + ", ".join(_q(v) for v in r.villes) + "]"
    rayon = (
        f"rayon_km = {r.rayon_km}"
        if r.rayon_km
        else "# rayon_km = 25           # facultatif : rayon d'intervention autour de la ville, en km"
    )
    return f'''{ENTETE}{remarques}
[entreprise]
nom = {_q(r.nom)}
metier = "{m.cle}"
{libelle}
slogan = {_q(r.slogan)}
presentation = """
{_multiligne(r.presentation)}
"""
{annee}
devis_gratuit = true
statut = {_q(r.statut)}            # EI, EURL, SARL, SAS, SASU, SA, SNC, SCOP ou autre
dirigeant = {_q(r.dirigeant)}
siret = {_q(r.siret)}  # 14 chiffres : annuaire-entreprises.data.gouv.fr
{immatriculation}
{capital}
# tva_intracom = "FR00123456789"               # si l'entreprise en a un
# assurance_decennale = "Assureur, contrat n°…, couverture France métropolitaine"
# logo = "photos/logo.png"                     # PNG, JPG, WEBP ou SVG
clients_particuliers = true   # true : le médiateur de la consommation est obligatoire

[contact]
telephone = {_q(r.telephone)}
email = {_q(r.email)}
adresse = {_q(r.adresse)}
code_postal = {_q(r.code_postal)}
ville = {_q(r.ville)}
# urgence = "Dépannage 7 j/7"                  # uniquement si c'est vrai
# lien_avis = "https://g.page/r/…"             # lien de la fiche Google (avis clients)
# facebook = "https://www.facebook.com/…"
# instagram = "https://www.instagram.com/…"

[horaires]
# Exemples : "8h-12h, 14h-18h" · "8h30-17h" · "fermé" · "sur rendez-vous"
lundi = "8h-12h, 14h-18h"
mardi = "8h-12h, 14h-18h"
mercredi = "8h-12h, 14h-18h"
jeudi = "8h-12h, 14h-18h"
vendredi = "8h-12h, 14h-18h"
samedi = "fermé"
dimanche = "fermé"

[zone]
villes = {villes}
{rayon}

# --- Services : un bloc [[services]] par service (12 au plus) -----------------
# icone (facultatif) : goutte, flamme, eclair, marteau, rouleau, carreau, toit,
# brique, feuille, cle, niveau, outil, maison, bouclier, devis, horloge, etoile
{blocs_services}
# --- Atouts : 3 à 6 raisons de choisir l'entreprise (uniquement des choses vraies) ---
{blocs_atouts}
# --- Réalisations : de vraies photos de chantiers du client --------------------
# Mettez les photos dans le dossier photos/ puis décommentez :
# [[realisations]]
# titre = "Rénovation d'une salle de bain"
# lieu = "Commune"
# description = "Ce qui a été fait, en une ou deux phrases."
# photo = "photos/chantier-1.jpg"

[mediateur]
# Obligatoire si l'entreprise travaille pour des particuliers (art. L616-1 Code de la consommation).
# Le client doit avoir adhéré à ce médiateur. Liste officielle : economie.gouv.fr/mediation-conso
# nom = "Nom du médiateur"
# adresse = "Adresse postale"
# site = "https://…"

[site]
domaine = {_q(domaine)}   # sans https://
theme = "ardoise"          # ardoise, brique, foret, ocean, prune, graphite
# couleur = "#1E3A5F"      # facultatif : couleur principale (assez foncée)
demo = "maquette"          # "maquette" tant que le client n'a pas validé, puis false
hebergeur = "cloudflare"   # ou "autre" avec hebergeur_nom, hebergeur_adresse, hebergeur_telephone
credit = true              # « Site réalisé par … » en bas de page
# credit_url = "https://…" # adresse de votre propre site
'''
