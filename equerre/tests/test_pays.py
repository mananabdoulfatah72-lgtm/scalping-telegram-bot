"""Prospects hors de France (module pays et script Overture), sur des lieux imaginaires."""

from __future__ import annotations

import codecs
import csv
import importlib.util
from datetime import date
from pathlib import Path

from equerre.pays import (
    COLONNES,
    PAYS,
    lignes_prospects,
    localite,
    numero_international,
    pays_de,
)

DJIBOUTI = PAYS["djibouti"]
JOUR = date(2026, 12, 22)
SOURCE = "Overture Maps 2026-12-16.0"


def lieu(nom: str = "Restaurant Exemple", **champs) -> dict:
    """Un lieu au format Overture, imaginaire."""
    base = {
        "names": {"primary": nom},
        "confidence": 0.8,
        "websites": None,
        "socials": ["https://www.facebook.com/100000000000001"],
        "emails": ["contact@exemple.example"],
        "phones": ["+25321000001"],
        "addresses": [{"freeform": "Rue de l'Exemple", "locality": "جيبوتي", "country": "DJ"}],
        "operating_status": None,
        "basic_category": "restaurant",
        "taxonomy": {"primary": "restaurant", "hierarchy": ["food_and_drink", "restaurant"]},
        "brand": None,
    }
    base.update(champs)
    return base


def test_numeros_de_djibouti():
    assert pays_de("Djibouti") is DJIBOUTI and pays_de(" DJIBOUTI ") is DJIBOUTI and pays_de("France") is None
    for brut in ("+25321000001", "+253 21 00 00 01", "00253 21000001", "253-21-00-00-01", "21 00 00 01"):
        assert numero_international(brut, DJIBOUTI) == "+253 21 00 00 01", brut
    for faux in ("", "123", "+253855995", "01 23 45 67 89", "+33 1 23 45 67 89", "+2532100000123"):
        assert numero_international(faux, DJIBOUTI) == "", faux


def test_noms_de_villes_en_lettres_latines():
    assert localite("جيبوتي") == "Djibouti"
    assert localite("Dikhil دخيل") == "Dikhil" and localite("Djibouti جيبوتي") == "Djibouti"
    assert localite("`Arta") == "Arta" and localite(None) == "" and localite("مدينة") == ""


def test_seules_les_entreprises_privees_sans_site_sont_gardees():
    lieux = [
        lieu("Hôtel Exemple", basic_category="hotel", taxonomy={"hierarchy": ["lodging", "hotel"]}, confidence=0.9),
        lieu("Boutique Sans Numéro", basic_category="shopping", taxonomy={"hierarchy": ["shopping"]}, phones=None),
        lieu("Restaurant Exemple"),
        lieu("Restaurant  exemple"),  # doublon (même nom, même numéro)
        lieu("École Privée Exemple", basic_category="place_of_learning",
             taxonomy={"primary": "private_school", "hierarchy": ["education"]}, phones=["21000002"]),
        lieu("Lycée Public Exemple", basic_category="high_school", taxonomy={"hierarchy": ["education"]}),
        lieu("Oued Exemple", basic_category="river", taxonomy={"hierarchy": ["geographic_entities"]}),
        lieu("Ministère Exemple", basic_category="government_office", taxonomy={"hierarchy": ["community_and_government"]}),
        lieu("Banque Exemple", basic_category="bank_or_credit_union", taxonomy={"hierarchy": ["services_and_business"]}),
        lieu("Chaîne Exemple", brand={"names": {"primary": "Chaîne Exemple"}}),
        lieu("Avec Site Exemple", websites=["https://avec-site.example"]),
        lieu("Fermé Exemple", operating_status="permanently_closed"),
        lieu("Fantôme Exemple", confidence=0.05),
        lieu("Galley Camp Lemonnier"),
        lieu("Voisin Exemple", addresses=[{"locality": "Dewele", "country": "ET"}]),
    ]
    lignes, ecartes = lignes_prospects(lieux, DJIBOUTI, JOUR, SOURCE)
    # Avec numéro d'abord (par confiance), puis sans numéro.
    assert [li["entreprise"] for li in lignes] == [
        "Hôtel Exemple", "École Privée Exemple", "Restaurant Exemple", "Boutique Sans Numéro"
    ]
    assert ecartes == {
        "doublon": 1, "pas une entreprise privée": 4, "chaîne ou grande marque": 1, "a déjà un site": 1,
        "fermé": 1, "existence peu probable": 1, "nom absent ou lieu inaccessible": 1, "hors du pays": 1,
    }
    hotel = lignes[0]
    assert list(hotel) == list(COLONNES)
    assert hotel["metier"] == "Hôtel" and hotel["ville"] == "Djibouti" and hotel["pays"] == "Djibouti"
    assert hotel["telephone"] == "+253 21 00 00 01" and hotel["statut"] == "a_verifier"
    assert hotel["date_ajout"] == "22/12/2026" and hotel["source"] == SOURCE and hotel["siren"] == ""
    assert hotel["facebook"] == "https://www.facebook.com/100000000000001" and hotel["email"] == "contact@exemple.example"
    assert lignes[1]["metier"] == "École privée" and lignes[1]["telephone"] == "+253 21 00 00 02"


