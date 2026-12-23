"""Lecture d'un fichier clients Excel ou CSV : encodage, séparateur, ligne de titres, rôle des colonnes."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime

from . import texte as t
from .identifiants import arrondi_par_excel, en_texte

TAILLE_MAX = 20 * 1024 * 1024
DEPLIE_MAX = 400 * 1024 * 1024
LIGNES_MAX = 20_000
COLONNES_MAX = 150

ROLES = {
    "nom": "Nom du client", "siren": "SIREN", "siret": "SIRET", "tva": "N° de TVA", "adresse": "Adresse",
    "adresse2": "Complément d'adresse", "cp": "Code postal", "ville": "Ville", "pays": "Pays", "email": "E-mail",
    "telephone": "Téléphone", "contact": "Nom du contact", "type": "Professionnel ou particulier", "code": "Code client",
}  # fmt: skip

# Titres reconnus, du plus précis au plus vague. Comparés sans accent, sans ponctuation, en majuscules.
SYNONYMES = {
    "siret": ["SIRET", "NUMERO SIRET", "NO SIRET", "N SIRET", "NUM SIRET", "CODE SIRET", "SIRET CLIENT"],
    "siren": ["SIREN", "NUMERO SIREN", "NO SIREN", "N SIREN", "NUM SIREN", "RCS", "SIREN SIRET", "SIRET SIREN", "SIREN CLIENT", "IDENTIFIANT SIREN"],
    "tva": ["TVA INTRACOMMUNAUTAIRE", "TVA INTRACOM", "TVA INTRA", "N TVA", "NO TVA", "NUMERO DE TVA", "NUMERO TVA", "NUM TVA", "N DE TVA", "VAT", "VAT NUMBER", "TVA", "IDENTIFIANT TVA"],
    "nom": ["RAISON SOCIALE", "DENOMINATION SOCIALE", "DENOMINATION", "NOM DU CLIENT", "NOM CLIENT", "NOM SOCIETE", "NOM DE LA SOCIETE", "NOM ENTREPRISE", "NOM DE L ENTREPRISE", "CLIENT", "SOCIETE", "ENTREPRISE", "INTITULE", "NOM TIERS", "TIERS", "COMPANY", "COMPANY NAME", "NOM COMPLET", "NOM"],
    "cp": ["CODE POSTAL", "CP", "C P", "CODEPOSTAL", "CODE POSTAL FACTURATION", "ZIP", "POSTAL CODE", "POSTCODE", "CP FACTURATION"],
    "ville": ["VILLE", "COMMUNE", "LOCALITE", "CITY", "VILLE FACTURATION", "CP VILLE", "CODE POSTAL VILLE", "CODE POSTAL ET VILLE"],
    "adresse2": ["COMPLEMENT D ADRESSE", "COMPLEMENT ADRESSE", "COMPLEMENT", "ADRESSE 2", "ADRESSE2", "ADRESSE LIGNE 2", "SUITE ADRESSE"],
    "adresse": ["ADRESSE DE FACTURATION", "ADRESSE FACTURATION", "ADRESSE 1", "ADRESSE1", "ADRESSE LIGNE 1", "ADRESSE POSTALE", "ADRESSE", "RUE", "VOIE", "ADDRESS", "STREET"],
    "pays": ["PAYS", "COUNTRY", "CODE PAYS", "PAYS FACTURATION"],
    "email": ["E MAIL", "EMAIL", "MAIL", "COURRIEL", "ADRESSE MAIL", "ADRESSE E MAIL", "ADRESSE EMAIL", "EMAIL FACTURATION", "MAIL FACTURATION"],
    "telephone": ["TELEPHONE", "TEL", "TELEPHONE FIXE", "PORTABLE", "MOBILE", "PHONE", "NUMERO DE TELEPHONE", "N TELEPHONE", "TEL 1"],
    "contact": ["CONTACT", "NOM DU CONTACT", "NOM CONTACT", "INTERLOCUTEUR", "RESPONSABLE", "CONTACT PRINCIPAL"],
    "type": ["TYPE", "TYPE DE CLIENT", "TYPE CLIENT", "CATEGORIE", "PROFESSIONNEL OU PARTICULIER", "CIVILITE", "PRO PARTICULIER", "TYPE DE TIERS"],
    "code": ["CODE CLIENT", "CODE TIERS", "REFERENCE CLIENT", "REF CLIENT", "NUMERO CLIENT", "N CLIENT", "NO CLIENT", "NUM CLIENT", "COMPTE", "COMPTE CLIENT", "NUMERO DE COMPTE", "N COMPTE", "CODE", "REFERENCE", "REF", "ID"],
}  # fmt: skip


class ErreurLecture(Exception):
    """Fichier illisible, avec une explication utile à l'écran."""


