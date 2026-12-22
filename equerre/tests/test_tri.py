"""Vérification des prospects un par un (equerre tri), sur des entreprises imaginaires."""

from __future__ import annotations

import codecs
from datetime import datetime
from pathlib import Path

import pytest

import equerre.cli as cli
from equerre.cli import main
from equerre.suivi import FICHIERS, STATUTS, lire_csv
from equerre.tri import ErreurTri, trier

MAINTENANT = datetime(2026, 12, 22, 16, 5, 0)
ENTETE = ";".join(FICHIERS["prospects.csv"])
# date_ajout;entreprise;metier;ville;adresse;siren;creation;effectif;source;site_actuel;telephone;email;statut;
# date_dernier_contact;prochaine_action;date_prochaine_action;notes
LIGNES = [
    "22/12/2026;Plomberie de l'Exemple;Plombier;Rennes;;100000001;01/01/2015;non employeur;annuaire;;;;a_verifier;;;;Dirigeant : Dominique Exemple",
    "22/12/2026;Exemple Renovation;Électricien;Lyon;;100000002;;1 à 2 salariés;annuaire;;;;a_contacter;;;;déjà vu",
    "22/12/2026;Camille Test Électricité;Électricien;Le Mans;1 RUE DE L'EXEMPLE 72000 LE MANS;100000003;;;annuaire;;;;a_verifier;;;;",
    "22/12/2026;Atelier Fictif;Menuisier;Angers;;100000004;;;annuaire;;;;A_VERIFIER;;;;",
]


def fichier(tmp_path: Path, lignes: list[str] = LIGNES, entete: str = ENTETE) -> Path:
    chemin = tmp_path / "suivi" / "prospects.csv"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(codecs.BOM_UTF8 + ("\r\n".join([entete, *lignes]) + "\r\n").encode("utf-8"))
    return chemin


def clavier(*reponses: str | None):
    questions: list[str] = []
    suite = iter(reponses)

    def demander(question: str) -> str | None:
        questions.append(question)
        return next(suite)

    return demander, questions


def par_siren(chemin: Path) -> dict[str, dict[str, str]]:
    return {li["siren"]: li for li in lire_csv(chemin)}


def test_trois_prospects_verifies_et_enregistres(tmp_path):
    chemin = fichier(tmp_path)
    avant = chemin.read_bytes()
    ecrit: list[str] = []
    demander, questions = clavier(
        "01 23 45 67 89", "",  # 1 : numéro, pas de site → à contacter
        "",  # 3 : pas de numéro → écarté
        "0123456780", "www.atelier-fictif.example", "o",  # 4 : site correct → écarté
    )
    b = trier(chemin, demander, ecrit.append, MAINTENANT)
    assert (b.a_verifier, b.a_contacter, b.ecartes, b.restants) == (3, 1, 2, 0)
    lignes = par_siren(chemin)
    assert lignes["100000001"]["statut"] == "a_contacter" and lignes["100000001"]["telephone"] == "01 23 45 67 89"
    assert lignes["100000001"]["site_actuel"] == "aucun"
    assert lignes["100000001"]["notes"] == "Dirigeant : Dominique Exemple ; Vérifié sur Google Maps le 22/12/2026"
    assert lignes["100000003"]["statut"] == "ecarte" and lignes["100000003"]["telephone"] == ""
    assert "pas de numéro sur Google Maps" in lignes["100000003"]["notes"]
    assert lignes["100000004"]["statut"] == "ecarte" and lignes["100000004"]["telephone"] == "01 23 45 67 80"
    assert lignes["100000004"]["site_actuel"] == "www.atelier-fictif.example"
    assert "a déjà un site correct" in lignes["100000004"]["notes"]
    # La ligne déjà triée, l'en-tête, la marque UTF-8 et les fins de ligne ne bougent pas.
    texte = chemin.read_bytes()
    assert texte.startswith(codecs.BOM_UTF8) and b"\r\n" in texte
    assert LIGNES[1].encode("utf-8") in texte and texte.split(b"\r\n")[0] == codecs.BOM_UTF8 + ENTETE.encode()
    # Une copie exacte du fichier d'avant est gardée, et le lien Google Maps est affiché.
    assert b.sauvegarde == tmp_path / "suivi" / "sauvegardes" / "prospects-avant-tri-2026-12-22-160500.csv"
    assert b.sauvegarde.read_bytes() == avant
    assert "  https://www.google.com/maps/search/?api=1&query=Plomberie+de+l%27Exemple+Plombier+Rennes" in ecrit
    assert "[1/3] Plomberie de l'Exemple · Plombier · Rennes" in ecrit
    assert "  Adresse déclarée : 1 RUE DE L'EXEMPLE 72000 LE MANS" in ecrit
    # Mode d'emploi avant le premier prospect ; sans navigateur, ni « Entrée pour commencer » ni ouverture.
    assert "3 entreprise(s) à vérifier. Compte 1 à 2 minutes chacune : fais-en 10 à 20 par jour." in ecrit
    assert any("Ctrl+clic sur le lien affiché" in li for li in ecrit)
    assert ecrit.count("  Ctrl+clic pour l'ouvrir dans Google Maps :") == 3
    assert questions[0].startswith("Numéro de téléphone vu sur Google Maps")
    assert len(questions) == 6 and set(STATUTS) >= {li["statut"] for li in lignes.values()}


