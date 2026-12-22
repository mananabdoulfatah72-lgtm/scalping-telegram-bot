"""Commande « equerre maquette » : entreprises et prospects imaginaires uniquement."""

from __future__ import annotations

import io
import json
import tomllib
import urllib.parse
from datetime import date
from pathlib import Path

import pytest
from conftest import RACINE, siret_valide_de

import equerre.cli as cli
import equerre.maquette as mod
from equerre.cli import main
from equerre.generateur import generer
from equerre.maquette import (
    EMAIL_PROVISOIRE,
    ErreurMaquette,
    a_la_ville,
    chercher_prospect,
    ecrire,
    fiche_annuaire,
    lien_google_maps,
    nom_de_dossier,
    preparer,
    statut_de,
)
from equerre.metiers import METIERS
from equerre.modele import de_la_ville, lire
from equerre.modele_fiche import fiche_vierge

JOUR = date(2026, 12, 22)
SIRET_EI = siret_valide_de("1000000010001")
SIRET_SARL = siret_valide_de("1000000020001")
ENTETE = "date_ajout;entreprise;metier;ville;adresse;siren;telephone;email;statut;notes"


def entreprise(siren: str = "100000001", **extra) -> dict:
    """Une entreprise imaginaire au format de l'annuaire (entrepreneur individuel par défaut)."""
    r = {
        "siren": siren,
        "nom_complet": "DOMINIQUE EXEMPLE",
        "nom_raison_sociale": None,
        "nature_juridique": "1000",
        "activite_principale": "43.22A",
        "activite_principale_naf25": "43.22G",
        "etat_administratif": "A",
        "statut_diffusion": "O",
        "opposition_diffusion_commerciale": False,
        "date_creation": "2015-03-01",
        "complements": {"est_entrepreneur_individuel": True},
        "dirigeants": [],
        "siege": {
            "siret": SIRET_EI,
            "adresse": "1 RUE DE L'EXEMPLE 35000 RENNES",
            "code_postal": "35000",
            "libelle_commune": "RENNES",
            "liste_enseignes": ["PLOMBERIE DE L'EXEMPLE"],
            "liste_rge": None,
        },
    }
    siege = extra.pop("siege", {})
    r.update(extra)
    r["siege"].update(siege)
    return r


def societe() -> dict:
    return entreprise(
        "100000002",
        nom_complet="EXEMPLE RENOVATION SARL",
        nom_raison_sociale="EXEMPLE RENOVATION SARL",
        nature_juridique="5499",
        activite_principale="43.21A",
        activite_principale_naf25="43.21G",
        date_creation="2009-06-15",
        complements={"est_entrepreneur_individuel": False},
        dirigeants=[
            {"type_dirigeant": "personne morale", "denomination": "HOLDING EXEMPLE", "qualite": "Associé"},
            {"type_dirigeant": "personne physique", "nom": "[PROTÉGÉ]", "prenoms": "[PROTÉGÉ]", "qualite": "Gérant"},
            {"type_dirigeant": "personne physique", "nom": "EXEMPLE", "prenoms": "CAMILLE MARIE", "qualite": "Gérant"},
        ],
        siege={
            "siret": SIRET_SARL,
            "adresse": "ZA DE L'EXEMPLE 12 B RUE DES ARTISANS 35200 RENNES",
            "code_postal": "35200",
            "liste_enseignes": [],
            "nom_commercial": None,
        },
    )


def fichier(tmp_path: Path, *lignes: str) -> Path:
    chemin = tmp_path / "prospects.csv"
    chemin.write_text("\ufeff" + "\r\n".join((ENTETE, *lignes)) + "\r\n", encoding="utf-8")
    return chemin


LIGNE_EI = "22/12/2026;Plomberie de l'Exemple (Dominique Exemple);Plombier;Rennes;1 RUE DE L'EXEMPLE 35000 RENNES;100000001;01 23 45 67 89;;a_contacter;"
LIGNE_SARL = "22/12/2026;Exemple Renovation SARL;Électricien;Rennes;;100 000 002;;contact@exemple-renovation.example;interesse;"
LIGNE_AUBEPINE = "22/12/2026;Menuiserie Aubépine;Menuisier;Lyon;;100000003;;;a_verifier;"
LIGNE_SANS_SIREN = "22/12/2026;Atelier Sansnumero;Peintre;Rennes;;;;;a_verifier;"


# --- Recherche du prospect ------------------------------------------------------


