from __future__ import annotations

import shutil
import zipfile
from datetime import date

import pytest
from conftest import RACINE, SIRET

from equerre.cli import main
from equerre.suivi import calculer, creer_si_absents, lire_csv
from equerre.vente import generer_vente


def test_nouveau_puis_verifier(tmp_path, capsys):
    dossier = tmp_path / "clients" / "dupont"
    main(["nouveau", str(dossier), "--metier", "electricien"])
    contenu = (dossier / "site.toml").read_text(encoding="utf-8")
    assert 'metier = "electricien"' in contenu and "Mise en conformité" in contenu
    assert (dossier / "photos").is_dir()
    with pytest.raises(SystemExit):
        main(["nouveau", str(dossier)])  # ne réécrit jamais une fiche
    with pytest.raises(SystemExit) as fin:
        main(["verifier", str(dossier)])  # fiche vierge : il manque le téléphone, le SIRET…
    assert fin.value.code == 1
    sortie = capsys.readouterr().out
    assert "contact.telephone" in sortie and "erreur" in sortie.lower()


def test_zip_sans_fichier_interne(client):
    main(["zip", str(client)])
    archive = client / f"{client.name}-site.zip"
    with zipfile.ZipFile(archive) as z:
        noms = z.namelist()
    assert "index.html" in noms and "_headers" in noms
    assert not any(n.endswith(".equerre-sortie") for n in noms)


def test_suivi_prevu_et_encaisse(tmp_path):
    creer_si_absents(tmp_path)
    (tmp_path / "prospects.csv").write_text(
        "date_ajout;entreprise;metier;ville;source;site_actuel;telephone;email;statut;date_dernier_contact;prochaine_action;date_prochaine_action;notes\n"
        "01/12/2026;A;plombier;Rennes;annuaire;aucun;;;contacte;;;;\n"
        "01/12/2026;B;plombier;Rennes;annuaire;aucun;;;interesse;;rappeler;15/12/2026;\n"
        "01/12/2026;C;peintre;Rennes;annuaire;ancien;;;signe;;;;\n"
        "01/12/2026;D;peintre;Rennes;annuaire;aucun;;;a_contacter;;;;\n",
        encoding="utf-8-sig",
    )
    (tmp_path / "ventes.csv").write_text(
        "date_signature;client;formule;prix_mensuel;date_mise_en_ligne;date_resiliation;domaine;renouvellement_domaine;notes\n"
        "05/12/2026;C;mensuel;39,00;10/12/2026;;c.fr;20/01/2027;\n"
        "05/11/2026;E;mensuel;39;10/11/2026;30/11/2026;;;\n",
        encoding="utf-8-sig",
    )
    (tmp_path / "encaissements.csv").write_text(
        "date;client;montant;moyen;facture;notes\n10/12/2026;C;39,00 €;virement;2026-001;\n10/11/2026;E;39;virement;2026-000;\n",
        encoding="utf-8-sig",
    )
    (tmp_path / "couts.csv").write_text(
        "date;libelle;montant;recurrence;notes\n01/12/2026;Domaine c.fr;12;annuel;\n01/12/2026;Cartes de visite;24;unique;\n",
        encoding="utf-8-sig",
    )
    b = calculer(tmp_path, date(2026, 12, 22))
    assert b.prospects == 4 and b.contactes == 3 and b.interesses == 2 and b.signes == 1
    assert b.clients_actifs == 1 and b.mrr_prevu == 39.0
    assert b.encaisse_mois == 39.0 and b.encaisse_mois_precedent == 39.0 and b.encaisse_total == 78.0
    assert b.couts_mensuels == 1.0 and b.couts_ponctuels == 24.0
    assert b.relances_en_retard and "B" in b.relances_en_retard[0]
    assert b.domaines_a_renouveler and "c.fr" in b.domaines_a_renouveler[0]


def test_csv_excel_virgule(tmp_path):
    (tmp_path / "x.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    assert lire_csv(tmp_path / "x.csv") == [{"a": "1", "b": "2"}]


def test_page_de_vente_brouillon_puis_complete(tmp_path):
    projet = tmp_path / "projet"
    shutil.copytree(RACINE / "vente", projet / "vente", ignore=shutil.ignore_patterns("site", "identite.toml"))
    shutil.copytree(RACINE / "demos", projet / "demos", ignore=shutil.ignore_patterns("site", "*.zip"))
    rapport, brouillon = generer_vente(projet / "vente", projet / "vente" / "site", date(2026, 12, 22))
    site = rapport.sortie
    assert brouillon
    index = (site / "index.html").read_text(encoding="utf-8")
    assert "noindex" in index and "Brouillon" in index
    assert (site / "exemples" / "plomberie-aubepine" / "index.html").is_file()
    cgv = (site / "cgv.html").read_text(encoding="utf-8")
    assert "Conditions générales de vente" in cgv and "Formulaire de rétractation" in cgv
    assert 'href="cgv.html"' in index
    (projet / "vente" / "identite.toml").write_text(
        f'nom_complet = "Sam Vendeur"\nsiret = "{SIRET}"\nadresse = "2 rue du Test"\ncode_postal = "35000"\n'
        'ville = "Rennes"\ntelephone = "06 11 22 33 44"\nemail = "contact@vendeur.fr"\ndomaine = "vendeur.fr"\n'
        'zone = "Rennes et alentours"\n',
        encoding="utf-8",
    )
    rapport, brouillon = generer_vente(projet / "vente", projet / "vente" / "site", date(2026, 12, 22))
    assert not brouillon
    index = (site / "index.html").read_text(encoding="utf-8")
    assert "noindex" not in index and 'href="tel:+33611223344"' in index
    assert "Sam Vendeur, entrepreneur individuel (EI)" in (site / "mentions-legales.html").read_text(encoding="utf-8")
    assert "Disallow: /exemples/" in (site / "robots.txt").read_text(encoding="utf-8")
