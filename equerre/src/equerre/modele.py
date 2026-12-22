"""Fiche d'un site : lecture de site.toml et vérifications, avec des messages en français.

Une erreur bloque la génération. Une attention est affichée sans bloquer.
En mode démonstration, les manques qui ne concernent que la mise en ligne réelle
(médiateur, SIRET, photos, textes à compléter) deviennent des attentions.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .horaires import JOURS, est_ferme, plages, sur_rendez_vous
from .icones import ICONES
from .metiers import METIERS, Metier
from .themes import HEX, THEMES, contraste, texte_sur

FICHIER = "site.toml"
MARQUEUR = re.compile(r"\[\s*à\s+compl[ée]ter[^\]]*\]", re.IGNORECASE)
STATUTS_SOCIETE = {"EURL", "SARL", "SAS", "SASU", "SA", "SNC", "SCOP"}
STATUTS = {"EI", "AUTRE"} | STATUTS_SOCIETE
EXTENSIONS_IMAGE = {".jpg", ".jpeg", ".png", ".webp"}
DOMAINE = re.compile(r"^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+$")
COURRIEL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
URL_HTTPS = re.compile(r"^https://[^\s\"'<>]+$")

CLES = {
    "entreprise": {
        "nom", "metier", "metier_libelle", "slogan", "presentation", "annee_creation",
        "devis_gratuit", "statut", "dirigeant", "siret", "immatriculation", "capital",
        "tva_intracom", "assurance_decennale", "logo", "clients_particuliers",
    },
    "contact": {
        "telephone", "email", "adresse", "code_postal", "ville", "urgence", "lien_avis",
        "facebook", "instagram", "linkedin",
    },
    "horaires": set(JOURS),
    "zone": {"villes", "rayon_km"},
    "services": {"titre", "description", "icone"},
    "atouts": {"titre", "texte"},
    "realisations": {"titre", "lieu", "description", "photo"},
    "mediateur": {"nom", "adresse", "site"},
    "site": {
        "domaine", "theme", "couleur", "accent", "demo", "formulaire",
        "formulaire_prestataire", "hebergeur", "hebergeur_nom", "hebergeur_adresse",
        "hebergeur_telephone", "credit", "credit_nom", "credit_url",
    },
}


@dataclass(frozen=True)
class Probleme:
    niveau: str  # "erreur" ou "attention"
    champ: str
    message: str

    def __str__(self) -> str:
        etiquette = "ERREUR" if self.niveau == "erreur" else "Attention"
        return f"{etiquette} [{self.champ}] {self.message}"


@dataclass(frozen=True)
class Hebergeur:
    nom: str
    adresse: str
    telephone: str
    hors_ue: bool = False


HEBERGEURS = {
    # Coordonnées publiées par Cloudflare (siège social).
    "cloudflare": Hebergeur(
        "Cloudflare, Inc.",
        "101 Townsend St, San Francisco, CA 94107, États-Unis",
        "+1 650 319 8930",
        hors_ue=True,
    ),
}


@dataclass(frozen=True)
class Service:
    titre: str
    description: str
    icone: str


@dataclass(frozen=True)
class Atout:
    titre: str
    texte: str


@dataclass(frozen=True)
class Realisation:
    titre: str
    lieu: str
    description: str
    photo: Path | None


@dataclass(frozen=True)
class Mediateur:
    nom: str
    adresse: str
    site: str


@dataclass
class Fiche:
    dossier: Path
    nom: str
    metier: Metier
    metier_libelle: str
    slogan: str
    presentation: str
    annee_creation: int | None
    devis_gratuit: bool
    statut: str
    dirigeant: str
    siret: str
    immatriculation: str
    capital: str
    tva_intracom: str
    assurance: str
    logo: Path | None
    clients_particuliers: bool
    telephone: str
    email: str
    adresse: str
    code_postal: str
    ville: str
    urgence: str
    lien_avis: str
    reseaux: dict[str, str]
    horaires: dict[str, str]
    zone_villes: list[str]
    rayon_km: int | None
    services: list[Service]
    atouts: list[Atout]
    realisations: list[Realisation]
    mediateur: Mediateur | None
    domaine: str
    theme_nom: str
    couleur_principale: str
    couleur_accent: str
    demo: str
    formulaire: str
    formulaire_prestataire: str
    hebergeur_cle: str
    hebergeur: Hebergeur
    credit: bool
    credit_nom: str
    credit_url: str
    problemes: list[Probleme] = field(default_factory=list)

    @property
    def telephone_affiche(self) -> str:
        return " ".join(self.telephone[i : i + 2] for i in range(0, 10, 2))

    @property
    def telephone_lien(self) -> str:
        return "+33" + self.telephone[1:]

    @property
    def siret_affiche(self) -> str:
        s = self.siret
        return f"{s[0:3]} {s[3:6]} {s[6:9]} {s[9:14]}"

    @property
    def siren(self) -> str:
        return self.siret[:9]

    @property
    def a_ville(self) -> str:
        return a_la_ville(self.ville)

    @property
    def de_ville(self) -> str:
        return de_la_ville(self.ville)

    @property
    def est_societe(self) -> bool:
        return self.statut in STATUTS_SOCIETE

    @property
    def url(self) -> str:
        return f"https://{self.domaine}/"


def luhn(chiffres: str) -> bool:
    total = 0
    for i, c in enumerate(reversed(chiffres)):
        n = int(c)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def siret_valide(siret: str) -> bool:
    if not re.fullmatch(r"\d{14}", siret):
        return False
    if siret.startswith("356000000"):
        # La Poste : ses établissements suivent la règle « somme des chiffres multiple de 5 »,
        # mais pas son siège (356 000 000 00048), qui suit la clé de Luhn comme les autres.
        return luhn(siret) or sum(int(c) for c in siret) % 5 == 0
    return luhn(siret)


def a_la_ville(ville: str) -> str:
    """« Lyon » → « à Lyon » ; « Le Mans » → « au Mans » ; « Les Sables-d'Olonne » → « aux Sables-d'Olonne »."""
    if ville.startswith("Le "):
        return "au " + ville[3:]
    if ville.startswith("Les "):
        return "aux " + ville[4:]
    return "à " + ville


def de_la_ville(ville: str) -> str:
    """« Lyon » → « de Lyon » ; « Le Mans » → « du Mans » ; « Angers » → « d'Angers »."""
    if ville.startswith("Le "):
        return "du " + ville[3:]
    if ville.startswith("Les "):
        return "des " + ville[4:]
    if ville[:1].upper() in "AEIOUYÀÂÉÈÊËÎÏÔÛÙ":
        return "d'" + ville
    return "de " + ville


