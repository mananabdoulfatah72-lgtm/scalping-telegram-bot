"""Fiche pré-remplie pour la maquette d'un prospect intéressé (« equerre maquette »).

Deux sources, rien d'autre :
- la fiche à jour de l'entreprise dans l'annuaire des entreprises, lue par son SIREN :
  nom, forme juridique, SIRET du siège, adresse, année de création, dirigeant, RGE ;
- sa ligne dans suivi/prospects.csv, si elle existe : métier, téléphone et e-mail notés à la main.

Rien n'est inventé. Ce qui n'est pas connu reste « [À COMPLÉTER] » ; l'e-mail inconnu est
remplacé par une adresse provisoire que la mise en ligne refuse. Les phrases proposées
(slogan, présentation, atouts) ne disent que des faits tirés de l'annuaire, et la liste de
ce que le client doit valider est écrite en tête de la fiche.
"""

from __future__ import annotations

import re
import unicodedata
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from .metiers import METIERS as METIERS_SITE
from .metiers import Metier
from .modele import (
    COURRIEL,
    FICHIER,
    STATUTS_SOCIETE,
    a_la_ville,
    normaliser_telephone,
    siret_valide,
)
from .modele_fiche import A_COMPLETER, LISEZMOI_PHOTOS, Remplissage, fiche_vierge
from .prospects import (
    API,
    PROTEGE,
    SIGLES,
    SIREN,
    SIRET,
    casse,
    obtenir_json,
    sigle_en_majuscules,
)
from .prospects import METIERS as METIERS_PROSPECTS
from .suivi import lire_csv

# Adresse affichée sur la maquette quand l'e-mail du prospect n'est pas connu. Domaine réservé
# (RFC 2606) : elle ne peut appartenir à personne, et la vérification la refuse hors maquette.
EMAIL_PROVISOIRE = "a-completer@exemple.example"
ACTIVITES = {
    "plombier": "plomberie",
    "chauffagiste": "chauffage",
    "electricien": "électricité",
    "menuisier": "menuiserie",
    "serrurier": "serrurerie",
    "peintre": "peinture",
    "carreleur": "carrelage",
    "couvreur": "couverture",
    "charpentier": "charpente",
    "macon": "maçonnerie",
    "plaquiste": "plâtrerie",
    "paysagiste": "paysagisme",
}
# Sigles d'adresse que la mise en forme des noms écrirait « Za », « Zi »…
SIGLES_ADRESSE = re.compile(r"\b(Za|Zi|Zac|Zae)\b")


class ErreurMaquette(Exception):
    """La maquette ne peut pas être préparée ; le message est prêt à afficher."""


@dataclass
class Preparation:
    siren: str
    metier: Metier
    remplissage: Remplissage
    dossier: str  # nom de dossier proposé : clients/<dossier>
    alertes: list[str] = field(default_factory=list)


# --- Petits outils ------------------------------------------------------------


def _texte(valeur: object) -> str:
    """Texte sur une seule ligne ; vide si l'annuaire le masque (non diffusible, protégé)."""
    t = " ".join(str(valeur or "").split())
    haut = t.upper()
    if "NON-DIFFUSIBLE" in haut or "NON DIFFUSIBLE" in haut or PROTEGE in haut:
        return ""
    return t


def _cle(texte: str) -> str:
    """Minuscules sans accents, pour comparer : « Électricien » → « electricien »."""
    t = texte.replace("œ", "oe").replace("Œ", "OE").replace("æ", "ae").replace("Æ", "AE")
    t = unicodedata.normalize("NFKD", t)
    return "".join(c for c in t if not unicodedata.combining(c)).casefold()


def _mots(texte: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _cle(texte))


def nom_de_dossier(texte: str) -> str:
    """« Plomberie de l'Exemple » → « plomberie-de-l-exemple » (sert aussi au domaine proposé)."""
    t = "-".join(_mots(texte))[:40].strip("-")
    return t or "maquette"


def siren_affiche(siren: str) -> str:
    return f"{siren[:3]} {siren[3:6]} {siren[6:9]}"


def _couper(texte: str, n: int) -> str:
    if len(texte) <= n:
        return texte
    coupe = texte[: n + 1].rsplit(" ", 1)[0]
    return coupe if 0 < len(coupe) <= n else texte[:n]