def test_google_maps_ouvert_dans_le_navigateur(tmp_path):
    chemin = fichier(tmp_path)
    avant = chemin.read_bytes()
    ouverts: list[str] = []
    # q dès « Entrée pour commencer » : rien n'est ouvert, rien n'est modifié.
    demander, questions = clavier("q")
    b = trier(chemin, demander, lambda _: None, MAINTENANT, ouvrir=lambda lien: ouverts.append(lien) or True)
    assert questions == ["Appuie sur Entrée pour commencer (q pour arrêter) : "]
    assert b.verifies == 0 and not ouverts and chemin.read_bytes() == avant
    # Entrée : chaque prospect s'ouvre dans le navigateur, et le lien reste affiché en secours.
    ecrit: list[str] = []
    demander, questions = clavier("", "0123456789", "", "q")
    b = trier(chemin, demander, ecrit.append, MAINTENANT, ouvrir=lambda lien: ouverts.append(lien) or True)
    assert b.a_contacter == 1 and len(ouverts) == 2
    assert ouverts[1] == "https://www.google.com/maps/search/?api=1&query=Camille+Test+%C3%89lectricit%C3%A9+%C3%89lectricien+Le+Mans"
    assert ecrit.count("  Google Maps est ouvert dans ton navigateur. Sinon, Ctrl+clic sur ce lien :") == 2
    assert any("s'ouvre tout seul dans ton navigateur" in li for li in ecrit)
    # Un navigateur qui échoue (False ou erreur) n'arrête rien : on retombe sur le Ctrl+clic.
    def en_panne(lien: str) -> bool:
        raise OSError("aucun navigateur")

    ecrit.clear()
    demander, _ = clavier("", "", "")
    b = trier(chemin, demander, ecrit.append, MAINTENANT, ouvrir=en_panne)
    assert b.ecartes == 2 and ecrit.count("  Ctrl+clic pour l'ouvrir dans Google Maps :") == 2


def test_arret_et_reprise(tmp_path):
    chemin = fichier(tmp_path)
    avant = chemin.read_bytes()
    demander, _ = clavier("q")
    b = trier(chemin, demander, lambda _: None, MAINTENANT)
    assert b.verifies == 0 and b.sauvegarde is None and chemin.read_bytes() == avant  # rien touché
    # Ctrl+C (None) au deuxième prospect : le premier est déjà enregistré.
    demander, _ = clavier("0123456789", "", None)
    b = trier(chemin, demander, lambda _: None, MAINTENANT)
    assert (b.a_contacter, b.restants) == (1, 2) and par_siren(chemin)["100000001"]["statut"] == "a_contacter"
    # La fois suivante, seuls les deux restants sont proposés.
    ecrit: list[str] = []
    demander, _ = clavier("", "")
    b = trier(chemin, demander, ecrit.append, MAINTENANT)
    assert b.a_verifier == 2 and b.ecartes == 2 and "[1/2] Camille Test Électricité · Électricien · Le Mans" in ecrit


def test_reponses_illisibles_jamais_inventees(tmp_path):
    chemin = fichier(tmp_path)
    demander, questions = clavier(
        "pas encore", "LE_NUMERO", "??",  # 1 : trois réponses illisibles → reste à vérifier
        "0123456781", "exemple.example", "peut-être", "bof", "?",  # 3 : o/n illisible → reste à vérifier
        "0123456782", "vieux-site.example", "n",  # 4 : site à refaire → à contacter
    )
    b = trier(chemin, demander, lambda _: None, MAINTENANT)
    assert (b.passes, b.a_contacter, b.ecartes, b.restants) == (2, 1, 0, 2)
    lignes = par_siren(chemin)
    assert lignes["100000001"]["statut"] == "a_verifier" and lignes["100000001"]["telephone"] == ""
    assert lignes["100000003"]["statut"] == "a_verifier" and lignes["100000003"]["telephone"] == ""
    assert lignes["100000004"]["statut"] == "a_contacter" and lignes["100000004"]["site_actuel"] == "vieux-site.example"
    assert "10 chiffres" in questions[1] and "o (oui) ou n (non)" in questions[6]


