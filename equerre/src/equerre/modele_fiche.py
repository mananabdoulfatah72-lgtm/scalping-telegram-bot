"""Fiche vierge commentée, créée par « equerre nouveau »."""

from __future__ import annotations

from .metiers import Metier

ENTETE = '''# =====================================================================
#  FICHE DU SITE — à remplir avec le client (enregistrer en UTF-8)
#  Les lignes qui commencent par # sont des explications : elles sont ignorées.
#  Gardez les guillemets autour des textes. Remplacez chaque [À COMPLÉTER].
#  Vérification : uv run equerre verifier <dossier>
# =====================================================================
'''


def _q(texte: str) -> str:
    return '"' + texte.replace("\\", "\\\\").replace('"', '\\"') + '"'


def fiche_vierge(m: Metier, domaine: str = "[À COMPLÉTER].fr") -> str:
    services = m.services_types or (("[À COMPLÉTER] premier service", "[À COMPLÉTER] description"),)
    blocs_services = "\n".join(
        f"[[services]]\ntitre = {_q(t)}\ndescription = {_q(d)}\n" for t, d in services
    )
    return f'''{ENTETE}
[entreprise]
nom = "[À COMPLÉTER] Nom de l'entreprise"
metier = "{m.cle}"
# metier_libelle = "Plombier chauffagiste"   # facultatif : remplace le libellé du métier
slogan = "[À COMPLÉTER] Une phrase courte, 90 caractères au plus"
presentation = """
[À COMPLÉTER] Présentez l'entreprise en 3 à 5 phrases : qui, depuis quand, quels clients, quelle façon de travailler.

Laissez une ligne vide pour commencer un nouveau paragraphe.
"""
# annee_creation = 2015
devis_gratuit = true
statut = "EI"            # EI, EURL, SARL, SAS, SASU, SA, SNC, SCOP ou autre
dirigeant = "[À COMPLÉTER] Prénom Nom"
siret = "[À COMPLÉTER]"  # 14 chiffres : annuaire-entreprises.data.gouv.fr
# immatriculation = "RCS Rennes 123 456 789"   # obligatoire pour une société
# capital = "5 000 €"                          # obligatoire pour une société
# tva_intracom = "FR00123456789"               # si l'entreprise en a un
# assurance_decennale = "Assureur, contrat n°…, couverture France métropolitaine"
# logo = "photos/logo.png"                     # PNG, JPG, WEBP ou SVG
clients_particuliers = true   # true : le médiateur de la consommation est obligatoire

[contact]
telephone = "[À COMPLÉTER]"
email = "[À COMPLÉTER]"
adresse = "[À COMPLÉTER] numéro et rue"
code_postal = "[À COMPLÉTER]"
ville = "[À COMPLÉTER]"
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
villes = ["[À COMPLÉTER] Ville principale", "Commune voisine"]
rayon_km = 25

# --- Services : un bloc [[services]] par service (12 au plus) -----------------
# icone (facultatif) : goutte, flamme, eclair, marteau, rouleau, carreau, toit,
# brique, feuille, cle, niveau, outil, maison, bouclier, devis, horloge, etoile
{blocs_services}
# --- Atouts : 3 à 6 raisons de choisir l'entreprise (uniquement des choses vraies) ---
[[atouts]]
titre = "Devis clair et gratuit"
texte = "Un prix détaillé avant le début des travaux."

[[atouts]]
titre = "Artisan local"
texte = "[À COMPLÉTER] Une phrase sur la proximité."

[[atouts]]
titre = "Chantier propre"
texte = "[À COMPLÉTER] Une phrase vraie sur la façon de travailler."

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
domaine = "{domaine}"   # sans https://
theme = "ardoise"          # ardoise, brique, foret, ocean, prune, graphite
# couleur = "#1E3A5F"      # facultatif : couleur principale (assez foncée)
demo = "maquette"          # "maquette" tant que le client n'a pas validé, puis false
hebergeur = "cloudflare"   # ou "autre" avec hebergeur_nom, hebergeur_adresse, hebergeur_telephone
credit = true              # « Site réalisé par … » en bas de page
# credit_url = "https://…" # adresse de votre propre site
'''
