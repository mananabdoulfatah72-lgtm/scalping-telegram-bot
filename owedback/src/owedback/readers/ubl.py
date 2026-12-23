"""UBL 2.1 invoices and credit notes (Peppol, XRechnung, Belgium, Netherlands, Nordics, Australia, France)."""

from __future__ import annotations

import xml.etree.ElementTree as ET  # noqa: S405 - only for types

from ..model import Extra, Invoice, Line, Party, ReadError, Tax
from ..money import ZERO
from .xmlsafe import address, day, every, find, iban, name, number, text


def read(root: ET.Element) -> list[Invoice]:
    if name(root) not in ("Invoice", "CreditNote"):
        raise ReadError("unknown_format", name(root))
    code = text(root, "InvoiceTypeCode", "CreditNoteTypeCode")
    credit = name(root) == "CreditNote" or code in ("381", "396", "81", "83", "261")
    invoice = Invoice(
        kind="credit" if credit else "invoice",
        number=text(root, "ID"),
        issue_date=day(text(root, "IssueDate")),
        due_date=day(text(root, "DueDate", "PaymentMeans/PaymentDueDate", "PaymentTerms/PaymentDueDate")),
        currency=text(root, "DocumentCurrencyCode") or "EUR",
        seller=_party(find(root, "AccountingSupplierParty/Party")),
        buyer=_party(find(root, "AccountingCustomerParty/Party")),
        order_ref=text(root, "OrderReference/ID"),
        refers_to=[t for e in every(root, "BillingReference/InvoiceDocumentReference") if (t := text(e, "ID"))],
        note=text(root, "Note"),
        source="ubl",
    )
    for means in every(root, "PaymentMeans"):
        account = iban(text(means, "PayeeFinancialAccount/ID"))
        if account and account not in invoice.ibans:
            invoice.ibans.append(account)
    for extra in every(root, "AllowanceCharge"):
        amount = number(extra, "Amount")
        if amount is None:
            continue
        item = Extra(amount, text(extra, "AllowanceChargeReason"))
        (invoice.charges if _is_charge(extra) else invoice.allowances).append(item)
    for total in every(root, "TaxTotal"):
        amount = total.find("{*}TaxAmount")
        if amount is not None and amount.get("currencyID", invoice.currency) == invoice.currency:
            invoice.vat_total = number(total, "TaxAmount")
            invoice.taxes = [
                Tax(number(t, "TaxableAmount"), number(t, "TaxCategory/Percent", "Percent"), number(t, "TaxAmount"))
                for t in every(total, "TaxSubtotal")
            ]
            break
    sums = find(root, "LegalMonetaryTotal")
    invoice.lines_total = number(sums, "LineExtensionAmount")
    invoice.net_total = number(sums, "TaxExclusiveAmount")
    invoice.gross_total = number(sums, "TaxInclusiveAmount")
    invoice.prepaid = number(sums, "PrepaidAmount") or ZERO
    invoice.rounding = number(sums, "PayableRoundingAmount") or ZERO
    invoice.payable = number(sums, "PayableAmount")
    for position, item in enumerate(every(root, "InvoiceLine", "CreditNoteLine"), 1):
        invoice.lines.append(_line(item, position))
    return [invoice]


def _is_charge(extra: ET.Element) -> bool:
    return text(extra, "ChargeIndicator").lower() in ("true", "1")


def _party(party: ET.Element | None) -> Party:
    vat = ""
    for scheme in every(party, "PartyTaxScheme"):
        if text(scheme, "TaxScheme/ID").upper() in ("VAT", "") or not vat:
            vat = text(scheme, "CompanyID") or vat
    return Party(
        name=text(party, "PartyLegalEntity/RegistrationName", "PartyName/Name"),
        vat_id=vat,
        reg_id=text(party, "PartyLegalEntity/CompanyID", "PartyIdentification/ID"),
        email=text(party, "Contact/ElectronicMail"),
        country=text(party, "PostalAddress/Country/IdentificationCode"),
        endpoint=address(find(party, "EndpointID"), "schemeID"),
    )


def _line(item: ET.Element, position: int) -> Line:
    quantity = find(item, "InvoicedQuantity", "CreditedQuantity")
    price = find(item, "Price")
    product = find(item, "Item")
    line = Line(
        position=position,
        description=text(product, "Name") or text(product, "Description"),
        quantity=number(item, "InvoicedQuantity", "CreditedQuantity"),
        unit=quantity.get("unitCode", "") if quantity is not None else "",
        unit_price=number(price, "PriceAmount"),
        price_base=number(price, "BaseQuantity") or Line(0).price_base,
        list_price=number(price, "AllowanceCharge/BaseAmount"),
        net=number(item, "LineExtensionAmount"),
        vat_rate=number(product, "ClassifiedTaxCategory/Percent"),
        sku=text(product, "SellersItemIdentification/ID"),
        buyer_sku=text(product, "BuyersItemIdentification/ID"),
        gtin=text(product, "StandardItemIdentification/ID"),
        note=text(item, "Note"),
    )
    for extra in every(item, "AllowanceCharge"):
        amount = number(extra, "Amount") or ZERO
        if _is_charge(extra):
            line.charge += amount
        else:
            line.discount += amount
    return line
