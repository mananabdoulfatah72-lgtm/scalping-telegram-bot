from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest
from conftest import RACINE, SIRET, fiche_production

from equerre.cli import main
from equerre.contrat import ContratImpossible, formater_siret, generer_contrat
from equerre.generateur import controler

JOUR = date(2026, 12, 22)
IDENTITE = (
    f'nom_complet = "Sam Vendeur"\nsiret = "{SIRET}"\nadresse = "2 rue du Test"\ncode_postal = "35000"\n'
    'ville = "Rennes"\ntelephone = "06 11 22 33 44"\nemail = "contact@vendeur.fr"\ndomaine = "vendeur.fr"\n'
)


@pytest.fixture
def projet(tmp_path: Path) -> Path:
    racine = tmp_path / "projet"
    (racine / "vente").mkdir(parents=True)
    shutil.copy(RACINE / "vente" / "offre.toml", racine / "vente" / "offre.toml")
    return racine


def lire(chemin: Path) -> str:
    return chemin.read_text(encoding="utf-8")


def test_modele_tant_que_l_identite_manque(client, projet):
    chemin, manques = generer_contrat(client, projet, JOUR)
    html = lire(chemin)
    assert chemin.name == "contrat-client.html"
    assert manques and "siret" in manques
    assert "NE PAS FAIRE SIGNER" in html
    assert "Plomberie Test" in html and formater_siret(SIRET) in html
    assert "plomberie-test.fr" in html and "06 12 34 56 78" in html
    assert "n° 20261222-client" in html


def test_document_complet_et_conditions(client, projet):
    (projet / "vente" / "identite.toml").write_text(IDENTITE, encoding="utf-8")
    chemin, manques = generer_contrat(client, projet, JOUR)
    html = lire(chemin)
    assert manques == []
    assert "NE PAS FAIRE SIGNER" not in html
    assert "Sam Vendeur, entrepreneur individuel (EI)" in html
    assert "39 € par mois" in html and "390 € par an" in html
    assert "5 × 39 € = 195 €" in html and "195 € sont remboursés" in html
    assert "indemnité forfaitaire de 40 €" in html and "L441-10" in html
    assert "TVA non applicable, art. 293 B du CGI" in html
    assert "L221-3" in html and "L221-10" in html and "huitième jour" in html
    assert "Formulaire de rétractation" in html and "(*) Rayez la mention inutile." in html
    assert "article 28 du RGPD" in html
    assert "[À COMPLÉTER]" not in html and "None" not in html


def test_tva_si_pas_de_franchise(client, projet):
    (projet / "vente" / "identite.toml").write_text(IDENTITE + "franchise_tva = false\n", encoding="utf-8")
    html = lire(generer_contrat(client, projet, JOUR)[0])
    assert "TVA non applicable" not in html and "hors taxes" in html


def test_champs_inconnus_en_pointilles(client, projet):
    texte = fiche_production(**{
        f'siret = "{SIRET}"': 'siret = "[À COMPLÉTER] 14 chiffres"',
        'domaine = "plomberie-test.fr"': 'domaine = ""',
    })
    (client / "site.toml").write_text(texte, encoding="utf-8")
    html = lire(generer_contrat(client, projet, JOUR)[0])
    assert html.count('class="vide"') >= 2
    assert "COMPLÉTER" not in html.replace("informations du prestataire à compléter", "")


def test_societe_capital_et_immatriculation(client, projet):
    texte = fiche_production(**{'statut = "EI"': 'statut = "SARL"\ncapital = "5000"\nimmatriculation = "RCS Rennes 123 456 789"'})
    (client / "site.toml").write_text(texte, encoding="utf-8")
    html = lire(generer_contrat(client, projet, JOUR)[0])
    assert "SARL, capital : 5000 €, immatriculation : RCS Rennes 123 456 789" in html


def test_fiche_absente(tmp_path, projet):
    with pytest.raises(ContratImpossible):
        generer_contrat(tmp_path / "inconnu", projet, JOUR)


def test_html_bien_forme_sans_ressource_externe(client, projet, tmp_path):
    chemin, _ = generer_contrat(client, projet, JOUR)
    controle = tmp_path / "controle"
    controle.mkdir()
    shutil.copy(chemin, controle / "contrat.html")
    assert controler(controle) == []


def test_commande_cli(client, capsys):
    main(["contrat", str(client), "--sans-navigateur"])
    assert (client / "contrat-client.html").is_file()
    assert "juriste" in capsys.readouterr().out
