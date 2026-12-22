from __future__ import annotations

from pathlib import Path

from conftest import RACINE, SIRET, fiche_production

from equerre.modele import lire, normaliser_telephone, siret_valide


def erreurs(problemes):
    return [p for p in problemes if p.niveau == "erreur"]


def ecrire(dossier: Path, texte: str) -> Path:
    (dossier / "site.toml").write_text(texte, encoding="utf-8")
    return dossier


def test_fiche_complete_valide(client):
    fiche, problemes = lire(client)
    assert fiche is not None, problemes
    assert not erreurs(problemes)
    assert fiche.telephone_affiche == "06 12 34 56 78"
    assert fiche.telephone_lien == "+33612345678"
    assert fiche.siret == SIRET
    assert fiche.metier.schema_type == "Plumber"
    assert fiche.realisations[0].photo.name == "sdb.jpg"


def test_demos_sans_erreur():
    dossiers = sorted(p.parent for p in (RACINE / "demos").glob("*/site.toml"))
    assert len(dossiers) == 3
    for d in dossiers:
        fiche, problemes = lire(d)
        assert fiche is not None, (d, erreurs(problemes))
        assert fiche.demo == "fictive"


def test_fichier_absent(tmp_path):
    fiche, problemes = lire(tmp_path)
    assert fiche is None and "introuvable" in problemes[0].message


def test_toml_mal_ecrit(tmp_path):
    fiche, problemes = lire(ecrire(tmp_path, '[entreprise]\nnom = "Sans fin\n'))
    assert fiche is None
    assert "guillemets" in problemes[0].message


def test_telephones():
    assert normaliser_telephone("06.12.34.56.78") == "0612345678"
    assert normaliser_telephone("+33 6 12 34 56 78") == "0612345678"
    assert normaliser_telephone("0033612345678") == "0612345678"
    assert normaliser_telephone("12345") is None
    assert normaliser_telephone("00 12 34 56 78") is None


def test_siret():
    assert siret_valide(SIRET)
    faux = SIRET[:-1] + str((int(SIRET[-1]) + 1) % 10)
    assert not siret_valide(faux)
    assert not siret_valide("123")
    # La Poste : le siège suit la clé de Luhn, les autres établissements la somme multiple de 5.
    assert siret_valide("35600000000048") and siret_valide("35600000000001")
    assert not siret_valide("35600000000002")


def test_texte_a_completer_bloque_en_production(client):
    ecrire(client, fiche_production(**{'slogan = "Dépannage et rénovation"': 'slogan = "[À COMPLÉTER] slogan"'}))
    fiche, problemes = lire(client)
    assert fiche is None
    assert any("À COMPLÉTER" in p.message for p in erreurs(problemes))


def test_texte_a_completer_toleré_en_maquette(client):
    texte = fiche_production(**{
        'slogan = "Dépannage et rénovation"': 'slogan = "[À COMPLÉTER] slogan"',
        "demo = false": 'demo = "maquette"',
    })
    fiche, problemes = lire(ecrire(client, texte))
    assert fiche is not None
    assert any(p.niveau == "attention" and "À COMPLÉTER" in p.message for p in problemes)


def test_mediateur_obligatoire_pour_les_particuliers(client):
    texte = fiche_production(**{
        'nom = "Médiateur Test"\n': "",
        'adresse = "1 place du Test, 75000 Paris"\n': "",
        'site = "https://mediateur.example"\n': "",
    })
    fiche, problemes = lire(ecrire(client, texte))
    assert fiche is None
    assert any(p.champ == "mediateur" for p in erreurs(problemes))
    texte_pro = texte.replace("clients_particuliers = true", "clients_particuliers = false")
    fiche, problemes = lire(ecrire(client, texte_pro))
    assert fiche is not None, erreurs(problemes)


def test_societe_exige_capital_et_immatriculation(client):
    fiche, problemes = lire(ecrire(client, fiche_production(**{'statut = "EI"': 'statut = "SARL"'})))
    assert fiche is None
    champs = {p.champ for p in erreurs(problemes)}
    assert {"entreprise.capital", "entreprise.immatriculation"} <= champs


def test_couleur_trop_claire_refusee(client):
    fiche, problemes = lire(ecrire(client, fiche_production(**{'theme = "ardoise"': 'theme = "ardoise"\ncouleur = "#FFE08A"'})))
    assert fiche is None
    assert any(p.champ == "site.couleur" for p in erreurs(problemes))


def test_domaine_avec_https_refuse(client):
    fiche, problemes = lire(ecrire(client, fiche_production(**{'domaine = "plomberie-test.fr"': 'domaine = "https://plomberie-test.fr"'})))
    assert fiche is None
    assert any(p.champ == "site.domaine" for p in erreurs(problemes))


def test_cle_inconnue_signalee(client):
    fiche, problemes = lire(ecrire(client, fiche_production(**{'ville = "Rennes"': 'ville = "Rennes"\nvile = "Rennes"'})))
    assert fiche is not None
    assert any("vile" in p.message for p in problemes)


def test_photo_hors_du_dossier_refusee(client):
    fiche, problemes = lire(ecrire(client, fiche_production(**{'photo = "photos/sdb.jpg"': 'photo = "../ailleurs.jpg"'})))
    assert fiche is None
    assert any("dossier du client" in p.message for p in erreurs(problemes))


def test_logo_svg_avec_script_refuse(client):
    (client / "photos" / "logo.svg").write_text('<svg><script>alert(1)</script></svg>', encoding="utf-8")
    fiche, problemes = lire(ecrire(client, fiche_production(**{'statut = "EI"': 'statut = "EI"\nlogo = "photos/logo.svg"'})))
    assert fiche is None
    assert any("code" in p.message for p in erreurs(problemes))


def test_formulaire_exige_le_prestataire(client):
    fiche, problemes = lire(ecrire(client, fiche_production(**{"demo = false": 'demo = false\nformulaire = "https://formulaire.example/f/abc"'})))
    assert fiche is None
    assert any(p.champ == "site.formulaire_prestataire" for p in erreurs(problemes))
