"""Un client du fichier : nettoyage de la ligne, nature du client, corrections possibles et statut.

Statuts : « pret », « a_verifier » (une décision suffit), « a_completer » (il faut demander au client),
« hors_champ » (particulier ou étranger), « attente » (pas encore contrôlé), « retire » et « fusionne ».
"""

from __future__ import annotations

import re

from . import texte as t
from .identifiants import lire as lire_identifiants
from .registre import Entreprise

CHAMPS = ("code", "nom", "siren", "siret", "tva", "adresse", "adresse2", "cp", "ville", "pays", "email", "telephone", "contact")
LIBELLES = {
    "code": "Code client", "nom": "Nom", "nom_officiel": "Nom officiel", "siren": "SIREN", "siret": "SIRET", "tva": "N° de TVA",
    "adresse": "Adresse", "adresse2": "Complément", "cp": "Code postal", "ville": "Ville", "pays": "Pays", "email": "E-mail",
    "telephone": "Téléphone", "contact": "Contact", "type": "Nature du client",
}  # fmt: skip
TYPES = {"entreprise": "Entreprise", "public": "Organisme public", "particulier": "Particulier", "etranger": "Client étranger", "a_preciser": "À préciser"}
STATUTS = {
    "pret": "Prêt", "a_verifier": "À vérifier", "a_completer": "À compléter", "hors_champ": "Hors champ",
    "attente": "Pas encore contrôlé", "retire": "Retiré", "fusionne": "Fusionné",
}  # fmt: skip

