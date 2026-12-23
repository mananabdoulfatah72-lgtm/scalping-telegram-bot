"""UN/CEFACT Cross Industry Invoice: Factur-X, ZUGFeRD 1 and 2, XRechnung, and the French reform."""

from __future__ import annotations

import xml.etree.ElementTree as ET  # noqa: S405 - only for types
from decimal import Decimal

from ..model import Extra, Invoice, Line, Party, ReadError, Tax
from ..money import ZERO, decimal
from .xmlsafe import address, day, every, find, iban, name, number, text

_CREDIT = {"381", "396", "81", "83", "261", "380C"}


def read(root: ET.Element) -> list[Invoice]:
    if name(root) not in ("CrossIndustryInvoice", "CrossIndustryDocument"):
        raise ReadError("unknown_format", name(root))
    head = find(root, "ExchangedDocument", "HeaderExchangedDocument")
    trade = find(root, "SupplyChainTradeTransaction", "SpecifiedSupplyChainTradeTransaction")
    agreement = find(trade, "ApplicableHeaderTradeAgreement", "ApplicableSupplyChainTradeAgreement")
    settlement = find(trade, "ApplicableHeaderTradeSettlement", "ApplicableSupplyChainTradeSettlement")
    sums = find(
        settlement,
        "SpecifiedTradeSettlementHeaderMonetarySummation",
        "SpecifiedTradeSettlementMonetarySummation",
    )
    invoice = Invoice(
        kind="credit" if text(head, "TypeCode") in _CREDIT else "invoice",
        number=text(head, "ID"),
        issue_date=day(text(head, "IssueDateTime/DateTimeString", "IssueDateTime/DateTime")),
        due_date=day(
            text(settlement, "SpecifiedTradePaymentTerms/DueDateDateTime/DateTimeString", "SpecifiedTradePaymentTerms/DueDateDateTime/DateTime")
        ),
        currency=text(settlement, "InvoiceCurrencyCode") or "EUR",
        seller=_party(find(agreement, "SellerTradeParty")),
        buyer=_party(find(agreement, "BuyerTradeParty")),
        order_ref=text(agreement, "BuyerOrderReferencedDocument/IssuerAssignedID", "BuyerOrderReferencedDocument/ID"),
        refers_to=[t for e in every(settlement, "InvoiceReferencedDocument") if (t := text(e, "IssuerAssignedID", "ID"))],
        note=text(head, "IncludedNote/Content"),
        source="cii",
    )
    for means in every(settlement, "SpecifiedTradeSettlementPaymentMeans"):
        account = iban(text(means, "PayeePartyCreditorFinancialAccount/IBANID"))
        if account and account not in invoice.ibans:
            invoice.ibans.append(account)
    for extra in every(settlement, "SpecifiedTradeAllowanceCharge"):
        amount = number(extra, "ActualAmount")
        if amount is None:
            continue
        item = Extra(amount, text(extra, "Reason"))
        (invoice.charges if _is_charge(extra) else invoice.allowances).append(item)
    for charge in every(settlement, "SpecifiedLogisticsServiceCharge"):
        amount = number(charge, "AppliedAmount")
        if amount is not None:
            invoice.charges.append(Extra(amount, text(charge, "Description")))
    invoice.taxes = [
        Tax(
            number(t, "BasisAmount"),
            number(t, "RateApplicablePercent", "ApplicablePercent"),
            number(t, "CalculatedAmount"),
        )
        for t in every(settlement, "ApplicableTradeTax")
    ]
    invoice.lines_total = number(sums, "LineTotalAmount")
    invoice.net_total = number(sums, "TaxBasisTotalAmount")
    invoice.vat_total = _tax_total(sums, invoice.currency)
    invoice.gross_total = number(sums, "GrandTotalAmount")
    invoice.prepaid = number(sums, "TotalPrepaidAmount") or ZERO
    invoice.rounding = number(sums, "RoundingAmount") or ZERO
    invoice.payable = number(sums, "DuePayableAmount")
    if invoice.payable is None:
        invoice.payable = invoice.gross_total
    for item in every(trade, "IncludedSupplyChainTradeLineItem"):
        line = _line(item, len(invoice.lines) + 1)
        if line is not None:
            invoice.lines.append(line)
    return [invoice]


def _tax_total(sums: ET.Element | None, currency: str) -> Decimal | None:
    for total in every(sums, "TaxTotalAmount"):
        if total.get("currencyID", currency) == currency:
            return decimal(total.text)
    return None


def _is_charge(extra: ET.Element) -> bool:
    return text(extra, "ChargeIndicator/Indicator", "ChargeIndicator").lower() in ("true", "1")


def _party(party: ET.Element | None) -> Party:
    vat = ""
    for registration in every(party, "SpecifiedTaxRegistration"):
        found = find(registration, "ID")
        if found is not None and (found.get("schemeID") in ("VA", "VAT") or not vat):
            vat = text(registration, "ID")
    return Party(
        name=text(party, "Name", "SpecifiedLegalOrganization/TradingBusinessName"),
        vat_id=vat,
        reg_id=text(party, "SpecifiedLegalOrganization/ID", "GlobalID", "ID"),
        email=text(party, "DefinedTradeContact/EmailURIUniversalCommunication/URIID"),
        country=text(party, "PostalTradeAddress/CountryID"),
        endpoint=address(find(party, "URIUniversalCommunication/URIID"), "schemeID"),
    )


def _line(item: ET.Element, position: int) -> Line | None:
    product = find(item, "SpecifiedTradeProduct")
    agreement = find(item, "SpecifiedLineTradeAgreement", "SpecifiedSupplyChainTradeAgreement")
    delivery = find(item, "SpecifiedLineTradeDelivery", "SpecifiedSupplyChainTradeDelivery")
    settlement = find(item, "SpecifiedLineTradeSettlement", "SpecifiedSupplyChainTradeSettlement")
    net = number(
        settlement,
        "SpecifiedTradeSettlementLineMonetarySummation/LineTotalAmount",
        "SpecifiedTradeSettlementMonetarySummation/LineTotalAmount",
    )
    note = text(item, "AssociatedDocumentLineDocument/IncludedNote/Content")
    if product is None and net is None:
        return None  # a comment line: it charges nothing
    price = find(agreement, "NetPriceProductTradePrice")
    quantity = find(delivery, "BilledQuantity")
    line = Line(
        position=position,
        description=text(product, "Name") or text(product, "Description") or note[:200],
        quantity=number(delivery, "BilledQuantity"),
        unit=quantity.get("unitCode", "") if quantity is not None else "",
        unit_price=number(price, "ChargeAmount"),
        price_base=number(price, "BasisQuantity") or Line(0).price_base,
        list_price=number(agreement, "GrossPriceProductTradePrice/ChargeAmount"),
        net=net,
        vat_rate=number(settlement, "ApplicableTradeTax/RateApplicablePercent", "ApplicableTradeTax/ApplicablePercent"),
        sku=text(product, "SellerAssignedID"),
        buyer_sku=text(product, "BuyerAssignedID"),
        gtin=text(product, "GlobalID"),
        note=note,
    )
    for extra in every(settlement, "SpecifiedTradeAllowanceCharge"):
        amount = number(extra, "ActualAmount") or ZERO
        if _is_charge(extra):
            line.charge += amount
        else:
            line.discount += amount
    return line
