"""Tests de l'outil de prospects, sur des réponses d'annuaire SYNTHÉTIQUES (aucune vraie entreprise)."""

from __future__ import annotations

import io
import re
import urllib.error
import urllib.parse
from datetime import date

import pytest

from equerre import prospects as mod
from equerre.cli import main
from equerre.prospects import (
    CodesRefuses,
    ErreurAnnuaire,
    ajouter_au_fichier,
    casse,
    chercher,
    construire_url,
    obtenir_json,
    series_de_codes,
    sirens_connus,
)
from equerre.suivi import lire_csv

JOUR = date(2026, 12, 22)
REV2 = re.compile(r"^\d\d\.\d\d[A-EZ]$")


def entreprise(siren: str, **extra) -> dict:
    """Une entreprise imaginaire au format de l'annuaire."""
    r = {
        "siren": siren,
        "nom_complet": "DOMINIQUE EXEMPLE",
        "nom_raison_sociale": None,
        "activite_principale": "43.22A",
        "etat_administratif": "A",
        "statut_diffusion": "O",
        "opposition_diffusion_commerciale": False,
        "tranche_effectif_salarie": "NN",
        "date_creation": "2015-03-01",
        "complements": {"est_entrepreneur_individuel": True},
        "dirigeants": [],
        "siege": {
            "adresse": "1 RUE DE L'EXEMPLE 35000 RENNES",
            "code_postal": "35000",
            "departement": "35",
            "libelle_commune": "RENNES",
            "etat_administratif": "A",
            "statut_diffusion_etablissement": "O",
            "liste_enseignes": ["PLOMBERIE DE L'EXEMPLE"],
        },
    }
    siege = extra.pop("siege", {})
    r.update(extra)
    r["siege"].update(siege)
    return r


class FauxAnnuaire:
    """Imite l'annuaire : n'accepte qu'une nomenclature (« rev2 » ou « naf2025 »), pages de résultats."""

    def __init__(self, pages: list[list[dict]], nomenclature: str = "rev2", vide: bool = False):
        self.pages, self.nomenclature, self.vide = pages, nomenclature, vide
        self.urls: list[str] = []

    def __call__(self, url: str) -> dict:
        self.urls.append(url)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        codes = q["activite_principale"][0].split(",")
        if any(bool(REV2.match(c)) != (self.nomenclature == "rev2") for c in codes):
            raise CodesRefuses("codes refusés")
        if self.vide:
            return {"results": [], "total_results": 0, "page": 1, "total_pages": 0}
        page = int(q["page"][0])
        resultats = self.pages[page - 1] if page <= len(self.pages) else []
        return {"results": resultats, "total_results": sum(len(p) for p in self.pages), "page": page, "total_pages": len(self.pages)}


def test_url_construite():
    url = construire_url(["43.22A", "43.21A"], "35", [], 2)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert url.startswith("https://recherche-entreprises.api.gouv.fr/search?")
    assert q["activite_principale"] == ["43.22A,43.21A"] and q["tranche_effectif_salarie"] == ["NN,00,01,02"]
    assert q["departement"] == ["35"] and q["etat_administratif"] == ["A"]
    assert q["page"] == ["2"] and q["per_page"] == ["25"]


def test_casse():
    assert casse("PLOMBERIE DE L'OUEST") == "Plomberie de l'Ouest"
    assert casse("JEAN-MARIE EXEMPLE") == "Jean-Marie Exemple"
    assert casse("EXEMPLE BATIMENT SARL") == "Exemple Batiment SARL"
    assert casse("JB EXEMPLE BTP") == "JB Exemple BTP" and casse("LYS DE L'ILE") == "Lys de l'Ile"


def test_casse_noms_et_villes():
    assert casse("SAINT-EXEMPLE-DE-LA-LANDE") == "Saint-Exemple-de-la-Lande"
    assert casse("LA ROCHE-SUR-EXEMPLE") == "La Roche-sur-Exemple"
    assert casse("EXEMPLE-LES-BAINS") == "Exemple-les-Bains" and casse("PONT-L'EXEMPLE") == "Pont-l'Exemple"
    assert casse("C.P.L.") == "C.P.L."
    assert casse("CAMILLE LE EXEMPLE") == "Camille Le Exemple"
    assert casse("PLOMBERIE DE LA VILAINE") == "Plomberie de la Vilaine"
    assert casse("DOMINIQUE EXEMPLE (A VOS PROJETS) (EURL TEST)") == "Dominique Exemple (A Vos Projets) (EURL Test)"


