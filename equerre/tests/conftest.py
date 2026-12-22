from __future__ import annotations

import textwrap
from pathlib import Path

import pytest
from PIL import Image

RACINE = Path(__file__).resolve().parents[1]


def siret_valide_de(prefixe13: str) -> str:
    """Complète 13 chiffres par la clé de Luhn (SIRET synthétique pour les tests)."""
    for c in "0123456789":
        candidat = prefixe13 + c
        total = 0
        for i, ch in enumerate(reversed(candidat)):
            n = int(ch)
            if i % 2 == 1:
                n *= 2
                if n > 9:
                    n -= 9
            total += n
        if total % 10 == 0:
            return candidat
    raise AssertionError


SIRET = siret_valide_de("1234567890123")


def fiche_production(**remplacements: str) -> str:
    """Fiche complète d'une entreprise imaginaire, en mode production."""
    texte = textwrap.dedent(
        f'''
        [entreprise]
        nom = "Plomberie Test"
        metier = "plombier"
        slogan = "Dépannage et rénovation"
        presentation = """
        Premier paragraphe.

        Second paragraphe.
        """
        annee_creation = 2015
        statut = "EI"
        dirigeant = "Jean Test"
        siret = "{SIRET}"
        assurance_decennale = "Assureur, contrat 123"
        clients_particuliers = true

        [contact]
        telephone = "06 12 34 56 78"
        email = "contact@plomberie-test.fr"
        adresse = "1 rue du Test"
        code_postal = "35000"
        ville = "Rennes"
        lien_avis = "https://g.page/r/exemple"

        [horaires]
        lundi = "8h-12h, 14h-18h"
        mardi = "8h-12h, 14h-18h"
        samedi = "9h-12h"
        dimanche = "fermé"

        [zone]
        villes = ["Rennes", "Bruz"]
        rayon_km = 20

        [[services]]
        titre = "Dépannage"
        description = "Réparations."

        [[services]]
        titre = "Salle de bain"
        description = "Rénovation."

        [[atouts]]
        titre = "Devis clair"
        texte = "Prix annoncé."

        [[realisations]]
        titre = "Salle de bain"
        lieu = "Bruz"
        photo = "photos/sdb.jpg"

        [mediateur]
        nom = "Médiateur Test"
        adresse = "1 place du Test, 75000 Paris"
        site = "https://mediateur.example"

        [site]
        domaine = "plomberie-test.fr"
        theme = "ardoise"
        demo = false
        '''
    )
    for ancien, nouveau in remplacements.items():
        assert ancien in texte, ancien
        texte = texte.replace(ancien, nouveau)
    return texte


def photo_avec_gps(chemin: Path, taille: tuple[int, int] = (2000, 1500)) -> None:
    image = Image.new("RGB", taille, (120, 140, 160))
    exif = Image.Exif()
    exif[0x010F] = "Fabricant"  # Make
    exif[0x0112] = 1  # Orientation
    gps = exif.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = (48.0, 6.0, 30.0)
    gps[3] = "W"
    gps[4] = (1.0, 40.0, 0.0)
    image.save(chemin, "JPEG", exif=exif.tobytes(), quality=85)


@pytest.fixture
def client(tmp_path: Path) -> Path:
    dossier = tmp_path / "client"
    (dossier / "photos").mkdir(parents=True)
    photo_avec_gps(dossier / "photos" / "sdb.jpg")
    (dossier / "site.toml").write_text(fiche_production(), encoding="utf-8")
    return dossier
