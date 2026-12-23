"""Démonstration : entreprises, communes et registre imaginaires.

Les numéros commencent par 000 et les codes postaux par 99 : ils n'appartiennent à personne. Leur clé est juste,
pour que l'outil les traite comme de vrais numéros. Aucun appel à internet.
"""

from __future__ import annotations

import csv
import io
import time

from . import texte as t
from .identifiants import luhn, tva_francaise
from .registre import Entreprise, Etablissement

COMMUNES = {"SE": ("99100", "SAINT-EXEMPLE-SUR-MER"), "VF": ("99200", "VAL-FICTIF"), "BE": ("99300", "BOURG-ESSAI"), "PE": ("99400", "PORT-EXEMPLE")}
TITRES = ["Code", "Nom du client", "Siren", "SIRET", "N° TVA", "Adresse", "CP", "Ville", "Téléphone", "E-mail"]


def _avec_cle(debut: str) -> str:
    return next(debut + c for c in "0123456789" if luhn(debut + c))


def siren(n: int) -> str:
    return _avec_cle(f"000{n:05d}")


def siret(n: int, etablissement: int = 1) -> str:
    return _avec_cle(f"{siren(n)}{etablissement:04d}")


def _etab(n: int, rue: str, ou: str, nic: int = 1, ferme: str = "", siege: bool = True, enseigne: str = "") -> Etablissement:
    cp, ville = COMMUNES[ou]
    return Etablissement(siret(n, nic), rue, cp, ville, not ferme, ferme, enseigne, siege)


def _e(n: int, nom: str, rue: str, ou: str, forme: str = "SARL", raison: str = "", fermee: str = "", public: bool = False, autres: tuple[Etablissement, ...] = ()) -> Entreprise:
    siege = _etab(n, rue, ou, ferme=fermee)
    return Entreprise(siren(n), nom, raison or nom.split(" (")[0], not fermee, fermee, "" if public or forme == "EI" else tva_francaise(siren(n)),
                      public, forme == "EI", False, "" if public else forme, siege, (siege, *autres), ())  # fmt: skip


REGISTRE = [
    _e(101, "GARAGE TOURNEMAIN", "12 RUE DES BOULONS", "SE"),
    _e(102, "BOULANGERIE CROQUELUNE", "3 PLACE DU FOURNIL", "SE"),
    _e(103, "PLOMBERIE GOUTTE A GOUTTE", "27 AVENUE DES ROBINETS", "VF"),
    _e(104, "MENUISERIE BOISPERDU", "8 IMPASSE DU RABOT", "BE", "SAS"),
    _e(105, "TRANSPORTS VAILLEFORT", "40 ROUTE DE LA BENNE", "PE", fermee="2025-06-30"),
    _e(106, "TRANSPORTS VAILLEFORT", "40 ROUTE DE LA BENNE", "PE", "SAS"),
    _e(107, "ATELIER BRINDEZINGUE", "5 RUE DES COPEAUX", "SE", "SAS"),
    _e(108, "CAFE DES TROIS MOUETTES ROUSSES", "1 QUAI DES FILETS", "PE"),
    _e(109, "CAFE DES TROIS MOUETTES ROUSSES", "1 QUAI DES FILETS", "PE", "SCI"),
    _e(110, "PEPINIERES FOLAVOINE", "2 CHEMIN DES SEMIS", "VF", autres=(_etab(110, "14 RUE DU HANGAR", "BE", 2, "2024-03-31", False),)),
    _e(111, "LIBRAIRIE PAGEVOLANTE", "9 RUE DES MARQUE-PAGES", "VF", "SAS"),
    _e(112, "ELECTRICITE BRILLEFORT", "31 RUE DES FUSIBLES", "SE"),
    _e(113, "PEINTURE TOURNECOULEUR", "6 ALLEE DES PINCEAUX", "BE"),
    _e(114, "MACONNERIE PIERREDURE", "18 ROUTE DU MORTIER", "VF"),
    _e(115, "COIFFURE EPIVERT", "4 PLACE DU PEIGNE", "PE"),
    _e(116, "FLEURS PETALOUEST", "22 RUE DU BOUQUET", "SE", "SAS"),
    _e(117, "BOUCHERIE TRANCHEFORT", "11 RUE DU BILLOT", "BE"),
    _e(118, "FROMAGERIE CROUTEDOREE", "7 COUR DES MEULES", "VF"),
    _e(119, "IMPRIMERIE ENCRENOIRE", "15 RUE DU PAPIER", "SE", "SAS"),
    _e(120, "INFORMATIQUE OCTETVIF", "3 RUE DU PIXEL", "PE", "SAS"),
    _e(121, "CABINET CHIFFREJUSTE", "10 BOULEVARD DU BILAN", "SE", "SAS"),
    _e(122, "ARCHITECTURE PLANCLAIR", "2 RUE DU COMPAS", "VF"),
    _e(123, "NETTOYAGE BLANCOMAISON", "19 RUE DU BALAI", "BE"),
    _e(124, "PAYSAGES VERDURETTE", "5 CHEMIN DE LA TONDEUSE", "PE"),
    _e(125, "COUVERTURE ARDOISINE", "33 RUE DU FAITAGE", "SE"),
    _e(126, "CARRELAGE JOINFIN", "12 RUE DE LA TRUELLE", "VF"),
    _e(127, "SERRURERIE CLEFDESOL", "8 PLACE DU VERROU", "BE"),
    _e(128, "RESTAURANT LA MARMITE PENCHEE", "6 RUE DE LA LOUCHE", "PE"),
    _e(129, "HOTEL DU PHARE ENDORMI", "1 PROMENADE DES BROUILLARDS", "SE", "SAS"),
    _e(130, "CAMPING DES SARDINES PLIEES", "50 ROUTE DES PIQUETS", "PE"),
    _e(131, "STUDIO CLAIRDIMAGE", "17 RUE DU DIAPHRAGME", "VF", "SAS"),
    _e(132, "TRAITEUR PETITSPLATS", "4 RUE DU FOUET", "BE"),
    _e(133, "BRASSERIE MOUSSEDOREE", "28 RUE DU HOUBLON", "SE", "SAS"),
    _e(134, "CHARPENTE POUTREJOIE", "9 ROUTE DES TENONS", "VF"),
    _e(135, "COMMUNE DE SAINT-EXEMPLE-SUR-MER", "PLACE DE LA MAIRIE", "SE", public=True),
    _e(136, "COMMUNE DE VAL-FICTIF", "1 PLACE DU MARCHE", "VF", public=True),
    _e(137, "CAMILLE EXEMPLE (EXEMPLE CLAVIERS)", "13 RUE DES GAMMES", "BE", "EI", "CAMILLE EXEMPLE"),
    _e(138, "SOCIETE SANS LIEN", "99 RUE DU HASARD", "BE", "SAS"),
    _e(139, "BRINDEZINGUE DECORS", "5 RUE DES COPEAUX", "SE"),
]


