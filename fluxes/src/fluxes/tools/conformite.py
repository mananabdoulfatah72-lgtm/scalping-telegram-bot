"""Requirements traceability: every line of the user's specification, its status and its evidence.

The registry (``docs/conformite/*.yaml``) re-encodes the specification the user handed over (the
« cahier des charges technique principal » followed by the « première instruction »). Each section
starts at an exact line of the specification and lists, in order, its structural lines (titles,
« Analyser : »...) and its requirements. Every requirement carries one status:

* ``FAIT``     done and verified: an automated test, a run on real data, or, for documents and
               working rules only, an explicit check (``controle``);
* ``PARTIEL``  partly done: what exists is cited, ``reste`` says what is missing;
* ``A_FAIRE``  not started: planned in ``phase``;
* ``BLOQUE``   cannot progress without an external element named in ``depend_de``.

Three independent checks keep the registry honest:

1. :func:`problemes_internes`: statuses are coherent and every cited file and test exists;
2. :func:`verifier_couverture`: given the specification text, every non-empty line is accounted
   for exactly once, in order, and the registry holds no line the specification does not;
3. :func:`rendre_markdown`: docs/09_matrice_de_conformite.md is generated, and a test checks that
   the committed file is identical, so the readable matrix can never drift from the registry.

The text is French because the matrix is written for the user.
"""

from __future__ import annotations

import ast
import hashlib
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from fluxes.config.yaml_strict import load_yaml_file
from fluxes.core.errors import ConfigurationError

REGISTRE_DIR: Final = Path("docs/conformite")
CAHIER_REFERENCE: Final = REGISTRE_DIR / "cahier_des_charges.txt"
"""Exact copy of the specification as received: the text every coverage check runs against."""
MATRICE_MD: Final = Path("docs/09_matrice_de_conformite.md")
ENTETE_REGISTRE: Final = "00_registre.yaml"
_PUCES: Final = ("* ", "- ", "• ")
_PREUVE_TEST: Final = re.compile(r"^(?P<fichier>tests/[\w/.-]+\.py)::(?P<fonction>test_\w+)$")


class Statut(StrEnum):
    FAIT = "FAIT"
    PARTIEL = "PARTIEL"
    A_FAIRE = "A_FAIRE"
    BLOQUE = "BLOQUE"


LIBELLES: Final = {
    Statut.FAIT: "Fait",
    Statut.PARTIEL: "Partiel",
    Statut.A_FAIRE: "À faire",
    Statut.BLOQUE: "Bloqué",
}
_SYMBOLES: Final = {Statut.FAIT: "✅", Statut.PARTIEL: "🟡", Statut.A_FAIRE: "⬜", Statut.BLOQUE: "⛔"}


def normaliser_ligne(ligne: str) -> str:
    """Unicode NFC, blanks collapsed, a leading list bullet removed: the unit of comparison."""
    texte = re.sub(r"\s+", " ", unicodedata.normalize("NFC", ligne).strip())
    for puce in _PUCES:
        if texte.startswith(puce):
            return texte[len(puce) :].strip()
    return texte


def lignes_du_cahier(texte: str) -> list[str]:
    return [normaliser_ligne(ligne) for ligne in texte.splitlines() if ligne.strip()]


def lire_cahier(chemin: Path) -> str:
    """Read a copy of the specification saved as UTF-8 text (with or without a byte-order mark)."""
    try:
        return chemin.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise ConfigurationError(f"specification text not found: {chemin}") from exc
    except UnicodeDecodeError as exc:
        raise ConfigurationError(f"{chemin} is not UTF-8 text: save it as « Texte (UTF-8) »") from exc


def empreinte_du_cahier(texte: str) -> str:
    """SHA-256 of the normalised non-empty lines: stable across line endings and indentation."""
    return hashlib.sha256("\n".join(lignes_du_cahier(texte)).encode("utf-8")).hexdigest()


