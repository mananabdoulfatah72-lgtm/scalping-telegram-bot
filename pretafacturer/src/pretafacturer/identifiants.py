"""Numéros SIREN, SIRET et TVA : nettoyage et clés de contrôle.

Une clé juste prouve que le numéro est bien formé, pas que l'entreprise existe : seul le registre
de l'État le confirme (voir registre.py).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

SIREN_LA_POSTE = "356000000"
SCIENTIFIQUE = re.compile(r"^\d(?:[.,]\d+)?E\+?\d{1,2}$", re.I)
# Longueur du numéro après les deux lettres du pays (format seulement, sans interroger VIES).
TVA_PAR_PAYS = {
    "AT": r"U\d{8}", "BE": r"[01]\d{9}", "BG": r"\d{9,10}", "CY": r"\d{8}[A-Z]", "CZ": r"\d{8,10}", "DE": r"\d{9}",
    "DK": r"\d{8}", "EE": r"\d{9}", "EL": r"\d{9}", "ES": r"[A-Z0-9]\d{7}[A-Z0-9]", "FI": r"\d{8}", "HR": r"\d{11}",
    "HU": r"\d{8}", "IE": r"\d[A-Z0-9+*]\d{5}[A-Z]{1,2}", "IT": r"\d{11}", "LT": r"\d{9}|\d{12}", "LU": r"\d{8}",
    "LV": r"\d{11}", "MT": r"\d{8}", "NL": r"[A-Z0-9+*]{12}", "PL": r"\d{10}", "PT": r"\d{9}", "RO": r"\d{2,10}",
    "SE": r"\d{12}", "SI": r"\d{8}", "SK": r"\d{10}", "XI": r"\d{9}|\d{12}|GD\d{3}|HA\d{3}",
}  # fmt: skip


def luhn(numero: str) -> bool:
    """Clé de contrôle de Luhn (SIREN et SIRET)."""
    if not numero.isascii() or not numero.isdigit():
        return False
    total = 0
    for i, c in enumerate(reversed(numero)):
        n = int(c)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def siren_valide(siren: str) -> bool:
    return len(siren) == 9 and luhn(siren) and siren != "0" * 9


def siret_valide(siret: str) -> bool:
    if len(siret) != 14 or not siret.isascii() or not siret.isdigit():
        return False
    if siret.startswith(SIREN_LA_POSTE) and siret != SIREN_LA_POSTE + "00048":
        # Les bureaux de La Poste suivent une règle à part : somme des chiffres multiple de 5.
        return sum(map(int, siret)) % 5 == 0
    return luhn(siret) and siren_valide(siret[:9])


def cle_tva(siren: str) -> str:
    """Clé du numéro de TVA français : (12 + 3 × (SIREN modulo 97)) modulo 97."""
    return f"{(12 + 3 * (int(siren) % 97)) % 97:02d}"


def tva_francaise(siren: str) -> str:
    """Numéro de TVA calculé d'après le SIREN. Le calcul ne dit pas si l'entreprise est assujettie."""
    return f"FR{cle_tva(siren)}{siren}"


def tva_valide(tva: str) -> bool:
    if tva.startswith("FR"):
        if not re.fullmatch(r"FR[0-9A-HJ-NP-Z]{2}\d{9}", tva) or not siren_valide(tva[4:]):
            return False
        # Les clés avec une lettre existent (autre formule) : seul leur format est contrôlé.
        return not tva[2:4].isdigit() or tva[2:4] == cle_tva(tva[4:])
    motif = TVA_PAR_PAYS.get("EL" if tva[:2] == "GR" else tva[:2])
    return bool(motif and re.fullmatch(motif, tva[2:]))


def en_texte(valeur: object) -> str:
    """Valeur d'une cellule en texte, sans les artefacts d'Excel (« 504090457.0 », « 5,04E+08 »)."""
    if valeur is None:
        return ""
    if isinstance(valeur, bool):
        return "oui" if valeur else "non"
    if isinstance(valeur, float) and valeur.is_integer() and abs(valeur) < 1e15:
        return str(int(valeur))
    texte = str(valeur).replace("\u00a0", " ").replace("\u202f", " ").strip()
    if re.fullmatch(r"\d+\.0", texte):
        return texte[:-2]
    if SCIENTIFIQUE.match(texte):
        try:
            nombre = Decimal(texte.replace(",", ".").upper())
        except InvalidOperation:
            return texte
        if nombre == nombre.to_integral_value():
            return str(int(nombre))
    return texte


def arrondi_par_excel(texte: str) -> bool:
    """« 5,04E+13 » : Excel a perdu la fin du numéro, il est irrécupérable."""
    texte = str(texte).strip()
    if not SCIENTIFIQUE.match(texte):
        return False
    mantisse, _, puissance = texte.upper().replace("+", "").partition("E")
    return len(re.sub(r"\D", "", mantisse)) <= int(puissance)


@dataclass
class Identifiants:
    siren: str = ""
    siret: str = ""
    tva: str = ""
    remarques: list[str] = field(default_factory=list)


def _numeros(texte: str, longueurs: tuple[int, ...]) -> str:
    """Le numéro écrit dans la cellule, même avec des espaces, des points ou un mot devant."""
    for bloc in re.findall(r"\d[\d .\-/]*\d|\d", texte):
        chiffres = re.sub(r"\D", "", bloc)
        if len(chiffres) in longueurs:
            return chiffres
    tout = re.sub(r"\D", "", texte)
    return tout if len(tout) in longueurs else ""


def _zeros_perdus(chiffres: str, longueur: int) -> str:
    """Excel efface les zéros au début d'un nombre : on les remet si la clé tombe juste."""
    complet = chiffres.zfill(longueur)
    if longueur - 2 <= len(chiffres) < longueur and (siren_valide(complet) if longueur == 9 else siret_valide(complet)):
        return complet
    return ""


