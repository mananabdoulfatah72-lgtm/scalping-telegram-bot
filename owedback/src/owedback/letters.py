"""Messages to suppliers, in their language: the claim, the reminders, the incomplete credit note.

Nothing is sent from here: the user reads the message, changes it, sends it and says so.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .dates import show_day
from .matching import unit_name
from .money import ZERO, show_money, show_number, show_percent

LANGUAGES = {"en": "English", "fr": "Français", "de": "Deutsch", "nl": "Nederlands", "es": "Español", "it": "Italiano"}
PAYMENT = ("none", "undisputed", "hold")

_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "hello": "Hello,",
        "bye": "Kind regards,",
        "units": "units",
        "of": "of {day}",
        "subject": "{title}: request for a credit note of {total}",
        "subject_ask": "{title}: a point to check",
        "subject_reminder": "Reminder: credit note of {total} ({title})",
        "subject_reminder_ask": "Reminder: our question ({title})",
        "intro": "We checked your invoice {number} {of_day} and need your help with the following:",
        "intro_many": "We checked your recent invoices and need your help with the following:",
        "invoice": "Invoice {number} {of_day}",
        "total": "Amount to correct: {total} before VAT.",
        "ask": "Please send us a credit note for this amount by {deadline}, or tell us what explains the difference.",
        "ask_plain": "Please let us know by {deadline}.",
        "undisputed": "We will pay the undisputed part of the invoice on time.",
        "hold": "We will pay the invoice as soon as it is corrected.",
        "reference": "Our reference: {reference}",
        "reminder": "We wrote to you on {sent} about {invoices} and have not received your answer yet.",
        "reminder_again": "We wrote to you on {sent} about {invoices}. Despite our reminder, we still have no answer.",
        "reminder_promised": "You told us that a credit note was on its way for {invoices}. We have not received it yet.",
        "reminder_left": "We received part of the credit note for {invoices}: {total} is still missing.",
        "reminder_ask": "Could you send us the credit note of {total} by {deadline}, or call us so that we can settle this?",
        "reminder_ask_plain": "Could you answer us by {deadline}, or call us so that we can settle this?",
        "recall": "As a reminder:",
        "incomplete_subject": "Credit note {credit}: {missing} still missing",
        "incomplete": "Thank you for credit note {credit} {of_day}. It covers {credited} of the {total} we asked for: {missing} is still missing.",
        "incomplete_ask": "Please send us a credit note for the balance by {deadline}, or tell us what explains the difference.",
        "price_up": "{item}: billed at {new} instead of {old} on your invoice {ref} {of_ref_day} ({percent}). Difference on {quantity}: {amount}.",
        "price_over_agreed": "{item}: billed at {new}, while the price agreed with you is {old} ({percent}). Difference on {quantity}: {amount}.",
        "price_creep": "{item}: billed at {new} instead of {old} on your invoice {ref} {of_ref_day}, after {steps} successive increases ({percent}). Difference on {quantity}: {amount}.",
        "discount_lost": "{item}: our discount is {discount} points lower than on your invoice {ref} {of_ref_day}. Net price {new} instead of {old}. Difference on {quantity}: {amount}.",
        "pack_shrunk": "{item}: the content went from {before} to {after} compared with your invoice {ref} {of_ref_day}. For the same price per content, it should cost {old} instead of {new}. Difference on {quantity}: {amount}.",
        "price_quoted": "{item}: billed at {new}, while your quote says {old} ({percent}). Difference on {quantity}: {amount}.",
        "new_charge": "{what}: this charge of {amount} was not on your previous invoices and we have no agreement on it.",
        "duplicate_number": "This invoice repeats invoice {ref} {of_ref_day}, which we already have. Please cancel it ({amount}).",
        "duplicate_content": "This invoice bills the same items, quantities and amounts as your invoice {ref} {of_ref_day}. We believe the same delivery was billed twice ({amount}).",
        "line_math": "{item}: billed {billed}, while quantity × price gives {expected}. Difference: {amount}.",
        "total_math": "The total before VAT is {billed}, while the lines add up to {expected}. Difference: {amount}.",
        "vat_math": "The VAT amount is {billed}, while the calculation gives {expected}.",
        "gross_math": "The total including VAT is {billed}, while the calculation gives {expected}.",
        "duplicate_line": "{item}: the same line appears twice ({amount}).",
        "unit_changed": "{item}: the billing unit changed since your invoice {ref} {of_ref_day} ({old_unit}, now {new_unit}). Please confirm the price per unit.",
        "vat_rate_changed": "{item}: the VAT rate went from {old_rate} to {new_rate} since your invoice {ref} {of_ref_day}. Please confirm the right rate.",
        "quantity_unusual": "{item}: quantity billed {quantity}, while we usually order {most} at most. Please confirm the quantity delivered.",
        "wrong_buyer": "The invoice is made out to {buyer} ({vat_id}), not to our company. Please issue it in the right name.",
        "terms_shorter": "The invoice gives us {days} days to pay instead of the usual {usual}. Please confirm our usual terms.",
        "page_differs": "The printed total ({printed}) differs from the total in the electronic data ({data}). Please tell us which one is right and send a corrected invoice.",
        "quantity_missing": "{item}: {part} missing out of {all} billed. Amount: {amount}.",
        "not_delivered": "{item}: billed but not delivered. Amount: {amount}.",
        "damaged": "{item}: goods received damaged ({part}). Amount: {amount}.",
        "wrong_item": "{item}: this is not the item we ordered. Amount: {amount}.",
        "not_ordered": "{item}: we did not order this. Amount: {amount}.",
        "other": "{what} Amount: {amount}.",
        "other_plain": "{what}",
        "title": "Invoice {numbers}",
        "titles": "Invoices {numbers}",
        "name": "invoice {numbers}",
        "names": "invoices {numbers}",
        "and": "and",
        "unit": "unit",
    },
    "fr": {
        "hello": "Bonjour,",
        "bye": "Cordialement,",
        "units": "unités",
        "of": "du {day}",
        "subject": "{title} : demande d'avoir de {total}",
        "subject_ask": "{title} : un point à vérifier",
        "subject_reminder": "Relance : avoir de {total} ({title})",
        "subject_reminder_ask": "Relance : notre question ({title})",
        "intro": "Nous avons vérifié votre facture {number} {of_day} et nous avons besoin de votre aide sur les points suivants :",
        "intro_many": "Nous avons vérifié vos dernières factures et nous avons besoin de votre aide sur les points suivants :",
        "invoice": "Facture {number} {of_day}",
        "total": "Montant à corriger : {total} HT.",
        "ask": "Merci de nous envoyer un avoir de ce montant avant le {deadline}, ou de nous expliquer cet écart.",
        "ask_plain": "Merci de nous répondre avant le {deadline}.",
        "undisputed": "Nous réglerons à l'échéance la partie de la facture qui n'est pas contestée.",
        "hold": "Nous réglerons la facture dès qu'elle sera corrigée.",
        "reference": "Notre référence : {reference}",
        "reminder": "Nous vous avons écrit le {sent} concernant {invoices} et nous n'avons pas encore reçu votre réponse.",
        "reminder_again": "Nous vous avons écrit le {sent} concernant {invoices}. Malgré notre relance, nous n'avons toujours pas de réponse.",
        "reminder_promised": "Vous nous aviez annoncé un avoir pour {invoices}. Nous ne l'avons pas encore reçu.",
        "reminder_left": "Nous avons reçu une partie de l'avoir pour {invoices} : il manque encore {total}.",
        "reminder_ask": "Pouvez-vous nous envoyer l'avoir de {total} avant le {deadline}, ou nous appeler pour régler ce point ?",
        "reminder_ask_plain": "Pouvez-vous nous répondre avant le {deadline}, ou nous appeler pour régler ce point ?",
        "recall": "Pour rappel :",
        "incomplete_subject": "Avoir {credit} : il manque {missing}",
        "incomplete": "Merci pour l'avoir {credit} {of_day}. Il couvre {credited} sur les {total} demandés : il manque encore {missing}.",
        "incomplete_ask": "Merci de nous envoyer un avoir pour le solde avant le {deadline}, ou de nous expliquer cet écart.",
        "price_up": "{item} : facturé {new} au lieu de {old} sur votre facture {ref} {of_ref_day} ({percent}). Écart sur {quantity} : {amount}.",
        "price_over_agreed": "{item} : facturé {new}, alors que le prix convenu avec vous est de {old} ({percent}). Écart sur {quantity} : {amount}.",
        "price_creep": "{item} : facturé {new} au lieu de {old} sur votre facture {ref} {of_ref_day}, après {steps} hausses successives ({percent}). Écart sur {quantity} : {amount}.",
        "discount_lost": "{item} : notre remise est inférieure de {discount} points à celle de votre facture {ref} {of_ref_day}. Prix net {new} au lieu de {old}. Écart sur {quantity} : {amount}.",
        "pack_shrunk": "{item} : le contenu est passé de {before} à {after} par rapport à votre facture {ref} {of_ref_day}. À prix égal pour le même contenu, l'article devrait coûter {old} au lieu de {new}. Écart sur {quantity} : {amount}.",
        "price_quoted": "{item} : facturé {new}, alors que votre devis indique {old} ({percent}). Écart sur {quantity} : {amount}.",
        "new_charge": "{what} : ces frais de {amount} ne figuraient pas sur vos factures précédentes et nous n'avons aucun accord à ce sujet.",
        "duplicate_number": "Cette facture répète la facture {ref} {of_ref_day}, que nous avons déjà reçue. Merci de l'annuler ({amount}).",
        "duplicate_content": "Cette facture reprend les mêmes articles, quantités et montants que votre facture {ref} {of_ref_day}. Nous pensons que la même livraison a été facturée deux fois ({amount}).",
        "line_math": "{item} : facturé {billed}, alors que quantité × prix donne {expected}. Écart : {amount}.",
        "total_math": "Le total HT est de {billed}, alors que la somme des lignes donne {expected}. Écart : {amount}.",
        "vat_math": "Le montant de TVA est de {billed}, alors que le calcul donne {expected}.",
        "gross_math": "Le total TTC est de {billed}, alors que le calcul donne {expected}.",
        "duplicate_line": "{item} : la même ligne apparaît deux fois ({amount}).",
        "unit_changed": "{item} : l'unité de facturation a changé depuis votre facture {ref} {of_ref_day} ({old_unit}, maintenant {new_unit}). Merci de nous confirmer le prix par unité.",
        "vat_rate_changed": "{item} : le taux de TVA est passé de {old_rate} à {new_rate} depuis votre facture {ref} {of_ref_day}. Merci de nous confirmer le bon taux.",
        "quantity_unusual": "{item} : quantité facturée {quantity}, alors que nous en commandons d'habitude {most} au maximum. Merci de nous confirmer la quantité livrée.",
        "wrong_buyer": "La facture est établie au nom de {buyer} ({vat_id}), et non au nom de notre entreprise. Merci de l'établir au bon nom.",
        "terms_shorter": "La facture nous laisse {days} jours pour payer au lieu de {usual} habituellement. Merci de nous confirmer nos conditions habituelles.",
        "page_differs": "Le total imprimé ({printed}) est différent du total des données électroniques ({data}). Merci de nous dire lequel est juste et de nous envoyer une facture corrigée.",
        "quantity_missing": "{item} : il manque {part} sur {all} facturés. Montant : {amount}.",
        "not_delivered": "{item} : facturé mais non livré. Montant : {amount}.",
        "damaged": "{item} : marchandise reçue abîmée ({part}). Montant : {amount}.",
        "wrong_item": "{item} : ce n'est pas l'article que nous avons commandé. Montant : {amount}.",
        "not_ordered": "{item} : nous n'avons pas commandé cet article. Montant : {amount}.",
        "other": "{what} Montant : {amount}.",
        "other_plain": "{what}",
        "title": "Facture {numbers}",
        "titles": "Factures {numbers}",
        "name": "la facture {numbers}",
        "names": "les factures {numbers}",
        "and": "et",
        "unit": "unité",
    },
    "de": {
        "hello": "Guten Tag,",
        "bye": "Mit freundlichen Grüßen",
        "units": "Stück",
        "of": "vom {day}",
        "subject": "{title}: Bitte um Gutschrift über {total}",
        "subject_ask": "{title}: ein Punkt zur Klärung",
        "subject_reminder": "Erinnerung: Gutschrift über {total} ({title})",
        "subject_reminder_ask": "Erinnerung: unsere Frage ({title})",
        "intro": "wir haben Ihre Rechnung {number} {of_day} geprüft und bitten Sie um Klärung der folgenden Punkte:",
        "intro_many": "wir haben Ihre letzten Rechnungen geprüft und bitten Sie um Klärung der folgenden Punkte:",
        "invoice": "Rechnung {number} {of_day}",
        "total": "Zu korrigierender Betrag: {total} netto.",
        "ask": "Bitte senden Sie uns bis zum {deadline} eine Gutschrift über diesen Betrag oder erklären Sie uns die Abweichung.",
        "ask_plain": "Bitte antworten Sie uns bis zum {deadline}.",
        "undisputed": "Den unstrittigen Teil der Rechnung bezahlen wir fristgerecht.",
        "hold": "Wir bezahlen die Rechnung, sobald sie korrigiert ist.",
        "reference": "Unser Zeichen: {reference}",
        "reminder": "wir haben Ihnen am {sent} bezüglich {invoices} geschrieben und noch keine Antwort erhalten.",
        "reminder_again": "wir haben Ihnen am {sent} bezüglich {invoices} geschrieben. Trotz unserer Erinnerung haben wir noch keine Antwort erhalten.",
        "reminder_promised": "Sie haben uns bezüglich {invoices} eine Gutschrift angekündigt. Wir haben sie noch nicht erhalten.",
        "reminder_left": "wir haben bezüglich {invoices} einen Teil der Gutschrift erhalten: Es fehlen noch {total}.",
        "reminder_ask": "Können Sie uns die Gutschrift über {total} bis zum {deadline} senden oder uns anrufen, damit wir dies klären können?",
        "reminder_ask_plain": "Können Sie uns bis zum {deadline} antworten oder uns anrufen, damit wir dies klären können?",
        "recall": "Zur Erinnerung:",
        "incomplete_subject": "Gutschrift {credit}: {missing} fehlen noch",
        "incomplete": "vielen Dank für die Gutschrift {credit} {of_day}. Sie deckt {credited} von den angeforderten {total} ab: Es fehlen noch {missing}.",
        "incomplete_ask": "Bitte senden Sie uns bis zum {deadline} eine Gutschrift über den Restbetrag oder erklären Sie uns die Abweichung.",
        "price_up": "{item}: berechnet mit {new} statt {old} auf Ihrer Rechnung {ref} {of_ref_day} ({percent}). Differenz bei {quantity}: {amount}.",
        "price_over_agreed": "{item}: berechnet mit {new}, vereinbart ist mit Ihnen ein Preis von {old} ({percent}). Differenz bei {quantity}: {amount}.",
        "price_creep": "{item}: berechnet mit {new} statt {old} auf Ihrer Rechnung {ref} {of_ref_day}, nach {steps} aufeinanderfolgenden Erhöhungen ({percent}). Differenz bei {quantity}: {amount}.",
        "discount_lost": "{item}: Unser Rabatt ist um {discount} Punkte niedriger als auf Ihrer Rechnung {ref} {of_ref_day}. Nettopreis {new} statt {old}. Differenz bei {quantity}: {amount}.",
        "pack_shrunk": "{item}: Der Inhalt hat sich gegenüber Ihrer Rechnung {ref} {of_ref_day} von {before} auf {after} verringert. Bei gleichem Preis pro Inhalt müsste der Artikel {old} statt {new} kosten. Differenz bei {quantity}: {amount}.",
        "price_quoted": "{item}: berechnet mit {new}, laut Ihrem Angebot sind es {old} ({percent}). Differenz bei {quantity}: {amount}.",
        "new_charge": "{what}: Diese Kosten von {amount} standen nicht auf Ihren bisherigen Rechnungen, und wir haben dazu keine Vereinbarung.",
        "duplicate_number": "Diese Rechnung wiederholt die Rechnung {ref} {of_ref_day}, die uns bereits vorliegt. Bitte stornieren Sie sie ({amount}).",
        "duplicate_content": "Diese Rechnung enthält dieselben Artikel, Mengen und Beträge wie Ihre Rechnung {ref} {of_ref_day}. Wir gehen davon aus, dass dieselbe Lieferung zweimal berechnet wurde ({amount}).",
        "line_math": "{item}: berechnet {billed}, Menge × Preis ergibt jedoch {expected}. Differenz: {amount}.",
        "total_math": "Die Nettosumme beträgt {billed}, die Summe der Positionen jedoch {expected}. Differenz: {amount}.",
        "vat_math": "Der Umsatzsteuerbetrag lautet {billed}, die Berechnung ergibt jedoch {expected}.",
        "gross_math": "Der Bruttobetrag lautet {billed}, die Berechnung ergibt jedoch {expected}.",
        "duplicate_line": "{item}: Dieselbe Position erscheint zweimal ({amount}).",
        "unit_changed": "{item}: Die Abrechnungseinheit hat sich seit Ihrer Rechnung {ref} {of_ref_day} geändert ({old_unit}, jetzt {new_unit}). Bitte bestätigen Sie uns den Preis pro Einheit.",
        "vat_rate_changed": "{item}: Der Umsatzsteuersatz hat sich seit Ihrer Rechnung {ref} {of_ref_day} von {old_rate} auf {new_rate} geändert. Bitte bestätigen Sie uns den richtigen Satz.",
        "quantity_unusual": "{item}: berechnete Menge {quantity}, üblicherweise bestellen wir höchstens {most}. Bitte bestätigen Sie uns die gelieferte Menge.",
        "wrong_buyer": "Die Rechnung ist auf {buyer} ({vat_id}) ausgestellt und nicht auf unser Unternehmen. Bitte stellen Sie sie auf den richtigen Namen aus.",
        "terms_shorter": "Die Rechnung nennt ein Zahlungsziel von {days} Tagen statt der üblichen {usual} Tage. Bitte bestätigen Sie uns die üblichen Bedingungen.",
        "page_differs": "Der gedruckte Gesamtbetrag ({printed}) weicht vom Betrag in den elektronischen Daten ({data}) ab. Bitte teilen Sie uns mit, welcher richtig ist, und senden Sie uns eine korrigierte Rechnung.",
        "quantity_missing": "{item}: Es fehlen {part} von {all} berechneten. Betrag: {amount}.",
        "not_delivered": "{item}: berechnet, aber nicht geliefert. Betrag: {amount}.",
        "damaged": "{item}: Ware beschädigt erhalten ({part}). Betrag: {amount}.",
        "wrong_item": "{item}: Das ist nicht der von uns bestellte Artikel. Betrag: {amount}.",
        "not_ordered": "{item}: Diesen Artikel haben wir nicht bestellt. Betrag: {amount}.",
        "other": "{what} Betrag: {amount}.",
        "other_plain": "{what}",
        "title": "Rechnung {numbers}",
        "titles": "Rechnungen {numbers}",
        "name": "der Rechnung {numbers}",
        "names": "der Rechnungen {numbers}",
        "and": "und",
        "unit": "Stück",
    },
    "nl": {
        "hello": "Beste,",
        "bye": "Met vriendelijke groet,",
        "units": "stuks",
        "of": "van {day}",
        "subject": "{title}: verzoek om een creditnota van {total}",
        "subject_ask": "{title}: een punt om na te kijken",
        "subject_reminder": "Herinnering: creditnota van {total} ({title})",
        "subject_reminder_ask": "Herinnering: onze vraag ({title})",
        "intro": "We hebben uw factuur {number} {of_day} gecontroleerd en vragen uw hulp bij de volgende punten:",
        "intro_many": "We hebben uw laatste facturen gecontroleerd en vragen uw hulp bij de volgende punten:",
        "invoice": "Factuur {number} {of_day}",
        "total": "Te corrigeren bedrag: {total} exclusief btw.",
        "ask": "Wilt u ons vóór {deadline} een creditnota voor dit bedrag sturen, of uitleggen waar het verschil vandaan komt?",
        "ask_plain": "Wilt u ons vóór {deadline} antwoorden?",
        "undisputed": "Het onbetwiste deel van de factuur betalen we op tijd.",
        "hold": "We betalen de factuur zodra die gecorrigeerd is.",
        "reference": "Onze referentie: {reference}",
        "reminder": "We hebben u op {sent} geschreven over {invoices} en hebben nog geen antwoord ontvangen.",
        "reminder_again": "We hebben u op {sent} geschreven over {invoices}. Ondanks onze herinnering hebben we nog steeds geen antwoord.",
        "reminder_promised": "U heeft ons een creditnota voor {invoices} toegezegd. We hebben die nog niet ontvangen.",
        "reminder_left": "We hebben een deel van de creditnota voor {invoices} ontvangen: er ontbreekt nog {total}.",
        "reminder_ask": "Kunt u ons de creditnota van {total} vóór {deadline} sturen, of ons bellen om dit op te lossen?",
        "reminder_ask_plain": "Kunt u ons vóór {deadline} antwoorden, of ons bellen om dit op te lossen?",
        "recall": "Ter herinnering:",
        "incomplete_subject": "Creditnota {credit}: er ontbreekt nog {missing}",
        "incomplete": "Dank u voor creditnota {credit} {of_day}. Die dekt {credited} van de gevraagde {total}: er ontbreekt nog {missing}.",
        "incomplete_ask": "Wilt u ons vóór {deadline} een creditnota voor het resterende bedrag sturen, of uitleggen waar het verschil vandaan komt?",
        "price_up": "{item}: gefactureerd voor {new} in plaats van {old} op uw factuur {ref} {of_ref_day} ({percent}). Verschil op {quantity}: {amount}.",
        "price_over_agreed": "{item}: gefactureerd voor {new}, terwijl met u een prijs van {old} is afgesproken ({percent}). Verschil op {quantity}: {amount}.",
        "price_creep": "{item}: gefactureerd voor {new} in plaats van {old} op uw factuur {ref} {of_ref_day}, na {steps} opeenvolgende verhogingen ({percent}). Verschil op {quantity}: {amount}.",
        "discount_lost": "{item}: onze korting is {discount} punten lager dan op uw factuur {ref} {of_ref_day}. Nettoprijs {new} in plaats van {old}. Verschil op {quantity}: {amount}.",
        "pack_shrunk": "{item}: de inhoud is van {before} naar {after} gegaan ten opzichte van uw factuur {ref} {of_ref_day}. Bij dezelfde prijs per inhoud zou het artikel {old} moeten kosten in plaats van {new}. Verschil op {quantity}: {amount}.",
        "price_quoted": "{item}: gefactureerd voor {new}, terwijl uw offerte {old} vermeldt ({percent}). Verschil op {quantity}: {amount}.",
        "new_charge": "{what}: deze kosten van {amount} stonden niet op uw eerdere facturen en we hebben hierover geen afspraak.",
        "duplicate_number": "Deze factuur herhaalt factuur {ref} {of_ref_day}, die we al hebben. Wilt u deze annuleren ({amount})?",
        "duplicate_content": "Deze factuur bevat dezelfde artikelen, aantallen en bedragen als uw factuur {ref} {of_ref_day}. We denken dat dezelfde levering twee keer is gefactureerd ({amount}).",
        "line_math": "{item}: gefactureerd {billed}, terwijl aantal × prijs {expected} geeft. Verschil: {amount}.",
        "total_math": "Het totaal exclusief btw is {billed}, terwijl de regels samen {expected} geven. Verschil: {amount}.",
        "vat_math": "Het btw-bedrag is {billed}, terwijl de berekening {expected} geeft.",
        "gross_math": "Het totaal inclusief btw is {billed}, terwijl de berekening {expected} geeft.",
        "duplicate_line": "{item}: dezelfde regel staat er twee keer op ({amount}).",
        "unit_changed": "{item}: de factuureenheid is veranderd sinds uw factuur {ref} {of_ref_day} ({old_unit}, nu {new_unit}). Wilt u de prijs per eenheid bevestigen?",
        "vat_rate_changed": "{item}: het btw-tarief ging van {old_rate} naar {new_rate} sinds uw factuur {ref} {of_ref_day}. Wilt u het juiste tarief bevestigen?",
        "quantity_unusual": "{item}: gefactureerde hoeveelheid {quantity}, terwijl we er gewoonlijk hooguit {most} bestellen. Wilt u de geleverde hoeveelheid bevestigen?",
        "wrong_buyer": "De factuur staat op naam van {buyer} ({vat_id}) en niet op naam van ons bedrijf. Wilt u de factuur op de juiste naam zetten?",
        "terms_shorter": "De factuur geeft ons {days} dagen om te betalen in plaats van de gebruikelijke {usual}. Wilt u onze gebruikelijke voorwaarden bevestigen?",
        "page_differs": "Het gedrukte totaal ({printed}) wijkt af van het totaal in de elektronische gegevens ({data}). Wilt u ons laten weten welk bedrag klopt en een gecorrigeerde factuur sturen?",
        "quantity_missing": "{item}: er ontbreken {part} van de {all} die zijn gefactureerd. Bedrag: {amount}.",
        "not_delivered": "{item}: gefactureerd maar niet geleverd. Bedrag: {amount}.",
        "damaged": "{item}: goederen beschadigd ontvangen ({part}). Bedrag: {amount}.",
        "wrong_item": "{item}: dit is niet het artikel dat we hebben besteld. Bedrag: {amount}.",
        "not_ordered": "{item}: dit hebben we niet besteld. Bedrag: {amount}.",
        "other": "{what} Bedrag: {amount}.",
        "other_plain": "{what}",
        "title": "Factuur {numbers}",
        "titles": "Facturen {numbers}",
        "name": "factuur {numbers}",
        "names": "facturen {numbers}",
        "and": "en",
        "unit": "stuk",
    },
    "es": {
        "hello": "Buenos días:",
        "bye": "Un cordial saludo,",
        "units": "unidades",
        "of": "del {day}",
        "subject": "{title}: solicitud de abono de {total}",
        "subject_ask": "{title}: un punto que comprobar",
        "subject_reminder": "Recordatorio: abono de {total} ({title})",
        "subject_reminder_ask": "Recordatorio: nuestra consulta ({title})",
        "intro": "Hemos revisado su factura {number} {of_day} y necesitamos su ayuda con lo siguiente:",
        "intro_many": "Hemos revisado sus últimas facturas y necesitamos su ayuda con lo siguiente:",
        "invoice": "Factura {number} {of_day}",
        "total": "Importe a corregir: {total} sin IVA.",
        "ask": "Les rogamos que nos envíen un abono por este importe antes del {deadline} o que nos expliquen la diferencia.",
        "ask_plain": "Les rogamos que nos respondan antes del {deadline}.",
        "undisputed": "Pagaremos a su vencimiento la parte de la factura que no está en discusión.",
        "hold": "Pagaremos la factura en cuanto esté corregida.",
        "reference": "Nuestra referencia: {reference}",
        "reminder": "Les escribimos el {sent} sobre {invoices} y todavía no hemos recibido su respuesta.",
        "reminder_again": "Les escribimos el {sent} sobre {invoices}. A pesar de nuestro recordatorio, seguimos sin respuesta.",
        "reminder_promised": "Nos anunciaron un abono para {invoices}. Todavía no lo hemos recibido.",
        "reminder_left": "Hemos recibido una parte del abono para {invoices}: todavía faltan {total}.",
        "reminder_ask": "¿Pueden enviarnos el abono de {total} antes del {deadline} o llamarnos para resolverlo?",
        "reminder_ask_plain": "¿Pueden respondernos antes del {deadline} o llamarnos para resolverlo?",
        "recall": "Como recordatorio:",
        "incomplete_subject": "Abono {credit}: faltan {missing}",
        "incomplete": "Gracias por el abono {credit} {of_day}. Cubre {credited} de los {total} solicitados: todavía faltan {missing}.",
        "incomplete_ask": "Les rogamos que nos envíen un abono por el resto antes del {deadline} o que nos expliquen la diferencia.",
        "price_up": "{item}: facturado a {new} en lugar de {old} en su factura {ref} {of_ref_day} ({percent}). Diferencia en {quantity}: {amount}.",
        "price_over_agreed": "{item}: facturado a {new}, cuando el precio acordado con ustedes es de {old} ({percent}). Diferencia en {quantity}: {amount}.",
        "price_creep": "{item}: facturado a {new} en lugar de {old} en su factura {ref} {of_ref_day}, tras {steps} subidas sucesivas ({percent}). Diferencia en {quantity}: {amount}.",
        "discount_lost": "{item}: nuestro descuento es {discount} puntos menor que en su factura {ref} {of_ref_day}. Precio neto {new} en lugar de {old}. Diferencia en {quantity}: {amount}.",
        "pack_shrunk": "{item}: el contenido ha pasado de {before} a {after} respecto a su factura {ref} {of_ref_day}. Al mismo precio por contenido, debería costar {old} en lugar de {new}. Diferencia en {quantity}: {amount}.",
        "price_quoted": "{item}: facturado a {new}, cuando su presupuesto indica {old} ({percent}). Diferencia en {quantity}: {amount}.",
        "new_charge": "{what}: este cargo de {amount} no figuraba en sus facturas anteriores y no tenemos ningún acuerdo al respecto.",
        "duplicate_number": "Esta factura repite la factura {ref} {of_ref_day}, que ya hemos recibido. Les rogamos que la anulen ({amount}).",
        "duplicate_content": "Esta factura incluye los mismos artículos, cantidades e importes que su factura {ref} {of_ref_day}. Creemos que la misma entrega se ha facturado dos veces ({amount}).",
        "line_math": "{item}: facturado {billed}, cuando cantidad × precio da {expected}. Diferencia: {amount}.",
        "total_math": "El total sin IVA es de {billed}, cuando la suma de las líneas da {expected}. Diferencia: {amount}.",
        "vat_math": "El importe del IVA es de {billed}, cuando el cálculo da {expected}.",
        "gross_math": "El total con IVA es de {billed}, cuando el cálculo da {expected}.",
        "duplicate_line": "{item}: la misma línea aparece dos veces ({amount}).",
        "unit_changed": "{item}: la unidad de facturación ha cambiado desde su factura {ref} {of_ref_day} ({old_unit}, ahora {new_unit}). Les rogamos que nos confirmen el precio por unidad.",
        "vat_rate_changed": "{item}: el tipo de IVA ha pasado de {old_rate} a {new_rate} desde su factura {ref} {of_ref_day}. Les rogamos que nos confirmen el tipo correcto.",
        "quantity_unusual": "{item}: cantidad facturada {quantity}, cuando normalmente pedimos {most} como máximo. Les rogamos que nos confirmen la cantidad entregada.",
        "wrong_buyer": "La factura está emitida a nombre de {buyer} ({vat_id}) y no a nombre de nuestra empresa. Les rogamos que la emitan al nombre correcto.",
        "terms_shorter": "La factura nos da {days} días para pagar en lugar de los {usual} habituales. Les rogamos que nos confirmen nuestras condiciones habituales.",
        "page_differs": "El total impreso ({printed}) es distinto del total de los datos electrónicos ({data}). Les rogamos que nos indiquen cuál es el correcto y nos envíen una factura corregida.",
        "quantity_missing": "{item}: faltan {part} de {all} facturadas. Importe: {amount}.",
        "not_delivered": "{item}: facturado pero no entregado. Importe: {amount}.",
        "damaged": "{item}: mercancía recibida con daños ({part}). Importe: {amount}.",
        "wrong_item": "{item}: no es el artículo que pedimos. Importe: {amount}.",
        "not_ordered": "{item}: no hemos pedido este artículo. Importe: {amount}.",
        "other": "{what} Importe: {amount}.",
        "other_plain": "{what}",
        "title": "Factura {numbers}",
        "titles": "Facturas {numbers}",
        "name": "la factura {numbers}",
        "names": "las facturas {numbers}",
        "and": "y",
        "unit": "unidad",
    },
    "it": {
        "hello": "Buongiorno,",
        "bye": "Cordiali saluti,",
        "units": "pezzi",
        "of": "del {day}",
        "subject": "{title}: richiesta di nota di credito di {total}",
        "subject_ask": "{title}: un punto da verificare",
        "subject_reminder": "Sollecito: nota di credito di {total} ({title})",
        "subject_reminder_ask": "Sollecito: la nostra domanda ({title})",
        "intro": "abbiamo controllato la vostra fattura {number} {of_day} e vi chiediamo di aiutarci sui punti seguenti:",
        "intro_many": "abbiamo controllato le vostre ultime fatture e vi chiediamo di aiutarci sui punti seguenti:",
        "invoice": "Fattura {number} {of_day}",
        "total": "Importo da correggere: {total} IVA esclusa.",
        "ask": "Vi preghiamo di inviarci una nota di credito per questo importo entro {deadline}, oppure di spiegarci la differenza.",
        "ask_plain": "Vi preghiamo di risponderci entro {deadline}.",
        "undisputed": "Pagheremo alla scadenza la parte della fattura non contestata.",
        "hold": "Pagheremo la fattura non appena sarà corretta.",
        "reference": "Nostro riferimento: {reference}",
        "reminder": "vi abbiamo scritto {sent} per {invoices} e non abbiamo ancora ricevuto risposta.",
        "reminder_again": "vi abbiamo scritto {sent} per {invoices}. Nonostante il nostro sollecito, non abbiamo ancora ricevuto risposta.",
        "reminder_promised": "ci avevate annunciato una nota di credito per {invoices}. Non l'abbiamo ancora ricevuta.",
        "reminder_left": "abbiamo ricevuto una parte della nota di credito per {invoices}: mancano ancora {total}.",
        "reminder_ask": "Potete inviarci la nota di credito di {total} entro {deadline}, oppure chiamarci per risolvere la questione?",
        "reminder_ask_plain": "Potete risponderci entro {deadline}, oppure chiamarci per risolvere la questione?",
        "recall": "Come promemoria:",
        "incomplete_subject": "Nota di credito {credit}: mancano {missing}",
        "incomplete": "grazie per la nota di credito {credit} {of_day}. Copre {credited} dei {total} richiesti: mancano ancora {missing}.",
        "incomplete_ask": "Vi preghiamo di inviarci una nota di credito per il saldo entro {deadline}, oppure di spiegarci la differenza.",
        "price_up": "{item}: fatturato a {new} invece di {old} nella vostra fattura {ref} {of_ref_day} ({percent}). Differenza su {quantity}: {amount}.",
        "price_over_agreed": "{item}: fatturato a {new}, mentre il prezzo concordato con voi è di {old} ({percent}). Differenza su {quantity}: {amount}.",
        "price_creep": "{item}: fatturato a {new} invece di {old} nella vostra fattura {ref} {of_ref_day}, dopo {steps} aumenti successivi ({percent}). Differenza su {quantity}: {amount}.",
        "discount_lost": "{item}: il nostro sconto è inferiore di {discount} punti rispetto alla vostra fattura {ref} {of_ref_day}. Prezzo netto {new} invece di {old}. Differenza su {quantity}: {amount}.",
        "pack_shrunk": "{item}: il contenuto è passato da {before} a {after} rispetto alla vostra fattura {ref} {of_ref_day}. A parità di prezzo per contenuto, dovrebbe costare {old} invece di {new}. Differenza su {quantity}: {amount}.",
        "price_quoted": "{item}: fatturato a {new}, mentre il vostro preventivo indica {old} ({percent}). Differenza su {quantity}: {amount}.",
        "new_charge": "{what}: questa spesa di {amount} non era presente nelle vostre fatture precedenti e non abbiamo alcun accordo in merito.",
        "duplicate_number": "Questa fattura ripete la fattura {ref} {of_ref_day}, che abbiamo già ricevuto. Vi preghiamo di annullarla ({amount}).",
        "duplicate_content": "Questa fattura riporta gli stessi articoli, quantità e importi della vostra fattura {ref} {of_ref_day}. Riteniamo che la stessa consegna sia stata fatturata due volte ({amount}).",
        "line_math": "{item}: fatturato {billed}, mentre quantità × prezzo dà {expected}. Differenza: {amount}.",
        "total_math": "Il totale IVA esclusa è di {billed}, mentre la somma delle righe dà {expected}. Differenza: {amount}.",
        "vat_math": "L'importo dell'IVA è di {billed}, mentre il calcolo dà {expected}.",
        "gross_math": "Il totale IVA inclusa è di {billed}, mentre il calcolo dà {expected}.",
        "duplicate_line": "{item}: la stessa riga compare due volte ({amount}).",
        "unit_changed": "{item}: l'unità di fatturazione è cambiata rispetto alla vostra fattura {ref} {of_ref_day} ({old_unit}, ora {new_unit}). Vi preghiamo di confermarci il prezzo per unità.",
        "vat_rate_changed": "{item}: l'aliquota IVA è passata da {old_rate} a {new_rate} rispetto alla vostra fattura {ref} {of_ref_day}. Vi preghiamo di confermarci l'aliquota corretta.",
        "quantity_unusual": "{item}: quantità fatturata {quantity}, mentre di solito ne ordiniamo al massimo {most}. Vi preghiamo di confermarci la quantità consegnata.",
        "wrong_buyer": "La fattura è intestata a {buyer} ({vat_id}) e non alla nostra azienda. Vi preghiamo di emetterla con l'intestazione corretta.",
        "terms_shorter": "La fattura ci concede {days} giorni per pagare invece dei {usual} abituali. Vi preghiamo di confermarci le condizioni abituali.",
        "page_differs": "Il totale stampato ({printed}) è diverso dal totale dei dati elettronici ({data}). Vi preghiamo di indicarci quale sia corretto e di inviarci una fattura corretta.",
        "quantity_missing": "{item}: mancano {part} su {all} fatturati. Importo: {amount}.",
        "not_delivered": "{item}: fatturato ma non consegnato. Importo: {amount}.",
        "damaged": "{item}: merce ricevuta danneggiata ({part}). Importo: {amount}.",
        "wrong_item": "{item}: non è l'articolo che abbiamo ordinato. Importo: {amount}.",
        "not_ordered": "{item}: non abbiamo ordinato questo articolo. Importo: {amount}.",
        "other": "{what} Importo: {amount}.",
        "other_plain": "{what}",
        "title": "Fattura {numbers}",
        "titles": "Fatture {numbers}",
        "name": "la fattura {numbers}",
        "names": "le fatture {numbers}",
        "and": "e",
        "unit": "pezzo",
    },
}


# French puts a no-break space before : ; ? and !
_TEXT["fr"] = {key: re.sub(r" (?=[:;?!])", "\u00a0", text) for key, text in _TEXT["fr"].items()}


@dataclass(slots=True)
class Issue:
    """One problem to write about."""

    code: str
    number: str
    day: date | None
    currency: str = "EUR"
    item: str = ""
    quantity: Decimal | None = None
    unit: str = ""
    amount: Decimal | None = None
    facts: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class Message:
    subject: str
    body: str


def _of(day: date | None, language: str) -> str:
    """« of 5 November 2026 », « dell'8 novembre 2026 »."""
    if day is None:
        return ""
    if language == "it" and day.day in (1, 8, 11):
        return f"dell'{show_day(day, language)}" if day.day != 1 else f"del 1º {show_day(day, language)[2:]}"
    return _TEXT[language]["of"].format(day=show_day(day, language))