def test_chercher_par_siren_siret_et_nom(tmp_path):
    chemin = fichier(tmp_path, LIGNE_EI, LIGNE_SARL, LIGNE_AUBEPINE, LIGNE_SANS_SIREN)
    avant = chemin.read_bytes()
    siren, ligne = chercher_prospect(chemin, "100 000 001")
    assert siren == "100000001" and ligne["telephone"] == "01 23 45 67 89"
    assert chercher_prospect(chemin, "10000000200015")[0] == "100000002"  # un SIRET suffit
    assert chercher_prospect(chemin, "100000002")[1]["metier"] == "Électricien"  # « 100 000 002 » dans le fichier
    assert chercher_prospect(chemin, "100000009") == ("100000009", None)  # absent du fichier : l'annuaire suffira
    assert chercher_prospect(chemin, "aubepine lyon")[0] == "100000003"  # sans accents ni majuscules
    with pytest.raises(ErreurMaquette, match="2 prospects correspondent"):
        chercher_prospect(chemin, "exemple")
    with pytest.raises(ErreurMaquette, match="aucun prospect"):
        chercher_prospect(chemin, "introuvable")
    with pytest.raises(ErreurMaquette, match="sans numéro SIREN"):
        chercher_prospect(chemin, "sansnumero")
    with pytest.raises(ErreurMaquette, match="SIREN"):
        chercher_prospect(chemin, " - ")
    with pytest.raises(ErreurMaquette, match="absent ou vide"):
        chercher_prospect(tmp_path / "rien.csv", "exemple")
    assert chemin.read_bytes() == avant  # le fichier n'est jamais modifié


def test_fiche_annuaire_une_requete(tmp_path):
    urls: list[str] = []

    def ouvrir(requete, timeout=30):
        urls.append(requete.full_url)
        corps = {"results": [entreprise("100000005"), entreprise("100000001")], "total_results": 2}
        return io.BytesIO(json.dumps(corps).encode("utf-8"))

    assert fiche_annuaire("100000001", ouvrir=ouvrir)["siren"] == "100000001"
    assert urllib.parse.parse_qs(urllib.parse.urlparse(urls[0]).query)["q"] == ["100000001"]
    with pytest.raises(ErreurMaquette, match="introuvable"):
        fiche_annuaire("100000009", ouvrir=ouvrir)


# --- Préparation -----------------------------------------------------------------


def test_petits_outils():
    assert a_la_ville("Lyon") == "à Lyon" and a_la_ville("Le Mans") == "au Mans"
    assert a_la_ville("Les Sables-d'Olonne") == "aux Sables-d'Olonne" and a_la_ville("La Rochelle") == "à La Rochelle"
    assert nom_de_dossier("Plomberie de l'Exemple") == "plomberie-de-l-exemple"
    assert nom_de_dossier("Électricité Œuvre & Fils") == "electricite-oeuvre-fils"
    assert nom_de_dossier("!!!") == "maquette"
    assert [de_la_ville(v) for v in ("Lyon", "Le Mans", "Les Sables-d'Olonne", "Angers", "Évreux")] == [
        "de Lyon", "du Mans", "des Sables-d'Olonne", "d'Angers", "d'Évreux"
    ]
    assert [statut_de(n) for n in ("1000", "5498", "5499", "5485", "5710", "5720", "5785", "5599", "5202", "5458", "3120", None)] == [
        "EI", "EURL", "SARL", "SARL", "SAS", "SASU", "SAS", "SA", "SNC", "SCOP", "AUTRE", "AUTRE"
    ]


def test_preparer_entrepreneur_individuel():
    ligne = dict(zip(ENTETE.split(";"), LIGNE_EI.split(";"), strict=True))
    prep = preparer(entreprise(), ligne, aujourd_hui=JOUR)
    f = prep.remplissage
    assert prep.metier.cle == "plombier" and prep.dossier == "plomberie-de-l-exemple"
    assert f.nom == "Plomberie de l'Exemple" and f.statut == "EI" and f.dirigeant == "Dominique Exemple"
    assert f.siret == f"{SIRET_EI[:3]} {SIRET_EI[3:6]} {SIRET_EI[6:9]} {SIRET_EI[9:]}"
    assert (f.adresse, f.code_postal, f.ville) == ("1 Rue de l'Exemple", "35000", "Rennes")
    assert f.annee_creation == 2015 and f.telephone == "01 23 45 67 89"
    assert f.slogan == "Dépannage plomberie, installation sanitaire et chauffe-eau"  # pas « Plombier à Rennes » : c'est déjà le titre
    assert f.presentation.startswith("Plomberie de l'Exemple, entreprise de plomberie créée en 2015, est installée à Rennes.")
    assert f.villes == ("Rennes",) and f.rayon_km is None and f.domaine == "plomberie-de-l-exemple.fr"
    assert [t for t, _ in f.atouts] == ["Devis clair et gratuit", "Artisan local"]  # rien d'invérifiable en plus
    assert f.email == EMAIL_PROVISOIRE and any("E-mail inconnu" in a for a in prep.alertes)
    assert f.immatriculation == "" and f.capital == ""
    assert any("NON réservé" in r for r in f.remarques) and any("MAQUETTE préparée le 22/12/2026" in r for r in f.remarques)


