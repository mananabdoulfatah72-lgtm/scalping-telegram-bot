"""Page de vente de l'offre Site pour tous, avec les démonstrations intégrées."""

from __future__ import annotations

import re
import tomllib
from datetime import date
from pathlib import Path

from .generateur import (
    MARQUE_SORTIE,
    Rapport,
    SiteInvalide,
    controler,
    environnement,
    generer,
    preparer_sortie,
)
from .images import preparer
from .modele import MARQUEUR, lire, normaliser_telephone, siret_valide

CHAMPS_IDENTITE = ("nom_complet", "siret", "adresse", "code_postal", "ville", "telephone", "email", "domaine")
A_COMPLETER = "[À compléter]"
# Valeurs du fichier identite.exemple.toml : recopiées telles quelles, elles comptent comme absentes.
EXEMPLES_IDENTITE = {
    "nom_complet": "Prénom Nom",
    "siret": "12345678900000",
    "adresse": "Adresse professionnelle (ou de domiciliation)",
    "code_postal": "00000",
    "ville": "Ville",
    "telephone": "06 00 00 00 00",
    "email": "contact@votre-domaine.fr",
    "domaine": "votre-domaine.fr",
    "zone": "Ville et alentours (30 km)",
}

LOGO = (
    '<svg class="logo" viewBox="0 0 48 48" aria-hidden="true" focusable="false">'
    '<rect width="48" height="48" rx="11" fill="#1C2B39"/>'
    '<path d="M15 9v24h24" fill="none" stroke="#E3A72F" stroke-width="6.5" stroke-linejoin="miter"/>'
    '<path d="M15 15h4M15 21h4M15 27h4M21 33v-4M27 33v-4M33 33v-4" stroke="#FAF7F2" stroke-width="1.8" stroke-linecap="round"/>'
    "</svg>"
)
FAVICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">'
    '<rect width="48" height="48" rx="11" fill="#1C2B39"/>'
    '<path d="M15 9v24h24" fill="none" stroke="#E3A72F" stroke-width="6.5"/></svg>'
)


def lire_identite(dossier: Path) -> tuple[dict[str, str], list[str]]:
    """Identité de l'éditeur. Renvoie (valeurs, manques) ; un manque rend la page brouillon."""
    chemin = dossier / "identite.toml"
    donnees: dict = {}
    if chemin.is_file():
        donnees = tomllib.loads(chemin.read_text(encoding="utf-8"))
    valeurs: dict[str, str] = {}
    manques: list[str] = []
    for cle in CHAMPS_IDENTITE + ("zone",):
        v = str(donnees.get(cle, "")).strip()
        if not v or MARQUEUR.search(v) or v == EXEMPLES_IDENTITE.get(cle):
            if cle != "zone":
                manques.append(cle)
            v = A_COMPLETER
        valeurs[cle] = v
    if valeurs["siret"] != A_COMPLETER and not siret_valide(re.sub(r"\s", "", valeurs["siret"])):
        manques.append("siret (invalide)")
    tel = normaliser_telephone(valeurs["telephone"]) if valeurs["telephone"] != A_COMPLETER else None
    if valeurs["telephone"] != A_COMPLETER and tel is None:
        manques.append("telephone (invalide)")
    valeurs["telephone_lien"] = f"tel:+33{tel[1:]}" if tel else ""
    valeurs["telephone_affiche"] = " ".join(tel[i : i + 2] for i in range(0, 10, 2)) if tel else valeurs["telephone"]
    valeurs["statut"] = str(donnees.get("statut", "EI")).strip() or "EI"
    valeurs["franchise_tva"] = "oui" if donnees.get("franchise_tva", True) else ""
    return valeurs, manques


def generer_vente(dossier: Path, sortie: Path, aujourd_hui: date | None = None) -> tuple[Rapport, bool]:
    aujourd_hui = aujourd_hui or date.today()
    offre = tomllib.loads((dossier / "offre.toml").read_text(encoding="utf-8"))
    identite, manques = lire_identite(dossier)
    brouillon = bool(manques)
    preparer_sortie(sortie)

    apercu = None
    image = dossier / "images" / "apercu-mobile.webp"
    if image.is_file():
        apercu = preparer(image, sortie / "img", "apercu", largeurs=(320, 640))

    racine = dossier.parent
    exemples = []
    for ex in offre.get("exemples", []):
        fiche, _ = lire(racine / "demos" / ex["dossier"])
        if fiche is None:
            continue
        generer(fiche, sortie / "exemples" / ex["dossier"], aujourd_hui)
        exemples.append({**ex, "lien": f"exemples/{ex['dossier']}/index.html", "couleur": fiche.couleur_principale})

    env = environnement()
    css = env.get_template("vente/vente.css").render()
    (sortie / "assets" / "vente.css").write_text(css, encoding="utf-8")
    (sortie / "favicon.svg").write_text(FAVICON, encoding="utf-8")
    domaine = identite["domaine"] if identite["domaine"] != A_COMPLETER else ""
    contexte = {
        "offre": offre,
        "marque": offre["marque"],
        "id": identite,
        "manques": manques,
        "brouillon": brouillon,
        "logo": LOGO,
        "apercu": apercu,
        "exemples": exemples,
        "annee": aujourd_hui.year,
        "date_maj": aujourd_hui,
        "url": f"https://{domaine}/" if domaine else "",
    }
    from .contrat import (
        contexte_juridique,  # import tardif : contrat dépend de ce module
    )

    contexte.update(contexte_juridique(racine))
    contexte["prestation"] = "Création, hébergement et maintenance d'un site internet (bon de commande n° ……………)"
    pages = {
        "index.html": "vente/index.html",
        "mentions-legales.html": "vente/mentions-legales.html",
        "confidentialite.html": "vente/confidentialite.html",
        "cgv.html": "vente/cgv.html",
    }
    for fichier, gabarit in pages.items():
        html = env.get_template(gabarit).render(**contexte, fichier=fichier)
        (sortie / fichier).write_text(html, encoding="utf-8")
    robots = "User-agent: *\nDisallow: /\n" if brouillon or not domaine else (
        f"User-agent: *\nAllow: /\nDisallow: /exemples/\n\nSitemap: https://{domaine}/sitemap.xml\n"
    )
    (sortie / "robots.txt").write_text(robots, encoding="utf-8")
    if domaine and not brouillon:
        urls = "".join(
            f"  <url><loc>https://{domaine}/{'' if f == 'index.html' else f}</loc><lastmod>{aujourd_hui.isoformat()}</lastmod></url>\n"
            for f in pages
        )
        (sortie / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{urls}</urlset>\n",
            encoding="utf-8",
        )
    (sortie / "_headers").write_text(
        "/*\n"
        "  Content-Security-Policy: default-src 'none'; img-src 'self'; style-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'\n"
        "  X-Content-Type-Options: nosniff\n"
        "  X-Frame-Options: DENY\n"
        "  Referrer-Policy: strict-origin-when-cross-origin\n"
        "  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()\n",
        encoding="utf-8",
    )
    defauts = controler(sortie)
    if defauts:
        raise SiteInvalide("Contrôle de la page de vente :\n- " + "\n- ".join(defauts))
    fichiers = [p for p in sortie.rglob("*") if p.is_file() and p.name != MARQUE_SORTIE]
    rapport = Rapport(sortie, tuple(pages), len(fichiers), sum(p.stat().st_size for p in fichiers))
    return rapport, brouillon