def _amount(text: str | None, currency: str, language: str, unit_price: bool = False) -> str:
    return show_money(Decimal(text), currency, language, unit_price) if text else ""


def _count(value: Decimal | str | None, unit: str, language: str) -> str:
    if value in (None, ""):
        return ""
    number = Decimal(value)
    name = unit_name(unit) or _TEXT[language]["unit" if number == 1 else "units"]
    return f"{show_number(number, language, 0, 3)}\u00a0{name}"


def _on(day: date, language: str) -> str:
    """A date inside a sentence. Italian needs its article: « il 5 gennaio », « l'8 gennaio »."""
    text = show_day(day, language)
    if language != "it":
        return text
    return f"l'{text}" if day.day in (8, 11) else f"il 1º{text[1:]}" if day.day == 1 else f"il {text}"


def sentence(issue: Issue, language: str) -> str:
    """One problem, with its evidence, in the supplier's language."""
    words, facts, currency = _TEXT[language], issue.facts, issue.currency
    code = issue.code
    if code == "other" and not issue.amount:
        code = "other_plain"
    values = {
        "item": issue.item,
        "what": facts.get("what", "").strip(),
        "new": _amount(facts.get("new"), currency, language, True) if _is_price(code) else "",
        "old": _amount(facts.get("old"), currency, language, True) if _is_price(code) else "",
        "percent": show_percent(Decimal(facts["percent"]), language, True) if facts.get("percent") else "",
        "ref": facts.get("number", ""),
        "of_ref_day": _of(_day(facts.get("date")), language),
        "steps": facts.get("steps", ""),
        "discount": show_number(Decimal(facts["discount"]), language, 0, 1) if facts.get("discount") else "",
        "before": facts.get("before", ""),
        "after": facts.get("after", ""),
        "billed": _amount(facts.get("billed"), currency, language),
        "expected": _amount(facts.get("expected"), currency, language),
        "printed": _amount(facts.get("printed"), currency, language),
        "data": _amount(facts.get("data"), currency, language),
        "old_unit": unit_name(facts.get("old", "")) or words["units"] if code == "unit_changed" else "",
        "new_unit": unit_name(facts.get("new", "")) or words["units"] if code == "unit_changed" else "",
        "old_rate": show_percent(Decimal(facts["old"]), language) if code == "vat_rate_changed" else "",
        "new_rate": show_percent(Decimal(facts["new"]), language) if code == "vat_rate_changed" else "",
        "most": show_number(Decimal(facts["most"]), language, 0, 3) if facts.get("most") else "",
        "buyer": facts.get("buyer", ""),
        "vat_id": facts.get("vat_id", ""),
        "days": facts.get("days", ""),
        "usual": facts.get("usual", ""),
        "part": _count(facts.get("part"), issue.unit, language),
        "quantity": _count(issue.quantity, issue.unit, language),
        "all": show_number(issue.quantity, language, 0, 3),
        "amount": show_money(issue.amount, currency, language) if issue.amount is not None else "–",
    }
    text = words[code].format(**values)
    return " ".join(text.split(" ")).replace(" .", ".").replace("  ", " ").strip()