@dataclass
class Tableau:
    titres: list[str]
    lignes: list[list[str]]
    numeros: list[int]  # numéro de chaque ligne dans le fichier d'origine
    feuille: str = ""
    feuilles: list[str] = field(default_factory=list)
    remarques: list[str] = field(default_factory=list)


def _cellule(v: object) -> str:
    if isinstance(v, datetime):
        return v.strftime("%d/%m/%Y") if (v.hour, v.minute, v.second) == (0, 0, 0) else v.strftime("%d/%m/%Y %H:%M")
    if isinstance(v, date):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, str) and arrondi_par_excel(v):
        return v.strip()  # gardé tel quel : le contrôle dira que la fin du numéro est perdue
    return re.sub(r"[ \t]+", " ", en_texte(v))


def _decoder(octets: bytes) -> str:
    if octets.startswith((b"\xff\xfe", b"\xfe\xff")):
        return octets.decode("utf-16")
    try:
        return octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        return octets.decode("cp1252", errors="replace")


def _separateur(texte: str) -> str:
    """Le séparateur qui donne le même nombre de colonnes (au moins deux) sur le plus de lignes."""
    extrait = "\n".join(texte.splitlines()[:60])
    meilleur, note = ";", -1.0
    for s in (";", "\t", ",", "|"):
        largeurs = [len(r) for r in csv.reader(io.StringIO(extrait), delimiter=s) if any(c.strip() for c in r)]
        if not largeurs:
            continue
        courante = max(set(largeurs), key=largeurs.count)
        if courante < 2:
            continue
        n = largeurs.count(courante) / len(largeurs) + min(courante, 12) / 100
        if n > note:
            meilleur, note = s, n
    return meilleur


def _brut_csv(octets: bytes) -> list[list[str]]:
    if b"\x00" in octets[:4096] and not octets.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ErreurLecture("Ce fichier n'est pas un tableau lisible. Enregistrez-le en .xlsx ou en .csv puis recommencez.")
    texte = _decoder(octets)
    premiere = texte.split("\n", 1)[0].strip()
    impose = re.fullmatch(r"sep=(.)", premiere)  # première ligne « sep=; » ajoutée pour Excel
    s = impose[1] if impose else _separateur(texte)
    csv.field_size_limit(1_000_000)
    try:
        lignes = [[_cellule(c) for c in r] for r in csv.reader(io.StringIO(texte, newline=""), delimiter=s)]
    except csv.Error as e:
        raise ErreurLecture("Le fichier CSV est abîmé : une ligne ne se termine pas correctement. Ouvrez-le dans Excel et enregistrez-le en .xlsx.") from e
    return [[]] + lignes[1:] if impose else lignes