def test_une_page_facebook_n_est_pas_un_site():
    lignes, _ = lignes_prospects(
        [lieu("Salon Exemple", websites=["https://www.facebook.com/salon.exemple"], socials=None, phones=["+253855995"])],
        DJIBOUTI, JOUR, SOURCE,
    )
    assert len(lignes) == 1
    assert lignes[0]["facebook"] == "https://www.facebook.com/salon.exemple"
    assert lignes[0]["telephone"] == ""  # numéro incomplet dans les données : rien n'est inventé


def _script():
    chemin = Path(__file__).resolve().parents[1] / "outils" / "prospects_overture.py"
    spec = importlib.util.spec_from_file_location("prospects_overture", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ecriture_du_fichier_sans_ecraser_les_statuts(tmp_path):
    script = _script()
    chemin = tmp_path / "suivi" / "prospects-djibouti.csv"
    lignes, _ = lignes_prospects(
        [lieu("Hôtel Exemple", confidence=0.9), lieu("Café Exemple", phones=["21000003"])], DJIBOUTI, JOUR, SOURCE
    )
    assert script.ecrire(chemin, lignes) == 2
    brut = chemin.read_bytes()
    assert brut.startswith(codecs.BOM_UTF8) and b"\r\n" in brut
    # Un statut noté à la main est gardé ; une nouvelle extraction n'ajoute que les nouveaux.
    texte = chemin.read_text(encoding="utf-8-sig").replace(";a_verifier;", ";a_contacter;", 1)
    chemin.write_text(texte, encoding="utf-8-sig", newline="")
    encore, _ = lignes_prospects([lieu("Hôtel Exemple"), lieu("Garage Exemple", phones=["21000004"])], DJIBOUTI, JOUR, SOURCE)
    assert script.ecrire(chemin, encore) == 1
    with chemin.open(encoding="utf-8-sig", newline="") as f:
        lues = list(csv.DictReader(f, delimiter=";"))
    assert [li["entreprise"] for li in lues] == ["Hôtel Exemple", "Café Exemple", "Garage Exemple"]
    assert lues[0]["statut"] == "a_contacter" and not chemin.read_bytes()[3:].count(codecs.BOM_UTF8)


def test_lecture_par_morceaux(monkeypatch):
    script = _script()
    contenu = bytes(range(256)) * 4
    demandes: list[str] = []

    def telecharger(url: str, plage: str | None = None, essais: int = 4) -> bytes:
        debut, fin = map(int, plage.split("-"))
        demandes.append(plage)
        return contenu[debut : fin + 1]

    monkeypatch.setattr(script, "_telecharger", telecharger)
    f = script.FichierDistant("https://exemple.example/fichier.parquet", len(contenu))
    f.seek(-8, 2)
    assert f.read() == contenu[-8:] and f.tell() == len(contenu)
    f.seek(10)
    assert f.read(5) == contenu[10:15] and f.read(0) == b"" and demandes == ["1016-1023", "10-14"]
    assert f.octets_lus == 13