def slogan_des_services(m: Metier) -> str:
    """« Dépannage plomberie, installation sanitaire et chauffe-eau » : les services proposés, 90 caractères au plus.

    Le titre du site dit déjà le métier et la ville ; le slogan dit ce que fait l'entreprise.
    """
    titres = [t for t, _ in m.services_types]
    for n in (3, 2, 1):
        if len(titres) < n:
            continue
        # Le dernier cité ne contient pas « et » : pas de « … faïence et chape et ragréage ».
        dernier = titres[0] if n == 1 else next((t for t in titres[n - 1 :] if " et " not in t), None)
        if dernier is None:
            continue
        choix = [*titres[: n - 1], dernier] if n > 1 else [dernier]
        mots = [choix[0]] + [t[:1].lower() + t[1:] for t in choix[1:]]
        texte = mots[0] if n == 1 else ", ".join(mots[:-1]) + " et " + mots[-1]
        if len(texte) <= 90:
            return texte
    return ""


def _de(activite: str) -> str:
    return ("d'" if _cle(activite[:1]) in "aeiouy" else "de ") + activite


def numero_siren(texte: str) -> str | None:
    """« 123 456 789 » ou un SIRET de 14 chiffres → « 123456789 » ; autre chose → None."""
    compact = re.sub(r"\s", "", texte)
    if re.fullmatch(r"\d{9}", compact):
        return compact
    if re.fullmatch(r"\d{14}", compact):
        return compact[:9]
    return None


def _sirens_de_ligne(ligne: dict[str, str]) -> set[str]:
    trouves: set[str] = set()
    for valeur in ligne.values():
        compact = re.sub(r"\s", "", valeur or "")
        trouves.update(SIREN.findall(compact))
        trouves.update(SIRET.findall(compact))
    return trouves


def _siren_de_ligne(ligne: dict[str, str]) -> str | None:
    numero = numero_siren(ligne.get("siren", ""))
    if numero:
        return numero
    trouves = _sirens_de_ligne(ligne)
    return min(trouves) if trouves else None


# --- Recherche du prospect ----------------------------------------------------


def chercher_prospect(chemin: Path, recherche: str) -> tuple[str, dict[str, str] | None]:
    """Renvoie (SIREN, ligne du fichier ou None). Le fichier n'est jamais modifié.

    « recherche » est un SIREN, un SIRET, ou des mots du nom (et de la ville) du prospect.
    """
    try:
        lignes = lire_csv(chemin)
    except PermissionError:
        raise ErreurMaquette(f"impossible de lire {chemin} : ferme-le dans Excel puis relance.") from None
    except UnicodeDecodeError:
        raise ErreurMaquette(
            f"{chemin} n'est pas enregistré en UTF-8. Dans Excel : Fichier > Enregistrer sous > « CSV UTF-8 »."
        ) from None

    siren = numero_siren(recherche)
    if siren:
        for ligne in lignes:
            if siren in _sirens_de_ligne(ligne):
                return siren, ligne
        return siren, None

    mots = _mots(recherche)
    if not mots:
        raise ErreurMaquette("indique le SIREN (9 chiffres) ou une partie du nom de l'entreprise.")
    if not lignes:
        raise ErreurMaquette(f"{chemin} est absent ou vide : donne le SIREN de l'entreprise (9 chiffres).")
    trouves: dict[str, dict[str, str]] = {}
    sans_siren = 0
    for ligne in lignes:
        texte = " ".join(_mots(f"{ligne.get('entreprise', '')} {ligne.get('ville', '')}"))
        if all(m in texte for m in mots):
            numero = _siren_de_ligne(ligne)
            if numero is None:
                sans_siren += 1
            else:
                trouves.setdefault(numero, ligne)
    if not trouves:
        if sans_siren:
            raise ErreurMaquette(
                f"« {recherche} » est dans {chemin}, mais sans numéro SIREN. Cherche-le sur "
                "annuaire-entreprises.data.gouv.fr, puis relance avec ce numéro."
            )
        raise ErreurMaquette(
            f"aucun prospect ne correspond à « {recherche} » dans {chemin}. Donne le SIREN de l'entreprise "
            "(9 chiffres, sur annuaire-entreprises.data.gouv.fr)."
        )
    if len(trouves) > 1:
        lignes_liste = [
            f"  {siren_affiche(s)} · {li.get('entreprise', '')} · {li.get('ville', '')}"
            for s, li in list(trouves.items())[:10]
        ]
        if len(trouves) > 10:
            lignes_liste.append(f"  … et {len(trouves) - 10} autre(s)")
        raise ErreurMaquette(
            f"{len(trouves)} prospects correspondent à « {recherche} » :\n"
            + "\n".join(lignes_liste)
            + "\nRelance avec le SIREN du bon prospect."
        )
    ((siren, ligne),) = trouves.items()
    return siren, ligne