def test_nom_sans_repetitions():
    def nom(nom_complet: str, enseigne: str | None = None, sigle: str | None = None) -> str:
        siege = {"liste_enseignes": [enseigne] if enseigne else None}
        return mod._nom({"nom_complet": nom_complet, "sigle": sigle, "siege": siege})

    assert nom("DOMINIQUE EXEMPLE (EXEMPLE) (EXEMPLE CREATIONS)") == "Dominique Exemple (Exemple Creations)"
    assert nom("ETABLISSEMENT EXEMPLE (EURL ETABLISSEMENT EXEMPLE)") == "Etablissement Exemple"
    assert nom("SARL EXEMPLE", "EXEMPLE ET FILS") == "Exemple et Fils (SARL Exemple)"
    assert nom("CAMILLE TEST (TEST)", "TEST ENERGIES") == "Camille Test (Test Energies)"
    assert nom("CAMILLE EXEMPLE", "EXEMPLE CAMILLE") == "Exemple Camille"  # mêmes mots, autre ordre
    assert nom("DOMINIQUE EXEMPLE ELECTRICITE (DEE)", sigle="DEE") == "Dominique Exemple Electricite (DEE)"
    assert casse("EXEMPLE 'O SERVICES") == "Exemple 'O Services"


def test_filtres_et_motifs():
    pages = [[
        entreprise("100000001"),
        entreprise("100000002", statut_diffusion="P"),
        entreprise("100000003", nom_complet="[NON-DIFFUSIBLE]"),
        entreprise("100000004", tranche_effectif_salarie="03"),
        entreprise("100000005", date_creation="2025-06-01"),
        entreprise("100000006", siege={"code_postal": "56000", "departement": "56"}),
        entreprise("100000007", etat_administratif="C"),
        entreprise("100000008", tranche_effectif_salarie=None, activite_principale="43.21A"),
        entreprise("100000009", opposition_diffusion_commerciale=True),
        entreprise("100000010", nom_complet="[PROTÉGÉ]"),
        entreprise("100000011", opposition_diffusion_commerciale=None),
    ]]
    res = chercher(["plombier", "electricien"], "35", [], 20, set(), JOUR, obtenir=FauxAnnuaire(pages), pause=0)
    assert [p.siren for p in res.ajoutes] == ["100000001", "100000008", "100000011"]
    assert res.exclus["diffusion partielle (prospection interdite)"] == 3
    assert res.exclus["opposition à la prospection (RNE)"] == 1
    assert res.exclus["plus de 5 salariés"] == 1
    assert res.exclus["créée il y a moins de 2 ans"] == 1
    assert res.exclus["siège hors de la zone"] == 1
    assert res.exclus["cessée"] == 1
    p = res.ajoutes[0]
    assert p.entreprise == "Plomberie de l'Exemple (Dominique Exemple)"
    assert p.metier == "Plombier" and p.ville == "Rennes" and p.effectif == "non employeur"
    assert p.dirigeant == "Dominique Exemple" and p.creation == date(2015, 3, 1)
    assert res.ajoutes[1].metier == "Électricien" and res.ajoutes[1].effectif == "non renseigné"


def test_series_de_codes_selon_la_date():
    assert series_de_codes(["plombier", "macon"], [], JOUR) == [["43.22A", "43.99C"], ["43.22G", "43.91Y"]]
    assert series_de_codes(["plombier"], [], date(2027, 1, 4)) == [["43.22G"], ["43.22A"]]
    assert series_de_codes([], ["43.29A"], JOUR) == [["43.29A"]]


@pytest.mark.parametrize(
    ("jour", "nomenclature", "codes_attendus"),
    [
        (JOUR, "rev2", ["43.22A"]),                  # avant la bascule
        (JOUR, "naf2025", ["43.22G"]),               # l'annuaire a basculé plus tôt que prévu
        (date(2027, 1, 4), "naf2025", ["43.22G"]),   # après la bascule
        (date(2027, 1, 4), "rev2", ["43.22A"]),      # l'annuaire bascule en retard
    ],
)
def test_bascule_naf2025(jour, nomenclature, codes_attendus):
    r = entreprise("700000001", activite_principale=codes_attendus[0])
    res = chercher(["plombier"], "35", [], 5, set(), jour, obtenir=FauxAnnuaire([[r]], nomenclature), pause=0)
    assert res.codes == codes_attendus and [p.metier for p in res.ajoutes] == ["Plombier"]


