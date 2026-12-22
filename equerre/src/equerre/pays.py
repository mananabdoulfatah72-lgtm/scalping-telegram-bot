"""Prospects hors de France : règles par pays et conversion des lieux Overture Maps.

Overture Maps Foundation publie une base mondiale ouverte de lieux (licences CDLA-Permissive-2.0,
Apache-2.0 ou CC0 selon la source, usage commercial permis). À Djibouti, ces lieux viennent
surtout des pages Facebook des commerces.

Ce module ne télécharge rien : il transforme des lieux déjà lus en lignes au format de
suivi/prospects.csv, plus deux colonnes (pays, facebook). Le téléchargement est fait par
outils/prospects_overture.py. « Sans site » veut dire « aucun site indiqué dans les données » :
la vérification sur Google Maps (equerre tri) reste indispensable.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from .suivi import FICHIERS

COLONNES_EN_PLUS = ("pays", "facebook")
COLONNES = (*FICHIERS["prospects.csv"], *COLONNES_EN_PLUS)
CONFIANCE_MINIMALE = 0.2  # en dessous, le lieu a peu de chances d'exister encore


@dataclass(frozen=True)
class Pays:
    nom: str
    code: str  # code ISO à deux lettres, comme dans les adresses Overture
    indicatif: str
    chiffres: int  # longueur du numéro national
    cadre: tuple[float, float, float, float]  # longitude min, latitude min, longitude max, latitude max


PAYS = {
    "djibouti": Pays("Djibouti", "DJ", "253", 8, (41.70, 10.85, 43.50, 12.80)),
}


def pays_de(nom: str) -> Pays | None:
    return PAYS.get(nom.strip().lower())


def numero_international(texte: str, pays: Pays) -> str:
    """« +253 77 12 34 56 », ou « » si ce n'est pas un numéro de ce pays."""
    chiffres = re.sub(r"\D", "", texte)
    for prefixe in ("00" + pays.indicatif, pays.indicatif):
        if chiffres.startswith(prefixe) and len(chiffres) == len(prefixe) + pays.chiffres:
            chiffres = chiffres[len(prefixe) :]
            break
    if len(chiffres) != pays.chiffres:
        return ""
    return f"+{pays.indicatif} " + " ".join(chiffres[i : i + 2] for i in range(0, pays.chiffres, 2))


_ARABE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+")
_VILLES_EN_ARABE = {"جيبوتي": "Djibouti"}


def localite(brut: str | None) -> str:
    """Le nom de ville en lettres latines : « Dikhil دخيل » → « Dikhil », « جيبوتي » → « Djibouti »."""
    if not brut:
        return ""
    latin = re.sub(r"\s+", " ", _ARABE.sub(" ", brut).replace("`", "")).strip(" ,-")
    return latin or _VILLES_EN_ARABE.get(brut.strip(), "")


# Familles de la classification Overture qui regroupent des entreprises privées.
FAMILLES = {
    "food_and_drink", "shopping", "services_and_business", "lodging", "travel_and_transportation",
    "lifestyle_services", "health_care", "sports_and_recreation", "arts_and_entertainment", "education",
}
# Dans ces familles : souvent publics, ou des chaînes qui ont déjà leur site.
EXCLUES = {
    "bank_or_credit_union", "airport", "air_transport_facility_or_service", "gas_station", "hospital",
    "stadium_arena", "animal_attraction", "park", "sport_league",
}
ECOLES_PRIVEES = {"specialty_school", "private_school"}  # auto-écoles, langues, écoles privées ; les autres sont publiques
STATUTS_FERMES = {"permanently_closed", "temporarily_closed", "closed"}
NOMS_EXCLUS = ("lemonnier",)  # Camp Lemonnier : base militaire, commerces inaccessibles

METIERS = {
    "restaurant": "Restaurant", "fast_food_restaurant": "Restauration rapide", "coffee_shop": "Café",
    "cafe": "Café", "casual_eatery": "Snack", "bar": "Bar", "lounge": "Lounge", "food_truck_stand": "Food truck",
    "hotel": "Hôtel", "resort": "Hôtel-club", "lodging": "Hébergement", "campground": "Camping",
    "fashion_and_apparel_store": "Boutique de vêtements", "shopping": "Boutique", "auto_dealer": "Vente de voitures",
    "vehicle_dealer": "Vente de véhicules", "hardware_home_and_garden_store": "Quincaillerie, maison",
    "electronics_store": "Électronique", "personal_care_and_beauty_store": "Cosmétiques",
    "food_and_beverage_store": "Alimentation", "shopping_mall": "Centre commercial",
    "pharmacy_and_drug_store": "Pharmacie", "books_music_and_video_store": "Librairie",
    "arts_crafts_and_hobby_store": "Loisirs créatifs", "flowers_and_gifts_store": "Fleurs et cadeaux",
    "vehicle_parts_store": "Pièces auto", "real_estate_service": "Immobilier",
    "corporate_or_business_office": "Société", "professional_service": "Services aux entreprises",
    "financial_service": "Services financiers", "media_service": "Média, communication",
    "home_service": "Services à domicile", "building_or_construction_service": "BTP, construction",
    "rental_service": "Location", "b2b_transportation_and_storage_service": "Transport, logistique",
    "b2b_service": "Services aux entreprises", "event_or_party_service": "Événementiel",
    "manufacturer": "Fabricant", "family_service": "Services aux familles", "travel_service": "Agence de voyage",
    "automotive_service": "Garage, services auto", "vehicle_service": "Services auto",
    "sport_or_fitness_facility": "Sport, fitness", "gym": "Salle de sport", "sports_and_recreation": "Loisirs",
    "sport_or_recreation_club": "Club de sport", "swimming_pool": "Piscine", "health_care": "Santé",
    "diagnostics_imaging_or_lab_service": "Laboratoire, imagerie", "dental_clinic": "Dentiste",
    "pediatric_clinic": "Pédiatre", "personal_or_beauty_service": "Beauté, coiffure",
    "wellness_service": "Bien-être", "food_service": "Traiteur", "movie_theater": "Cinéma",
    "music_venue": "Salle de concert", "theatre_venue": "Théâtre", "nightlife_venue": "Vie nocturne",
    "casino": "Casino", "arts_and_entertainment": "Loisirs", "specialty_school": "École privée",
    "place_of_learning": "École privée", "printing_service": "Imprimerie", "sport_court": "Terrain de sport",
    "shipping_or_delivery_service": "Livraison, colis", "design_service": "Architecture, design",
    "warehouse_club_store": "Grossiste", "attorney_or_law_firm": "Avocat", "laundry_service": "Pressing, laverie",
}