def fiche_annuaire(siren: str, ouvrir: Callable = urllib.request.urlopen) -> dict:
    """La fiche de l'entreprise dans l'annuaire des entreprises (une seule requête)."""
    url = API + "?" + urlencode({"q": siren, "page": 1, "per_page": 5})
    for r in obtenir_json(url, ouvrir=ouvrir).get("results") or []:
        if str(r.get("siren")) == siren:
            return r
    raise ErreurMaquette(
        f"SIREN {siren_affiche(siren)} introuvable dans l'annuaire des entreprises (numéro erroné, ou "
        "entreprise non diffusible). Vérifie le numéro, ou crée une fiche vide : "
        "uv run equerre nouveau clients\\nom-du-client --metier plombier"
    )


# --- Lecture de la fiche de l'annuaire ----------------------------------------


def statut_de(nature_juridique: object) -> str:
    """Catégorie juridique Insee → statut de la fiche (EI, EURL, SARL, SAS, SASU, SA, SNC, SCOP, AUTRE)."""
    n = str(nature_juridique or "")
    if n == "1000":
        return "EI"
    if n == "5498":
        return "EURL"
    if n in ("5458", "5558", "5658"):
        return "SCOP"
    if n.startswith("54"):
        return "SARL"
    if n == "5720":
        return "SASU"
    if n.startswith("57"):
        return "SAS"
    if n.startswith(("55", "56")):
        return "SA"
    if n == "5202":
        return "SNC"
    return "AUTRE"


def _sans_forme(nom: str) -> str:
    mots = nom.split()
    while len(mots) > 1 and mots[0].lower().strip(".") in SIGLES:
        mots.pop(0)
    while len(mots) > 1 and mots[-1].lower().strip(".") in SIGLES:
        mots.pop()
    return " ".join(mots)


def nom_du_site(r: dict) -> str:
    """Le nom à afficher : enseigne ou nom commercial, sinon le nom officiel sans forme juridique."""
    siege = r.get("siege") or {}
    candidats = [_texte(e) for e in siege.get("liste_enseignes") or []]
    candidats += [_texte(siege.get("nom_commercial")), _texte(r.get("nom_raison_sociale")), _texte(r.get("nom_complet"))]
    brut = next((c for c in candidats if c), "")
    brut = re.sub(r"\s*\([^()]*\)\s*$", "", brut)  # « CAMILLE EXEMPLE (DUPONT) » → « CAMILLE EXEMPLE »
    return _couper(_sans_forme(sigle_en_majuscules(casse(brut), r)), 80)


def dirigeant_du_site(r: dict) -> str:
    """Pour une EI, l'entrepreneur ; sinon le premier dirigeant personne physique (prénom usuel et nom)."""
    if (r.get("complements") or {}).get("est_entrepreneur_individuel") or str(r.get("nature_juridique")) == "1000":
        return casse(re.sub(r"\s*\([^()]*\)\s*$", "", _texte(r.get("nom_complet"))))
    for d in r.get("dirigeants") or []:
        nom, prenoms = _texte(d.get("nom")), _texte(d.get("prenoms"))
        if d.get("type_dirigeant") == "personne physique" and nom:
            prenom = prenoms.split()[0] if prenoms else ""
            return f"{casse(prenom)} {casse(nom)}".strip()
    return ""


