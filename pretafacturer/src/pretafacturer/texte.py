"""Comparaison de noms, d'adresses et de communes écrits de façons différentes."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

FORMES = {
    "SARL", "SARLU", "SAS", "SASU", "EURL", "SA", "SNC", "SCI", "SCM", "SCP", "SCOP", "SCIC", "SELARL", "SELAS", "SELAFA",
    "SELURL", "EARL", "GAEC", "SCEA", "EI", "EIRL", "GIE", "SEM", "SPL", "ETS", "ETABLISSEMENT", "ETABLISSEMENTS", "STE",
    "SOCIETE", "ENTREPRISE", "CIE", "COMPAGNIE", "ASSOCIATION", "ASSOC", "LTD", "GMBH", "BV", "SPRL", "SRL",
}  # fmt: skip
CIVILITES = {"M", "MR", "MME", "MLLE", "MONSIEUR", "MADAME", "MADEMOISELLE", "MM"}
VIDES = {"LE", "LA", "LES", "DE", "DU", "DES", "D", "L", "ET", "A", "AU", "AUX", "EN", "SUR", "THE", "OF", "AND"}
# Mots très courants dans les noms : ils comptent peu pour reconnaître une entreprise.
COURANTS = {
    "SERVICE", "SERVICES", "GROUPE", "GROUP", "FRANCE", "HOLDING", "INTERNATIONAL", "CONSEIL", "CONSEILS", "BATIMENT",
    "TRAVAUX", "TRANSPORT", "TRANSPORTS", "OUEST", "BRETAGNE", "ATLANTIQUE", "DISTRIBUTION", "GESTION", "COMMERCE",
    "RESTAURANT", "BOULANGERIE", "GARAGE", "PLOMBERIE", "ELECTRICITE", "MENUISERIE", "PEINTURE", "MACONNERIE",
    "IMMOBILIER", "IMMOBILIERE", "INDUSTRIE", "INDUSTRIES", "SOLUTIONS", "CABINET", "ATELIER", "ATELIERS", "PHARMACIE",
    "BAR", "HOTEL", "CAFE", "AGENCE", "MAISON", "CENTRE", "CLUB", "COMITE", "COMMUNE", "MAIRIE", "ECOLE", "SYNDICAT",
}  # fmt: skip
VOIES = {
    "AV": "AVENUE", "AVE": "AVENUE", "BD": "BOULEVARD", "BLD": "BOULEVARD", "BVD": "BOULEVARD", "BOUL": "BOULEVARD",
    "CH": "CHEMIN", "CHE": "CHEMIN", "CHEM": "CHEMIN", "IMP": "IMPASSE", "PL": "PLACE", "RTE": "ROUTE", "R": "RUE",
    "ALL": "ALLEE", "ALLEES": "ALLEE", "SQ": "SQUARE", "QU": "QUAI", "CRS": "COURS", "FG": "FAUBOURG", "FBG": "FAUBOURG",
    "PAS": "PASSAGE", "RES": "RESIDENCE", "LOT": "LOTISSEMENT", "ST": "SAINT", "STE": "SAINTE", "GAL": "GENERAL",
    "MAL": "MARECHAL", "DR": "DOCTEUR", "PDT": "PRESIDENT", "LD": "LIEUDIT", "HAM": "HAMEAU",
}  # fmt: skip
TYPES_DE_VOIE = {
    "RUE", "AVENUE", "BOULEVARD", "CHEMIN", "IMPASSE", "PLACE", "ROUTE", "ALLEE", "SQUARE", "QUAI", "COURS", "FAUBOURG",
    "PASSAGE", "RESIDENCE", "LOTISSEMENT", "LIEUDIT", "LIEU", "DIT", "HAMEAU", "ZONE", "ZA", "ZI", "ZAC", "PARC", "SAINT", "SAINTE",
}  # fmt: skip


def sans_accent(texte: str) -> str:
    texte = texte.replace("œ", "oe").replace("Œ", "OE").replace("æ", "ae").replace("Æ", "AE").replace("ß", "ss")
    return "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c))


def majuscules(texte: str) -> str:
    """Majuscules sans accent ni ponctuation, un seul espace entre les mots."""
    texte = sans_accent(texte).upper().replace("&", " ET ").replace("’", "'")
    texte = re.sub(r"\b((?:[A-Z]\.){2,}[A-Z]?)(?![A-Z])", lambda m: m[1].replace(".", ""), texte)  # S.A.R.L., B.C.E.A.
    return re.sub(r"[^A-Z0-9]+", " ", texte).strip()


def _organisme(texte: str) -> str:
    """Mêmes mots pour un même organisme public : « Mairie de X », « Ville de X » et « Commune de X »."""
    texte = re.sub(r"^(?:MAIRIE|VILLE|COMMUNE)(?= (?:DE|D|DU|DES|LA|LE|LES)\b)", "COMMUNE", texte)
    texte = re.sub(r"^CONSEIL (?:DEPARTEMENTAL|GENERAL)\b", "DEPARTEMENT", texte)
    return re.sub(r"^CONSEIL REGIONAL\b", "REGION", texte)


def mots_du_nom(nom: str) -> list[str]:
    """Mots qui distinguent l'entreprise : sans forme juridique, sans article, sigles recollés."""
    mots: list[str] = []
    seuls: list[str] = []

    def vider() -> None:
        if len(seuls) > 1:
            mots.append("".join(seuls))  # « L 2 P AUDIT » → « L2P AUDIT »
        elif seuls and seuls[0] not in VIDES:
            mots.append(seuls[0])
        seuls.clear()

    for mot in _organisme(majuscules(nom)).split():
        if len(mot) == 1:
            seuls.append(mot)
            continue
        vider()
        mots.append(mot)
    vider()
    utiles = [m for m in mots if m not in FORMES and m not in VIDES]
    return utiles or [m for m in mots if m not in VIDES] or mots