def test_preparer_societe():
    ligne = dict(zip(ENTETE.split(";"), LIGNE_SARL.split(";"), strict=True))
    prep = preparer(societe(), ligne, telephone="01.23.45.67.80", aujourd_hui=JOUR)
    f = prep.remplissage
    assert prep.metier.cle == "electricien" and f.nom == "Exemple Renovation"  # forme juridique retirée
    assert f.statut == "SARL" and f.dirigeant == "Camille Exemple"  # dirigeant protégé et personne morale ignorés
    assert f.immatriculation == "RCS [À COMPLÉTER] 100 000 002" and f.capital == "[À COMPLÉTER] €"
    assert f.adresse == "ZA de l'Exemple 12 B Rue des Artisans" and f.code_postal == "35200"
    assert f.telephone == "01 23 45 67 80" and f.email == "contact@exemple-renovation.example"
    assert f.presentation.startswith("Exemple Renovation, entreprise d'électricité créée en 2009")
    assert any("greffe" in a for a in prep.alertes)


def test_metier_telephone_et_refus():
    with pytest.raises(ErreurMaquette, match="il me faut le numéro"):
        preparer(entreprise(), None, aujourd_hui=JOUR)  # le numéro n'est jamais inventé
    with pytest.raises(ErreurMaquette, match="numéro invalide"):
        preparer(entreprise(), None, telephone="02 xx xx xx xx", aujourd_hui=JOUR)
    with pytest.raises(ErreurMaquette, match="il me faut le numéro"):
        preparer(entreprise(), {"telephone": "à demander"}, aujourd_hui=JOUR)
    with pytest.raises(ErreurMaquette, match="adresse e-mail invalide"):
        preparer(entreprise(), None, telephone="0123456789", email="pas-une-adresse", aujourd_hui=JOUR)
    with pytest.raises(ErreurMaquette, match="cessée"):
        preparer(entreprise(etat_administratif="C"), None, telephone="0123456789", aujourd_hui=JOUR)
    charpente = entreprise(activite_principale="43.91A", activite_principale_naf25="43.41G")
    assert preparer(charpente, None, telephone="0123456789", aujourd_hui=JOUR).metier.cle == "charpentier"
    assert preparer(entreprise(), {"metier": "Électricien"}, telephone="0123456789").metier.cle == "electricien"
    assert preparer(entreprise(), None, metier="couvreur", telephone="0123456789").metier.cle == "couvreur"
    with pytest.raises(ErreurMaquette, match="métier non reconnu"):
        preparer(entreprise(activite_principale="47.11A", activite_principale_naf25=None), None, telephone="0123456789")
    with pytest.raises(ErreurMaquette, match="métier inconnu"):
        preparer(entreprise(), None, metier="astronaute", telephone="0123456789")