def _brut_excel(octets: bytes, feuille: str) -> tuple[list[list[str]], str, list[str]]:
    import openpyxl
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        with zipfile.ZipFile(io.BytesIO(octets)) as z:
            if sum(i.file_size for i in z.infolist()) > DEPLIE_MAX:
                raise ErreurLecture("Ce classeur est trop gros une fois ouvert. Gardez seulement la feuille des clients.")
        classeur = openpyxl.load_workbook(io.BytesIO(octets), read_only=True, data_only=True)
    except (zipfile.BadZipFile, InvalidFileException, KeyError, ValueError, OSError) as e:
        raise ErreurLecture("Ce classeur Excel est abîmé ou protégé. Ouvrez-le dans Excel et enregistrez-le au format .xlsx, sans mot de passe.") from e
    try:
        noms = [f.title for f in classeur.worksheets]
        if not noms:
            raise ErreurLecture("Ce classeur ne contient aucune feuille de données.")

        def lire(nom: str) -> list[list[str]]:
            f = classeur[nom]
            f.reset_dimensions()  # certains logiciels écrivent une taille fausse
            lignes: list[list[str]] = []
            for ligne in f.iter_rows(values_only=True):
                lignes.append([_cellule(c) for c in ligne[:COLONNES_MAX]])
                if len(lignes) > LIGNES_MAX + 50:
                    break
            return lignes

        if feuille in noms:
            return lire(feuille), feuille, noms
        # Sans choix : la feuille qui ressemble le plus à une liste de clients.
        essais = [(lire(n), n) for n in noms[:12]]
        lignes, choisie = max(essais, key=lambda x: (_note_titres(x[0]), sum(any(l) for l in x[0])))
        return lignes, choisie, noms
    finally:
        classeur.close()


def _propre(titre: str) -> str:
    return re.sub(r"\s+", " ", t.majuscules(titre.replace("°", " ").replace("º", " ")))


