"""FatturaPA: the Italian e-invoice, mandatory between companies in Italy. One file may hold several invoices."""

from __future__ import annotations

import xml.etree.ElementTree as ET  # noqa: S405 - only for types
from decimal import Decimal

from ..model import Extra, Invoice, Line, Party, ReadError, Tax
from ..money import ZERO, cents
from .xmlsafe import day, every, find, iban, name, number, text

_CREDIT = {"TD04", "TD08"}


def read(root: ET.Element) -> list[Invoice]:
    if name(root) not in ("FatturaElettronica", "FatturaElettronicaSemplificata"):
        raise ReadError("unknown_format", name(root))
    head = find(root, "FatturaElettronicaHeader")
    seller = _party(find(head, "CedentePrestatore"))
    buyer = _party(find(head, "CessionarioCommittente"))
    invoices = [_body(body, seller, buyer) for body in every(root, "FatturaElettronicaBody")]
    if not invoices:
        raise ReadError("no_invoice")
    return invoices


def _party(party: ET.Element | None) -> Party:
    person = find(party, "DatiAnagrafici")
    country = text(person, "IdFiscaleIVA/IdPaese")
    company = text(person, "Anagrafica/Denominazione")
    if not company:
        company = " ".join(t for t in (text(person, "Anagrafica/Nome"), text(person, "Anagrafica/Cognome")) if t)
    return Party(
        name=company,
        vat_id=country + text(person, "IdFiscaleIVA/IdCodice"),
        reg_id=text(person, "CodiceFiscale"),
        email=text(party, "Contatti/Email"),
        country=text(party, "Sede/Nazione") or country,
    )


def _body(body: ET.Element, seller: Party, buyer: Party) -> Invoice:
    head = find(body, "DatiGenerali/DatiGeneraliDocumento")
    invoice = Invoice(
        kind="credit" if text(head, "TipoDocumento") in _CREDIT else "invoice",
        number=text(head, "Numero"),
        issue_date=day(text(head, "Data")),
        currency=text(head, "Divisa") or "EUR",
        seller=seller,
        buyer=buyer,
        order_ref=text(body, "DatiGenerali/DatiOrdineAcquisto/IdDocumento"),
        refers_to=[t for e in every(body, "DatiGenerali/DatiFattureCollegate") if (t := text(e, "IdDocumento"))],
        note=text(head, "Causale"),
        source="fatturapa",
        gross_total=number(head, "ImportoTotaleDocumento"),
        rounding=number(head, "Arrotondamento") or ZERO,
    )
    withheld = sum((number(w, "ImportoRitenuta") or ZERO for w in every(head, "DatiRitenuta")), ZERO)
    invoice.withheld = withheld
    for extra in every(head, "ScontoMaggiorazione"):
        amount = number(extra, "Importo")
        if amount is not None:
            (invoice.charges if text(extra, "Tipo") == "MG" else invoice.allowances).append(Extra(amount))
    for fund in every(head, "DatiCassaPrevidenziale"):
        amount = number(fund, "ImportoContributoCassa")
        if amount is not None:
            invoice.charges.append(Extra(amount, "Cassa previdenziale"))
    goods = find(body, "DatiBeniServizi")
    for position, item in enumerate(every(goods, "DettaglioLinee"), 1):
        invoice.lines.append(_line(item, position))
    for group in every(goods, "DatiRiepilogo"):
        invoice.taxes.append(Tax(number(group, "ImponibileImporto"), number(group, "AliquotaIVA"), number(group, "Imposta")))
    invoice.lines_total = sum((line.net or ZERO for line in invoice.lines), ZERO)
    if invoice.taxes:
        invoice.net_total = sum((t.base or ZERO for t in invoice.taxes), ZERO)
        invoice.vat_total = sum((t.amount or ZERO for t in invoice.taxes), ZERO)
    if invoice.gross_total is None and invoice.net_total is not None:
        invoice.gross_total = invoice.net_total + (invoice.vat_total or ZERO)
    payable = ZERO
    for payment in every(body, "DatiPagamento/DettaglioPagamento"):
        payable += number(payment, "ImportoPagamento") or ZERO
        due = day(text(payment, "DataScadenzaPagamento"))
        if due and (invoice.due_date is None or due < invoice.due_date):
            invoice.due_date = due
        account = iban(text(payment, "IBAN"))
        if account and account not in invoice.ibans:
            invoice.ibans.append(account)
    invoice.payable = payable or invoice.gross_total
    return invoice


def _line(item: ET.Element, position: int) -> Line:
    quantity = number(item, "Quantita")
    price = number(item, "PrezzoUnitario")
    line = Line(
        position=position,
        description=text(item, "Descrizione"),
        quantity=quantity if quantity is not None else Decimal(1),
        unit=text(item, "UnitaMisura"),
        unit_price=price,
        net=number(item, "PrezzoTotale"),
        vat_rate=number(item, "AliquotaIVA"),
        sku=text(item, "CodiceArticolo/CodiceValore"),
    )
    running = price or ZERO
    for extra in every(item, "ScontoMaggiorazione"):
        percent, amount = number(extra, "Percentuale"), number(extra, "Importo")
        step = amount if amount is not None else (running * percent / 100 if percent is not None else ZERO)
        running += step if text(extra, "Tipo") == "MG" else -step
    gap = cents(((price or ZERO) - running) * (line.quantity or ZERO))
    if gap >= 0:
        line.discount = gap
    else:
        line.charge = -gap
    return line