def lire(siren_brut: object = "", siret_brut: object = "", tva_brute: object = "") -> Identifiants:
    """Met de l'ordre dans les trois cellules : bon numéro au bon endroit, contradictions signalées.

    Rien n'est inventé : un SIREN n'est déduit que d'un SIRET ou d'un numéro de TVA valides.
    """
    r = Identifiants()
    a, b, t = en_texte(siren_brut), en_texte(siret_brut), en_texte(tva_brute)
    for brut in (siren_brut, siret_brut):
        if isinstance(brut, str) and arrondi_par_excel(brut):
            r.remarques.append("arrondi_excel")
            if brut == siren_brut:
                a = ""
            if brut == siret_brut:
                b = ""

    def ranger(texte: str, colonne: str) -> None:
        if not texte or not re.search(r"\d", texte):
            return
        sans_espace = re.sub(r"[\s.\-]", "", texte).upper()
        if re.fullmatch(r"FR[0-9A-Z]{2}\d{9}", sans_espace):  # un numéro de TVA dans la mauvaise colonne
            if not r.tva:
                r.tva = sans_espace
                r.remarques.append("tva_mal_rangee")
            return
        n = _numeros(texte, (14,)) or _numeros(texte, (9,))
        if not n:
            n = _numeros(texte, (12, 13))
            n = _zeros_perdus(n, 14) if n else ""
        if not n:
            n = _numeros(texte, (7, 8))
            n = _zeros_perdus(n, 9) if n else ""
            if n:
                r.remarques.append("zeros_remis")
        elif len(n) == 14 and len(re.sub(r"\D", "", texte)) < 14:
            r.remarques.append("zeros_remis")
        if not n:
            r.remarques.append(f"{colonne}_illisible")
        elif len(n) == 14:
            if not siret_valide(n):
                r.remarques.append("siret_invalide")
            elif not r.siret:
                r.siret = n
            elif r.siret != n:
                r.remarques.append("deux_sirets")
        elif not siren_valide(n):
            r.remarques.append("siren_invalide")
        elif not r.siren:
            r.siren = n
        elif r.siren != n:
            r.remarques.append("deux_sirens")

    ranger(b, "siret")
    ranger(a, "siren")
    if t and re.search(r"[0-9]", t):
        propre = re.sub(r"[^0-9A-Z+*]", "", t.upper())
        if re.fullmatch(r"\d{11}", propre) and siren_valide(propre[2:]) and propre[:2] == cle_tva(propre[2:]):
            propre = "FR" + propre
        if propre.startswith("GR"):
            propre = "EL" + propre[2:]
        if tva_valide(propre):
            r.tva = propre
        else:
            r.tva = r.tva or ""
            r.remarques.append("tva_invalide")
    if r.tva and not tva_valide(r.tva):
        r.remarques.append("tva_invalide")
        r.tva = ""

    if r.siret and r.siren and r.siret[:9] != r.siren:
        r.remarques.append("siren_siret_differents")
    if r.siret and not r.siren:
        r.siren = r.siret[:9]
    if r.tva.startswith("FR"):
        if r.siren and r.tva[4:] != r.siren:
            r.remarques.append("tva_autre_entreprise")
        elif not r.siren:
            r.siren = r.tva[4:]
            r.remarques.append("siren_deduit_tva")
    r.remarques = list(dict.fromkeys(r.remarques))
    return r


def afficher_siren(siren: str) -> str:
    return f"{siren[:3]} {siren[3:6]} {siren[6:]}" if len(siren) == 9 else siren


def afficher_siret(siret: str) -> str:
    return f"{afficher_siren(siret[:9])} {siret[9:]}" if len(siret) == 14 else siret
