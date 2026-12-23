"""What each problem is called on the e-invoicing networks.

- Peppol codes: OPStatusReason, OPStatusAction and UNCL4343-T111 lists of the Peppol Invoice Response (OpenPEPPOL, poacc-upgrade-3).
- French codes: reasons of AFNOR XP Z12-012, annex A, only those whose meaning could be read in a published source
  (OVHcloud, Tiime, Tungsten Automation). A price or quantity disagreement uses the status « En litige » (207), never « Refusée ».
  To be checked against the standard itself before any direct connection to a platform.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET  # noqa: S405 - writes only
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class Problem:
    group: str  # price, quantity, amount, duplicate, bank, delivery, terms, reading
    reason: str  # Peppol OPStatusReason
    action: str  # Peppol OPStatusAction
    french: str = ""
    claim: bool = True  # can be written to the supplier
    price: bool = False  # the price of the line must not become a reference


PROBLEMS = {
    "reading": Problem("reading", "", "", claim=False),
    "page_differs": Problem("amount", "LEG", "NIN"),
    "duplicate_number": Problem("duplicate", "OTH", "CNF", "DOUBLON"),
    "duplicate_content": Problem("duplicate", "OTH", "CNF"),
    "wrong_buyer": Problem("terms", "LEG", "NIN"),
    "iban_invalid": Problem("bank", "FIN", "PIN", claim=False),
    "iban_changed": Problem("bank", "FIN", "PIN", claim=False),
    "line_math": Problem("amount", "OTH", "CNP", "CALCUL_ERR"),
    "total_math": Problem("amount", "OTH", "CNP", "MONTANTTOTAL_ERR"),
    "vat_math": Problem("amount", "LEG", "NIN", "CALCUL_ERR"),
    "gross_math": Problem("amount", "LEG", "NIN", "MONTANTTOTAL_ERR"),
    "price_over_agreed": Problem("price", "PRI", "CNP", "PU_ERR", price=True),
    "price_up": Problem("price", "PRI", "CNP", "PU_ERR", price=True),
    "price_creep": Problem("price", "PRI", "CNP", "PU_ERR", price=True),
    "discount_lost": Problem("price", "PRI", "CNP", "REM_ERR", price=True),
    "pack_shrunk": Problem("price", "PRI", "CNP", "PU_ERR", price=True),
    "unit_changed": Problem("quantity", "ITM", "PIN"),
    "vat_rate_changed": Problem("amount", "LEG", "PIN", "TX_TVA_ERR"),
    "quantity_unusual": Problem("quantity", "QTY", "PIN", "QTE_ERR"),
    "duplicate_line": Problem("quantity", "QTY", "CNP", "QTE_ERR"),
    "new_charge": Problem("price", "PRI", "CNP"),
    "terms_shorter": Problem("terms", "PAY", "PIN"),
    # reported by a person
    "quantity_missing": Problem("quantity", "QTY", "CNP", "QTE_ERR"),
    "not_delivered": Problem("delivery", "DEL", "CNP", "LIVR_INCOMP"),
    "damaged": Problem("delivery", "QUA", "CNP"),
    "wrong_item": Problem("delivery", "ITM", "CNP", "ART_ERR"),
    "price_quoted": Problem("price", "PRI", "CNP", "PU_ERR", price=True),
    "not_ordered": Problem("delivery", "UNR", "CNP"),
    "other": Problem("amount", "OTH", "CNP"),
}
MANUAL = ("quantity_missing", "not_delivered", "damaged", "wrong_item", "price_quoted", "not_ordered", "other")
CLAIMABLE = tuple(code for code, p in PROBLEMS.items() if p.claim)
PRICE = tuple(code for code, p in PROBLEMS.items() if p.price)

# Names of the lists, as published
PEPPOL_REASONS = {
    "LEG": "Legal information incorrect", "QUA": "Item quality insufficient", "DEL": "Delivery issues", "PRI": "Prices incorrect", "QTY": "Quantity incorrect",
    "ITM": "Items incorrect", "PAY": "Payment terms incorrect", "UNR": "Not recognized", "FIN": "Finance incorrect", "OTH": "Other",
}
PEPPOL_ACTIONS = {"PIN": "Provide information", "NIN": "Issue new invoice", "CNF": "Credit fully", "CNP": "Credit partially", "CNA": "Credit the amount"}
FRENCH_REASONS = {
    "PU_ERR": "Prix unitaire incorrect", "REM_ERR": "Remise erronée", "QTE_ERR": "Quantité facturée incorrecte", "TX_TVA_ERR": "Taux de TVA erroné",
    "MONTANTTOTAL_ERR": "Montant total erroné", "CALCUL_ERR": "Erreur de calcul", "DOUBLON": "Facture en doublon", "ART_ERR": "Article facturé incorrect",
    "LIVR_INCOMP": "Problème de livraison",
}
_ORDER = ("CNF", "NIN", "CNP", "PIN")

_NS = "urn:oasis:names:specification:ubl:schema:xsd:"
_CAC, _CBC = _NS + "CommonAggregateComponents-2", _NS + "CommonBasicComponents-2"


def reasons(codes: list[str]) -> list[str]:
    return list(dict.fromkeys(PROBLEMS[c].reason for c in codes if PROBLEMS[c].reason))


def french(codes: list[str]) -> list[str]:
    return list(dict.fromkeys(PROBLEMS[c].french for c in codes if PROBLEMS[c].french))


def action(codes: list[str], paid: bool = False) -> str:
    """What the supplier is asked to do, the strongest request first."""
    asked = {PROBLEMS[c].action for c in codes}
    best = next((a for a in _ORDER if a in asked), "PIN")
    return "CNA" if paid and best in ("CNF", "CNP") else best


def invoice_response(
    reference: str, day: date, buyer: tuple[str, str], seller: tuple[str, str], invoice: tuple[str, date | None], codes: list[str], text: str, paid: bool = False
) -> bytes:
    """A Peppol Invoice Response « under query », to hand to the access point. Parties are (name, « scheme:address »)."""
    ET.register_namespace("", _NS + "ApplicationResponse-2")
    ET.register_namespace("cac", _CAC)
    ET.register_namespace("cbc", _CBC)
    root = ET.Element(f"{{{_NS}ApplicationResponse-2}}ApplicationResponse")

    def put(parent: ET.Element, name: str, value: str, **attributes: str) -> None:
        ET.SubElement(parent, f"{{{_CBC}}}{name}", attributes).text = value

    def group(parent: ET.Element, name: str) -> ET.Element:
        return ET.SubElement(parent, f"{{{_CAC}}}{name}")

    put(root, "CustomizationID", "urn:fdc:peppol.eu:poacc:trns:invoice_response:3")
    put(root, "ProfileID", "urn:fdc:peppol.eu:poacc:bis:invoice_response:3")
    put(root, "ID", reference)
    put(root, "IssueDate", day.isoformat())
    if text:
        put(root, "Note", " ".join(text.split())[:2000])
    for tag, (name, address) in (("SenderParty", buyer), ("ReceiverParty", seller)):
        scheme, _, value = address.partition(":")
        party = group(root, tag)
        put(party, "EndpointID", value, schemeID=scheme)
        put(group(party, "PartyLegalEntity"), "RegistrationName", name)
    document = group(root, "DocumentResponse")
    response = group(document, "Response")
    put(response, "ResponseCode", "UQ")
    put(response, "EffectiveDate", day.isoformat())
    for code in reasons(codes):
        status = group(response, "Status")
        put(status, "StatusReasonCode", code, listID="OPStatusReason")
        put(status, "StatusReason", PEPPOL_REASONS[code])
    status = group(response, "Status")
    asked = action(codes, paid)
    put(status, "StatusReasonCode", asked, listID="OPStatusAction")
    put(status, "StatusReason", PEPPOL_ACTIONS[asked])
    target = group(document, "DocumentReference")
    put(target, "ID", invoice[0])
    if invoice[1]:
        put(target, "IssueDate", invoice[1].isoformat())
    put(target, "DocumentTypeCode", "380")
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
