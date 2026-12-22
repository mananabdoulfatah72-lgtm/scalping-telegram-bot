from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest
from conftest import fiche_production
from PIL import Image

from equerre.generateur import MARQUE_SORTIE, SortieRefusee, controler, generer
from equerre.modele import lire

JOUR = date(2026, 12, 22)


def construire(client: Path, texte: str | None = None) -> Path:
    if texte is not None:
        (client / "site.toml").write_text(texte, encoding="utf-8")
    fiche, problemes = lire(client)
    assert fiche is not None, problemes
    generer(fiche, client / "site", JOUR)
    return client / "site"


def page(site: Path, nom: str) -> str:
    return (site / nom).read_text(encoding="utf-8")


def json_ld(html: str) -> dict:
    bloc = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert bloc
    return json.loads(bloc.group(1))


def test_pages_et_fichiers(client):
    site = construire(client)
    for nom in ("index.html", "services.html", "realisations.html", "contact.html",
                "mentions-legales.html", "confidentialite.html", "404.html",
                "sitemap.xml", "robots.txt", "_headers", "favicon.svg"):
        assert (site / nom).is_file(), nom
    assert len(list((site / "assets").glob("site-*.css"))) == 1
    assert controler(site) == []


def test_referencement(client):
    site = construire(client)
    accueil = page(site, "index.html")
    assert "<title>Plombier à Rennes | Plomberie Test</title>" in accueil
    assert '<link rel="canonical" href="https://plomberie-test.fr/">' in accueil
    assert 'name="robots"' not in accueil
    ld = json_ld(accueil)
    assert ld["@type"] == "Plumber"
    assert ld["telephone"] == "+33612345678"
    assert ld["address"]["postalCode"] == "35000"
    assert {"Monday", "Tuesday"} <= set(ld["openingHoursSpecification"][0]["dayOfWeek"])
    assert ld["sameAs"] == ["https://g.page/r/exemple"]
    plan = page(site, "sitemap.xml")
    assert "<loc>https://plomberie-test.fr/</loc>" in plan
    assert "<loc>https://plomberie-test.fr/contact</loc>" in plan  # Cloudflare : sans .html
    assert "404" not in plan
    assert "Sitemap: https://plomberie-test.fr/sitemap.xml" in page(site, "robots.txt")


def test_mentions_legales_et_confidentialite(client):
    site = construire(client)
    mentions = page(site, "mentions-legales.html")
    assert "Jean Test, entrepreneur individuel (EI)" in mentions
    assert "SIRET : 123 456 789 0123" in mentions
    assert "Cloudflare, Inc." in mentions and "101 Townsend St" in mentions
    assert "Médiateur Test" in mentions
    assert "Directeur de la publication" in mentions
    conf = page(site, "confidentialite.html")
    assert "CNIL" in conf and "3 ans" in conf
    assert "États-Unis" in conf


def test_aucune_ressource_tierce_ni_script(client):
    site = construire(client)
    for html_page in site.glob("*.html"):
        html = html_page.read_text(encoding="utf-8")
        assert not re.search(r'<(img|script|link|iframe)[^>]+(src|href)="https?://(?!plomberie-test\.fr)', html), html_page.name
        assert "<script>" not in html and "<script src" not in html
    entetes = page(site, "_headers")
    assert "default-src 'none'" in entetes and "form-action 'none'" in entetes


def test_photos_sans_gps_ni_metadonnees(client):
    site = construire(client)
    images = list((site / "img").glob("realisation-1-*.webp"))
    assert {int(p.stem.rsplit("-", 1)[1]) for p in images} == {480, 960, 1600}
    for p in images + list((site / "img").glob("partage-*.jpg")):
        with Image.open(p) as im:
            assert not im.getexif(), p.name
            assert "exif" not in im.info
    with Image.open(client / "photos" / "sdb.jpg") as source:
        assert source.getexif().get_ifd(0x8825)  # la source avait bien un GPS


def test_mode_maquette(client):
    site = construire(client, fiche_production(**{"demo = false": 'demo = "maquette"'}))
    accueil = page(site, "index.html")
    assert '<meta name="robots" content="noindex, nofollow">' in accueil
    assert "tel:" not in accueil and "mailto:" not in accueil
    assert "Maquette" in accueil
    assert page(site, "robots.txt") == "User-agent: *\nDisallow: /\n"
    assert "<url>" not in page(site, "sitemap.xml")


def test_texte_saisi_echappe(client):
    texte = fiche_production(**{'nom = "Plomberie Test"': 'nom = "Plomberie </script><b>Test"'})
    site = construire(client, texte)
    accueil = page(site, "index.html")
    assert "</script><b>" not in accueil
    assert json_ld(accueil)["name"] == "Plomberie </script><b>Test"


def test_formulaire_et_politique(client):
    texte = fiche_production(**{"demo = false": 'demo = false\nformulaire = "https://formulaire.example/f/abc"\nformulaire_prestataire = "Service Exemple (États-Unis)"'})
    site = construire(client, texte)
    assert 'action="https://formulaire.example/f/abc"' in page(site, "contact.html")
    assert "Service Exemple" in page(site, "confidentialite.html")
    assert "form-action https://formulaire.example" in page(site, "_headers")


def test_page_404_liens_depuis_la_racine(client):
    site = construire(client)
    html = page(site, "404.html")
    assert 'href="/index.html"' in html and 'href="/assets/site-' in html


def test_refuse_de_vider_un_dossier_etranger(client):
    fiche, _ = lire(client)
    autre = client / "autre"
    autre.mkdir()
    (autre / "important.txt").write_text("ne pas effacer", encoding="utf-8")
    with pytest.raises(SortieRefusee):
        generer(fiche, autre, JOUR)
    assert (autre / "important.txt").exists()


def test_regeneration_remplace_l_ancienne_sortie(client):
    site = construire(client)
    (site / "ancien.html").write_text("x", encoding="utf-8")
    construire(client)
    assert not (site / "ancien.html").exists()
    assert (site / MARQUE_SORTIE).exists()


def test_controle_detecte_un_lien_casse(tmp_path):
    (tmp_path / "index.html").write_text(
        "<!doctype html><html><head><title>t</title></head><body><h1>x</h1>"
        '<a href="absente.html">x</a><img src="https://tiers.example/a.png" alt=""></body></html>',
        encoding="utf-8",
    )
    defauts = controler(tmp_path)
    assert any("page absente" in d for d in defauts)
    assert any("ressource tierce" in d for d in defauts)