def test_ancien_fichier_et_erreurs(tmp_path):
    # Ancien fichier à virgules, sans marque UTF-8 ni colonne site_actuel : la colonne est ajoutée à droite.
    chemin = tmp_path / "vieux.csv"
    chemin.write_text("entreprise,ville,siren,telephone,statut,notes\nAtelier Fictif,Angers,100000004,,a_verifier,\n", encoding="utf-8")
    demander, _ = clavier("0123456782", "")
    trier(chemin, demander, lambda _: None, MAINTENANT, dossier_sauvegardes=tmp_path / "copies")
    texte = chemin.read_text(encoding="utf-8")
    assert not chemin.read_bytes().startswith(codecs.BOM_UTF8)
    assert texte.splitlines()[0] == "entreprise,ville,siren,telephone,statut,notes,site_actuel"
    assert lire_csv(chemin)[0]["site_actuel"] == "aucun" and len(list((tmp_path / "copies").iterdir())) == 1
    with pytest.raises(ErreurTri, match="introuvable"):
        trier(tmp_path / "absent.csv", clavier()[0])
    with pytest.raises(ErreurTri, match="prospects_overture.py --pays djibouti"):
        trier(tmp_path / "prospects-djibouti.csv", clavier()[0])
    (tmp_path / "ansi.csv").write_bytes("entreprise;statut\nÉlec Exemple;a_verifier\n".encode("cp1252"))
    with pytest.raises(ErreurTri, match="CSV UTF-8"):
        trier(tmp_path / "ansi.csv", clavier()[0])


def test_fichier_verrouille(tmp_path, monkeypatch):
    chemin = fichier(tmp_path)

    def refuse(*_):
        raise PermissionError

    monkeypatch.setattr("equerre.tri.os.replace", refuse)
    demander, _ = clavier("0123456789", "")
    with pytest.raises(ErreurTri, match="ferme-le dans Excel"):
        trier(chemin, demander, lambda _: None, MAINTENANT)
    assert not list(chemin.parent.glob("*.tmp"))  # pas de fichier provisoire laissé derrière


def test_commande_tri(tmp_path, monkeypatch, capsys):
    chemin = fichier(tmp_path)
    with pytest.raises(SystemExit) as fin:  # sans clavier (tests, redirection) : refus clair
        main(["tri", "--fichier", str(chemin)])
    assert "pose des questions" in str(fin.value.code)
    monkeypatch.setattr(cli, "_console_interactive", lambda: True)
    ouverts: list[str] = []
    monkeypatch.setattr(cli, "_ouvrir_dans_navigateur", lambda lien: ouverts.append(lien) or True)
    reponses = iter(["", "01 23 45 67 89", "", "q"])  # Entrée pour commencer, puis le premier prospect
    monkeypatch.setattr(cli, "_demander", lambda question: next(reponses))
    main(["tri", "--fichier", str(chemin)])
    sortie = capsys.readouterr().out
    assert len(ouverts) == 2 and "Pour chaque entreprise :" in sortie
    assert "✓ 1 prospect(s) vérifié(s) : 1 à contacter, 0 écarté(s). Il en reste 2 à vérifier." in sortie
    assert "Copie de ton fichier d'avant" in sortie and "uv run equerre tri" in sortie
    assert "commercial\\prospection.md" in sortie
    monkeypatch.setattr(cli, "_demander", lambda question: "")
    main(["tri", "--fichier", str(chemin)])
    main(["tri", "--fichier", str(chemin)])
    assert "Aucun prospect « a_verifier »" in capsys.readouterr().out