FAMILLES = {
    "SARL": "SARL", "SARLU": "SARL", "EURL": "SARL", "SAS": "SAS", "SASU": "SAS", "SA": "SA", "SCI": "SCI", "SNC": "SNC",
    "SELARL": "SELARL", "SELURL": "SELARL", "SELAS": "SELAS", "GAEC": "GAEC", "EARL": "EARL", "EI": "EI", "EIRL": "EI",
    "ASSOCIATION": "ASSOCIATION", "ASSOC": "ASSOCIATION",
}  # fmt: skip


def forme(nom: str) -> str:
    """Famille juridique écrite dans le nom (« EURL Untel » → « SARL »), ou rien."""
    mots = majuscules(nom).split()
    # « EI » et « SA » seulement en tête ou en fin : ailleurs, ce sont souvent des bouts de nom.
    for i, m in enumerate(mots):
        if m in FAMILLES and (m not in ("EI", "SA") or i in (0, len(mots) - 1)):
            return FAMILLES[m]
    return ""


def pour_recherche(nom: str) -> str:
    """Nom à envoyer au registre : sans forme juridique, sans parenthèses, sans civilité."""
    dehors = re.sub(r"\s*\([^()]*\)", " ", nom).strip() or nom
    mots = _organisme(majuscules(dehors)).split()
    utiles = [m for m in mots if m not in FORMES and m not in CIVILITES]
    propre = " ".join(utiles or mots)
    return propre if len(propre) >= 3 else majuscules(nom)


def variantes(nom: str) -> list[str]:
    """« CAMILLE EXEMPLE (EXEMPLE PLOMBERIE) » → le nom complet, puis chaque partie."""
    dedans = [p.strip() for p in re.findall(r"\(([^()]*)\)", nom) if p.strip()]
    dehors = re.sub(r"\s*\([^()]*\)", " ", nom).strip()
    parties = [dehors, *dedans] if dedans else [nom.strip()]
    for p in list(parties):  # nom commercial après un tiret : « SARL Untel - Le Bistrot »
        morceaux = [m.strip() for m in re.split(r"\s+[-–/]\s+", p) if len(m.strip()) > 2]
        if len(morceaux) > 1:
            parties += morceaux
    return list(dict.fromkeys(p for p in parties if p))


def _poids(mot: str) -> float:
    if mot in COURANTS:
        return 0.4
    return 0.5 if len(mot) <= 2 else 1.0


def _semblables(a: str, b: str) -> bool:
    if a == b:
        return True
    if min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 2:
        return False
    return SequenceMatcher(None, a, b).ratio() >= 0.84  # une faute de frappe, un pluriel


