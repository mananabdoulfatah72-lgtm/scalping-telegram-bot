"""Génération du site statique d'une fiche, puis contrôle automatique du résultat."""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote_plus, urlparse

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from .horaires import JOURS, specification
from .icones import sprite
from .images import ImagePrete, favicon_svg, preparer, preparer_logo, preparer_partage
from .modele import Fiche
from .themes import variables

GABARITS = Path(__file__).parent / "gabarits"
MARQUE_SORTIE = ".equerre-sortie"
VIDES = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "source", "track", "wbr",
}


class SortieRefusee(Exception):
    """Le dossier de sortie existe et n'a pas été créé par ce programme."""


class SiteInvalide(Exception):
    """Le contrôle automatique du site généré a trouvé un défaut."""


@dataclass(frozen=True)
class Page:
    cle: str
    fichier: str
    titre_nav: str
    titre: str
    description: str
    nav: bool = True
    plan: bool = True


@dataclass(frozen=True)
class Rapport:
    sortie: Path
    pages: tuple[str, ...]
    fichiers: int
    octets: int


def environnement() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(GABARITS)),
        autoescape=select_autoescape(["html", "xml"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["paragraphes"] = lambda texte: [p.strip() for p in texte.split("\n\n") if p.strip()]
    return env


def preparer_sortie(sortie: Path) -> None:
    if sortie.exists():
        if any(sortie.iterdir()) and not (sortie / MARQUE_SORTIE).exists():
            raise SortieRefusee(
                f"Le dossier {sortie} existe et n'a pas été créé par equerre : je ne le vide pas."
            )
        shutil.rmtree(sortie)
    (sortie / "img").mkdir(parents=True)
    (sortie / "assets").mkdir()
    (sortie / MARQUE_SORTIE).write_text("Dossier généré par equerre : il est vidé à chaque génération.\n", encoding="utf-8")


def minuscule_initiale(texte: str) -> str:
    return texte[:1].lower() + texte[1:]


def couper(texte: str, longueur: int) -> str:
    if len(texte) <= longueur:
        return texte
    coupe = texte[: longueur - 1].rsplit(" ", 1)[0].rstrip(",;:")
    return coupe + "…"


def initiales(nom: str) -> str:
    mots = [m for m in nom.replace("&", " ").replace("-", " ").split() if m[:1].isalnum()]
    ignorer = {"de", "du", "des", "la", "le", "les", "et", "l'", "d'"}
    utiles = [m for m in mots if m.lower() not in ignorer] or mots
    return "".join(m[0] for m in utiles[:2]).upper() or "?"


def pages_du_site(f: Fiche) -> list[Page]:
    metier = minuscule_initiale(f.metier_libelle)
    services = ", ".join(minuscule_initiale(s.titre) for s in f.services[:3])
    description = f"{f.nom}, {metier} à {f.ville} et alentours : {services}."
    if f.devis_gratuit:
        description += " Devis gratuit."
    description += f" Tél. {f.telephone_affiche}"
    pages = [
        Page("accueil", "index.html", "Accueil", f"{f.metier_libelle} à {f.ville} | {f.nom}", couper(description, 158)),
        Page(
            "services",
            "services.html",
            "Services",
            f"Services de {metier} à {f.ville} | {f.nom}",
            couper(f"Les services de {f.nom}, {metier} à {f.ville} : {services}.", 158),
        ),
    ]
    if f.realisations:
        pages.append(
            Page(
                "realisations",
                "realisations.html",
                "Réalisations",
                f"Réalisations | {f.nom}, {metier} à {f.ville}",
                couper(f"Quelques chantiers réalisés par {f.nom}, {metier} à {f.ville} et alentours.", 158),
            )
        )
    pages += [
        Page(
            "contact",
            "contact.html",
            "Contact",
            f"Contact et devis | {f.nom}, {metier} à {f.ville}",
            couper(f"Contactez {f.nom}, {metier} à {f.ville} : téléphone {f.telephone_affiche}, adresse et horaires.", 158),
        ),
        Page("mentions", "mentions-legales.html", "Mentions légales", f"Mentions légales | {f.nom}", f"Mentions légales du site de {f.nom}.", nav=False),
        Page(
            "confidentialite",
            "confidentialite.html",
            "Confidentialité",
            f"Politique de confidentialité | {f.nom}",
            f"Comment {f.nom} traite vos données personnelles.",
            nav=False,
        ),
        Page("introuvable", "404.html", "Page introuvable", f"Page introuvable | {f.nom}", "Cette page n'existe pas.", nav=False, plan=False),
    ]
    return pages


def canonique(f: Fiche, fichier: str) -> str:
    if fichier == "index.html":
        return f.url
    # Cloudflare Pages sert les pages sans l'extension .html (il redirige vers cette forme)
    if f.hebergeur_cle == "cloudflare":
        return f.url + fichier.removesuffix(".html")
    return f.url + fichier


def json_ld(f: Fiche, logo: ImagePrete | None, partage: str | None) -> str:
    donnees: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": f.metier.schema_type,
        "@id": f.url + "#entreprise",
        "name": f.nom,
        "url": f.url,
        "telephone": f.telephone_lien,
        "email": f.email,
        "address": {
            "@type": "PostalAddress",
            "streetAddress": f.adresse,
            "postalCode": f.code_postal,
            "addressLocality": f.ville,
            "addressCountry": "FR",
        },
        "areaServed": [{"@type": "City", "name": v} for v in f.zone_villes],
    }
    if f.slogan:
        donnees["description"] = f.slogan
    spec = specification(f.horaires)
    if spec:
        donnees["openingHoursSpecification"] = spec
    liens = [*f.reseaux.values()] + ([f.lien_avis] if f.lien_avis else [])
    if liens:
        donnees["sameAs"] = liens
    if logo:
        donnees["logo"] = f.url + logo.versions[0][0]
    if partage:
        donnees["image"] = f.url + partage
    if f.annee_creation:
        donnees["foundingDate"] = str(f.annee_creation)
    texte = json.dumps(donnees, ensure_ascii=False, indent=1)
    # Empêche toute sortie du bloc <script> par un texte saisi
    return texte.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def entetes_http(f: Fiche) -> str:
    action = "'none'"
    if f.formulaire:
        u = urlparse(f.formulaire)
        action = f"{u.scheme}://{u.netloc}"
    csp = (
        "default-src 'none'; img-src 'self'; style-src 'self'; "
        f"form-action {action}; base-uri 'none'; frame-ancestors 'none'"
    )
    return (
        "/*\n"
        f"  Content-Security-Policy: {csp}\n"
        "  X-Content-Type-Options: nosniff\n"
        "  X-Frame-Options: DENY\n"
        "  Referrer-Policy: strict-origin-when-cross-origin\n"
        "  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()\n"
        "/assets/*\n"
        "  Cache-Control: public, max-age=31536000, immutable\n"
        "/img/*\n"
        "  Cache-Control: public, max-age=31536000, immutable\n"
    )


def generer(f: Fiche, sortie: Path, aujourd_hui: date | None = None) -> Rapport:
    aujourd_hui = aujourd_hui or date.today()
    sortie = Path(sortie)
    preparer_sortie(sortie)
    dossier_img = sortie / "img"

    logo = preparer_logo(f.logo, dossier_img) if f.logo else None
    photos: list[ImagePrete | None] = []
    for i, r in enumerate(f.realisations, 1):
        photos.append(preparer(r.photo, dossier_img, f"realisation-{i}") if r.photo else None)
    premiere = next((r.photo for r in f.realisations if r.photo), None)
    partage = preparer_partage(premiere, dossier_img) if premiere else None

    couleurs = variables(f.couleur_principale, f.couleur_accent)
    env = environnement()
    css = env.get_template("site/site.css").render(couleurs=couleurs)
    nom_css = f"assets/site-{hashlib.sha256(css.encode()).hexdigest()[:10]}.css"
    (sortie / nom_css).write_text(css, encoding="utf-8")
    ini = initiales(f.nom)
    (sortie / "favicon.svg").write_text(favicon_svg(ini, couleurs["c"], couleurs["c-texte"]), encoding="utf-8")

    pages = pages_du_site(f)
    badges = []
    if f.devis_gratuit:
        badges.append("Devis gratuit")
    if f.assurance:
        badges.append("Assurance décennale")
    if f.annee_creation:
        badges.append(f"Depuis {f.annee_creation}")
    if f.urgence:
        badges.append(f.urgence)


    contexte = {
        "f": f,
        "pages": pages,
        "pages_nav": [p for p in pages if p.nav],
        "couleurs": couleurs,
        "css": nom_css,
        "sprite": sprite(),  # toutes les icônes : environ 3 Ko, aucune ne peut manquer
        "demo": f.demo,
        "lien_tel": None if f.demo else f"tel:{f.telephone_lien}",
        "lien_mail": None if f.demo else f"mailto:{f.email}",
        "lien_carte": None
        if f.demo
        else "https://www.openstreetmap.org/search?query=" + quote_plus(f"{f.adresse}, {f.code_postal} {f.ville}"),
        "tel": f.telephone_affiche,
        "initiales": ini,
        "logo": logo,
        "photos": photos,
        "image_partage": partage,
        "badges": badges[:4],
        "jours": [(j, f.horaires.get(j, "")) for j in JOURS],
        "json_ld": json_ld(f, logo, partage),
        "annee": aujourd_hui.year,
        "date_maj": aujourd_hui,
        "canonique": lambda fichier: canonique(f, fichier),
        "metier_min": minuscule_initiale(f.metier_libelle),
    }

    gabarits = {
        "accueil": "index.html",
        "services": "services.html",
        "realisations": "realisations.html",
        "contact": "contact.html",
        "mentions": "mentions-legales.html",
        "confidentialite": "confidentialite.html",
        "introuvable": "404.html",
    }
    for page in pages:
        # La page 404 peut être servie à n'importe quelle adresse : liens depuis la racine
        prefixe = "/" if page.cle == "introuvable" else ""
        html = env.get_template(f"site/{gabarits[page.cle]}").render(**contexte, page=page, prefixe=prefixe)
        (sortie / page.fichier).write_text(html, encoding="utf-8")

    if f.demo:
        robots = "User-agent: *\nDisallow: /\n"
    else:
        robots = f"User-agent: *\nAllow: /\n\nSitemap: {f.url}sitemap.xml\n"
    (sortie / "robots.txt").write_text(robots, encoding="utf-8")
    urls = "".join(
        f"  <url><loc>{canonique(f, p.fichier)}</loc><lastmod>{aujourd_hui.isoformat()}</lastmod></url>\n"
        for p in pages
        if p.plan and not f.demo
    )
    (sortie / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n",
        encoding="utf-8",
    )
    (sortie / "_headers").write_text(entetes_http(f), encoding="utf-8")

    defauts = controler(sortie)
    if defauts:
        raise SiteInvalide("Contrôle du site généré :\n- " + "\n- ".join(defauts))

    fichiers = [p for p in sortie.rglob("*") if p.is_file() and p.name != MARQUE_SORTIE]
    return Rapport(
        sortie=sortie,
        pages=tuple(p.fichier for p in pages),
        fichiers=len(fichiers),
        octets=sum(p.stat().st_size for p in fichiers),
    )


class _Analyse(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pile: list[str] = []
        self.defauts: list[str] = []
        self.liens: list[str] = []
        self.ressources: list[str] = []
        self.ids: set[str] = set()
        self.titre = 0
        self.h1 = 0
        self.images_sans_alt = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"] or "")
        if tag == "title":
            self.titre += 1
        if tag == "h1":
            self.h1 += 1
        if tag == "img" and a.get("alt") is None:
            self.images_sans_alt += 1
        if tag == "a" and a.get("href"):
            self.liens.append(a["href"] or "")
        for cle in ("src", "srcset"):
            if a.get(cle) and tag in ("img", "script", "iframe", "source", "video", "audio", "embed"):
                for morceau in (a[cle] or "").split(","):
                    self.ressources.append(morceau.strip().split(" ")[0])
        rels = set((a.get("rel") or "").lower().split())
        if tag == "link" and a.get("href") and rels & {"stylesheet", "icon", "preload", "modulepreload", "manifest", "apple-touch-icon", "prefetch"}:
            self.ressources.append(a["href"] or "")
        if tag in ("iframe", "object", "embed"):
            self.defauts.append(f"balise <{tag}> interdite (contenu tiers)")
        if tag == "script" and (a.get("type") != "application/ld+json"):
            self.defauts.append("script interdit (le site fonctionne sans JavaScript)")
        if tag not in VIDES:
            self.pile.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in VIDES:
            self.handle_starttag(tag, attrs)
            return
        # <use .../> ou <path .../> dans le SVG : élément ouvert puis fermé
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in VIDES:
            return
        if not self.pile or self.pile[-1] != tag:
            attendu = self.pile[-1] if self.pile else "rien"
            self.defauts.append(f"balise fermante </{tag}> inattendue (attendu : </{attendu}>)")
            if tag in self.pile:
                while self.pile and self.pile.pop() != tag:
                    pass
            return
        self.pile.pop()


def _externe(url: str) -> bool:
    return url.startswith(("http://", "https://", "//"))


def controler(sortie: Path) -> list[str]:
    """Contrôle : HTML bien formé, liens internes valides, aucune ressource tierce chargée."""
    defauts: list[str] = []
    analyses: dict[str, _Analyse] = {}
    for page in sorted(sortie.glob("*.html")):
        analyse = _Analyse()
        analyse.feed(page.read_text(encoding="utf-8"))
        analyse.close()
        analyses[page.name] = analyse
        for d in analyse.defauts:
            defauts.append(f"{page.name} : {d}")
        if analyse.pile:
            defauts.append(f"{page.name} : balises non fermées {analyse.pile}")
        if analyse.titre != 1:
            defauts.append(f"{page.name} : il faut exactement un <title>")
        if analyse.h1 != 1:
            defauts.append(f"{page.name} : il faut exactement un <h1> ({analyse.h1} trouvés)")
        if analyse.images_sans_alt:
            defauts.append(f"{page.name} : {analyse.images_sans_alt} image(s) sans texte alternatif")
        for r in analyse.ressources:
            if _externe(r):
                defauts.append(f"{page.name} : ressource tierce chargée ({r})")
            elif r and not r.startswith("data:") and not (sortie / r.split("#")[0].split("?")[0].lstrip("/")).is_file():
                defauts.append(f"{page.name} : fichier manquant ({r})")
    for nom, analyse in analyses.items():
        for lien in analyse.liens:
            if _externe(lien) or lien.startswith(("tel:", "mailto:")):
                continue
            cible, _, ancre = lien.partition("#")
            fichier = cible.lstrip("/") or nom
            if fichier not in analyses:
                if not (sortie / fichier).is_file():
                    defauts.append(f"{nom} : lien vers une page absente ({lien})")
            elif ancre and ancre not in analyses[fichier].ids:
                defauts.append(f"{nom} : ancre absente ({lien})")
    return defauts