class RegistreDemo:
    """Même comportement que le vrai registre, sur les entreprises imaginaires ci-dessus."""

    def __init__(self, pause: float = 0.0) -> None:
        self._pause = pause

    def par_numero(self, numero: str, cp: str = "") -> Entreprise | None:
        time.sleep(self._pause)
        e = next((e for e in REGISTRE if e.siren == numero[:9]), None)
        if e is None:
            return None
        etabs = tuple(x for x in e.etablissements if (len(numero) != 14 or x.siret == numero) and (not cp or x.cp == cp))
        if (len(numero) == 14 or cp) and not etabs:
            return None
        return Entreprise(**{**e.__dict__, "etablissements": etabs if len(numero) == 14 or cp else ()})

    def par_nom(self, nom: str, cp: str = "", departement: str = "") -> list[Entreprise]:
        time.sleep(self._pause)
        mots = {m for m in t.mots_du_nom(nom) if m not in t.COURANTS} or set(t.mots_du_nom(nom))
        trouvees = []
        for e in REGISTRE:
            if any(cp == x.cp or (not cp and (not departement or x.cp.startswith(departement))) for x in e.etablissements) and mots & set(t.mots_du_nom(e.nom)):
                trouvees.append(e)
        return trouvees[:10]


def _l(code: str, nom: str, s: str = "", st: str = "", tva: str = "", rue: str = "", ou: str = "", tel: int = 0, mail: str = "", cp: str | None = None, ville: str | None = None) -> list[str]:
    c = COMMUNES.get(ou, ("", ""))
    return [code, nom, s, st, tva, rue, c[0] if cp is None else cp, c[1].title() if ville is None else ville, f"02 61 91 00 {tel:02d}" if tel else "", mail]


def _tva(n: int) -> str:
    return tva_francaise(siren(n))


def _faute(numero: str) -> str:
    """Deux chiffres inversés, la faute de frappe la plus courante."""
    for i in range(len(numero) - 2, 0, -1):
        essai = numero[:i] + numero[i + 1] + numero[i] + numero[i + 2 :]
        if essai != numero and not luhn(essai):
            return essai
    return numero