def test_prospects_de_djibouti(tmp_path):
    from equerre.pays import COLONNES, PAYS
    from equerre.prospects import lien_google_maps
    from equerre.tri import numero_lisible

    def ligne(**champs: str) -> str:
        base = dict.fromkeys(COLONNES, "")
        base.update(date_ajout="22/12/2026", source="Overture Maps 2026-12-16.0", statut="a_verifier", pays="Djibouti")
        base.update(champs)
        return ";".join(base[c] for c in COLONNES)

    chemin = fichier(tmp_path, [
        ligne(entreprise="Hôtel Exemple", metier="Hôtel", ville="Djibouti", adresse="Rue de l'Exemple",
              telephone="+253 21 00 00 01", facebook="https://www.facebook.com/100000000000001"),
        ligne(entreprise="Café Exemple", metier="Café", ville="Arta", telephone="+253 21 00 00 03"),
        ligne(entreprise="Garage Exemple", metier="Garage, services auto", ville="Djibouti"),
    ], entete=";".join(COLONNES))
    ecrit: list[str] = []
    demander, questions = clavier(
        "", "",  # 1 : Entrée garde le numéro connu, pas de site → à contacter
        "0",  # 2 : 0 = aucun numéro retenu → écarté
        "01 23 45 67 89", "77 00 00 05", "www.garage.example", "n",  # 3 : numéro français refusé, puis 8 chiffres
    )
    b = trier(chemin, demander, ecrit.append, MAINTENANT)
    assert (b.a_contacter, b.ecartes, b.restants) == (2, 1, 0)
    lignes = {li["entreprise"]: li for li in lire_csv(chemin)}
    assert lignes["Hôtel Exemple"]["statut"] == "a_contacter" and lignes["Hôtel Exemple"]["telephone"] == "+253 21 00 00 01"
    assert lignes["Café Exemple"]["statut"] == "ecarte" and lignes["Café Exemple"]["telephone"] == "+253 21 00 00 03"
    assert "numéro des données ouvertes non retenu" in lignes["Café Exemple"]["notes"]
    assert lignes["Garage Exemple"]["telephone"] == "+253 77 00 00 05" and lignes["Garage Exemple"]["statut"] == "a_contacter"
    assert lignes["Hôtel Exemple"]["facebook"].endswith("100000000000001") and lignes["Garage Exemple"]["pays"] == "Djibouti"
    # Écran : le pays dans l'en-tête et dans la recherche Google Maps, la page Facebook, l'adresse.
    assert "[1/3] Hôtel Exemple · Hôtel · Djibouti" in ecrit and "[2/3] Café Exemple · Café · Arta · Djibouti" in ecrit
    assert "  https://www.google.com/maps/search/?api=1&query=Caf%C3%A9+Exemple+Arta+Djibouti" in ecrit
    assert "  " + lien_google_maps("Hôtel Exemple", "Djibouti") in ecrit
    assert "  Page Facebook : https://www.facebook.com/100000000000001" in ecrit and "  Adresse : Rue de l'Exemple" in ecrit
    assert any("Entrée le garde, 0 = aucun numéro" in li for li in ecrit) and any("page Facebook" in li for li in ecrit)
    assert questions[0] == "Numéro (Entrée = garder +253 21 00 00 01 · 0 = aucun · q pour arrêter) : "
    assert "Ce n'est pas un numéro de Djibouti : il faut ses 8 chiffres." in questions[4]
    assert numero_lisible("0123456789") == "01 23 45 67 89" and numero_lisible("+253 77 00 00 05", PAYS["djibouti"]) == "+253 77 00 00 05"


def test_commande_tri_sur_un_fichier_de_djibouti(tmp_path, monkeypatch, capsys):
    from equerre.pays import COLONNES

    base = dict.fromkeys(COLONNES, "")
    base.update(entreprise="Hôtel Exemple", ville="Djibouti", pays="Djibouti", telephone="+253 21 00 00 01", statut="a_verifier")
    chemin = tmp_path / "prospects-djibouti.csv"
    chemin.write_text(";".join(COLONNES) + "\r\n" + ";".join(base[c] for c in COLONNES) + "\r\n", encoding="utf-8-sig")
    autre = dict(base, entreprise="Café Exemple", telephone="")
    with chemin.open("a", encoding="utf-8", newline="") as f:
        f.write(";".join(autre[c] for c in COLONNES) + "\r\n")
    monkeypatch.setattr(cli, "_console_interactive", lambda: True)
    monkeypatch.setattr(cli, "_ouvrir_dans_navigateur", lambda lien: True)
    reponses = iter(["", "", "", "q"])  # commencer, garder le numéro, pas de site, puis arrêter
    monkeypatch.setattr(cli, "_demander", lambda question: next(reponses))
    main(["tri", "--fichier", str(chemin)])
    sortie = capsys.readouterr().out
    assert f"Pour continuer plus tard : uv run equerre tri --fichier {chemin}" in sortie
    assert "docs\\test-djibouti.md" in sortie and "commercial\\prospection.md" not in sortie
