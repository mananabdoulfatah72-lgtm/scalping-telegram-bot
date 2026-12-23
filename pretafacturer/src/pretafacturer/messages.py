"""Messages prêts à copier pour demander à un client ce qui manque. L'outil n'envoie rien lui-même."""

from __future__ import annotations

from urllib.parse import quote

from . import clients as cl


def a_demander(c: dict) -> list[str]:
    """Informations à demander, en français courant."""
    manque = cl.manques(c)
    public = c["type"] == "public"
    niveau = (c.get("resultat") or {}).get("niveau", "")
    demandes = []
    if public and "siret" in manque:
        demandes.append("votre numéro SIRET (14 chiffres), nécessaire pour le dépôt sur Chorus Pro")
        demandes.append("le code du service qui reçoit nos factures, s'il est obligatoire chez vous")
    elif "siren" in manque or c["statut"] == "a_completer" and niveau in ("fermee", "introuvable"):
        demandes.append("votre numéro SIREN (9 chiffres) ou SIRET (14 chiffres)")
    if {"adresse", "cp", "ville"} & set(manque):
        demandes.append("l'adresse complète à faire figurer sur la facture")
    return demandes


def message(c: dict, signature: str) -> dict[str, str]:
    """Objet, texte et lien « mailto: » pour ce client."""
    demandes = a_demander(c) or ["votre numéro SIREN (9 chiffres)"]
    nom = c["nom"] or "votre entreprise"
    niveau = (c.get("resultat") or {}).get("niveau", "")
    contexte = "Nous mettons à jour nos fiches clients pour la facture électronique : une facture sans le bon numéro d'entreprise peut être rejetée."
    if niveau == "fermee":
        contexte += " Le numéro que nous avons pour vous correspond à une entreprise fermée au registre."
    lignes = "\n".join(f"- {d}{' ;' if i < len(demandes) - 1 else '.'}" for i, d in enumerate(demandes))
    texte = f"Bonjour,\n\n{contexte}\n\nPour {nom}, pouvez-vous nous indiquer :\n{lignes}\n\nMerci d'avance,\n{signature or '[Votre nom et votre entreprise]'}\n"
    objet = f"Vos informations de facturation, {nom}"
    lien = f"mailto:{quote(c['email'], safe='@')}?subject={quote(objet)}&body={quote(texte)}" if "@" in c["email"] else ""
    return {"objet": objet, "texte": texte, "lien": lien}