def test_zero_resultat_essaie_l_autre_nomenclature():
    class Vide(FauxAnnuaire):
        def __call__(self, url):
            if "43.22A" in urllib.parse.unquote(url):
                self.urls.append(url)
                return {"results": [], "total_results": 0, "total_pages": 0}
            self.nomenclature = "naf2025"
            return super().__call__(url)

    faux = Vide([[entreprise("700000002", activite_principale="43.22G")]])
    res = chercher(["plombier"], "35", [], 5, set(), JOUR, obtenir=faux, pause=0)
    assert res.codes == ["43.22G"] and len(res.ajoutes) == 1 and len(faux.urls) == 2


def test_codes_refuses_partout():
    def refuse(url):
        raise CodesRefuses("non")

    with pytest.raises(ErreurAnnuaire, match="git pull"):
        chercher(["plombier"], "35", [], 5, set(), JOUR, obtenir=refuse, pause=0)


def test_pages_maximum_et_doublons():
    pages = [[entreprise(f"2000000{i:02d}") for i in range(25)], [entreprise(f"2000001{i:02d}") for i in range(25)]]
    faux = FauxAnnuaire(pages)
    res = chercher(["plombier"], "35", [], 30, {"200000000"}, JOUR, obtenir=faux, pause=0)
    assert len(res.ajoutes) == 30 and len(faux.urls) == 2
    assert res.exclus["déjà dans ton fichier"] == 1
    assert "200000000" not in {p.siren for p in res.ajoutes}


def test_codes_postaux():
    pages = [[entreprise("300000001"), entreprise("300000002", siege={"code_postal": "35200"})]]
    res = chercher(["plombier"], None, ["35200"], 5, set(), JOUR, obtenir=FauxAnnuaire(pages), pause=0)
    assert [p.siren for p in res.ajoutes] == ["300000002"]


def test_dirigeant_de_societe():
    r = entreprise(
        "400000001",
        nom_complet="EXEMPLE BATIMENT",
        complements={"est_entrepreneur_individuel": False},
        dirigeants=[{"type_dirigeant": "personne morale", "denomination": "HOLDING"},
                    {"type_dirigeant": "personne physique", "nom": "[PROTÉGÉ]", "prenoms": ""},
                    {"type_dirigeant": "personne physique", "nom": "EXEMPLE", "prenoms": "CAMILLE", "qualite": "Gérant"}],
    )
    res = chercher(["plombier"], "35", [], 5, set(), JOUR, obtenir=FauxAnnuaire([[r]]), pause=0)
    assert res.ajoutes[0].dirigeant == "Camille Exemple, gérant"


def test_ajout_au_fichier_et_relecture(tmp_path):
    fichier = tmp_path / "suivi" / "prospects.csv"
    res = chercher(["plombier"], "35", [], 5, set(), JOUR, obtenir=FauxAnnuaire([[entreprise("500000001")]]), pause=0)
    assert ajouter_au_fichier(fichier, res.ajoutes, JOUR) == 1
    lignes = lire_csv(fichier)
    assert lignes[0]["siren"] == "500000001" and lignes[0]["statut"] == "a_verifier"
    assert lignes[0]["date_ajout"] == "22/12/2026" and lignes[0]["creation"] == "01/03/2015"
    assert lignes[0]["notes"] == "Dirigeant : Dominique Exemple"
    assert fichier.read_bytes().startswith(b"\xef\xbb\xbf") and fichier.read_bytes().count(b"\xef\xbb\xbf") == 1
    assert sirens_connus(fichier) == {"500000001"}
    # Deuxième passage : rien n'est ajouté en double.
    res2 = chercher(["plombier"], "35", [], 5, sirens_connus(fichier), JOUR, obtenir=FauxAnnuaire([[entreprise("500000001")]]), pause=0)
    assert res2.ajoutes == [] and res2.exclus["déjà dans ton fichier"] == 1


def test_fichier_vide(tmp_path):
    fichier = tmp_path / "prospects.csv"
    fichier.write_bytes(b"")
    res = chercher(["plombier"], "35", [], 5, set(), JOUR, obtenir=FauxAnnuaire([[entreprise("500000002")]]), pause=0)
    ajouter_au_fichier(fichier, res.ajoutes, JOUR)
    assert [ligne["siren"] for ligne in lire_csv(fichier)] == ["500000002"]