def adresse_du_siege(siege: dict) -> tuple[str, str, str]:
    """(numéro et rue, code postal, commune) à partir de l'adresse du siège dans l'annuaire."""
    code_postal = _texte(siege.get("code_postal"))
    if not re.fullmatch(r"\d{5}", code_postal):
        code_postal = ""
    ville = casse(_texte(siege.get("libelle_commune")))
    brut = _texte(siege.get("adresse"))
    position = brut.rfind(code_postal) if code_postal else -1
    rue = brut[:position] if position >= 0 else brut
    rue = casse(rue.strip(" ,"))
    rue = re.sub(r"\b(\d+) (Bis|Ter|Quater)\b", lambda m: f"{m.group(1)} {m.group(2).lower()}", rue)
    rue = SIGLES_ADRESSE.sub(lambda m: m.group(1).upper(), rue)
    return _couper(rue, 120), code_postal, ville


def _metier(option: str | None, ligne: dict[str, str], r: dict) -> Metier:
    if option:
        m = METIERS_SITE.get(option.strip().lower())
        if m is None:
            raise ErreurMaquette("métier inconnu ; choix : " + ", ".join(METIERS_SITE))
        return m
    candidats: list[str] = []
    note = _cle(ligne.get("metier", ""))
    codes = {str(c) for c in (r.get("activite_principale"), r.get("activite_principale_naf25")) if c}
    for cle, (libelle, rev2, naf25) in METIERS_PROSPECTS.items():
        if note and note in (cle, _cle(libelle), rev2.lower(), naf25.lower()):
            candidats.insert(0, cle)  # le métier noté dans le fichier passe avant le code d'activité
        elif codes & {rev2, naf25}:
            candidats.append(cle)
    for cle in candidats:
        if cle in METIERS_SITE:
            return METIERS_SITE[cle]
    code = r.get("activite_principale") or "inconnu"
    raise ErreurMaquette(
        f"métier non reconnu (code d'activité {code}). Relance avec --metier, choix : " + ", ".join(METIERS_SITE)
    )


def lien_google_maps(*morceaux: str) -> str:
    """Lien qui ouvre une recherche dans Google Maps (format public « Maps URLs », sans clé ni compte)."""
    texte = " ".join(m for m in morceaux if m)
    return "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": texte})


def _telephone(
    option: str | None,
    ligne: dict[str, str],
    siren: str,
    alertes: list[str],
    demander: Callable[[str], str | None] | None = None,
    qui: str = "",
    lien: str = "",
) -> str:
    """Le numéro du prospect : option, sinon fichier, sinon demandé au clavier. Jamais inventé.

    « demander » pose une question et renvoie la réponse, ou None s'il n'y a personne pour répondre.
    Une réponse vide à la première question est redemandée (touche Entrée tapée d'avance) ; ensuite,
    elle annule. Aucun exemple chiffré n'est proposé : il pourrait être recopié tel quel.
    """
    entete = f"Il manque le téléphone de ce prospect : {qui}.\n" if qui else ""
    if lien:
        entete += f"  Pour le trouver, Ctrl+clic sur ce lien (Google Maps) :\n  {lien}\n"
    question = entete + "Tape le numéro puis Entrée : "
    if option:
        numero = normaliser_telephone(option)
        if numero is None and demander is None:
            raise ErreurMaquette(f"numéro invalide : « {option} » (il faut les 10 chiffres du numéro du prospect).")
        if numero is None:
            question = f"« {option} » n'est pas un numéro.\n" + question
    else:
        note = ligne.get("telephone", "")
        numero = normaliser_telephone(note) if note else None
        if note and numero is None:
            alertes.append(f"Téléphone du fichier illisible, ignoré : « {note} ».")
    premiere, invalides = True, 0
    while numero is None and demander is not None and invalides < 3:
        reponse = demander(question)
        if reponse is None:
            break  # personne pour répondre
        if not reponse:
            if not premiere:
                break  # Entrée seule, la question sous les yeux : annulé
            question = "Aucun numéro tapé. Tape-le puis Entrée, ou Entrée encore une fois pour annuler : "
        else:
            numero = normaliser_telephone(reponse)
            if numero is None:
                invalides += 1
                question = "Ce n'est pas un numéro : il faut ses 10 chiffres. Réessaie, ou Entrée seule pour annuler : "
            elif ligne and not normaliser_telephone(ligne.get("telephone", "")):
                alertes.append("Téléphone tapé à la main : note-le aussi dans la colonne telephone de prospects.csv.")
        premiere = False
    if numero is None:
        raise ErreurMaquette(
            "il me faut le numéro de téléphone du prospect (celui que tu as appelé) : la maquette l'affiche.\n"
            + (f"  Pour le trouver : {lien}\n" if lien else "")
            + f"  Relance « uv run equerre maquette {siren} » et tape le numéro quand la commande le demande,\n"
            "  ou note-le d'abord dans la colonne telephone de prospects.csv."
        )
    return " ".join(numero[i : i + 2] for i in range(0, 10, 2))