def test_telephone_demande_au_clavier():
    def clavier(*reponses: str | None):
        questions: list[str] = []
        suite = iter(reponses)

        def demander(question: str) -> str | None:
            questions.append(question)
            return next(suite)

        return demander, questions

    lien = "https://www.google.com/maps/search/?api=1&query=Plomberie+de+l%27Exemple+35000+Rennes"
    assert lien_google_maps("Plomberie de l'Exemple", "35000", "Rennes") == lien
    # Numéro absent : la commande le demande avec un lien pour le trouver, puis rappelle de le noter.
    demander, questions = clavier("01 23 45 67 87")
    prep = preparer(entreprise(), {"siren": "100000001"}, aujourd_hui=JOUR, demander_telephone=demander)
    assert prep.remplissage.telephone == "01 23 45 67 87" and len(questions) == 1
    assert "Il manque le téléphone de ce prospect : Plomberie de l'Exemple, Rennes." in questions[0]
    assert lien in questions[0]
    assert any("note-le aussi dans la colonne telephone" in a for a in prep.alertes)
    # Texte recopié à la place du numéro : il est cité, puis une réponse invalide est redemandée.
    demander, questions = clavier("pas encore", "0123456786")
    prep = preparer(entreprise(), None, telephone="LE_NUMERO", aujourd_hui=JOUR, demander_telephone=demander)
    assert prep.remplissage.telephone == "01 23 45 67 86"
    assert "« LE_NUMERO » n'est pas un numéro" in questions[0] and "10 chiffres" in questions[1]
    # Un Entrée tapé d'avance ne répond pas à la première question : elle est reposée.
    demander, questions = clavier("", "0123456783")
    prep = preparer(entreprise(), None, aujourd_hui=JOUR, demander_telephone=demander)
    assert prep.remplissage.telephone == "01 23 45 67 83" and "Aucun numéro tapé" in questions[1]
    # Entrée deux fois, pas de clavier, réponse fausse puis Entrée, trois réponses fausses : rien n'est inventé.
    for reponses, n in ((("", ""), 2), ((None,), 1), (("x", ""), 2), (("a", "b", "c", "0123456785"), 3)):
        demander, questions = clavier(*reponses)
        with pytest.raises(ErreurMaquette, match="il me faut le numéro") as erreur:
            preparer(entreprise(), None, aujourd_hui=JOUR, demander_telephone=demander)
        assert len(questions) == n and lien in str(erreur.value)
    # Numéro valable déjà connu : aucune question.
    demander, questions = clavier()
    assert preparer(entreprise(), {"telephone": "0123456789"}, aujourd_hui=JOUR, demander_telephone=demander)
    assert questions == []


def test_alertes_opposition_rge_et_ville_avec_article(tmp_path):
    r = entreprise(opposition_diffusion_commerciale=True, siege={"libelle_commune": "LE MANS", "adresse": "2 RUE DU PONT 72000 LE MANS", "code_postal": "72000", "liste_rge": ["Q000000001"]})
    prep = preparer(r, None, telephone="0123456789", aujourd_hui=JOUR)
    assert any("Opposition à la prospection" in a for a in prep.alertes)
    assert ("Entreprise RGE" in [t for t, _ in prep.remplissage.atouts]) and any("RGE" in a for a in prep.alertes)
    assert ("Artisan local", "Une entreprise installée au Mans.") in prep.remplissage.atouts
    assert "est installée au Mans." in prep.remplissage.presentation
    dossier = tmp_path / "mans"
    ecrire(dossier, prep)
    fiche, _ = lire(dossier)
    site = generer(fiche, dossier / "site").sortie
    accueil = (site / "index.html").read_text(encoding="utf-8")
    assert "<h1>Plombier au Mans</h1>" in accueil and "intervient au Mans" in accueil
    assert "à Le Mans" not in accueil and "à Le Mans" not in (site / "contact.html").read_text(encoding="utf-8")


# --- Écriture, vérification et génération ------------------------------------------


def test_maquette_ecrite_verifiee_et_generee(tmp_path):
    prep = preparer(entreprise(), {"telephone": "01 23 45 67 89"}, aujourd_hui=JOUR)
    dossier = tmp_path / "clients" / prep.dossier
    chemin = ecrire(dossier, prep)
    texte = chemin.read_text(encoding="utf-8")
    assert texte.startswith("# ====") and "# MAQUETTE préparée le 22/12/2026" in texte
    donnees = tomllib.loads(texte)
    assert donnees["site"]["demo"] == "maquette" and donnees["entreprise"]["annee_creation"] == 2015
    assert "rayon_km" not in donnees["zone"] and (dossier / "photos" / "LISEZMOI.txt").is_file()
    fiche, problemes = lire(dossier)
    assert fiche is not None, [str(p) for p in problemes]
    assert fiche.demo == "maquette" and fiche.nom == "Plomberie de l'Exemple"
    assert any(p.champ == "contact.email" and "provisoire" in p.message for p in problemes)
    rapport = generer(fiche, dossier / "site")
    accueil = (rapport.sortie / "index.html").read_text(encoding="utf-8")
    assert "Plomberie de l&#39;Exemple" in accueil or "Plomberie de l'Exemple" in accueil
    assert "noindex" in accueil and "Au service de nos clients depuis 2015" in accueil
    mentions = (rapport.sortie / "mentions-legales.html").read_text(encoding="utf-8")
    assert "Dominique Exemple, entrepreneur individuel (EI)" in mentions
    with pytest.raises(ErreurMaquette, match="je ne l'écrase pas"):
        ecrire(dossier, prep)