LIGNES = [
    _l("C001", "SARL Garage Tournemain", siren(101), siret(101), _tva(101), "12 rue des Boulons", "SE", 1, "compta@tournemain.example"),
    _l("C002", "Boulangerie Croquelune", rue="3 pl. du Fournil", ou="SE", tel=2, mail="bonjour@croquelune.example"),
    _l("C003", "Plomberie Goutte à Goutte", _faute(siren(103)), rue="27 av. des Robinets", ou="VF", tel=3, mail="contact@goutte.example"),
    _l("C004", "Menuiserie Boisperdu", siren(104), siret(104), _tva(104), "8 impasse du Rabot", "BE", 4),
    _l("C005", "Transports Vaillefort", siren(105), siret(105), "", "40 route de la Benne", "PE", 5, "exploitation@vaillefort.example"),
    _l("C006", "Atelier Brindezingue", siren(138), "", "", "5 rue des Copeaux", "SE", 6),
    _l("C007", "Café des Trois Mouettes Rousses", rue="1 quai des Filets", ou="PE", tel=7),
    _l("C008", "Pépinières Folavoine", siren(110), siret(110, 2), "", "14 rue du Hangar", "BE", 8, "serres@folavoine.example"),
    _l("C009", "Mairie de Saint-Exemple-sur-Mer", rue="Place de la Mairie", ou="SE", tel=9, mail="finances@saint-exemple.example"),
    _l("C010", "Mme Zélie Fictive", rue="2 rue des Lilas", ou="SE", tel=10),
    _l("C011", "Camille Exemple", rue="13 rue des Gammes", ou="BE", tel=11),
    _l("C012", "Beispiel GmbH", tva="DE123456789", rue="Musterstrasse 1", cp="10115", ville="Berlin (Allemagne)"),
    _l("C013", "GARAGE TOURNEMAIN", rue="12 rue des Boulons", ou="SE", mail="atelier@tournemain.example"),
    _l("C014", "Cordonnerie Pasperdus", rue="6 rue du Talon", ou="BE", tel=14, mail="cordonnerie@pasperdus.example"),
    _l("C015", "Librairie Pagevolante", siren(111), siret(111), _tva(111), "20 rue de l'Ancienne Gare", "BE", 15),
    _l("C016", "Électricité Brillefort", siren(112), siret(112), _tva(113), "31 rue des Fusibles", "SE", 16),
    _l("C017", "Peinture Tournecouleur", siren(113), siret(113), _tva(113), "6 allée des Pinceaux", "BE", 17),
    _l("C018", "Maçonnerie Pierredure", "", "1,14E+09", "", "18 route du Mortier", "VF", 18),
    _l("C019", "Coiffure Épivert", siren(115), siret(115), "", "", "", 19, "salon@epivert.example"),
    _l("C020", "Fleurs Pétalouest", siren(116), siret(116), _tva(116), "22 rue du Bouquet", "SE", 20),
    _l("C021", "Boucherie Tranchefort", siren(117), "", _tva(117), "11 rue du Billot", "BE", 21),
    _l("C022", "Fromagerie Croûtedorée", siren(118), siret(118), _tva(118), "7 cour des Meules", "VF", 22),
    _l("C023", "Imprimerie Encrenoire", "", siret(119), "", "15 rue du Papier", "SE", 23, "devis@encrenoire.example"),
    _l("C024", "Informatique Octetvif", "", "", _tva(120), "3 rue du Pixel", "PE", 24),
    _l("C025", "Cabinet Chiffrejuste", siren(121), siret(121), _tva(121), "10 bd du Bilan", "SE", 25),
    _l("C026", "Architecture Planclair", siren(122), "", "", "2 rue du Compas", "VF", 26),
    _l("C027", "Nettoyage Blancomaison", siren(123), siret(123), _tva(123), "19 rue du Balai", "BE", 27),
    _l("C028", "Paysages Verdurette", rue="5 ch. de la Tondeuse", ou="PE", tel=28),
    _l("C029", "Couverture Ardoisine", siren(125), siret(125), _tva(125), "33 rue du Faîtage", "SE", 29),
    _l("C030", "Carrelage Joinfin", rue="12 rue de la Truelle", ou="VF", tel=30),
    _l("C031", "Serrurerie Clefdesol", siren(127), siret(127), _tva(127), "8 place du Verrou", "BE", 31),
    _l("C032", "Restaurant La Marmite Penchée", siren(128), siret(128), "", "6 rue de la Louche", "PE", 32),
    _l("C033", "Hôtel du Phare Endormi", siren(129), siret(129), _tva(129), "1 promenade des Brouillards", "SE", 33),
    _l("C034", "Camping des Sardines Pliées", rue="Route des Piquets", ou="PE", tel=34),
    _l("C035", "Studio Clairdimage", siren(131), siret(131), _tva(131), "17 rue du Diaphragme", "VF", 35),
    _l("C036", "Traiteur Petitsplats", siren(132), siret(132), _tva(132), "4 rue du Fouet", "BE", 36),
    _l("C037", "Brasserie Moussedorée", siren(133), siret(133), _tva(133), "28 rue du Houblon", "SE", 37),
    _l("C038", "Charpente Poutrejoie", siren(134), siret(134), _tva(134), "9 route des Tenons", "VF", 38),
    _l("C039", "Commune de Val-Fictif", siren(136), siret(136), "", "1 place du Marché", "VF", 39),
    _l("C040", "Menuiserie Boisperdu SAS", siren(104), "", "", "8 imp. du Rabot", "BE", 0, "facture@boisperdu.example"),
    _l("C041", "Épicerie Vracadabra", rue="3 rue du Bocal", ou="SE", tel=41),
    _l("C042", "M. et Mme Imaginaire", rue="9 rue des Tilleuls", ou="VF", tel=42),
]


def fichier_exemple() -> bytes:
    """Le fichier de la démonstration, au format CSV lisible par Excel."""
    sortie = io.StringIO()
    ecrivain = csv.writer(sortie, delimiter=";", lineterminator="\r\n")
    ecrivain.writerow(TITRES)
    ecrivain.writerows(LIGNES)
    return sortie.getvalue().encode("utf-8-sig")