PRENOMS = set("""ADAM ADELE ADRIEN AGATHE AGNES AHMED ALAIN ALBERT ALEXANDRA ALEXANDRE ALEXIS ALI ALICE ALINE AMANDINE AMELIE AMINA ANAIS ANDRE
ANDREA ANGELIQUE ANITA ANNE ANNIE ANTHONY ANTOINE ARNAUD ARTHUR AUDREY AURELIE AURELIEN AXEL BAPTISTE BEATRICE BENJAMIN BENOIT BERNADETTE BERNARD
BERTRAND BRIGITTE BRUNO CAMILLE CARINE CAROLE CAROLINE CATHERINE CECILE CEDRIC CELINE CHANTAL CHARLES CHARLOTTE CHLOE CHRISTELLE CHRISTIAN
CHRISTIANE CHRISTINE CHRISTOPHE CLAIRE CLAUDE CLAUDINE CLEMENCE CLEMENT COLETTE CORINNE CYRIL DAMIEN DANIEL DANIELE DANIELLE DAVID DELPHINE DENIS
DENISE DIDIER DOMINIQUE DYLAN EDITH ELISABETH ELISE ELODIE EMILIE EMMA EMMANUEL EMMANUELLE ENZO ERIC ESTELLE ETIENNE EVA EVELYNE FABIEN FABIENNE
FABRICE FANNY FATIMA FLORENCE FLORENT FLORIAN FRANCINE FRANCIS FRANCK FRANCOIS FRANCOISE FREDERIC GABRIEL GAEL GAELLE GENEVIEVE GEORGES GERALD
GERARD GILBERT GILLES GINETTE GISELE GREGORY GUILLAUME GUY GWENAELLE HELENE HENRI HERVE HUBERT HUGO INES IRENE ISABELLE JACQUELINE JACQUES JEAN
JEANNE JEANNINE JENNIFER JEREMY JEROME JESSICA JOCELYNE JOEL JOELLE JONATHAN JORDAN JOSEPH JOSETTE JOSIANE JULIE JULIEN JULIETTE JUSTINE KARIM KARINE
KEVIN KHADIJA LAETITIA LAURA LAURE LAURENCE LAURENT LEA LEO LILIANE LINA LIONEL LOIC LOUIS LOUISE LUC LUCAS LUCIE LUCIEN LUDOVIC LUDIVINE LYDIE MAEL
MAGALI MANON MARC MARCEL MARGAUX MARGUERITE MARIA MARIE MARINE MARION MARTIAL MARTINE MARYSE MATHIEU MATHILDE MATTHIEU MAURICE MAX MAXIME MEHDI
MELANIE MELISSA MICHEL MICHELE MICHELINE MICKAEL MIREILLE MOHAMED MOHAMMED MONIQUE MORGANE MURIEL MYRIAM NADIA NADINE NATHALIE NATHAN NELLY NICOLAS
NICOLE NOE NOEMIE ODETTE ODILE OCEANE OLIVIER OPHELIE PASCAL PASCALE PATRICE PATRICIA PATRICK PAUL PAULETTE PAULINE PHILIPPE PIERRE PIERRETTE
QUENTIN RACHID RAPHAEL RAYMOND REGINE REGIS REMI REMY RENE RENEE ROBERT ROGER ROLAND ROMAIN ROMANE ROSE SABINE SABRINA SAID SAMIR SAMUEL SANDRA
SANDRINE SARAH SEBASTIEN SERGE SEVERINE SIMON SIMONE SOLENE SONIA SOPHIE STEPHANE STEPHANIE SUZANNE SYLVAIN SYLVIANE SYLVIE TANGUY THEO THERESE
THIBAULT THIERRY THOMAS TIPHAINE TRISTAN VALENTIN VALERIE VANESSA VERONIQUE VICTOR VINCENT VIRGINIE VIVIANE WILLIAM XAVIER YANN YANNICK YASMINE
YOUSSEF YVES YVETTE YVONNE ZOE""".split())  # fmt: skip
PUBLIC = re.compile(
    r"^(?:MAIRIE|VILLE|COMMUNE)\b|\b(?:COMMUNAUTE (?:DE COMMUNES|D AGGLOMERATION|URBAINE)|METROPOLE|CCAS|SDIS|EHPAD|CENTRE HOSPITALIER"
    r"|HOPITAL|CHU|LYCEE|COLLEGE|UNIVERSITE|PREFECTURE|RECTORAT|MINISTERE|CONSEIL (?:DEPARTEMENTAL|GENERAL|REGIONAL)|SYNDICAT (?:MIXTE|INTERCOMMUNAL"
    r"|DEPARTEMENTAL)|OFFICE PUBLIC|TRESOR PUBLIC|DIRECTION (?:DEPARTEMENTALE|REGIONALE|GENERALE) D|GENDARMERIE|ECOLE (?:PRIMAIRE|MATERNELLE|ELEMENTAIRE) PUBLIQUE)\b"
)
METIERS = t.COURANTS | set("""GARAGE COIFFURE COIFFEUR SALON ARCHITECTE ARCHITECTES ARCHITECTURE AVOCAT AVOCATS NOTAIRE NOTAIRES CHARPENTE COUVERTURE ELEC
AMBULANCE AMBULANCES TAXI TAXIS TRAITEUR BOUCHERIE FLEURISTE FLEURS PRIMEUR PRIMEURS LIBRAIRIE PRESSE TABAC AUTO AUTOMOBILES MOTO CYCLES TP BTP CONSTRUCTION
CONSTRUCTIONS RENOVATION ISOLATION CHAUFFAGE PAYSAGE PAYSAGES PAYSAGISTE JARDINS NETTOYAGE SECURITE INFORMATIQUE DIGITAL WEB STUDIO PRODUCTION PRODUCTIONS
IMPRIMERIE COMMUNICATION FORMATION FORMATIONS EXPERTISE AUDIT COMPTABLE ASSURANCES ASSURANCE BANQUE LOGISTIQUE EXPORT IMPORT NEGOCE FERME ELEVAGE PEPINIERE
PEPINIERES CAVE CAVES DOMAINE CHATEAU BRASSERIE CREPERIE PIZZERIA BISTROT EPICERIE SUPERMARCHE MAGASIN BOUTIQUE OPTIQUE DENTAIRE MEDICAL SANTE KINE
VETERINAIRE CLINIQUE FRERES FILS ASSOCIES MENUISIER PLOMBIER ELECTRICIEN MACON PEINTRE COUVREUR AMICALE FEDERATION FOYER MUTUELLE FONDATION THEATRE
FESTIVAL SPORT SPORTS SPORTIVE GYMNASE PISCINE CAMPING GITE GITES VOYAGES TOURISME USINE METALLERIE SERRURERIE FERRONNERIE CARRELAGE PLATRERIE
TERRASSEMENT DEMOLITION RECYCLAGE LOCATION DEPANNAGE REPARATION""".split())  # fmt: skip
CIVILITE = re.compile(r"^(?:M|MR|MME|MLLE|MONSIEUR|MADAME|MADEMOISELLE|M ET MME|MR ET MME|MONSIEUR ET MADAME|M OU MME|FAMILLE|INDIVISION|SUCCESSION)\b")