def test_societe_generee_avec_reperes_et_production_refusee(tmp_path):
    prep = preparer(societe(), None, telephone="0123456780", aujourd_hui=JOUR)
    dossier = tmp_path / prep.dossier
    ecrire(dossier, prep)
    fiche, problemes = lire(dossier)
    assert fiche is not None and fiche.statut == "SARL"
    restants = {p.champ for p in problemes if "COMPLÉTER" in p.message}
    assert restants == {"entreprise.capital", "entreprise.immatriculation"}
    generer(fiche, dossier / "site")
    # Passée en production sans être complétée, la fiche est refusée (e-mail provisoire, repères…).
    chemin = dossier / "site.toml"
    chemin.write_text(chemin.read_text(encoding="utf-8").replace('demo = "maquette"', "demo = false"), encoding="utf-8")
    fiche, problemes = lire(dossier)
    erreurs = {p.champ for p in problemes if p.niveau == "erreur"}
    assert fiche is None and {"contact.email", "entreprise.capital", "mediateur"} <= erreurs


def test_forme_autre_pas_presentee_comme_ei(tmp_path):
    prep = preparer(entreprise(nature_juridique="3120", complements={}), None, telephone="0123456789", aujourd_hui=JOUR)
    assert prep.remplissage.statut == "AUTRE" and any("Forme juridique non reconnue" in a for a in prep.alertes)
    dossier = tmp_path / "autre"
    ecrire(dossier, prep)
    fiche, _ = lire(dossier)
    rapport = generer(fiche, dossier / "site")
    mentions = (rapport.sortie / "mentions-legales.html").read_text(encoding="utf-8")
    assert "entrepreneur individuel" not in mentions


def test_demo_fictive_sans_alerte_email():
    _, problemes = lire(RACINE / "demos" / "plomberie-aubepine")
    assert not any("provisoire" in p.message for p in problemes)


def test_fiche_vierge_inchangee_pour_nouveau():
    texte = fiche_vierge(METIERS["plombier"])
    assert "rayon_km = 25\n" in texte and 'statut = "EI"            #' in texte
    assert texte.count("[[atouts]]") == 3 and "MAQUETTE" not in texte
    tomllib.loads(texte)


# --- Commande ----------------------------------------------------------------------


def test_commande_maquette(tmp_path, monkeypatch, capsys):
    chemin = fichier(tmp_path, LIGNE_EI, LIGNE_SARL)
    avant = chemin.read_bytes()
    monkeypatch.setattr(mod, "fiche_annuaire", lambda siren: entreprise(siren))
    dossier = tmp_path / "clients" / "essai"
    main(["maquette", "Dominique", "--fichier", str(chemin), "--dossier", str(dossier)])
    sortie = capsys.readouterr().out
    assert "✓ Maquette préparée" in sortie and "E-mail inconnu" in sortie
    assert "uv run equerre apercu" in sortie and "maquette_envoyee" in sortie
    assert (dossier / "site.toml").is_file() and chemin.read_bytes() == avant
    with pytest.raises(SystemExit) as fin:
        main(["maquette", "100000001", "--fichier", str(chemin), "--dossier", str(dossier)])
    assert fin.value.code == 1 and "je ne l'écrase pas" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["maquette", "100000009", "--fichier", str(chemin), "--dossier", str(tmp_path / "x")])
    sortie = capsys.readouterr().out
    assert "il me faut le numéro" in sortie and not (tmp_path / "x").exists()  # rien n'est créé sans numéro
    main(["maquette", "100000009", "--telephone", "01 23 45 67 88", "--fichier", str(chemin), "--dossier", str(tmp_path / "x")])
    assert "absente de prospects.csv" in capsys.readouterr().out
    # Au clavier : le numéro tapé est utilisé, le fichier de prospects reste intact.
    monkeypatch.setattr(cli, "_demander", lambda question: "01 23 45 67 84")
    main(["maquette", "100000002", "--telephone", "LE_NUMERO", "--fichier", str(chemin), "--dossier", str(tmp_path / "y")])
    assert "✓ Maquette préparée" in capsys.readouterr().out and chemin.read_bytes() == avant
    assert 'telephone = "01 23 45 67 84"' in (tmp_path / "y" / "site.toml").read_text(encoding="utf-8")
