"""Liste de prospects tirée de l'annuaire officiel des entreprises (API « Recherche d'entreprises »).

Source : base Sirene de l'Insee et Registre national des entreprises, diffusés par l'État
(https://recherche-entreprises.api.gouv.fr, gratuit, sans clé). L'outil ne fait que lire, à au
plus 4 appels par seconde (la limite officielle est de 7).

Règles appliquées à chaque entreprise :
- active (non cessée), siège dans la zone demandée, 0 à 5 salariés ;
- PAS de « diffusion partielle » Sirene (articles R123-232-1 et A123-96 du Code de commerce) ;
- PAS d'opposition à la prospection commerciale inscrite au RNE (article 21 du RGPD,
  article R123-320 du Code de commerce) ;
- créée depuis au moins N ans (2 par défaut) ;
- pas déjà présente dans suivi/prospects.csv.
L'annuaire ne donne ni téléphone ni e-mail : ils se cherchent ensuite à la main (fiche Google…).
"""

from __future__ import annotations

import csv
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from .suivi import FICHIERS, creer_si_absents, lire_csv

API = "https://recherche-entreprises.api.gouv.fr/search"
AGENT = "equerre/0.1 (prospection locale ; outil open source)"
SOURCE = "Annuaire des entreprises (Sirene/RNE)"
PAR_PAGE = 25
BASCULE_NAF2025 = date(2027, 1, 1)

# Code d'activité de chaque métier : NAF rév. 2 (jusqu'au 31/12/2026) et NAF 2025 (à partir du
# 1er janvier 2027). La correspondance a été MESURÉE le 22/12/2026 dans l'annuaire, qui donnait
# alors les deux codes de chaque entreprise : sur un échantillon de 50 à 75 entreprises par
# métier, 85 à 100 % passent dans le code retenu (maçons : 72 %, les autres partent dans des
# codes partagés avec d'autres métiers, volontairement non retenus).
METIERS: dict[str, tuple[str, str, str]] = {
    # clé : (libellé, NAF rév. 2, NAF 2025)
    "plombier": ("Plombier", "43.22A", "43.22G"),
    "chauffagiste": ("Chauffagiste", "43.22B", "43.22H"),
    "electricien": ("Électricien", "43.21A", "43.21G"),
    "menuisier": ("Menuisier", "43.32A", "43.32G"),
    "serrurier": ("Serrurier-métallier", "43.32B", "43.32H"),
    "peintre": ("Peintre", "43.34Z", "43.34G"),
    "carreleur": ("Carreleur", "43.33Z", "43.33Y"),
    "couvreur": ("Couvreur", "43.91B", "43.41H"),
    "charpentier": ("Charpentier", "43.91A", "43.41G"),
    "macon": ("Maçon", "43.99C", "43.91Y"),
    "plaquiste": ("Plaquiste", "43.31Z", "43.31Y"),
    "paysagiste": ("Paysagiste", "81.30Z", "81.30Y"),
}
NAF_PAR_METIER = {cle: [rev2, naf25] for cle, (_, rev2, naf25) in METIERS.items()}
# Tranches d'effectif Insee retenues : non employeur, 0, 1-2, 3-5 salariés.
EFFECTIFS = {"NN": "non employeur", "00": "0 salarié", "01": "1 à 2 salariés", "02": "3 à 5 salariés"}
DEPARTEMENT = re.compile(r"^(0[1-9]|1\d|2[1-9]|[3-8]\d|9[0-5]|2A|2B|97[1-6])$")
CODE_POSTAL = re.compile(r"^\d{5}$")
SIREN = re.compile(r"(?<!\d)\d{9}(?!\d)")
SIRET = re.compile(r"(?<!\d)(\d{9})\d{5}(?!\d)")
# En minuscules hors début : prépositions, et articles placés juste après une préposition
# (« Plomberie de la Vilaine », « Saint-Jacques-de-la-Lande », mais « Camille Le Gall »).
PREPOSITIONS = {"de", "du", "des", "à", "a", "au", "aux", "sur", "sous", "en", "lès", "lez", "et"}
ARTICLES = {"le", "la", "les"}
SIGLES = {"sarl", "sas", "sasu", "eurl", "sa", "snc", "scop", "sci", "eirl", "ei"}
PROTEGE = "[PROTÉGÉ]"
VOYELLES = set("aeiouyàâäéèêëîïôöûüù")