REMARQUES = {
    "arrondi_excel": "Excel a arrondi le numéro : la fin est perdue",
    "siren_invalide": "Le Siren du fichier est mal recopié (clé fausse)",
    "siret_invalide": "Le SIRET du fichier est mal recopié (clé fausse)",
    "siren_illisible": "La case Siren ne contient pas un numéro complet",
    "siret_illisible": "La case SIRET ne contient pas un numéro complet",
    "deux_sirens": "Deux Siren différents sur la même ligne",
    "deux_sirets": "Deux SIRET différents sur la même ligne",
    "siren_siret_differents": "Le Siren et le SIRET du fichier désignent deux entreprises",
    "zeros_remis": "Zéros effacés par Excel, remis en tête du numéro",
    "tva_mal_rangee": "Numéro de TVA trouvé dans une autre colonne",
    "tva_invalide": "Numéro de TVA mal formé",
    "tva_autre_entreprise": "Le numéro de TVA est celui d'une autre entreprise",
    "siren_deduit_tva": "Siren retrouvé grâce au numéro de TVA",
}
SANS_GRAVITE = {"zeros_remis", "tva_mal_rangee", "siren_deduit_tva"}


def deviner_type(c: dict, colonne_type: str = "") -> str:
    """Nature du client. Dans le doute, « a_preciser » : son nom ne sera pas envoyé au registre."""
    indice = t.majuscules(colonne_type)
    nom = t.majuscules(c["nom"])
    if re.search(r"\b(?:PUBLIC|ADMINISTRATION|COLLECTIVITE|MAIRIE)\b", indice):
        return "public"
    if c["siren"]:
        return "public" if PUBLIC.search(nom) else "entreprise"
    if not t.en_france(c["pays"]) or (c["tva"] and not c["tva"].startswith("FR")):
        return "etranger"
    if re.search(r"\b(?:PARTICULIERS?|PRIVE|PERSONNE PHYSIQUE|B2C|MONSIEUR|MADAME|MME|MR|M|MLLE)\b", indice):
        return "particulier"
    if re.search(r"\b(?:PROFESSIONNELS?|PROS?|ENTREPRISES?|SOCIETES?|B2B|ARTISANS?|COMMERCANTS?|ASSOCIATIONS?)\b", indice):
        return "public" if PUBLIC.search(nom) else "entreprise"
    if not nom:
        return "a_preciser"
    mots = nom.split()
    metier = t.forme(c["nom"]) or any(m in METIERS or m in t.FORMES for m in mots)
    if CIVILITE.match(nom) and not metier:
        return "particulier"
    if PUBLIC.search(nom):
        return "public"
    if metier or re.search(r"\d", nom):
        return "entreprise"
    if 2 <= len(mots) <= 4 and any(m in PRENOMS for m in mots):
        return "a_preciser"
    return "entreprise"


def preparer(ligne: list[str], roles: dict[str, int]) -> dict:
    """Champs de travail d'une ligne : chaque information au bon endroit, sans rien inventer."""

    def v(role: str) -> str:
        k = roles.get(role, -1)
        return re.sub(r"\s+", " ", ligne[k]).strip() if 0 <= k < len(ligne) else ""

    c = {champ: v(champ) for champ in CHAMPS}
    ids = lire_identifiants(c["siren"], c["siret"], c["tva"])
    c |= {"siren": ids.siren, "siret": ids.siret, "tva": ids.tva}
    cp, ville = t.code_postal(c["cp"]), c["ville"]
    if not cp and re.search(r"\d{5}", c["cp"]):  # « 69003 Lyon » dans la colonne du code postal
        cp, reste = t.separer_ville(c["cp"])
        ville = ville or reste
    trouve, reste = t.separer_ville(ville)
    if trouve:  # « 69003 Lyon » dans la colonne de la ville
        cp, ville = cp or trouve, reste
    if not cp and not ville and (m := re.search(r"^(.*?)[\s,;–-]+(\d{5})\s+(\D{2,})$", c["adresse"])):  # tout dans l'adresse
        c["adresse"], cp, ville = m[1].strip(), m[2], m[3].strip()
    if t.en_france(c["pays"]):
        c["cp"] = cp or c["cp"]
    c["ville"] = ville
    c["type"] = deviner_type(c, v("type"))
    c["remarques"] = ids.remarques
    return c


def nom_a_envoyer(c: dict) -> bool:
    """Seuls les entreprises et les organismes publics sont cherchés au registre."""
    return c["type"] in ("entreprise", "public") and bool(c["siren"] or c["siret"] or len(t.majuscules(c["nom"])) >= 3)


def etablissement_de(p: dict):
    e = Entreprise.de_dict(p["entreprise"])
    return e, next((x for x in e.tous() if x.siret == p["siret"]), e.siege)