def _is_price(code: str) -> bool:
    return code in ("price_up", "price_over_agreed", "price_creep", "discount_lost", "pack_shrunk", "price_quoted")


def _day(text: str | None) -> date | None:
    return date.fromisoformat(text) if text else None


def total(issues: list[Issue]) -> Decimal:
    return sum((i.amount for i in issues if i.amount), ZERO)


def _names(issues: list[Issue], language: str, start: bool = True) -> dict[str, str]:
    """« Invoices F-1, F-2 » for a subject line, « invoices F-1 and F-2 » inside a sentence."""
    words, found = _TEXT[language], list(dict.fromkeys(i.number for i in issues))
    many = "s" if len(found) > 1 else ""
    joined = f" {words['and']} ".join([", ".join(found[:-1]), found[-1]]) if many else found[0]
    title = words["title" + many].format(numbers=", ".join(found))
    if not start and language != "de":
        title = title[0].lower() + title[1:]
    return {"title": title, "invoices": words["name" + many].format(numbers=joined)}


def _points(issues: list[Issue], language: str) -> list[str]:
    """The problems, under a title per invoice when several invoices are concerned."""
    grouped: dict[str, list[Issue]] = {}
    for issue in issues:
        grouped.setdefault(issue.number, []).append(issue)
    lines: list[str] = []
    for number, some in grouped.items():
        if len(grouped) > 1:
            lines += ["", _TEXT[language]["invoice"].format(number=number, of_day=_of(some[0].day, language)).strip()]
        lines += [f"- {sentence(i, language)}" for i in some]
    return lines