def _email(option: str | None, ligne: dict[str, str], alertes: list[str]) -> str:
    adresse = (option or "").strip()
    if adresse and not COURRIEL.match(adresse):
        raise ErreurMaquette(f"adresse e-mail invalide : « {adresse} ».")
    if not adresse:
        note = ligne.get("email", "").strip()
        if note and not COURRIEL.match(note):
            alertes.append(f"E-mail du fichier illisible, ignoré : « {note} ».")
        elif note:
            adresse = note
    if not adresse:
        alertes.append(
            f"E-mail inconnu : la maquette affiche « {EMAIL_PROVISOIRE} ». Demande l'adresse du client "
            "(la mise en ligne est refusée tant que l'adresse provisoire reste)."
        )
        adresse = EMAIL_PROVISOIRE
    return adresse


# --- Préparation --------------------------------------------------------------


def preparer(
    r: dict,
    ligne: dict[str, str] | None = None,
    *,
    metier: str | None = None,
    telephone: str | None = None,
    email: str | None = None,
    aujourd_hui: date | None = None,
    demander_telephone: Callable[[str], str | None] | None = None,
) -> Preparation:
    """Les valeurs de la fiche, à partir de la fiche de l'annuaire et de la ligne du prospect.

    Sans numéro valable, « demander_telephone » (s'il est donné) le demande au clavier.
    """
    aujourd_hui = aujourd_hui or date.today()
    ligne = ligne or {}
    siren = str(r.get("siren") or "")
    siege = r.get("siege") or {}
    alertes: list[str] = []

    if r.get("etat_administratif", "A") != "A":
        raise ErreurMaquette(f"d'après l'annuaire, l'entreprise {siren_affiche(siren)} est cessée : pas de maquette.")
    if r.get("opposition_diffusion_commerciale") is True:
        alertes.append(
            "Opposition à la prospection inscrite au RNE : continue seulement si l'entreprise t'a elle-même "
            "demandé cette maquette."
        )
    if _texte(r.get("nom_complet")) == "" or not _texte(siege.get("adresse")):
        alertes.append("L'annuaire masque une partie des informations : complète la fiche avec le client.")

    m = _metier(metier, ligne, r)
    nom = nom_du_site(r)
    rue, code_postal, ville = adresse_du_siege(siege)
    qui = ", ".join(x for x in (nom, ville) if x)
    tel = _telephone(
        telephone, ligne, siren, alertes, demander_telephone, qui, lien_google_maps(nom, code_postal, ville)
    )
    mail = _email(email, ligne, alertes)

    if not (rue and code_postal and ville):
        alertes.append("Adresse du siège incomplète dans l'annuaire : à compléter avec le client.")
    creation = str(r.get("date_creation") or "")[:4]
    annee = int(creation) if creation.isdigit() and 1900 <= int(creation) <= aujourd_hui.year else None
    statut = statut_de(r.get("nature_juridique"))
    siret = re.sub(r"\D", "", str(siege.get("siret") or ""))
    if not siret_valide(siret):
        alertes.append("SIRET du siège absent de l'annuaire : à demander au client.")
        siret = A_COMPLETER
    else:
        siret = f"{siret[:3]} {siret[3:6]} {siret[6:9]} {siret[9:]}"
    dirigeant = dirigeant_du_site(r)
    immatriculation = capital = ""
    if statut in STATUTS_SOCIETE:
        immatriculation = f"RCS {A_COMPLETER} {siren_affiche(siren)}"
        capital = f"{A_COMPLETER} €"
        alertes.append(f"{statut} : ville du greffe (RCS) et capital social à demander au client (mentions légales).")
    elif statut == "AUTRE":
        alertes.append(
            f"Forme juridique non reconnue (catégorie Insee {r.get('nature_juridique') or 'inconnue'}) : "
            "vérifie le statut et les mentions légales avec le client."
        )

    activite = ACTIVITES.get(m.cle)
    sorte = _de(activite) if activite else "artisanale"
    lieu = a_la_ville(ville) if ville else ""
    sujet = nom or "L'entreprise"
    if ville and annee:
        phrase = f"{sujet}, entreprise {sorte} créée en {annee}, est installée {lieu}."
    elif ville:
        phrase = f"{sujet} est une entreprise {sorte} installée {lieu}."
    elif annee:
        phrase = f"{sujet} est une entreprise {sorte} créée en {annee}."
    else:
        phrase = f"{sujet} est une entreprise {sorte}."
    slogan = slogan_des_services(m)
    presentation = phrase + "\n\nPour un devis ou un renseignement, contactez-nous par téléphone ou par e-mail."

    atouts = [("Devis clair et gratuit", "Un prix détaillé avant le début des travaux.")]
    if ville:
        atouts.append(("Artisan local", f"Une entreprise installée {lieu}."))
    if siege.get("liste_rge"):
        atouts.append(
            ("Entreprise RGE", "Qualification « Reconnu garant de l'environnement » pour les travaux de rénovation énergétique.")
        )
        alertes.append("RGE d'après l'annuaire : vérifie avec le client que la qualification est toujours valable.")

    dossier = nom_de_dossier(nom) if nom else f"entreprise-{siren}"
    domaine = f"{dossier}.fr"
    jour = f"{aujourd_hui:%d/%m/%Y}"
    remarques = [
        f"MAQUETTE préparée le {jour} pour {nom or 'SIREN ' + siren_affiche(siren)} (SIREN {siren_affiche(siren)}).",
        f"Sources : annuaire des entreprises (consulté le {jour})"
        + (" et ton fichier de prospects." if ligne else "."),
        "Propositions à faire valider par le client avant toute mise en ligne : nom affiché,",
        "slogan, présentation, services, atouts, horaires, devis gratuit, communes desservies,",
        "dirigeant, et l'adresse affichée (si c'est son domicile, demandez-lui s'il veut la montrer).",
        "L'annuaire écrit sans accents : corrigez le nom, la ville et l'adresse partout",
        "(Bloc-notes : Ctrl+H, puis « Remplacer tout »).",
        f"Nom de domaine proposé, NON réservé : {domaine} (vérifiez qu'il est libre).",
        'Ne publiez jamais une maquette : gardez demo = "maquette" jusqu\'à la signature.',
    ]
    remarques += [f"À faire : {a}" for a in alertes]

    remplissage = Remplissage(
        nom=nom or Remplissage.nom,
        metier_libelle=f"{A_COMPLETER} Métier" if m.cle == "autre" else "",
        slogan=slogan or Remplissage.slogan,
        presentation=presentation,
        annee_creation=annee,
        statut=statut,
        dirigeant=dirigeant or Remplissage.dirigeant,
        siret=siret,
        immatriculation=immatriculation,
        capital=capital,
        telephone=tel,
        email=mail,
        adresse=rue or Remplissage.adresse,
        code_postal=code_postal or A_COMPLETER,
        ville=ville or A_COMPLETER,
        villes=(ville,) if ville else Remplissage.villes,
        rayon_km=None,
        atouts=tuple(atouts),
        domaine=domaine,
        remarques=tuple(" ".join(x.split()) for x in remarques),
    )
    return Preparation(siren=siren, metier=m, remplissage=remplissage, dossier=dossier, alertes=alertes)


def ecrire(dossier: Path, prep: Preparation) -> Path:
    """Crée le dossier de la maquette (fiche + photos/). Ne remplace jamais une fiche existante."""
    chemin = dossier / FICHIER
    if chemin.exists():
        raise ErreurMaquette(f"{chemin} existe déjà : je ne l'écrase pas.")
    (dossier / "photos").mkdir(parents=True, exist_ok=True)
    chemin.write_text(fiche_vierge(prep.metier, r=prep.remplissage), encoding="utf-8")
    lisezmoi = dossier / "photos" / "LISEZMOI.txt"
    if not lisezmoi.exists():
        lisezmoi.write_text(LISEZMOI_PHOTOS, encoding="utf-8")
    return chemin