def corrections(c: dict, p: dict, adresse_du_registre: bool = False) -> dict[str, str]:
    """Ce que valider cette proposition changerait dans la fiche : champ → nouvelle valeur."""
    e, etab = etablissement_de(p)
    n: dict[str, str] = {}
    if e.siren != c["siren"]:
        n["siren"] = e.siren
    utile = c["siret"] or not c["siren"] or c["type"] == "public" or p["lieu"] >= 3
    if etab.siret and etab.actif and etab.siret != c["siret"] and utile:
        n["siret"] = etab.siret
    elif c["siret"] and c["siret"][:9] != e.siren:
        n["siret"] = ""
    if e.raison and e.raison != c.get("nom_officiel"):
        n["nom_officiel"] = e.raison
    if not (c["tva"].startswith("FR") and c["tva"][4:] == e.siren):
        if e.tva:
            n["tva"] = e.tva
        elif c["tva"]:
            n["tva"] = ""  # numéro d'une autre entreprise, et le registre n'en donne pas
    registre = {"adresse": etab.adresse, "cp": etab.cp, "ville": etab.ville}
    for champ, valeur in registre.items():
        if valeur and valeur != c[champ] and (adresse_du_registre or not c[champ]):
            n[champ] = valeur
    if e.public and c["type"] == "entreprise":
        n["type"] = "public"
    return n


def manques(c: dict) -> list[str]:
    """Informations encore vides et nécessaires sur une facture à un professionnel."""
    absents = [champ for champ in ("siren", "adresse", "cp", "ville") if not c[champ]]
    if c["type"] == "public" and not c["siret"]:
        absents.append("siret")
    return absents


def _liste(champs: list[str]) -> str:
    noms = [LIBELLES[x] if LIBELLES[x].isupper() else LIBELLES[x].lower() for x in champs]
    return noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1]


def evaluer(c: dict) -> tuple[str, list[str]]:
    """Statut du client et raisons, en phrases courtes."""
    if c.get("fusion_dans"):
        return "fusionne", ["Regroupé avec une autre ligne"]
    if c.get("retire"):
        return "retire", ["Retiré de la liste"]
    if c["type"] == "particulier":
        return "hors_champ", ["Particulier : pas de Siren à indiquer"]
    if c["type"] == "etranger":
        sans_tva = "" if c["tva"] else ", numéro de TVA à vérifier"
        return "hors_champ", [f"Client étranger : absent de l'annuaire français{sans_tva}"]
    if not c["nom"] and not c["siren"]:
        return "a_completer", ["Ni nom ni numéro sur cette ligne"]
    if c["type"] == "a_preciser":
        return "a_verifier", ["Entreprise ou particulier ?"]
    if c["controle"] == "a_faire":
        return "attente", ["Pas encore contrôlé au registre"]
    if c["controle"] == "erreur":
        return "attente", ["Le registre n'a pas répondu : à relancer"]

    r = c.get("resultat") or {"niveau": "aucune", "message": "", "propositions": []}
    niveau, props, choix = r["niveau"], r["propositions"], c.get("choix", "")
    graves = [REMARQUES[x] for x in c["remarques"] if x not in SANS_GRAVITE and x in REMARQUES]
    if choix in ("accepte", "garde"):  # la décision est prise : il ne reste que les trous
        absents = manques(c)
        return ("a_completer", [f"Manque : {_liste(absents)}"]) if absents else ("pret", [])
    if choix == "aucun":
        raison = r["message"] if niveau in ("fermee", "introuvable") else ""
        return "a_completer", [x for x in (raison, f"À demander au client : {_liste(manques(c) or ['siren'])}") if x]
    if niveau == "aucune":
        return "a_completer", [*graves, "Introuvable au registre : Siren à demander au client"]
    if niveau != "conforme":
        return "a_verifier", [*graves, r["message"]]
    utiles = [x for x in corrections(c, props[0]) if x not in ("nom_officiel", "type")] if props else []
    absents = manques(c)
    if absents:
        if set(absents) <= set(utiles):
            return "a_verifier", [*graves, f"Le registre peut compléter : {_liste(absents)}"]
        return "a_completer", [*graves, f"Manque : {_liste(absents)}"]
    if graves:
        return "a_verifier", graves
    return "pret", []


def proposition_sure(c: dict) -> bool:
    """Peut être validée en groupe : correspondance nette, ou simple trou que le registre remplit."""
    r = c.get("resultat")
    if c["statut"] != "a_verifier" or c.get("choix") or not r or not r["propositions"]:
        return False
    if "deux_sirens" in c["remarques"] or "deux_sirets" in c["remarques"] or "siren_siret_differents" in c["remarques"]:
        return False
    return r["niveau"] == "sure" or (r["niveau"] == "conforme" and bool(corrections(c, r["propositions"][0])))