class ErreurAnnuaire(Exception):
    """L'annuaire est injoignable ou a refusé la demande."""


class CodesRefuses(ErreurAnnuaire):
    """L'annuaire n'accepte pas ces codes d'activité (nomenclature non en vigueur chez lui)."""


@dataclass(frozen=True)
class Prospect:
    siren: str
    entreprise: str
    metier: str
    ville: str
    adresse: str
    creation: date | None
    effectif: str
    dirigeant: str


@dataclass
class Resultat:
    ajoutes: list[Prospect] = field(default_factory=list)
    exclus: Counter = field(default_factory=Counter)
    total_annuaire: int = 0
    pages_lues: int = 0
    codes: list[str] = field(default_factory=list)


def _partie(p: str, debut: bool, apres_preposition: bool) -> str:
    """Casse d'un morceau de mot (sans ponctuation autour ni trait d'union)."""
    if not p:
        return p
    if p in SIGLES or (len(p) <= 4 and p.isalpha() and not VOYELLES & set(p)):
        return p.upper()  # forme juridique ou sigle sans voyelle : SARL, BTP, JB…
    if re.fullmatch(r"(?:[^\W\d_]\.){2,}[^\W\d_]?", p):
        return p.upper()  # sigle à points : C.P.L.
    if not debut and (p in PREPOSITIONS or (p in ARTICLES and apres_preposition)):
        return p
    tete, apostrophe, reste = p.partition("'")
    if apostrophe and reste and tete in ("l", "d"):
        minuscule = not debut and (tete == "d" or apres_preposition)
        return f"{tete if minuscule else tete.upper()}'{reste[:1].upper()}{reste[1:]}"
    i = len(p) - len(p.lstrip("'"))  # « 'o » → « 'O »
    return p[:i] + p[i : i + 1].upper() + p[i + 1 :]


def casse(texte: str) -> str:
    """« PLOMBERIE DE L'OUEST SARL » → « Plomberie de l'Ouest SARL » (lisibilité dans Excel)."""
    sortie: list[str] = []
    precedent = ""
    for i, mot in enumerate(texte.replace("’", "'").strip().lower().split()):
        avant, coeur, apres = re.fullmatch(r"([^\w']*)(.*?)([^\w']*)", mot).groups()
        debut = i == 0 or "(" in avant  # début du nom ou d'une parenthèse
        morceaux = []
        for j, morceau in enumerate(coeur.split("-")):
            # Après un trait d'union, l'article reste en minuscules : « Soultz-les-Bains », « Pont-l'Abbé ».
            morceaux.append(_partie(morceau, debut and j == 0, precedent in PREPOSITIONS or j > 0))
            precedent = morceau
        sortie.append(avant + "-".join(morceaux) + apres)
    return " ".join(sortie)


def _sans_doublons(nom: str) -> str:
    """Retire les parenthèses qui répètent le nom : « Dominique Exemple (Exemple) »,
    « Etablissement Exemple (EURL Etablissement Exemple) », « Camille Exemple (Exemple Camille) »."""
    if re.search(r"\([^()]*\(", nom) or nom.count("(") != nom.count(")"):
        return nom  # parenthèses imbriquées ou déséquilibrées : on ne touche à rien
    dehors = re.sub(r"\s*\([^()]*\)", "", nom).strip()
    if not dehors:
        return nom

    def mots(t: str) -> list[str]:
        return re.findall(r"[^\W_]+", t.lower())

    def sans_forme(t: str) -> list[str]:
        return sorted(m for m in mots(t) if m not in SIGLES)  # l'ordre des mots ne compte pas

    gardes: list[str] = []
    for groupe in re.findall(r"\(([^()]*)\)", nom):
        m = mots(groupe)
        if not m or (len(m) == 1 and m[0] in mots(dehors)):
            continue
        if sans_forme(groupe) == sans_forme(dehors) or any(sans_forme(groupe) == sans_forme(g) for g in gardes):
            continue
        gardes.append(groupe.strip())
    return dehors + "".join(f" ({g})" for g in gardes)


