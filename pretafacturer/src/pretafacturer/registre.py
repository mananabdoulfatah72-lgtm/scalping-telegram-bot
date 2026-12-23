"""Registre de l'État : API « Recherche d'entreprises » (Insee Sirene et Registre national des entreprises).

https://recherche-entreprises.api.gouv.fr est gratuite et sans clé. L'outil ne fait que lire, à au plus
4 appels par seconde (limite officielle : 7). Il n'envoie qu'un numéro SIREN ou SIRET, ou bien un nom
d'entreprise avec son code postal. Jamais un e-mail, un téléphone ou une ligne entière du fichier.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Protocol

from . import __version__

API = "https://recherche-entreprises.api.gouv.fr/search"
AGENT = f"pretafacturer/{__version__} (outil local de mise au propre de fichiers clients)"
INTERVALLE = 0.27  # secondes entre deux appels
MASQUE = "[NON-DIFFUSIBLE]"


class ErreurRegistre(Exception):
    """Le registre est injoignable ou a refusé la demande : à réessayer, le client n'est pas en cause."""


@dataclass(frozen=True)
class Etablissement:
    siret: str
    adresse: str = ""  # numéro et rue, sans le code postal ni la ville
    cp: str = ""
    ville: str = ""
    actif: bool = True
    ferme_le: str = ""
    enseigne: str = ""
    siege: bool = False


@dataclass(frozen=True)
class Entreprise:
    siren: str
    nom: str  # nom complet du registre, avec le sigle ou l'enseigne entre parenthèses
    raison: str = ""  # nom à écrire sur la facture
    active: bool = True
    fermee_le: str = ""
    tva: str = ""
    public: bool = False
    individuelle: bool = False
    masquee: bool = False  # l'entreprise a demandé que ses données ne soient pas diffusées
    forme: str = ""  # famille juridique : SARL, SAS, SCI, ASSOCIATION, EI…
    siege: Etablissement = field(default_factory=lambda: Etablissement(""))
    etablissements: tuple[Etablissement, ...] = ()
    autres_noms: tuple[str, ...] = ()

    def tous(self) -> list[Etablissement]:
        """Siège puis autres établissements connus de la réponse, sans répétition."""
        vus: dict[str, Etablissement] = {}
        for e in (self.siege, *self.etablissements):
            if e.siret and e.siret not in vus:
                vus[e.siret] = e
        return list(vus.values())

    def en_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def de_dict(d: dict) -> Entreprise:
        d = dict(d)
        d["siege"] = Etablissement(**d["siege"])
        d["etablissements"] = tuple(Etablissement(**e) for e in d["etablissements"])
        d["autres_noms"] = tuple(d["autres_noms"])
        return Entreprise(**d)


class Annuaire(Protocol):
    """Ce que la vérification attend d'un registre (le vrai, ou celui de la démonstration)."""

    def par_numero(self, numero: str, cp: str = "") -> Entreprise | None: ...
    def par_nom(self, nom: str, cp: str = "", departement: str = "") -> list[Entreprise]: ...


def _visible(valeur: object) -> str:
    texte = str(valeur or "").strip()
    return "" if MASQUE in texte else texte


def _etablissement(e: dict, siege: bool = False) -> Etablissement:
    cp, ville = _visible(e.get("code_postal")), _visible(e.get("libelle_commune"))
    rue = _visible(e.get("adresse"))
    if cp and cp in rue:  # « 8 RUE X 35760 SAINT-GREGOIRE » : on garde la rue
        rue = rue[: rue.rindex(cp)].strip()
    enseignes = [n for n in [e.get("nom_commercial"), *(e.get("liste_enseignes") or [])] if _visible(n)]
    return Etablissement(
        siret=str(e.get("siret") or ""),
        adresse=rue,
        cp=cp,
        ville=ville,
        actif=e.get("etat_administratif") == "A",
        ferme_le=str(e.get("date_fermeture") or ""),
        enseigne=str(enseignes[0]) if enseignes else "",
        siege=siege or bool(e.get("est_siege")),
    )


def famille_juridique(nature: str) -> str:
    """Famille d'après la catégorie juridique de l'Insee (« 5499 » → « SARL »). Vide si peu parlante."""
    precis = {"1000": "EI", "5202": "SNC", "5485": "SELARL", "5710": "SAS", "5720": "SAS", "5785": "SELAS", "6533": "GAEC", "6540": "SCI", "6598": "EARL"}
    if nature in precis:
        return precis[nature]
    return {"54": "SARL", "55": "SA", "56": "SA", "92": "ASSOCIATION"}.get(nature[:2], "")