def domaine_reserve(email: str) -> bool:
    """Adresse sur un domaine réservé (RFC 2606 et 6761) : provisoire, jamais celle d'un vrai client."""
    domaine = email.rsplit("@", 1)[-1].lower().rstrip(".")
    reserves = ("example", "invalid", "test", "localhost")
    return domaine in reserves or domaine.endswith(tuple("." + r for r in reserves)) or domaine in {
        "example.com", "example.net", "example.org"
    }


def normaliser_telephone(brut: str) -> str | None:
    t = re.sub(r"[\s.\-()]", "", brut)
    if t.startswith("+33"):
        t = "0" + t[3:]
    elif t.startswith("0033"):
        t = "0" + t[4:]
    return t if re.fullmatch(r"0[1-9]\d{8}", t) else None


class _Lecteur:
    def __init__(self, donnees: dict, demo: bool) -> None:
        self.donnees = donnees
        self.demo = demo
        self.problemes: list[Probleme] = []

    def erreur(self, champ: str, message: str) -> None:
        self.problemes.append(Probleme("erreur", champ, message))

    def attention(self, champ: str, message: str) -> None:
        self.problemes.append(Probleme("attention", champ, message))

    def bloquant_hors_demo(self, champ: str, message: str) -> None:
        (self.attention if self.demo else self.erreur)(champ, message)

    def section(self, nom: str) -> dict:
        valeur = self.donnees.get(nom, {})
        if not isinstance(valeur, dict):
            self.erreur(nom, f"la section [{nom}] est mal écrite")
            return {}
        self._cles_inconnues(nom, valeur)
        return valeur

    def liste(self, nom: str) -> list[dict]:
        valeur = self.donnees.get(nom, [])
        if not isinstance(valeur, list) or not all(isinstance(v, dict) for v in valeur):
            self.erreur(nom, f"écrivez chaque élément sous un titre [[{nom}]]")
            return []
        for i, element in enumerate(valeur, 1):
            self._cles_inconnues(f"{nom} n°{i}", element, cle_section=nom)
        return valeur

    def _cles_inconnues(self, champ: str, valeur: dict, cle_section: str | None = None) -> None:
        connues = CLES.get(cle_section or champ, set())
        for cle in valeur:
            if cle not in connues:
                self.attention(champ, f"« {cle} » n'est pas un champ connu : il est ignoré (faute de frappe ?)")

    def texte(self, sec: dict, champ: str, cle: str, *, requis: bool = False, max_len: int | None = None) -> str:
        nom = f"{champ}.{cle}"
        valeur = sec.get(cle, "")
        if valeur is None:
            valeur = ""
        if isinstance(valeur, (int, float)) and not isinstance(valeur, bool):
            valeur = str(valeur)
        if not isinstance(valeur, str):
            self.erreur(nom, "doit être un texte entre guillemets")
            return ""
        valeur = valeur.strip()
        if requis and not valeur:
            self.erreur(nom, "est obligatoire")
        if max_len is not None and len(valeur) > max_len:
            self.erreur(nom, f"est trop long ({len(valeur)} caractères, {max_len} au plus)")
        if MARQUEUR.search(valeur):
            self.bloquant_hors_demo(nom, "contient encore « [À COMPLÉTER] »")
        return valeur

    def booleen(self, sec: dict, champ: str, cle: str, defaut: bool) -> bool:
        valeur = sec.get(cle, defaut)
        if not isinstance(valeur, bool):
            self.erreur(f"{champ}.{cle}", "doit valoir true (oui) ou false (non), sans guillemets")
            return defaut
        return valeur

    def entier(self, sec: dict, champ: str, cle: str, mini: int, maxi: int) -> int | None:
        valeur = sec.get(cle)
        if valeur is None or valeur == "":
            return None
        if not isinstance(valeur, int) or isinstance(valeur, bool):
            self.erreur(f"{champ}.{cle}", "doit être un nombre entier, sans guillemets")
            return None
        if not mini <= valeur <= maxi:
            self.erreur(f"{champ}.{cle}", f"doit être compris entre {mini} et {maxi}")
            return None
        return valeur

    def url(self, sec: dict, champ: str, cle: str) -> str:
        valeur = self.texte(sec, champ, cle)
        if valeur and not URL_HTTPS.match(valeur):
            self.erreur(f"{champ}.{cle}", "doit être une adresse complète commençant par https://")
            return ""
        return valeur