def test_ancien_format_de_fichier(tmp_path):
    fichier = tmp_path / "prospects.csv"
    fichier.write_text(
        "entreprise;ville;statut;notes\nAncien client;Rennes;contacte;SIRET 600 000 009 00012", encoding="utf-8-sig"
    )
    assert sirens_connus(fichier) == {"600000009"}
    res = chercher(["plombier"], "35", [], 5, sirens_connus(fichier), JOUR, obtenir=FauxAnnuaire([[entreprise("600000001")]]), pause=0)
    ajouter_au_fichier(fichier, res.ajoutes, JOUR)
    lignes = lire_csv(fichier)
    assert len(lignes) == 2 and lignes[0]["entreprise"] == "Ancien client"
    assert "siren : 600000001" in lignes[1]["notes"] and lignes[1]["statut"] == "a_verifier"


def test_respecte_retry_after(monkeypatch):
    pauses = []
    monkeypatch.setattr(mod.time, "sleep", pauses.append)
    appels = []

    def ouvrir(requete, timeout):
        appels.append(requete)
        if len(appels) == 1:
            raise urllib.error.HTTPError(requete.full_url, 429, "Too Many Requests", {"Retry-After": "3"}, None)
        return io.BytesIO(b'{"results": [], "total_results": 0}')

    assert obtenir_json("https://exemple.invalid/search", ouvrir=ouvrir)["total_results"] == 0
    assert pauses == [3.0] and appels[0].get_header("User-agent").startswith("equerre/")


def test_coupure_reseau_passagere(monkeypatch):
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    appels = []

    def ouvrir(requete, timeout):
        appels.append(1)
        if len(appels) < 3:
            raise urllib.error.URLError(ConnectionResetError(104, "Connection reset by peer"))
        return io.BytesIO(b'{"results": [], "total_results": 0}')

    assert obtenir_json("https://exemple.invalid/search", ouvrir=ouvrir) == {"results": [], "total_results": 0}
    assert len(appels) == 3


def test_annuaire_injoignable(monkeypatch):
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)

    def ouvrir(requete, timeout):
        raise urllib.error.URLError("pas de réseau")

    with pytest.raises(ErreurAnnuaire, match="injoignable"):
        obtenir_json("https://exemple.invalid/search", ouvrir=ouvrir)


def test_code_refuse_400():
    def ouvrir(requete, timeout):
        corps = io.BytesIO('{"erreur":"Au moins un paramètre `activite_principale` est non valide."}'.encode())
        raise urllib.error.HTTPError(requete.full_url, 400, "Bad Request", {}, corps)

    with pytest.raises(CodesRefuses):
        obtenir_json("https://exemple.invalid/search", ouvrir=ouvrir)


def test_cli_controle_les_arguments():
    with pytest.raises(SystemExit, match="zone"):
        main(["prospects", "--metier", "plombier"])
    with pytest.raises(SystemExit, match="métier inconnu"):
        main(["prospects", "--metier", "astronaute", "--departement", "35"])
    with pytest.raises(SystemExit, match="département invalide"):
        main(["prospects", "--metier", "plombier", "--departement", "99"])


def test_cli_de_bout_en_bout(monkeypatch, tmp_path, capsys):
    vrai_chercher = mod.chercher
    recu = {}

    def faux_chercher(metiers, departement, codes_postaux, maximum, deja_connus, **kw):
        recu.update(metiers=metiers, departement=departement, maximum=maximum)
        return vrai_chercher(metiers, departement, codes_postaux, maximum, deja_connus,
                             obtenir=FauxAnnuaire([[entreprise("800000001", siege={"departement": "06", "code_postal": "06000"})]]),
                             pause=0, aujourd_hui=JOUR)

    monkeypatch.setattr(mod, "chercher", faux_chercher)
    fichier = tmp_path / "prospects.csv"
    main(["prospects", "--metier", "Plombier", "--departement", "6", "--max", "3", "--fichier", str(fichier), "--apercu"])
    sortie = capsys.readouterr().out
    assert recu == {"metiers": ["plombier"], "departement": "06", "maximum": 3}
    assert "1 nouveau(x) prospect(s)" in sortie and "Aperçu seulement" in sortie and not fichier.exists()
    main(["prospects", "--metier", "plombier", "--departement", "06", "--fichier", str(fichier)])
    assert "1 ligne(s) ajoutée(s)" in capsys.readouterr().out
    assert [ligne["siren"] for ligne in lire_csv(fichier)] == ["800000001"]
