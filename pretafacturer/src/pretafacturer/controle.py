"""Contrôle d'un dossier au registre, en arrière-plan. On peut l'arrêter et le reprendre : rien n'est perdu."""

from __future__ import annotations

import sys
import threading
import time
import traceback
from collections.abc import Callable

from .base import Base
from .rapprochement import Demande, Resultat, comparer, verifier
from .registre import Annuaire, ErreurRegistre

ECHECS_DE_SUITE = 3
INJOIGNABLE = "Le registre de l'État ne répond pas. Vérifiez la connexion internet, puis relancez : ce qui est déjà fait est gardé."


def controler_client(c: dict, annuaire: Annuaire) -> Resultat:
    d = Demande(c["nom"], c["siren"], c["siret"], c["adresse"], c["cp"], c["ville"])
    if "siren_siret_differents" in c["remarques"] and c["siren"] and c["siret"]:
        # Deux numéros, deux entreprises : on montre les deux, la mieux nommée d'abord.
        trouvees = [comparer(d, e, None) for n in (c["siret"], c["siren"]) if (e := annuaire.par_numero(n, "" if len(n) == 14 else c["cp"]) or annuaire.par_numero(n))]
        trouvees.sort(key=lambda p: (p.entreprise.active, p.nom, p.lieu), reverse=True)
        if trouvees:
            return Resultat("a_choisir", trouvees, "Choisissez la bonne entreprise.")
    return verifier(d, annuaire)


class Controle:
    def __init__(self, base: Base, annuaire_pour: Callable[[dict], Annuaire]) -> None:
        self.base, self._annuaire_pour = base, annuaire_pour
        self._verrou = threading.Lock()
        self._arret = threading.Event()
        self._fil: threading.Thread | None = None
        self._etat: dict = {"dossier": 0, "total": 0, "faits": 0, "debut": 0.0, "message": ""}

    def en_cours(self, did: int | None = None) -> bool:
        actif = self._fil is not None and self._fil.is_alive()
        return actif and (did is None or self._etat["dossier"] == did)

    def lancer(self, did: int) -> bool:
        """Démarre le contrôle des clients pas encore vus. Faux si un contrôle tourne déjà."""
        with self._verrou:
            if self.en_cours():
                return False
            ids = self.base.a_controler(did)
            self._arret.clear()
            self._etat = {"dossier": did, "total": len(ids), "faits": 0, "debut": time.monotonic(), "message": ""}
            if not ids:
                return True
            self._fil = threading.Thread(target=self._travailler, args=(did, ids), daemon=True, name="controle")
            self._fil.start()
            return True

    def arreter(self, attendre: float = 0) -> None:
        self._arret.set()
        if attendre and self._fil:
            self._fil.join(attendre)

    def attendre(self, delai: float = 60) -> None:
        if self._fil:
            self._fil.join(delai)

    def _travailler(self, did: int, ids: list[int]) -> None:
        dossier = self.base.dossier(did)
        if not dossier:
            return
        annuaire = self._annuaire_pour(dossier)
        echecs = 0
        for cid in ids:
            if self._arret.is_set():
                self._etat["message"] = "Contrôle mis en pause."
                return
            c = self.base.client(cid, did)
            if c is None or c["controle"] not in ("a_faire", "erreur") or c["retire"] or c["fusion_dans"]:
                self._etat["faits"] += 1
                continue
            try:
                resultat = controler_client(c, annuaire)
                self.base.noter_resultat(cid, resultat.en_dict())
                echecs = 0
            except ErreurRegistre:
                self.base.noter_resultat(cid, None, "erreur")
                echecs += 1
                if echecs >= ECHECS_DE_SUITE:
                    self._etat["message"] = INJOIGNABLE
                    return
            except Exception:  # une ligne imprévue ne doit pas arrêter les autres
                traceback.print_exc(file=sys.stderr)
                self.base.noter_resultat(cid, None, "erreur")
            self._etat["faits"] += 1
        self.base.noter_controle(did)

    def etat(self, did: int) -> dict:
        """Avancement pour l'écran : fait, total, minutes restantes estimées sur le rythme observé."""
        e = self._etat
        if e["dossier"] != did:
            return {"en_cours": False, "faits": 0, "total": 0, "reste": "", "message": ""}
        reste = ""
        if self.en_cours(did) and e["faits"] >= 5:
            secondes = (time.monotonic() - e["debut"]) / e["faits"] * (e["total"] - e["faits"])
            reste = f"encore {max(1, round(secondes))} s environ" if secondes < 90 else f"encore {round(secondes / 60)} min environ"
        return {"en_cours": self.en_cours(did), "faits": e["faits"], "total": e["total"], "reste": reste, "message": e["message"]}

    def un_client(self, cid: int, did: int) -> None:
        """Contrôle immédiat d'une fiche corrigée à la main."""
        c = self.base.client(cid, did)
        dossier = self.base.dossier(did)
        if not c or not dossier or c["controle"] == "inutile":
            return
        try:
            self.base.noter_resultat(cid, controler_client(c, self._annuaire_pour(dossier)).en_dict())
        except ErreurRegistre:
            self.base.noter_resultat(cid, None, "erreur")