def lire(dossier: Path) -> tuple[Fiche | None, list[Probleme]]:
    """Lit et vérifie la fiche d'un dossier client. Renvoie (fiche ou None, problèmes)."""
    dossier = Path(dossier)
    chemin = dossier / FICHIER
    if not chemin.is_file():
        return None, [Probleme("erreur", FICHIER, f"fichier introuvable : {chemin}")]
    try:
        donnees = tomllib.loads(chemin.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return None, [
            Probleme(
                "erreur",
                FICHIER,
                f"erreur d'écriture ({exc}). Vérifiez les guillemets et les crochets près de la ligne indiquée.",
            )
        ]
    except UnicodeDecodeError:
        return None, [Probleme("erreur", FICHIER, "le fichier doit être enregistré en UTF-8")]

    site_brut = donnees.get("site", {}) if isinstance(donnees.get("site", {}), dict) else {}
    demo_brut = site_brut.get("demo", False)
    if demo_brut is True:
        demo_brut = "maquette"
    demo = demo_brut if demo_brut in ("fictive", "maquette") else ""
    lecteur = _Lecteur(donnees, demo=bool(demo))
    if demo_brut not in (False, "", "fictive", "maquette"):
        lecteur.erreur("site.demo", "valeurs possibles : false, \"maquette\" ou \"fictive\"")

    for nom in donnees:
        if nom not in CLES:
            lecteur.attention(nom, f"la section [{nom}] est inconnue : elle est ignorée")

    ent = lecteur.section("entreprise")
    con = lecteur.section("contact")
    hor = lecteur.section("horaires")
    zon = lecteur.section("zone")
    med = lecteur.section("mediateur")
    sit = lecteur.section("site")

    # --- Entreprise -------------------------------------------------------
    nom = lecteur.texte(ent, "entreprise", "nom", requis=True, max_len=80)
    cle_metier = lecteur.texte(ent, "entreprise", "metier", requis=True).lower()
    m = METIERS.get(cle_metier)
    if cle_metier and m is None:
        lecteur.erreur("entreprise.metier", "métier inconnu ; choix : " + ", ".join(METIERS))
    m = m or METIERS["autre"]
    metier_libelle = lecteur.texte(ent, "entreprise", "metier_libelle", max_len=40) or m.libelle
    if m.cle == "autre" and not ent.get("metier_libelle"):
        lecteur.erreur("entreprise.metier_libelle", "obligatoire quand le métier est « autre »")
    slogan = lecteur.texte(ent, "entreprise", "slogan", max_len=90)
    presentation = lecteur.texte(ent, "entreprise", "presentation", requis=True, max_len=1500)
    annee = lecteur.entier(ent, "entreprise", "annee_creation", 1900, date.today().year)
    devis_gratuit = lecteur.booleen(ent, "entreprise", "devis_gratuit", True)
    statut = lecteur.texte(ent, "entreprise", "statut", requis=True).upper()
    if statut and statut not in STATUTS:
        lecteur.erreur("entreprise.statut", "choix : EI, EURL, SARL, SAS, SASU, SA, SNC, SCOP ou autre")
    dirigeant = lecteur.texte(ent, "entreprise", "dirigeant", requis=True, max_len=80)
    siret = re.sub(r"\s", "", lecteur.texte(ent, "entreprise", "siret", requis=True))
    if siret and not siret_valide(siret):
        lecteur.erreur("entreprise.siret", "SIRET invalide : 14 chiffres (vérifiez sur annuaire-entreprises.data.gouv.fr)")
    elif siret and set(siret) == {"0"}:
        lecteur.bloquant_hors_demo("entreprise.siret", "SIRET fictif (que des zéros)")
    immatriculation = lecteur.texte(ent, "entreprise", "immatriculation", max_len=120)
    capital = lecteur.texte(ent, "entreprise", "capital", max_len=40)
    if statut in STATUTS_SOCIETE:
        if not capital:
            lecteur.erreur("entreprise.capital", f"obligatoire pour une {statut} (mentions légales)")
        if not immatriculation:
            lecteur.erreur("entreprise.immatriculation", "obligatoire pour une société, par exemple « RCS Rennes 123 456 789 »")
    tva = lecteur.texte(ent, "entreprise", "tva_intracom", max_len=20)
    assurance = lecteur.texte(ent, "entreprise", "assurance_decennale", max_len=200)
    if not assurance and m.schema_type not in ("LocalBusiness",):
        lecteur.attention(
            "entreprise.assurance_decennale",
            "non renseignée : si l'entreprise y est soumise, l'afficher rassure les clients",
        )
    clients_particuliers = lecteur.booleen(ent, "entreprise", "clients_particuliers", True)
    logo = _image(lecteur, dossier, ent, "entreprise", "logo", svg=True)

    # --- Contact ------------------------------------------------------------
    tel_brut = lecteur.texte(con, "contact", "telephone", requis=True)
    telephone = normaliser_telephone(tel_brut) if tel_brut else None
    if tel_brut and telephone is None:
        lecteur.erreur("contact.telephone", "numéro invalide : 10 chiffres, par exemple 06 12 34 56 78")
    email = lecteur.texte(con, "contact", "email", requis=True)
    if email and not COURRIEL.match(email):
        lecteur.erreur("contact.email", "adresse e-mail invalide")
    elif email and demo != "fictive" and domaine_reserve(email):
        lecteur.bloquant_hors_demo("contact.email", "adresse provisoire : remplacez-la par la vraie adresse du client")
    adresse = lecteur.texte(con, "contact", "adresse", requis=True, max_len=120)
    code_postal = lecteur.texte(con, "contact", "code_postal", requis=True)
    if code_postal and not re.fullmatch(r"\d{5}", code_postal):
        lecteur.erreur("contact.code_postal", "5 chiffres, entre guillemets")
    ville = lecteur.texte(con, "contact", "ville", requis=True, max_len=60)
    urgence = lecteur.texte(con, "contact", "urgence", max_len=60)
    lien_avis = lecteur.url(con, "contact", "lien_avis")
    reseaux = {r: v for r in ("facebook", "instagram", "linkedin") if (v := lecteur.url(con, "contact", r))}

    # --- Horaires -----------------------------------------------------------
    horaires: dict[str, str] = {}
    for jour in JOURS:
        texte = lecteur.texte(hor, "horaires", jour, max_len=60)
        if texte:
            horaires[jour] = texte
            if not est_ferme(texte) and not plages(texte) and not sur_rendez_vous(texte):
                lecteur.attention(f"horaires.{jour}", "affiché tel quel, mais illisible pour Google (exemple : 8h-12h, 14h-18h)")

    # --- Zone ---------------------------------------------------------------
    villes_brutes = zon.get("villes", [])
    zone_villes: list[str] = []
    if not isinstance(villes_brutes, list) or not all(isinstance(v, str) for v in villes_brutes):
        lecteur.erreur("zone.villes", 'liste de communes entre crochets, par exemple ["Rennes", "Bruz"]')
    else:
        zone_villes = [v.strip() for v in villes_brutes if v.strip()]
        if not zone_villes:
            lecteur.erreur("zone.villes", "indiquez au moins une commune")
        if len(zone_villes) > 30:
            lecteur.erreur("zone.villes", "30 communes au plus")
    rayon = lecteur.entier(zon, "zone", "rayon_km", 1, 200)

    # --- Services, atouts, réalisations -------------------------------------
    services: list[Service] = []
    for i, s in enumerate(lecteur.liste("services"), 1):
        champ = f"services n°{i}"
        titre = lecteur.texte(s, champ, "titre", requis=True, max_len=60)
        description = lecteur.texte(s, champ, "description", max_len=400)
        icone = lecteur.texte(s, champ, "icone") or m.icone
        if icone not in ICONES:
            lecteur.erreur(f"{champ}.icone", "icône inconnue ; choix : " + ", ".join(sorted(ICONES)))
            icone = m.icone
        services.append(Service(titre, description, icone))
    if not services:
        lecteur.erreur("services", "indiquez au moins un service ([[services]])")
    if len(services) > 12:
        lecteur.erreur("services", "12 services au plus")

    atouts = []
    for i, a in enumerate(lecteur.liste("atouts"), 1):
        champ = f"atouts n°{i}"
        atouts.append(
            Atout(
                lecteur.texte(a, champ, "titre", requis=True, max_len=50),
                lecteur.texte(a, champ, "texte", max_len=200),
            )
        )
    if len(atouts) > 6:
        lecteur.erreur("atouts", "6 atouts au plus")

    realisations = []
    for i, r in enumerate(lecteur.liste("realisations"), 1):
        champ = f"realisations n°{i}"
        titre = lecteur.texte(r, champ, "titre", requis=True, max_len=80)
        lieu = lecteur.texte(r, champ, "lieu", max_len=60)
        description = lecteur.texte(r, champ, "description", max_len=300)
        photo = _image(lecteur, dossier, r, champ, "photo")
        if photo is None and not r.get("photo"):
            lecteur.bloquant_hors_demo(f"{champ}.photo", "photo obligatoire (une vraie photo du chantier)")
        realisations.append(Realisation(titre, lieu, description, photo))
    if len(realisations) > 24:
        lecteur.erreur("realisations", "24 réalisations au plus")

    # --- Médiateur ------------------------------------------------------------
    mediateur = None
    med_nom = lecteur.texte(med, "mediateur", "nom", max_len=120)
    med_adresse = lecteur.texte(med, "mediateur", "adresse", max_len=200)
    med_site = lecteur.url(med, "mediateur", "site")
    if med_nom and med_site:
        mediateur = Mediateur(med_nom, med_adresse, med_site)
    elif med_nom or med_site:
        lecteur.erreur("mediateur", "indiquez au moins le nom et le site internet du médiateur")
    elif clients_particuliers:
        lecteur.bloquant_hors_demo(
            "mediateur",
            "obligatoire si l'entreprise travaille pour des particuliers (art. L616-1 du Code de la consommation)",
        )

    # --- Site -----------------------------------------------------------------
    domaine = lecteur.texte(sit, "site", "domaine", requis=True).lower().rstrip("/")
    if domaine.startswith(("http://", "https://")):
        lecteur.erreur("site.domaine", "écrivez le nom seul, sans https:// (exemple : plomberie-dupont.fr)")
        domaine = domaine.split("://", 1)[1]
    if domaine and not DOMAINE.match(domaine):
        lecteur.erreur("site.domaine", "nom de domaine invalide (exemple : plomberie-dupont.fr)")

    theme_nom = lecteur.texte(sit, "site", "theme") or "ardoise"
    if theme_nom not in THEMES:
        lecteur.erreur("site.theme", "choix : " + ", ".join(THEMES))
        theme_nom = "ardoise"
    principale = lecteur.texte(sit, "site", "couleur") or THEMES[theme_nom].principale
    accent = lecteur.texte(sit, "site", "accent") or THEMES[theme_nom].accent
    for cle, valeur in (("couleur", principale), ("accent", accent)):
        if not HEX.match(valeur):
            lecteur.erreur(f"site.{cle}", "couleur au format #RRVVBB, par exemple #1E3A5F")
    if HEX.match(principale) and contraste(principale, "#FFFFFF") < 4.5:
        lecteur.erreur("site.couleur", "trop claire : le texte ne serait pas lisible (choisissez une couleur plus foncée)")
    if HEX.match(accent) and contraste(accent, texte_sur(accent)) < 4.5:
        lecteur.erreur("site.accent", "le texte des boutons ne serait pas lisible sur cette couleur")

    formulaire = lecteur.url(sit, "site", "formulaire")
    prestataire = lecteur.texte(sit, "site", "formulaire_prestataire", max_len=120)
    if formulaire and not prestataire:
        lecteur.erreur(
            "site.formulaire_prestataire",
            "indiquez le service qui reçoit les messages du formulaire (nom et pays), pour la politique de confidentialité",
        )

    hebergeur_cle = (lecteur.texte(sit, "site", "hebergeur") or "cloudflare").lower()
    if hebergeur_cle in HEBERGEURS:
        hebergeur = HEBERGEURS[hebergeur_cle]
    elif hebergeur_cle == "autre":
        hebergeur = Hebergeur(
            lecteur.texte(sit, "site", "hebergeur_nom", requis=True),
            lecteur.texte(sit, "site", "hebergeur_adresse", requis=True),
            lecteur.texte(sit, "site", "hebergeur_telephone", requis=True),
        )
    else:
        lecteur.erreur("site.hebergeur", "choix : cloudflare ou autre (avec hebergeur_nom, hebergeur_adresse, hebergeur_telephone)")
        hebergeur = HEBERGEURS["cloudflare"]

    credit = lecteur.booleen(sit, "site", "credit", True)
    credit_nom = lecteur.texte(sit, "site", "credit_nom", max_len=60) or "Site pour tous"
    credit_url = lecteur.url(sit, "site", "credit_url")

    problemes = lecteur.problemes
    if any(p.niveau == "erreur" for p in problemes):
        return None, problemes

    fiche = Fiche(
        dossier=dossier,
        nom=nom,
        metier=m,
        metier_libelle=metier_libelle,
        slogan=slogan,
        presentation=presentation,
        annee_creation=annee,
        devis_gratuit=devis_gratuit,
        statut=statut,
        dirigeant=dirigeant,
        siret=siret,
        immatriculation=immatriculation,
        capital=capital,
        tva_intracom=tva,
        assurance=assurance,
        logo=logo,
        clients_particuliers=clients_particuliers,
        telephone=telephone or "",
        email=email,
        adresse=adresse,
        code_postal=code_postal,
        ville=ville,
        urgence=urgence,
        lien_avis=lien_avis,
        reseaux=reseaux,
        horaires=horaires,
        zone_villes=zone_villes,
        rayon_km=rayon,
        services=services,
        atouts=atouts,
        realisations=realisations,
        mediateur=mediateur,
        domaine=domaine,
        theme_nom=theme_nom,
        couleur_principale=principale.upper(),
        couleur_accent=accent.upper(),
        demo=demo,
        formulaire=formulaire,
        formulaire_prestataire=prestataire,
        hebergeur_cle=hebergeur_cle,
        hebergeur=hebergeur,
        credit=credit,
        credit_nom=credit_nom,
        credit_url=credit_url,
        problemes=problemes,
    )
    return fiche, problemes


def _image(lecteur: _Lecteur, dossier: Path, sec: dict, champ: str, cle: str, *, svg: bool = False) -> Path | None:
    chemin_texte = lecteur.texte(sec, champ, cle)
    if not chemin_texte:
        return None
    chemin = (dossier / chemin_texte).resolve()
    extensions = EXTENSIONS_IMAGE | ({".svg"} if svg else set())
    if not chemin.is_relative_to(dossier.resolve()):
        lecteur.erreur(f"{champ}.{cle}", "l'image doit se trouver dans le dossier du client")
        return None
    if chemin.suffix.lower() not in extensions:
        lecteur.erreur(f"{champ}.{cle}", "format accepté : " + ", ".join(sorted(extensions)))
        return None
    if not chemin.is_file():
        lecteur.bloquant_hors_demo(f"{champ}.{cle}", f"image introuvable : {chemin_texte}")
        return None
    if chemin.suffix.lower() == ".svg":
        contenu = chemin.read_text(encoding="utf-8", errors="replace").lower()
        if "<script" in contenu or re.search(r"\son[a-z]+\s*=", contenu) or "javascript:" in contenu:
            lecteur.erreur(f"{champ}.{cle}", "ce SVG contient du code : utilisez un PNG ou un SVG propre")
            return None
    return chemin
