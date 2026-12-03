"""Compliance registry: every specification line accounted for, every claim backed by evidence.

The first four tests run on the project's real registry (docs/conformite) and its reference copy
of the specification; the others exercise the checker itself on a tiny synthetic registry.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from fluxes import cli
from fluxes.core.errors import ConfigurationError
from fluxes.tools import conformite as conf

pytestmark = pytest.mark.unit


# ======================================================================== the project registry
@pytest.fixture(scope="module")
def registre() -> conf.Registre:
    return conf.charger_registre(Path(__file__).resolve().parents[2])


def test_registre_du_projet_est_coherent(registre: conf.Registre, project_root: Path) -> None:
    assert conf.problemes_internes(registre, project_root) == []
    assert set(registre.dependances) == {
        "rithmic",
        "apex",
        "commissions",
        "support_federgex",
        "pc_windows",
        "historique",
    }


def test_registre_couvre_toutes_les_lignes_du_cahier(registre: conf.Registre, project_root: Path) -> None:
    texte = conf.lire_cahier(project_root / conf.CAHIER_REFERENCE)
    rapport = conf.verifier_couverture(texte, registre)
    assert rapport.meme_empreinte, "the reference copy is not the specification the registry was built from"
    assert rapport.debuts_introuvables == () and rapport.hors_section == () and rapport.ecarts == ()
    assert rapport.lignes_rattachees == rapport.lignes_cahier == registre.reference.lignes == 927
    assert registre.nombre_de_lignes == 927


def test_chaque_exigence_faite_est_prouvee(registre: conf.Registre, project_root: Path) -> None:
    faites = [e for e in registre.exigences if e.statut is conf.Statut.FAIT]
    assert faites
    assert [e.id for e in faites if not (e.tests or e.essai_reel or e.controle)] == []
    # A renamed or deleted test, or a moved file, makes the claim it supports fail here.
    introuvables = [p for p in conf.problemes_internes(registre, project_root) if "introuvable" in p]
    assert introuvables == []


def test_matrice_markdown_a_jour(registre: conf.Registre, project_root: Path) -> None:
    matrice = (project_root / conf.MATRICE_MD).read_text(encoding="utf-8")
    assert matrice == conf.rendre_markdown(registre), "run: uv run fluxes conformite --ecrire"


def test_aucun_ordre_ne_peut_etre_marque_autrement_que_fait(registre: conf.Registre) -> None:
    # The non-negotiable rule « no automatic order » must stay proven, wherever it is repeated.
    lignes = [
        e for e in registre.exigences if "ordre" in e.texte.lower() and "automatique" in e.texte.lower()
    ]
    assert lignes
    assert all(e.statut is conf.Statut.FAIT and e.tests for e in lignes), [e.id for e in lignes]


def test_cli_conformite_du_projet(
    project_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FLUXES_HOME", str(project_root))
    assert cli.main(["conformite"]) == 0
    sortie = capsys.readouterr().out
    assert "Contrôle interne : OK" in sortie
    assert "927/927 lignes rattachées, texte identique à la référence reçue : oui" in sortie
    assert "à jour" in sortie


# ======================================================================== synthetic registry
CAHIER = """Titre du cahier
Section A
* premier point
* second point
Section B
Un point
"""


def _ecrire(racine: Path, chapitres: list[dict[str, Any]], *, texte: str = CAHIER, lignes: int = 6) -> Path:
    base = racine / conf.REGISTRE_DIR
    base.mkdir(parents=True, exist_ok=True)
    (racine / "config").mkdir(exist_ok=True)
    (racine / "config" / "fluxes.yaml").write_text("", encoding="utf-8")
    entete = {
        "schema_version": 1,
        "reference": {
            "titre": "essai",
            "recu_le": "2026-12-03",
            "empreinte_sha256": conf.empreinte_du_cahier(texte),
            "lignes": lignes,
        },
        "dependances": {"rithmic": "accès Rithmic"},
    }
    (base / conf.ENTETE_REGISTRE).write_text(yaml.safe_dump(entete, allow_unicode=True), encoding="utf-8")
    for rang, chapitre in enumerate(chapitres, start=1):
        (base / f"chapitre_{rang:02d}.yaml").write_text(
            yaml.safe_dump(chapitre, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
    (racine / conf.CAHIER_REFERENCE).write_text(texte, encoding="utf-8")
    return racine


def _chapitre(**remplacements: Any) -> dict[str, Any]:
    section_a: dict[str, Any] = {
        "id": "A",
        "titre": "Section A",
        "debut": "Titre du cahier",
        "structure": ["Section A"],
        "defaut": {"statut": "A_FAIRE", "phase": 2},
        "exigences": [
            "premier point",
            {"texte": "second point", "statut": "BLOQUE", "depend_de": ["rithmic"]},
        ],
    }
    section_b: dict[str, Any] = {
        "id": "B",
        "titre": "Section B",
        "debut": "Section B",
        "defaut": {"statut": "FAIT", "controle": "vérifié à la main"},
        "exigences": ["Un point"],
    }
    section_a.update(remplacements.get("A", {}))
    section_b.update(remplacements.get("B", {}))
    return {"chapitre": "1", "titre": "Essai", "sections": [section_a, section_b]}


@pytest.fixture
def mini(tmp_path: Path) -> Path:
    return _ecrire(tmp_path, [_chapitre()])


def test_les_chaines_heritent_du_defaut_et_les_fiches_non(mini: Path) -> None:
    registre = conf.charger_registre(mini)
    premier, second, point = registre.exigences
    assert (premier.id, premier.statut, premier.phase) == ("A.01", conf.Statut.A_FAIRE, 2)
    assert (second.id, second.statut, second.phase, second.depend_de) == (
        "A.02",
        conf.Statut.BLOQUE,
        None,
        ("rithmic",),
    )
    assert (point.id, point.statut, point.controle) == ("B.01", conf.Statut.FAIT, "vérifié à la main")
    assert registre.nombre_de_lignes == 6
    assert conf.problemes_internes(registre, mini) == []
    assert conf.compter(registre.exigences) == {
        conf.Statut.A_FAIRE: 1,
        conf.Statut.BLOQUE: 1,
        conf.Statut.FAIT: 1,
    }


def test_couverture_complete(mini: Path) -> None:
    rapport = conf.verifier_couverture(CAHIER, conf.charger_registre(mini))
    assert rapport.complet and rapport.meme_empreinte
    assert rapport.lignes_rattachees == rapport.lignes_cahier == 6


def test_couverture_insensible_aux_fins_de_ligne_et_aux_puces(mini: Path) -> None:
    variante = CAHIER.replace("* ", "• ").replace("\n", "\r\n").replace("Un point", "  Un   point ")
    rapport = conf.verifier_couverture(variante, conf.charger_registre(mini))
    assert rapport.complet and rapport.meme_empreinte


def test_ligne_du_cahier_absente_du_registre(mini: Path) -> None:
    texte = CAHIER.replace("* second point\n", "* second point\n* troisième point\n")
    rapport = conf.verifier_couverture(texte, conf.charger_registre(mini))
    assert not rapport.complet and not rapport.meme_empreinte
    assert rapport.ecarts == (conf.EcartSection("A", ("troisième point",), ()),)


def test_ligne_du_registre_absente_du_cahier(mini: Path) -> None:
    rapport = conf.verifier_couverture(CAHIER.replace("* second point\n", ""), conf.charger_registre(mini))
    assert rapport.ecarts == (conf.EcartSection("A", (), ("second point",)),)


def test_ordre_des_sections_verifie(mini: Path) -> None:
    texte = "Titre du cahier\nSection B\nUn point\nSection A\n* premier point\n* second point\n"
    rapport = conf.verifier_couverture(texte, conf.charger_registre(mini))
    assert not rapport.complet
    assert {e.section for e in rapport.ecarts} == {"A", "B"}


def test_debut_de_section_introuvable_et_ligne_hors_section(mini: Path) -> None:
    texte = "Préambule\n" + CAHIER.replace("Section B\n", "")
    rapport = conf.verifier_couverture(texte, conf.charger_registre(mini))
    assert rapport.debuts_introuvables == ("B",)
    assert rapport.hors_section == ("Préambule",)
    assert not rapport.complet


@pytest.mark.parametrize(
    ("remplacements", "attendu"),
    [
        ({"B": {"defaut": {"statut": "FAIT"}}}, "FAIT sans test, sans essai réel et sans contrôle"),
        ({"B": {"defaut": {"statut": "FAIT", "preuves": ["src/inexistant.py"]}}}, "FAIT sans test"),
        ({"B": {"defaut": {"statut": "PARTIEL", "controle": "vu"}}}, "PARTIEL sans « reste »"),
        ({"B": {"defaut": {"statut": "PARTIEL", "reste": "tout"}}}, "PARTIEL sans rien de réalisé"),
        ({"B": {"defaut": {"statut": "BLOQUE"}}}, "BLOQUE sans dépendance externe"),
        ({"B": {"defaut": {"statut": "A_FAIRE"}}}, "A_FAIRE sans phase prévue"),
        ({"B": {"defaut": {"statut": "A_FAIRE", "phase": 3, "controle": "vu"}}}, "A_FAIRE avec des preuves"),
        (
            {"B": {"defaut": {"statut": "BLOQUE", "depend_de": ["inconnue"]}}},
            "dépendance inconnue 'inconnue'",
        ),
        (
            {"B": {"defaut": {"statut": "FAIT", "controle": "vu", "preuves": ["src/absent.py"]}}},
            "preuve introuvable src/absent.py",
        ),
        (
            {"B": {"defaut": {"statut": "FAIT", "preuves": ["tests/test_x.py::test_absent"]}}},
            "test introuvable tests/test_x.py::test_absent",
        ),
        ({"B": {"id": "A"}}, "section A : identifiant en double"),
        ({"B": {"exigences": ["Un point", "point ajouté"]}}, "le registre couvre 7 lignes"),
    ],
)
def test_problemes_internes_detectes(tmp_path: Path, remplacements: dict[str, Any], attendu: str) -> None:
    racine = _ecrire(tmp_path, [_chapitre(**remplacements)])
    (racine / "tests").mkdir()
    (racine / "tests" / "test_x.py").write_text("def test_present() -> None:\n    pass\n", encoding="utf-8")
    problemes = conf.problemes_internes(conf.charger_registre(racine), racine)
    assert any(attendu in p for p in problemes), problemes


def test_un_test_existant_est_une_preuve_valide(tmp_path: Path) -> None:
    preuves = {"B": {"defaut": {"statut": "FAIT", "preuves": ["tests/test_x.py::test_present"]}}}
    racine = _ecrire(tmp_path, [_chapitre(**preuves)])
    (racine / "tests").mkdir()
    (racine / "tests" / "test_x.py").write_text("def test_present() -> None:\n    pass\n", encoding="utf-8")
    assert conf.problemes_internes(conf.charger_registre(racine), racine) == []


@pytest.mark.parametrize(
    "remplacements",
    [
        {"B": {"inconnu": 1}},  # unknown key: refused, never ignored
        {"B": {"defaut": {"statut": "PRESQUE"}}},  # unknown status
        {"B": {"defaut": {"phase": 2}}},  # a plain string item without any status
    ],
)
def test_registre_invalide_refuse(tmp_path: Path, remplacements: dict[str, Any]) -> None:
    racine = _ecrire(tmp_path, [_chapitre(**remplacements)])
    with pytest.raises(ConfigurationError):
        conf.charger_registre(racine)


def test_registre_sans_chapitre_refuse(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="no chapter file"):
        conf.charger_registre(_ecrire(tmp_path, []))


def test_normalisation_des_lignes() -> None:
    assert conf.normaliser_ligne("  *  Gestion   HTTP\t429  ") == "Gestion HTTP 429"
    assert conf.normaliser_ligne("- tiret") == "tiret"
    assert conf.normaliser_ligne("• puce") == "puce"
    assert conf.normaliser_ligne("-5 ticks") == "-5 ticks"
    assert conf.normaliser_ligne("état") == "état"  # NFC
    assert conf.lignes_du_cahier("a\n\n   \n b \n") == ["a", "b"]
    assert conf.empreinte_du_cahier("a\r\n  b\n") == conf.empreinte_du_cahier("a\nb")


def test_lecture_du_cahier(tmp_path: Path) -> None:
    utf8 = tmp_path / "bom.txt"
    utf8.write_bytes("﻿Titre".encode())
    assert conf.lire_cahier(utf8) == "Titre"
    ansi = tmp_path / "ansi.txt"
    ansi.write_bytes("Fraîcheur".encode("cp1252"))
    with pytest.raises(ConfigurationError, match="not UTF-8"):
        conf.lire_cahier(ansi)
    with pytest.raises(ConfigurationError, match="not found"):
        conf.lire_cahier(tmp_path / "absent.txt")


def test_matrice_markdown(mini: Path) -> None:
    registre = conf.charger_registre(mini)
    rendu = conf.rendre_markdown(registre)
    assert rendu == conf.rendre_markdown(registre)  # deterministic
    assert "| A.01 | premier point | ⬜ À faire | 2 |" in rendu
    assert "| A.02 | second point | ⛔ Bloqué |  | **Dépend de :** rithmic |" in rendu
    assert "| B.01 | Un point | ✅ Fait |  | Contrôle : vérifié à la main |" in rendu
    assert "| **Total** | 3 | 1 | 0 | 1 | 1 |" in rendu
    assert "| `rithmic` | accès Rithmic | 1 |" in rendu


def test_cli_ecrit_la_matrice_et_signale_les_ecarts(
    mini: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FLUXES_HOME", str(mini))
    assert cli.main(["conformite"]) == 1  # the matrix has never been written
    assert "PÉRIMÉE" in capsys.readouterr().out
    assert cli.main(["conformite", "--ecrire"]) == 0
    assert (mini / conf.MATRICE_MD).is_file()
    assert cli.main(["conformite", "--statut", "BLOQUE"]) == 0
    sortie = capsys.readouterr().out
    assert "A.02" in sortie and "dépend de : rithmic" in sortie and "A.01 " not in sortie
    autre = mini / "mon_cahier.txt"
    autre.write_text(CAHIER + "Une exigence ajoutée\n", encoding="utf-8")
    assert cli.main(["conformite", "--cahier", str(autre)]) == 1
    sortie = capsys.readouterr().out
    assert "6/7 lignes rattachées, texte identique à la référence reçue : non" in sortie
    assert "section B, absente du registre : Une exigence ajoutée" in sortie
    assert cli.main(["conformite", "--cahier", str(mini / "absent.txt")]) == 1
    assert "not found" in capsys.readouterr().err