def _roles_du_titre(titre: str) -> list[tuple[int, str]]:
    """Rôles possibles d'un titre, avec une note : 100 pour un titre exact, moins pour un titre qui le contient."""
    p = _propre(titre)
    if not p:
        return []
    notes = []
    for role, mots in SYNONYMES.items():
        for rang, m in enumerate(mots):
            if p == m:
                notes.append((100 - rang, role))
                break
            if len(m) >= 3 and re.search(rf"\b{re.escape(m)}\b", p):
                notes.append((60 - rang - abs(len(p) - len(m)) // 3, role))
                break
    return sorted(notes, reverse=True)


def _note_titres(lignes: list[list[str]]) -> int:
    return max((sum(1 for c in l if _roles_du_titre(c)[:1] and _roles_du_titre(c)[0][0] >= 80) for l in lignes[:25]), default=0)


def _ligne_de_titres(lignes: list[list[str]]) -> int:
    """Indice de la ligne de titres parmi les 25 premières, ou -1 s'il n'y en a pas."""
    notes = []
    for i, ligne in enumerate(lignes[:25]):
        connus = {r[0][1] for c in ligne if (r := _roles_du_titre(c)) and r[0][0] >= 55}
        # Une ligne de données peut contenir « SARL » ou « Rue » : un vrai titre ne contient pas de longs chiffres.
        chiffres = sum(1 for c in ligne if re.search(r"\d{4,}|@", c))
        notes.append((len(connus) - 2 * chiffres, -i, i))
    if not notes:
        return -1
    note, _, i = max(notes)
    return i if note >= 2 or (note >= 1 and sum(1 for c in lignes[i] if c) <= 2) else -1


def lire_fichier(nom: str, octets: bytes, feuille: str = "") -> Tableau:
    if len(octets) > TAILLE_MAX:
        raise ErreurLecture(f"Ce fichier dépasse {TAILLE_MAX // 1024 // 1024} Mo.")
    if not octets.strip():
        raise ErreurLecture("Ce fichier est vide.")
    if octets.startswith(b"\xd0\xcf\x11\xe0"):
        raise ErreurLecture("Ancien format Excel (.xls) ou classeur protégé par un mot de passe. Dans Excel : Fichier, Enregistrer sous, « Classeur Excel (.xlsx) », sans mot de passe.")
    feuilles: list[str] = []
    if octets.startswith(b"PK"):
        if nom.lower().endswith((".ods", ".numbers", ".docx")):
            raise ErreurLecture("Ce format n'est pas pris en charge. Enregistrez le tableau au format .xlsx ou .csv puis recommencez.")
        lignes, feuille, feuilles = _brut_excel(octets, feuille)
    else:
        lignes, feuille = _brut_csv(octets), ""
    if not any(any(l) for l in lignes):
        raise ErreurLecture("Aucune ligne remplie dans ce fichier.")

    i = _ligne_de_titres(lignes)
    remarques = []
    corps = [(n, l) for n, l in enumerate(lignes[i + 1 :], start=i + 2) if any(l)]
    if len(corps) > LIGNES_MAX:
        raise ErreurLecture(f"Ce fichier dépasse {LIGNES_MAX:,} lignes. Coupez-le en plusieurs fichiers.".replace(",", " "))
    largeur = max([len(l) for _, l in corps] + [len(lignes[i]) if i >= 0 else 0], default=0)
    if i >= 0:
        titres = [c or f"Colonne {k + 1}" for k, c in enumerate(lignes[i] + [""] * (largeur - len(lignes[i])))]
    else:
        titres = [f"Colonne {k + 1}" for k in range(largeur)]
        remarques.append("Aucune ligne de titres reconnue : vérifiez le rôle de chaque colonne.")
    if not corps:
        raise ErreurLecture("Ce fichier contient des titres mais aucun client.")
    vus: dict[str, int] = {}
    for k, titre in enumerate(titres):  # deux colonnes du même nom restent deux colonnes
        vus[titre] = vus.get(titre, 0) + 1
        if vus[titre] > 1:
            titres[k] = f"{titre} ({vus[titre]})"
    complets = [l + [""] * (largeur - len(l)) for _, l in corps]
    utiles = [k for k in range(largeur) if titres[k] != f"Colonne {k + 1}" or any(l[k] for l in complets)]
    return Tableau([titres[k] for k in utiles], [[l[k] for k in utiles] for l in complets], [n for n, _ in corps], feuille, feuilles, remarques)


def _part(valeurs: list[str], motif: str) -> float:
    remplies = [v for v in valeurs if v]
    return sum(1 for v in remplies if re.fullmatch(motif, v)) / len(remplies) if remplies else 0.0


def deviner_colonnes(tab: Tableau) -> dict[str, int]:
    """Rôle → numéro de colonne, d'après le titre puis le contenu. L'écran laisse toujours corriger."""
    choix: dict[str, int] = {}
    prises: set[int] = set()
    notes = sorted(((note, role, k) for k, titre in enumerate(tab.titres) for note, role in _roles_du_titre(titre)), key=lambda x: (-x[0], x[2]))
    for note, role, k in notes:
        if note >= 30 and role not in choix and k not in prises:
            choix[role] = k
            prises.add(k)
    extrait = [[l[k] for l in tab.lignes[:300]] for k in range(len(tab.titres))]
    par_contenu = {
        "email": r"[^@\s]+@[^@\s]+\.[^@\s]+", "tva": r"(?i)[A-Z]{2}\s?[0-9A-Z]{2}\s?\d{3}\s?\d{3}\s?\d{3}",
        "siret": r"\d{3}\s?\d{3}\s?\d{3}\s?\d{5}", "siren": r"\d{3}\s?\d{3}\s?\d{3}", "cp": r"\d{5}|[1-9]\d{3}",
    }  # fmt: skip
    for role, motif in par_contenu.items():
        if role in choix:
            continue
        libres = [(k, _part(extrait[k], motif)) for k in range(len(tab.titres)) if k not in prises]
        if libres and (m := max(libres, key=lambda x: x[1]))[1] >= 0.6:
            choix[role] = m[0]
            prises.add(m[0])
    if "nom" not in choix:  # à défaut, la première colonne de textes variés
        for k in range(len(tab.titres)):
            pleines = [v for v in extrait[k] if re.search(r"[A-Za-zÀ-ÿ]{3}", v)]
            if k not in prises and len(pleines) >= 0.6 * len(tab.lignes[:300]) and len(set(pleines)) >= 0.5 * len(pleines):
                choix["nom"] = k
                break
    return choix