def _finish(parts: list[str], signature: str, reference: str, language: str) -> str:
    words = _TEXT[language]
    end = [words["bye"], *([signature] if signature.strip() else []), "", words["reference"].format(reference=reference)]
    text = "\n".join([words["hello"], "", *parts, "", *end])
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text


def claim(issues: list[Issue], language: str, deadline: date, signature: str, reference: str, payment: str = "none") -> Message:
    words, sum_, one = _TEXT[language], total(issues), len({i.number for i in issues}) == 1
    money = show_money(sum_, issues[0].currency, language)
    intro = words["intro"].format(number=issues[0].number, of_day=_of(issues[0].day, language)) if one else words["intro_many"]
    parts = [" ".join(intro.split(" ")).replace("  ", " "), "" if one else None, *_points(issues, language), ""]
    if sum_:
        parts += [words["total"].format(total=money), ""]
    parts.append(words["ask" if sum_ else "ask_plain"].format(deadline=_on(deadline, language)))
    if payment in ("undisputed", "hold"):
        parts.append(words[payment])
    subject = words["subject" if sum_ else "subject_ask"].format(total=money, **_names(issues, language))
    return Message(subject, _finish([p for p in parts if p is not None], signature, reference, language))


def reminder(issues: list[Issue], language: str, deadline: date, signature: str, reference: str, sent: date, count: int, promised: bool = False, left: Decimal | None = None) -> Message:
    """`count` reminders were already sent; `left` is what is still missing after a first credit note."""
    words = _TEXT[language]
    sum_ = total(issues) if left is None else left
    money = show_money(sum_, issues[0].currency, language)
    kind = "reminder_promised" if promised else "reminder_left" if left is not None else "reminder_again" if count else "reminder"
    parts = [
        words[kind].format(sent=_on(sent, language), total=money, **_names(issues, language)),
        "",
        words["reminder_ask" if sum_ else "reminder_ask_plain"].format(total=money, deadline=_on(deadline, language)),
        "",
        words["recall"],
        *_points(issues, language),
    ]
    subject = words["subject_reminder" if sum_ else "subject_reminder_ask"].format(total=money, **_names(issues, language, start=False))
    return Message(subject, _finish(parts, signature, reference, language))


def incomplete(issues: list[Issue], language: str, deadline: date, signature: str, reference: str, credit: str, credit_day: date | None, credited: Decimal) -> Message:
    """The credit note arrived, but for less than what was asked."""
    words, currency = _TEXT[language], issues[0].currency
    asked = total(issues)
    values = {
        "credit": credit,
        "of_day": _of(credit_day, language),
        "credited": show_money(credited, currency, language),
        "total": show_money(asked, currency, language),
        "missing": show_money(asked - credited, currency, language),
    }
    parts = [words["incomplete"].format(**values), "", words["incomplete_ask"].format(deadline=_on(deadline, language)), "", words["recall"], *_points(issues, language)]
    return Message(words["incomplete_subject"].format(**values), _finish(parts, signature, reference, language))