def lien_google_maps(*morceaux: str) -> str:
    """Lien qui ouvre une recherche dans Google Maps (format public « Maps URLs », sans clé ni compte)."""
    texte = " ".join(m for m in morceaux if m)
    return "https://www.google.com/maps/search/?" + urllib.parse.urlencode({"api": 1, "query": texte})


def construire_url(naf: list[str], departement: str | None, codes_postaux: list[str], page: int) -> str:
    params: dict[str, str | int] = {
        "activite_principale": ",".join(naf),
        "etat_administratif": "A",
        "tranche_effectif_salarie": ",".join(EFFECTIFS),
        "page": page,
        "per_page": PAR_PAGE,
    }
    if departement:
        params["departement"] = departement
    if codes_postaux:
        params["code_postal"] = ",".join(codes_postaux)
    return f"{API}?{urllib.parse.urlencode(params)}"


def _attente(e: urllib.error.HTTPError, essai: int) -> float:
    try:
        return min(float(e.headers.get("Retry-After") or ""), 60.0)
    except (TypeError, ValueError):
        return float(2**essai)


def obtenir_json(url: str, essais: int = 4, ouvrir: Callable = urllib.request.urlopen) -> dict:
    derniere = ""
    for i in range(essais):
        requete = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"})
        try:
            with ouvrir(requete, timeout=30) as reponse:
                return json.loads(reponse.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                derniere = "l'annuaire limite le nombre d'appels ou est surchargé : réessaie dans quelques minutes"
                time.sleep(_attente(e, i))
                continue
            corps = e.read().decode("utf-8", "replace") if e.fp else ""
            if e.code == 400 and "activite_principale" in corps:
                raise CodesRefuses("codes d'activité refusés par l'annuaire") from e
            raise ErreurAnnuaire(f"l'annuaire a refusé la demande (code {e.code}) : {corps[:160]}") from e
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            derniere = f"annuaire injoignable ({getattr(e, 'reason', e)}) : vérifie ta connexion internet"
            time.sleep(2**i)
    raise ErreurAnnuaire(derniere or "annuaire injoignable")


def _jour(texte: object) -> date | None:
    try:
        return datetime.strptime(str(texte)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _departement_de(siege: dict) -> str:
    if siege.get("departement"):
        return str(siege["departement"]).upper()
    code_postal = str(siege.get("code_postal") or "")
    if code_postal.startswith("97"):
        return code_postal[:3]
    if code_postal.startswith("20"):
        return "2A" if code_postal < "20200" else "2B"
    return code_postal[:2]


def diffusion_partielle(r: dict) -> bool:
    siege = r.get("siege") or {}
    if r.get("statut_diffusion") in ("P", "N") or siege.get("statut_diffusion_etablissement") in ("P", "N"):
        return True
    texte = " ".join(str(x) for x in (r.get("nom_complet"), r.get("nom_raison_sociale"), siege.get("adresse")) if x).upper()
    return "NON-DIFFUSIBLE" in texte or "NON DIFFUSIBLE" in texte or PROTEGE in texte


def sigle_en_majuscules(nom: str, r: dict) -> str:
    """Remet en majuscules le sigle officiel de l'entreprise (« Exemple Electricite (Dee) » → « (DEE) »)."""
    sigle = str(r.get("sigle") or "").strip()
    if not 2 <= len(sigle) <= 12 or PROTEGE in sigle.upper() or "DIFFUSIBLE" in sigle.upper():
        return nom
    return re.sub(rf"(?<!\w){re.escape(sigle)}(?!\w)", sigle.upper(), nom, flags=re.IGNORECASE)


def _nom(r: dict) -> str:
    siege = r.get("siege") or {}
    base = str(r.get("nom_complet") or r.get("nom_raison_sociale") or "").strip()
    enseignes = [str(e).strip() for e in (siege.get("liste_enseignes") or []) if e]
    principal = enseignes[0] if enseignes else str(siege.get("nom_commercial") or "").strip()
    if principal and principal.upper() not in base.upper():
        # L'enseigne d'abord, sauf si le nom officiel a déjà ses parenthèses (pas d'imbrication).
        base = f"{base} ({principal})" if "(" in base else f"{principal} ({base})"
    return _sans_doublons(sigle_en_majuscules(casse(base), r))


def _dirigeant(r: dict) -> str:
    if (r.get("complements") or {}).get("est_entrepreneur_individuel"):
        return casse(re.sub(r"\s*\(.*\)\s*$", "", str(r.get("nom_complet") or "")))
    for d in r.get("dirigeants") or []:
        nom, prenoms = str(d.get("nom") or ""), str(d.get("prenoms") or "")
        if d.get("type_dirigeant") == "personne physique" and nom and PROTEGE not in nom + prenoms:
            qualite = f", {str(d['qualite']).lower()}" if d.get("qualite") else ""
            return f"{casse(prenoms)} {casse(nom)}".strip() + qualite
    return ""


def examiner(
    r: dict,
    departement: str | None,
    codes_postaux: set[str],
    libelle_de_code: dict[str, str],
    aujourd_hui: date,
    anciennete_min: int,
) -> tuple[Prospect | None, str]:
    """Renvoie (prospect, "") ou (None, motif d'exclusion)."""
    siege = r.get("siege") or {}
    if diffusion_partielle(r):
        return None, "diffusion partielle (prospection interdite)"
    if r.get("opposition_diffusion_commerciale") is True:
        return None, "opposition à la prospection (RNE)"
    if r.get("etat_administratif", "A") != "A" or siege.get("etat_administratif", "A") != "A":
        return None, "cessée"
    tranche = str(r.get("tranche_effectif_salarie") or "")
    if tranche and tranche not in EFFECTIFS:
        return None, "plus de 5 salariés"
    if codes_postaux and str(siege.get("code_postal") or "") not in codes_postaux:
        return None, "siège hors de la zone"
    if departement and _departement_de(siege) != departement:
        return None, "siège hors de la zone"
    creation = _jour(r.get("date_creation") or siege.get("date_creation") or "")
    limite = aujourd_hui.replace(year=aujourd_hui.year - anciennete_min) if anciennete_min else None
    if limite and (creation is None or creation > limite):
        return None, f"créée il y a moins de {anciennete_min} ans"
    siren = str(r.get("siren") or "")
    if not SIREN.fullmatch(siren):
        return None, "numéro SIREN absent"
    naf = str(r.get("activite_principale") or "")
    return Prospect(
        siren=siren,
        entreprise=_nom(r),
        metier=libelle_de_code.get(naf, naf),
        ville=casse(str(siege.get("libelle_commune") or "")),
        adresse=str(siege.get("adresse") or "").strip(),
        creation=creation,
        effectif=EFFECTIFS.get(tranche, "non renseigné"),
        dirigeant=_dirigeant(r),
    ), ""


def series_de_codes(metiers: list[str], naf_libres: list[str], aujourd_hui: date) -> list[list[str]]:
    """Les deux séries de codes à essayer, la nomenclature en vigueur à cette date d'abord.

    L'annuaire refuse une requête qui mélange les deux nomenclatures : on essaie l'une, puis
    l'autre si l'annuaire la refuse ou ne trouve rien (la date exacte de bascule de l'annuaire
    n'est pas connue à l'avance)."""
    rev2 = [METIERS[m][1] for m in metiers] + naf_libres
    naf25 = [METIERS[m][2] for m in metiers] + naf_libres
    series = [naf25, rev2] if aujourd_hui >= BASCULE_NAF2025 else [rev2, naf25]
    uniques: list[list[str]] = []
    for s in series:
        s = list(dict.fromkeys(s))
        if s and s not in uniques:
            uniques.append(s)
    return uniques


def chercher(
    metiers: list[str],
    departement: str | None,
    codes_postaux: list[str],
    maximum: int,
    deja_connus: set[str],
    aujourd_hui: date | None = None,
    anciennete_min: int = 2,
    naf_libres: list[str] | None = None,
    obtenir: Callable[[str], dict] = obtenir_json,
    pause: float = 0.25,
    pages_max: int = 40,
) -> Resultat:
    aujourd_hui = aujourd_hui or date.today()
    series = series_de_codes(metiers, naf_libres or [], aujourd_hui)
    if not series:
        raise ValueError("aucun code d'activité : indique --metier ou --naf")
    libelle_de_code = {code: METIERS[m][0] for m in metiers for code in METIERS[m][1:]}

    # Première page : choisir la série de codes que l'annuaire accepte.
    premiere, refus = None, 0
    for codes in series:
        try:
            donnees = obtenir(construire_url(codes, departement, codes_postaux, 1))
        except CodesRefuses:
            refus += 1
            continue
        if premiere is None or int(donnees.get("total_results") or 0) > 0:
            premiere = (codes, donnees)
        if int(donnees.get("total_results") or 0) > 0:
            break
        time.sleep(pause)
    if premiere is None:
        raise ErreurAnnuaire(
            "l'annuaire refuse ces codes d'activité (" + " / ".join(",".join(s) for s in series) + ")."
            " La nomenclature a peut-être changé : récupère la dernière version de l'outil (git pull)."
            if refus else "aucune réponse de l'annuaire"
        )
    codes, donnees = premiere

    vus = set(deja_connus)
    res = Resultat(codes=codes)
    page = 1
    while True:
        res.pages_lues += 1
        res.total_annuaire = int(donnees.get("total_results") or 0)
        resultats = donnees.get("results") or []
        for r in resultats:
            prospect, motif = examiner(r, departement, set(codes_postaux), libelle_de_code, aujourd_hui, anciennete_min)
            if prospect is None:
                res.exclus[motif] += 1
            elif prospect.siren in vus:
                res.exclus["déjà dans ton fichier"] += 1
            else:
                vus.add(prospect.siren)
                res.ajoutes.append(prospect)
                if len(res.ajoutes) >= maximum:
                    return res
        if not resultats or page >= int(donnees.get("total_pages") or page) or page >= pages_max:
            return res
        page += 1
        time.sleep(pause)
        donnees = obtenir(construire_url(codes, departement, codes_postaux, page))


def sirens_connus(chemin: Path) -> set[str]:
    """Numéros SIREN déjà présents dans le fichier (colonne siren, SIRET ou numéro noté ailleurs)."""
    connus: set[str] = set()
    for ligne in lire_csv(chemin):
        for valeur in ligne.values():
            compact = (valeur or "").replace(" ", "")
            connus.update(SIREN.findall(compact))
            connus.update(SIRET.findall(compact))
    return connus


def ajouter_au_fichier(chemin: Path, prospects: list[Prospect], aujourd_hui: date | None = None) -> int:
    """Ajoute les prospects à la fin du fichier (statut « a_verifier ») sans toucher aux lignes existantes."""
    aujourd_hui = aujourd_hui or date.today()
    if not chemin.exists() and chemin.name == "prospects.csv":
        creer_si_absents(chemin.parent)
    brut = chemin.read_bytes() if chemin.exists() else b""
    try:
        if not brut.strip():
            chemin.parent.mkdir(parents=True, exist_ok=True)
            with chemin.open("w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f, delimiter=";").writerow(FICHIERS["prospects.csv"])
            brut = chemin.read_bytes()
        entete = brut.decode("utf-8-sig").splitlines()[0]
        separateur = ";" if entete.count(";") >= entete.count(",") else ","
        colonnes = [c.strip() for c in next(csv.reader([entete], delimiter=separateur))]
        lignes = []
        for p in prospects:
            valeurs = {
                "date_ajout": aujourd_hui.strftime("%d/%m/%Y"),
                "entreprise": p.entreprise,
                "metier": p.metier,
                "ville": p.ville,
                "adresse": p.adresse,
                "siren": p.siren,
                "creation": p.creation.strftime("%d/%m/%Y") if p.creation else "",
                "effectif": p.effectif,
                "source": SOURCE,
                "statut": "a_verifier",
            }
            notes = [f"Dirigeant : {p.dirigeant}"] if p.dirigeant else []
            notes += [f"{cle} : {v}" for cle, v in valeurs.items() if cle not in colonnes and v]
            valeurs["notes"] = " ; ".join(notes)
            lignes.append([valeurs.get(c, "") for c in colonnes])
        with chemin.open("a", encoding="utf-8", newline="") as f:
            if not brut.endswith((b"\n", b"\r")):
                f.write("\r\n")
            csv.writer(f, delimiter=separateur).writerows(lignes)
    except PermissionError as e:
        raise ErreurAnnuaire(f"impossible d'écrire dans {chemin} : ferme-le dans Excel puis relance") from e
    return len(lignes)
