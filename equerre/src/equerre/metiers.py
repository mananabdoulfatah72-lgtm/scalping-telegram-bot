"""Métiers pris en charge : libellé, type schema.org, icône et services types.

Les services types sont des points de départ neutres, à adapter avec le client.
Ils ne promettent ni délai ni prix.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Metier:
    cle: str
    libelle: str
    schema_type: str
    icone: str
    services_types: tuple[tuple[str, str], ...] = field(default=())


METIERS: dict[str, Metier] = {
    m.cle: m
    for m in (
        Metier(
            "plombier",
            "Plombier",
            "Plumber",
            "goutte",
            (
                ("Dépannage plomberie", "Fuites, canalisations bouchées, robinetterie : diagnostic et réparation."),
                ("Installation sanitaire", "Pose de lavabos, douches, baignoires, WC et meubles de salle de bain."),
                ("Chauffe-eau", "Remplacement et entretien de chauffe-eau électriques et thermodynamiques."),
                ("Rénovation de salle de bain", "De la dépose à la finition, une salle de bain refaite à neuf."),
            ),
        ),
        Metier(
            "chauffagiste",
            "Chauffagiste",
            "HVACBusiness",
            "flamme",
            (
                ("Entretien de chaudière", "Entretien annuel et attestation pour votre chaudière."),
                ("Installation de chauffage", "Chaudières, radiateurs, planchers chauffants."),
                ("Pompe à chaleur", "Étude, pose et mise en service de pompes à chaleur."),
                ("Dépannage chauffage", "Panne, perte de pression, radiateurs froids : diagnostic et réparation."),
            ),
        ),
        Metier(
            "electricien",
            "Électricien",
            "Electrician",
            "eclair",
            (
                ("Dépannage électrique", "Pannes, disjonctions, prises et éclairage : recherche et réparation."),
                ("Mise en conformité", "Mise aux normes du tableau électrique et des installations."),
                ("Rénovation électrique", "Refaire l'installation d'un logement, pièce par pièce ou en entier."),
                ("Bornes de recharge", "Installation de bornes de recharge pour véhicules électriques."),
            ),
        ),
        Metier(
            "menuisier",
            "Menuisier",
            "HomeAndConstructionBusiness",
            "marteau",
            (
                ("Menuiseries extérieures", "Fenêtres, portes d'entrée et volets, en bois, PVC ou aluminium."),
                ("Agencement intérieur", "Placards, dressings, bibliothèques et rangements sur mesure."),
                ("Escaliers", "Création et rénovation d'escaliers en bois."),
                ("Parquets et terrasses", "Pose de parquets et de terrasses en bois."),
            ),
        ),
        Metier(
            "peintre",
            "Peintre en bâtiment",
            "HousePainter",
            "rouleau",
            (
                ("Peinture intérieure", "Murs, plafonds et boiseries : préparation des supports et finitions."),
                ("Ravalement de façade", "Nettoyage, réparation et peinture des façades."),
                ("Revêtements muraux", "Pose de papiers peints, toiles de verre et enduits décoratifs."),
            ),
        ),
        Metier(
            "carreleur",
            "Carreleur",
            "HomeAndConstructionBusiness",
            "carreau",
            (
                ("Pose de carrelage", "Sols et murs, intérieur et extérieur, tous formats."),
                ("Faïence de salle de bain", "Habillage des murs de douche et de salle de bain."),
                ("Chape et ragréage", "Préparation des sols avant la pose."),
            ),
        ),
        Metier(
            "couvreur",
            "Couvreur",
            "RoofingContractor",
            "toit",
            (
                ("Réparation de toiture", "Recherche de fuites, tuiles et ardoises cassées, faîtage."),
                ("Rénovation de toiture", "Réfection complète de la couverture."),
                ("Zinguerie", "Gouttières, chéneaux et descentes d'eau pluviale."),
                ("Démoussage", "Nettoyage et traitement des toitures."),
            ),
        ),
        Metier(
            "charpentier",
            "Charpentier",
            "HomeAndConstructionBusiness",
            "toit",
            (
                ("Charpente traditionnelle", "Conception et pose de charpentes en bois, en construction neuve comme en rénovation."),
                ("Rénovation de charpente", "Diagnostic, renforcement et remplacement des pièces de bois abîmées."),
                ("Extensions à ossature bois", "Agrandissements, surélévations et constructions à ossature bois."),
                ("Carports et auvents", "Abris de voiture, auvents et préaux en bois sur mesure."),
            ),
        ),
        Metier(
            "macon",
            "Maçon",
            "GeneralContractor",
            "brique",
            (
                ("Maçonnerie générale", "Murs, ouvertures, dalles et fondations."),
                ("Extension de maison", "Agrandissements et annexes, du gros œuvre au hors d'eau."),
                ("Rénovation", "Reprises de maçonnerie et transformations intérieures."),
            ),
        ),
        Metier(
            "paysagiste",
            "Paysagiste",
            "HomeAndConstructionBusiness",
            "feuille",
            (
                ("Création de jardins", "Conception et aménagement de jardins et d'espaces verts."),
                ("Entretien de jardins", "Tonte, taille de haies, désherbage, ramassage des feuilles."),
                ("Aménagements extérieurs", "Allées, terrasses, clôtures et murets."),
            ),
        ),
        Metier(
            "serrurier",
            "Serrurier",
            "Locksmith",
            "cle",
            (
                ("Ouverture de porte", "Ouverture de portes claquées ou fermées à clé."),
                ("Changement de serrure", "Remplacement de serrures et de cylindres."),
                ("Portes blindées", "Pose et renforcement de portes."),
            ),
        ),
        Metier(
            "plaquiste",
            "Plaquiste",
            "HomeAndConstructionBusiness",
            "niveau",
            (
                ("Cloisons et doublages", "Création de cloisons et doublage des murs en plaques de plâtre."),
                ("Faux plafonds", "Plafonds suspendus et plafonds acoustiques."),
                ("Isolation intérieure", "Isolation des murs et des combles par l'intérieur."),
            ),
        ),
        Metier("autre", "Artisan", "LocalBusiness", "outil", ()),
    )
}


def metier(cle: str) -> Metier | None:
    return METIERS.get(cle)