def lire_entreprise(r: dict) -> Entreprise:
    plus = r.get("complements") or {}
    nature = str(r.get("nature_juridique") or "")
    siege = _etablissement(r.get("siege") or {}, siege=True)
    etabs = tuple(_etablissement(e) for e in r.get("matching_etablissements") or [])
    nom = _visible(r.get("nom_complet")) or _visible(r.get("nom_raison_sociale"))
    autres = [_visible(r.get("nom_raison_sociale")), _visible(r.get("sigle")), siege.enseigne, *(e.enseigne for e in etabs)]
    tva = r.get("tva") or []
    tva = [tva] if isinstance(tva, str) else tva  # plusieurs numéros (communes) : lequel servir reste inconnu
    return Entreprise(
        siren=str(r.get("siren") or ""),
        nom=nom,
        raison=_visible(r.get("nom_raison_sociale")) or re.sub(r"\s*\([^()]*\)\s*$", "", nom),
        active=r.get("etat_administratif") == "A",
        fermee_le=str(r.get("date_fermeture") or ""),
        tva=str(tva[0]) if len(tva) == 1 else "",
        public=nature.startswith("7") or bool(plus.get("est_administration")) or bool(plus.get("collectivite_territoriale")),
        individuelle=nature == "1000" or bool(plus.get("est_entrepreneur_individuel")),
        masquee=r.get("statut_diffusion") not in (None, "O") or not nom,
        forme=famille_juridique(nature),
        siege=siege,
        etablissements=etabs,
        autres_noms=tuple(dict.fromkeys(a for a in autres if a and a != nom)),
    )


class Registre:
    """Client du registre : lent exprès, patient quand la connexion est mauvaise, avec mémoire des réponses."""

    def __init__(
        self,
        lire_cache: Callable[[str], str | None] = lambda cle: None,
        ecrire_cache: Callable[[str, str], None] = lambda cle, texte: None,
        ouvrir: Callable = urllib.request.urlopen,
        dormir: Callable[[float], None] = time.sleep,
        essais: int = 5,
    ) -> None:
        self._lire, self._ecrire, self._ouvrir, self._dormir, self._essais = lire_cache, ecrire_cache, ouvrir, dormir, essais
        self._verrou = threading.Lock()
        self._prochain = 0.0
        self.appels = 0

    def _attendre_son_tour(self) -> None:
        with self._verrou:
            maintenant = time.monotonic()
            attente = max(0.0, self._prochain - maintenant)
            self._prochain = max(maintenant, self._prochain) + INTERVALLE
        if attente:
            self._dormir(attente)

    def _demander(self, params: dict[str, str | int]) -> list[Entreprise]:
        cle = json.dumps(params, sort_keys=True, ensure_ascii=False)
        connu = self._lire(cle)
        if connu is not None:
            return [Entreprise.de_dict(d) for d in json.loads(connu)]
        url = f"{API}?{urllib.parse.urlencode(params)}"
        raison = ""
        for i in range(self._essais):
            self._attendre_son_tour()
            self.appels += 1
            demande = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"})
            try:
                with self._ouvrir(demande, timeout=15) as reponse:
                    brut = json.loads(reponse.read().decode("utf-8"))
                resultats = [lire_entreprise(r) for r in brut.get("results") or []]
                self._ecrire(cle, json.dumps([e.en_dict() for e in resultats], ensure_ascii=False))
                return resultats
            except urllib.error.HTTPError as e:
                if e.code == 400:
                    return []  # recherche trop courte ou refusée : aucun résultat exploitable
                raison = "le registre limite le nombre d'appels" if e.code == 429 else f"le registre répond en erreur ({e.code})"
                if e.code not in (408, 425, 429) and e.code < 500:
                    raise ErreurRegistre(raison) from e
                try:
                    pause = float(e.headers.get("Retry-After") or 0)
                except (AttributeError, TypeError, ValueError):
                    pause = 0.0
                self._dormir(min(max(pause, 1.0 * 2**i), 30.0))
            except (urllib.error.URLError, ConnectionError, TimeoutError, OSError, json.JSONDecodeError) as e:
                raison = f"connexion au registre impossible ({getattr(e, 'reason', None) or type(e).__name__})"
                self._dormir(0.5 * 2**i)
        raise ErreurRegistre(raison or "registre injoignable")

    def par_numero(self, numero: str, cp: str = "") -> Entreprise | None:
        """Entreprise d'un SIREN ou d'un SIRET. Avec un code postal, l'établissement qui s'y trouve."""
        params: dict[str, str | int] = {"q": numero, "page": 1, "per_page": 5}
        if cp:
            params |= {"code_postal": cp, "limite_matching_etablissements": 50}
        return next((e for e in self._demander(params) if e.siren == numero[:9]), None)

    def par_nom(self, nom: str, cp: str = "", departement: str = "") -> list[Entreprise]:
        nom = re.sub(r"\s+", " ", nom).strip()
        if len(nom) < 3:
            return []
        params: dict[str, str | int] = {"q": nom[:120], "page": 1, "per_page": 10, "limite_matching_etablissements": 20}
        if cp:
            params["code_postal"] = cp
        elif departement:
            params["departement"] = departement
        return self._demander(params)