def _texte(valeur: object) -> str:
    return str(valeur).strip() if valeur else ""


def _premier(valeurs: Iterable[str] | None, garder=lambda _: True) -> str:
    for v in valeurs or []:
        if v and garder(v):
            return v.strip()
    return ""


def _reseau_social(url: str) -> bool:
    return any(x in url.lower() for x in ("facebook.com", "fb.me", "fb.com", "instagram.com"))


def _raison_d_ecarter(lieu: dict, pays: Pays) -> str:
    adresse = (lieu.get("addresses") or [{}])[0] or {}
    if adresse.get("country") != pays.code:
        return "hors du pays"
    taxonomie = lieu.get("taxonomy") or {}
    famille = (taxonomie.get("hierarchy") or [""])[0]
    categorie = lieu.get("basic_category") or ""
    ecole_privee = categorie in ECOLES_PRIVEES or taxonomie.get("primary") in ECOLES_PRIVEES
    if famille not in FAMILLES or categorie in EXCLUES or (famille == "education" and not ecole_privee):
        return "pas une entreprise privée"
    brand = lieu.get("brand") or {}
    if brand.get("wikidata") or (brand.get("names") or {}).get("primary"):
        return "chaîne ou grande marque"
    if any(not _reseau_social(w) for w in lieu.get("websites") or [] if w):
        return "a déjà un site"
    if (lieu.get("operating_status") or "") in STATUTS_FERMES:
        return "fermé"
    if (lieu.get("confidence") or 0) < CONFIANCE_MINIMALE:
        return "existence peu probable"
    nom = _texte((lieu.get("names") or {}).get("primary"))
    if not nom or any(x in nom.lower() for x in NOMS_EXCLUS):
        return "nom absent ou lieu inaccessible"
    return ""


def ligne_prospect(lieu: dict, pays: Pays, jour: date, source: str) -> dict[str, str] | None:
    """La ligne de prospect d'un lieu Overture, ou None s'il ne fait pas un bon prospect."""
    return None if _raison_d_ecarter(lieu, pays) else _ligne(lieu, pays, jour, source)


def _ligne(lieu: dict, pays: Pays, jour: date, source: str) -> dict[str, str]:
    adresse = (lieu.get("addresses") or [{}])[0] or {}
    telephone = ""
    for brut in lieu.get("phones") or []:
        if telephone := numero_international(brut or "", pays):
            break
    ligne = dict.fromkeys(COLONNES, "")
    ligne.update(
        date_ajout=jour.strftime("%d/%m/%Y"),
        entreprise=_texte((lieu.get("names") or {}).get("primary")),
        metier=METIERS.get(lieu.get("basic_category") or "", ""),
        ville=localite(adresse.get("locality")),
        adresse=_texte(adresse.get("freeform")),
        source=source,
        telephone=telephone,
        email=_premier(lieu.get("emails"), lambda e: "@" in e),
        statut="a_verifier",
        pays=pays.nom,
        facebook=_premier([*(lieu.get("socials") or []), *(lieu.get("websites") or [])], _reseau_social),
    )
    return ligne


def _sans_accents(texte: str) -> str:
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()


def lignes_prospects(lieux: Iterable[dict], pays: Pays, jour: date, source: str) -> tuple[list[dict[str, str]], dict[str, int]]:
    """Les prospects (avec numéro d'abord, puis par confiance) et le nombre de lieux écartés par raison."""
    gardes: list[tuple[float, dict[str, str]]] = []
    ecartes: dict[str, int] = {}
    vus: set[tuple[str, str]] = set()
    for lieu in lieux:
        raison = _raison_d_ecarter(lieu, pays)
        if not raison:
            ligne = _ligne(lieu, pays, jour, source)
            cle = (re.sub(r"\W+", " ", ligne["entreprise"].lower()).strip(), ligne["telephone"])
            if cle in vus:
                raison = "doublon"
            else:
                vus.add(cle)
                gardes.append((lieu.get("confidence") or 0, ligne))
                continue
        ecartes[raison] = ecartes.get(raison, 0) + 1
    gardes.sort(key=lambda cl: (not cl[1]["telephone"], -cl[0], _sans_accents(cl[1]["entreprise"])))
    return [ligne for _, ligne in gardes], ecartes