# ================================================================================ file models
class _Modele(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _Champs(_Modele):
    statut: Statut | None = None
    phase: int | None = Field(default=None, ge=0, le=8)
    preuves: tuple[str, ...] = ()
    essai_reel: str | None = None
    controle: str | None = None
    reste: str | None = None
    depend_de: tuple[str, ...] = ()
    note: str | None = None


class _ExigenceFichier(_Champs):
    texte: str = Field(min_length=1)
    lignes_associees: tuple[str, ...] = ()


class _SectionFichier(_Modele):
    id: str = Field(pattern=r"^[0-9A-Za-z][0-9A-Za-z.\-]*$")
    titre: str = Field(min_length=1)
    debut: str = Field(min_length=1)
    structure: tuple[str, ...] = ()
    defaut: _Champs = _Champs()
    exigences: tuple[_ExigenceFichier | str, ...] = ()


class _ChapitreFichier(_Modele):
    chapitre: str = Field(min_length=1)
    titre: str = Field(min_length=1)
    sections: tuple[_SectionFichier, ...] = Field(min_length=1)


class Reference(_Modele):
    titre: str
    recu_le: str
    empreinte_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    lignes: int = Field(gt=0)


class _RegistreFichier(_Modele):
    schema_version: Literal[1]
    reference: Reference
    dependances: dict[str, str]


# ============================================================================ resolved objects
@dataclass(frozen=True, slots=True)
class Exigence:
    id: str
    chapitre: str
    section: str
    texte: str
    statut: Statut
    phase: int | None = None
    lignes_associees: tuple[str, ...] = ()
    preuves: tuple[str, ...] = ()
    essai_reel: str | None = None
    controle: str | None = None
    reste: str | None = None
    depend_de: tuple[str, ...] = ()
    note: str | None = None

    @property
    def tests(self) -> tuple[str, ...]:
        return tuple(p for p in self.preuves if _PREUVE_TEST.match(p))


@dataclass(frozen=True, slots=True)
class Section:
    id: str
    chapitre: str
    titre: str
    debut: str
    structure: tuple[str, ...]
    exigences: tuple[Exigence, ...]

    def lignes(self) -> list[str]:
        """Every specification line this section accounts for (heading included)."""
        lignes = [self.debut, *self.structure]
        for exigence in self.exigences:
            lignes += [exigence.texte, *exigence.lignes_associees]
        return [normaliser_ligne(ligne) for ligne in lignes]


@dataclass(frozen=True, slots=True)
class Chapitre:
    numero: str
    titre: str
    sections: tuple[Section, ...]

    @property
    def exigences(self) -> tuple[Exigence, ...]:
        return tuple(e for s in self.sections for e in s.exigences)


@dataclass(frozen=True, slots=True)
class Registre:
    reference: Reference
    dependances: Mapping[str, str]
    chapitres: tuple[Chapitre, ...]

    @property
    def sections(self) -> tuple[Section, ...]:
        return tuple(s for c in self.chapitres for s in c.sections)

    @property
    def exigences(self) -> tuple[Exigence, ...]:
        return tuple(e for c in self.chapitres for e in c.exigences)

    @property
    def nombre_de_lignes(self) -> int:
        return sum(len(s.lignes()) for s in self.sections)


def compter(exigences: Iterable[Exigence]) -> Counter[Statut]:
    return Counter(e.statut for e in exigences)


def _resoudre(chapitre: str, section: _SectionFichier) -> Section:
    exigences = []
    for rang, brute in enumerate(section.exigences, start=1):
        source: _Champs
        associees: tuple[str, ...]
        if isinstance(brute, str):  # inherits every field of the section's defaults
            source, texte, associees = section.defaut, brute, ()
        else:  # written in full: inherits nothing
            source, texte, associees = brute, brute.texte, brute.lignes_associees
        if source.statut is None:
            raise ConfigurationError(f"section {section.id}: no status for {texte!r}")
        exigences.append(
            Exigence(
                id=f"{section.id}.{rang:02d}",
                chapitre=chapitre,
                section=section.id,
                texte=texte,
                statut=source.statut,
                phase=source.phase,
                lignes_associees=associees,
                preuves=source.preuves,
                essai_reel=source.essai_reel,
                controle=source.controle,
                reste=source.reste,
                depend_de=source.depend_de,
                note=source.note,
            )
        )
    return Section(section.id, chapitre, section.titre, section.debut, section.structure, tuple(exigences))


def charger_registre(racine: Path, dossier: Path = REGISTRE_DIR) -> Registre:
    """Load ``docs/conformite``: ``00_registre.yaml`` then the chapter files in name order."""
    base = racine / dossier
    try:
        entete = _RegistreFichier.model_validate(load_yaml_file(base / ENTETE_REGISTRE))
        chapitres = []
        for chemin in sorted(base.glob("*.yaml")):
            if chemin.name == ENTETE_REGISTRE:
                continue
            fichier = _ChapitreFichier.model_validate(load_yaml_file(chemin))
            sections = tuple(_resoudre(fichier.chapitre, s) for s in fichier.sections)
            chapitres.append(Chapitre(fichier.chapitre, fichier.titre, sections))
    except ValidationError as exc:
        raise ConfigurationError(f"invalid conformity registry under {base}: {exc}") from exc
    if not chapitres:
        raise ConfigurationError(f"no chapter file under {base}")
    return Registre(entete.reference, dict(entete.dependances), tuple(chapitres))


# ============================================================================ internal checks
def _fonctions_de_test(chemin: Path, cache: dict[Path, frozenset[str]]) -> frozenset[str]:
    if chemin not in cache:
        arbre = ast.parse(chemin.read_text(encoding="utf-8"), filename=str(chemin))
        cache[chemin] = frozenset(
            noeud.name
            for noeud in arbre.body
            if isinstance(noeud, ast.FunctionDef | ast.AsyncFunctionDef) and noeud.name.startswith("test_")
        )
    return cache[chemin]


def problemes_internes(registre: Registre, racine: Path) -> list[str]:
    """Every incoherence of the registry, in French. An empty list means the registry is sound."""
    problemes: list[str] = []
    vus: set[str] = set()
    cache: dict[Path, frozenset[str]] = {}
    for section in registre.sections:
        if section.id in vus:
            problemes.append(f"section {section.id} : identifiant en double")
        vus.add(section.id)
    for e in registre.exigences:
        prefixe = f"{e.id} « {e.texte[:60]} »"
        if e.statut is Statut.FAIT and not (e.tests or e.essai_reel or e.controle):
            problemes.append(f"{prefixe} : FAIT sans test, sans essai réel et sans contrôle")
        if e.statut is Statut.PARTIEL:
            if not e.reste:
                problemes.append(f"{prefixe} : PARTIEL sans « reste » (ce qui manque)")
            if not (e.preuves or e.essai_reel or e.controle):
                problemes.append(f"{prefixe} : PARTIEL sans rien de réalisé à citer")
        if e.statut is Statut.BLOQUE and not e.depend_de:
            problemes.append(f"{prefixe} : BLOQUE sans dépendance externe")
        if e.statut is Statut.A_FAIRE:
            if e.phase is None:
                problemes.append(f"{prefixe} : A_FAIRE sans phase prévue")
            if e.preuves or e.essai_reel or e.controle:
                problemes.append(f"{prefixe} : A_FAIRE avec des preuves (devrait être PARTIEL)")
        for cle in e.depend_de:
            if cle not in registre.dependances:
                problemes.append(f"{prefixe} : dépendance inconnue {cle!r}")
        for preuve in e.preuves:
            test = _PREUVE_TEST.match(preuve)
            chemin = racine / (test["fichier"] if test else preuve)
            if not chemin.exists():
                problemes.append(f"{prefixe} : preuve introuvable {preuve}")
            elif test and test["fonction"] not in _fonctions_de_test(chemin, cache):
                problemes.append(f"{prefixe} : test introuvable {preuve}")
    if registre.nombre_de_lignes != registre.reference.lignes:
        problemes.append(
            f"le registre couvre {registre.nombre_de_lignes} lignes, le cahier de référence en compte "
            f"{registre.reference.lignes}"
        )
    return problemes


# =============================================================================== coverage check
@dataclass(frozen=True, slots=True)
class EcartSection:
    section: str
    manquantes: tuple[str, ...]
    en_trop: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RapportCouverture:
    lignes_cahier: int
    lignes_rattachees: int
    meme_empreinte: bool
    debuts_introuvables: tuple[str, ...] = ()
    hors_section: tuple[str, ...] = ()
    ecarts: tuple[EcartSection, ...] = field(default=())

    @property
    def complet(self) -> bool:
        return not (self.debuts_introuvables or self.hors_section or self.ecarts)


def verifier_couverture(texte_cahier: str, registre: Registre) -> RapportCouverture:
    """Check, line by line and in order, that the registry accounts for the whole specification."""
    lignes = lignes_du_cahier(texte_cahier)
    debuts: list[tuple[Section, int]] = []
    introuvables: list[str] = []
    curseur = 0
    for section in registre.sections:
        debut = normaliser_ligne(section.debut)
        try:
            position = lignes.index(debut, curseur)
        except ValueError:
            introuvables.append(section.id)
            continue
        debuts.append((section, position))
        curseur = position + 1
    hors_section = tuple(lignes[: debuts[0][1]]) if debuts else tuple(lignes)
    ecarts = []
    rattachees = 0
    for rang, (section, position) in enumerate(debuts):
        fin = debuts[rang + 1][1] if rang + 1 < len(debuts) else len(lignes)
        attendu, observe = Counter(section.lignes()), Counter(lignes[position:fin])
        rattachees += sum((attendu & observe).values())
        manquantes, en_trop = observe - attendu, attendu - observe
        if manquantes or en_trop:
            ecarts.append(EcartSection(section.id, tuple(manquantes.elements()), tuple(en_trop.elements())))
    return RapportCouverture(
        lignes_cahier=len(lignes),
        lignes_rattachees=rattachees,
        meme_empreinte=empreinte_du_cahier(texte_cahier) == registre.reference.empreinte_sha256,
        debuts_introuvables=tuple(introuvables),
        hors_section=hors_section,
        ecarts=tuple(ecarts),
    )


# ============================================================================ markdown matrix
def _cellule(texte: str) -> str:
    return texte.replace("|", "\\|").replace("\n", " ")


def _court(preuve: str) -> str:
    test = _PREUVE_TEST.match(preuve)
    if test:
        return f"`{Path(test['fichier']).name}::{test['fonction']}`"
    return f"`{preuve}`"


def _justification(e: Exigence) -> str:
    morceaux = []
    if e.preuves:
        morceaux.append("Preuves : " + ", ".join(_court(p) for p in e.preuves))
    if e.essai_reel:
        morceaux.append(f"Essai réel : {e.essai_reel}")
    if e.controle:
        morceaux.append(f"Contrôle : {e.controle}")
    if e.reste:
        morceaux.append(f"**Reste :** {e.reste}")
    if e.depend_de:
        morceaux.append("**Dépend de :** " + ", ".join(e.depend_de))
    if e.note:
        morceaux.append(f"Note : {e.note}")
    return "<br>".join(_cellule(m) for m in morceaux)


def _ligne_compte(titre: str, exigences: tuple[Exigence, ...]) -> str:
    compte = compter(exigences)
    cellules = " | ".join(str(compte[s]) for s in Statut)
    return f"| {titre} | {len(exigences)} | {cellules} |"


def rendre_markdown(registre: Registre) -> str:
    """The readable matrix (French). Deterministic: the same registry always gives the same bytes."""
    ref = registre.reference
    toutes = registre.exigences
    compte = compter(toutes)
    md: list[str] = [
        "# 09 - Matrice de conformité au cahier des charges",
        "",
        "> Fichier **généré** à partir de `docs/conformite/*.yaml` par `uv run fluxes conformite --ecrire`.",
        "> Ne pas le modifier à la main : un test vérifie qu'il correspond exactement au registre.",
        "",
        f"Référence : {ref.titre} (reçu le {ref.recu_le}, {ref.lignes} lignes non vides, "
        f"empreinte SHA-256 `{ref.empreinte_sha256[:16]}…`).",
        "",
        "## Comment lire cette matrice",
        "",
        "Chaque ligne de votre cahier des charges y figure, avec un état :",
        "",
        f"* {_SYMBOLES[Statut.FAIT]} **Fait** : réalisé et vérifié par un test automatique, un essai sur "
        "données réelles ou, pour un document ou une règle de travail, un contrôle explicite ;",
        f"* {_SYMBOLES[Statut.PARTIEL]} **Partiel** : une partie existe (preuves citées), « Reste » dit ce "
        "qui manque ;",
        f"* {_SYMBOLES[Statut.A_FAIRE]} **À faire** : pas encore commencé, phase prévue indiquée ;",
        f"* {_SYMBOLES[Statut.BLOQUE]} **Bloqué** : impossible d'avancer sans un élément extérieur "
        "(« Dépend de »).",
        "",
        "Les titres et les lignes d'introduction (« Analyser : », « Détecter : »...) sont rattachés à "
        "leur section sans état propre.",
        "",
        "## Comment la vérifier vous-même",
        "",
        "Trois contrôles automatiques, relancés à chaque exécution des tests, empêchent cette matrice "
        "de mentir :",
        "",
        "1. chaque preuve citée (fichier ou test) doit exister, et rien n'est marqué « Fait » sans test, "
        "essai réel ou contrôle ;",
        f"2. la couverture : la copie exacte de votre cahier (`{CAHIER_REFERENCE.as_posix()}`) est "
        "comparée au registre ligne à ligne et dans l'ordre : aucune ligne oubliée, aucune ligne "
        "inventée ;",
        "3. ce document est régénéré à partir du registre et comparé au fichier enregistré.",
        "",
        "Depuis `C:\\FLUXES\\fluxes`, en PowerShell :",
        "",
        "```powershell",
        "uv run fluxes conformite",
        "```",
        "",
        "Pour vérifier que cette copie est bien votre texte, enregistrez votre propre exemplaire au "
        "format « Texte (UTF-8) » puis comparez-le ; « texte identique à la référence : oui » prouve "
        "qu'il s'agit du même texte, ligne pour ligne :",
        "",
        "```powershell",
        'uv run fluxes conformite --cahier "C:\\FLUXES\\mon_cahier_des_charges.txt"',
        "```",
        "",
        "## Synthèse",
        "",
        f"{len(toutes)} exigences : {compte[Statut.FAIT]} faites, {compte[Statut.PARTIEL]} partielles, "
        f"{compte[Statut.A_FAIRE]} à faire, {compte[Statut.BLOQUE]} bloquées.",
        "",
        "| Chapitre | Exigences | " + " | ".join(f"{_SYMBOLES[s]} {LIBELLES[s]}" for s in Statut) + " |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    md += [_ligne_compte(f"{c.numero}. {c.titre}", c.exigences) for c in registre.chapitres]
    md += [_ligne_compte("**Total**", toutes), ""]
    md += [
        "## Éléments extérieurs attendus",
        "",
        "| Dépendance | Ce qu'il faut | Exigences concernées |",
        "|---|---|---:|",
    ]
    for cle, description in registre.dependances.items():
        nombre = sum(1 for e in toutes if cle in e.depend_de)
        md.append(f"| `{cle}` | {_cellule(description)} | {nombre} |")
    md.append("")
    md += ["## Détail", ""]
    for chapitre in registre.chapitres:
        md += [f"### {chapitre.numero}. {chapitre.titre}", ""]
        for section in chapitre.sections:
            if not section.exigences:
                continue
            md += [
                f"#### {section.id} — {section.titre}",
                "",
                "| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |",
                "|---|---|---|---:|---|",
            ]
            for e in section.exigences:
                texte = " / ".join((e.texte, *e.lignes_associees))
                phase = "" if e.phase is None else str(e.phase)
                etat = f"{_SYMBOLES[e.statut]} {LIBELLES[e.statut]}"
                md.append(f"| {e.id} | {_cellule(texte)} | {etat} | {phase} | {_justification(e)} |")
            md.append("")
    return "\n".join(md)