def _proximite_simple(a: str, b: str) -> float:
    ma, mb = mots_du_nom(a), mots_du_nom(b)
    if not ma or not mb:
        return 0.0
    if "".join(ma) == "".join(mb) or sorted(ma) == sorted(mb):
        return 1.0
    restants, commun = list(mb), 0.0
    for m in ma:
        trouve = next((x for x in restants if x == m), None) or next((x for x in restants if _semblables(m, x)), None)
        if trouve:
            restants.remove(trouve)
            commun += _poids(m) if trouve == m else 0.9 * _poids(m)
    pa, pb = sum(map(_poids, ma)), sum(map(_poids, mb))
    inclus = commun / min(pa, pb)
    partage = commun / (pa + pb - commun)
    if commun < 0.95:  # seuls des mots courants en commun : ce n'est pas un indice
        inclus *= 0.5
    mots = 0.5 * inclus + 0.5 * partage
    ca, cb = "".join(ma), "".join(mb)
    lettres = SequenceMatcher(None, ca, cb).ratio() if min(len(ca), len(cb)) >= 6 else 0.0
    return round(min(0.96, max(mots, lettres if lettres >= 0.88 else 0.0)), 3)


def proximite(a: str, b: str) -> float:
    """De 0 (rien à voir) à 1 (même nom, à la forme juridique et à la ponctuation près)."""
    return max((_proximite_simple(x, y) for x in variantes(a) for y in variantes(b)), default=0.0)


def commune(nom: str) -> str:
    """« LYON CEDEX 3 » et « Lyon » donnent « LYON » ; « St-Malo » donne « SAINT MALO »."""
    nom = re.sub(r"\bCEDEX\b.*$", "", majuscules(nom)).strip()
    nom = re.sub(r"\b\d{5}\b", "", nom)
    return " ".join({"ST": "SAINT", "STE": "SAINTE"}.get(m, m) for m in nom.split())


def voie(adresse: str) -> tuple[str, set[str]]:
    """Numéro dans la rue et mots qui distinguent la voie."""
    mots = [VOIES.get(m, m) for m in majuscules(adresse).split()]
    numero = next((m for m in mots if re.fullmatch(r"\d{1,4}[A-Z]?", m)), "")
    distinctifs = {m for m in mots if m not in TYPES_DE_VOIE and m not in VIDES and len(m) > 1 and not m[0].isdigit()}
    return numero, distinctifs


def meme_voie(a: str, b: str) -> tuple[bool, bool]:
    """(même rue, même numéro) entre deux adresses écrites différemment."""
    na, va = voie(a)
    nb, vb = voie(b)
    if not va or not vb:
        return False, False
    commun = sum(1 for m in va if any(_semblables(m, x) for x in vb))
    rue = commun / min(len(va), len(vb)) >= 0.6
    return rue, bool(rue and na and na.rstrip("ABT") == nb.rstrip("ABT"))


PAYS_FRANCE = {"", "FR", "FRA", "FRANCE", "FRANCE METROPOLITAINE", "GUADELOUPE", "MARTINIQUE", "GUYANE", "REUNION", "LA REUNION", "MAYOTTE"}


def en_france(pays: str) -> bool:
    return majuscules(pays) in PAYS_FRANCE


def code_postal(texte: str) -> str:
    """Cinq chiffres ; « 1000 » (zéro effacé par Excel) devient « 01000 » ; « F-69003 » devient « 69003 »."""
    texte = re.sub(r"^\s*(?:F|FR)\s*-?\s*(?=\d)", "", str(texte), flags=re.I)
    chiffres = re.sub(r"\D", "", texte)
    if len(chiffres) == 4 and 1 <= int(chiffres[0]) <= 9 and re.fullmatch(r"[\d\s]+", texte):
        return "0" + chiffres
    return chiffres if len(chiffres) == 5 else ""


def separer_ville(texte: str) -> tuple[str, str]:
    """« 69003 Lyon » ou « Lyon 69003 » → (« 69003 », « Lyon »)."""
    m = re.search(r"(?<!\d)(\d{5})(?!\d)", texte)
    if not m:
        return "", texte.strip()
    ville = (texte[: m.start()] + " " + texte[m.end() :]).strip(" ,;-–")
    return m[1], re.sub(r"\s+", " ", ville)


def departement(cp: str) -> str:
    if len(cp) != 5:
        return ""
    if cp.startswith(("97", "98")):
        return cp[:3]
    if cp.startswith("20"):
        return "2A" if cp < "20200" else "2B"
    return cp[:2]
