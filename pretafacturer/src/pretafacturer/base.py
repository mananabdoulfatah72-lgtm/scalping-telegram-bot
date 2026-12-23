"""Base SQLite locale : dossiers, clients, journal des corrections et réponses du registre."""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterable
from datetime import datetime, timedelta
from pathlib import Path

from . import clients as cl
from . import doublons as db
from .identifiants import siren_valide, siret_valide, tva_valide

SCHEMA = """
CREATE TABLE IF NOT EXISTS dossiers(
  id INTEGER PRIMARY KEY, nom TEXT NOT NULL, signature TEXT NOT NULL DEFAULT '', demo INTEGER NOT NULL DEFAULT 0,
  fichier TEXT NOT NULL DEFAULT '', titres TEXT NOT NULL DEFAULT '[]', cree_le TEXT NOT NULL, controle_le TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS clients(
  id INTEGER PRIMARY KEY, dossier_id INTEGER NOT NULL REFERENCES dossiers(id) ON DELETE CASCADE, ligne INTEGER NOT NULL,
  original TEXT NOT NULL, depart TEXT NOT NULL,
  code TEXT NOT NULL DEFAULT '', nom TEXT NOT NULL DEFAULT '', nom_officiel TEXT NOT NULL DEFAULT '', siren TEXT NOT NULL DEFAULT '',
  siret TEXT NOT NULL DEFAULT '', tva TEXT NOT NULL DEFAULT '', adresse TEXT NOT NULL DEFAULT '', adresse2 TEXT NOT NULL DEFAULT '',
  cp TEXT NOT NULL DEFAULT '', ville TEXT NOT NULL DEFAULT '', pays TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '',
  telephone TEXT NOT NULL DEFAULT '', contact TEXT NOT NULL DEFAULT '', type TEXT NOT NULL DEFAULT 'a_preciser',
  remarques TEXT NOT NULL DEFAULT '[]', controle TEXT NOT NULL DEFAULT 'a_faire', resultat TEXT NOT NULL DEFAULT '',
  choix TEXT NOT NULL DEFAULT '', statut TEXT NOT NULL DEFAULT 'attente', raisons TEXT NOT NULL DEFAULT '[]',
  fusion_dans INTEGER, retire INTEGER NOT NULL DEFAULT 0, demande_le TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS clients_statut ON clients(dossier_id, statut);
CREATE TABLE IF NOT EXISTS journal(
  id INTEGER PRIMARY KEY, dossier_id INTEGER NOT NULL REFERENCES dossiers(id) ON DELETE CASCADE, client_id INTEGER NOT NULL,
  quand TEXT NOT NULL, champ TEXT NOT NULL, avant TEXT NOT NULL, apres TEXT NOT NULL, origine TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS journal_dossier ON journal(dossier_id, client_id);
CREATE TABLE IF NOT EXISTS pas_doublons(dossier_id INTEGER NOT NULL REFERENCES dossiers(id) ON DELETE CASCADE, cle TEXT NOT NULL, UNIQUE(dossier_id, cle));
CREATE TABLE IF NOT EXISTS registre(cle TEXT PRIMARY KEY, reponse TEXT NOT NULL, le TEXT NOT NULL);
"""
JSON = {"original", "depart", "remarques", "resultat", "raisons", "titres"}
TRAVAIL = (*cl.CHAMPS, "nom_officiel", "type", "remarques")
VALIDITE_REPONSE = timedelta(days=15)


class ErreurSaisie(Exception):
    """Valeur refusée, avec une explication pour l'écran."""


def maintenant() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _fiche(ligne: sqlite3.Row) -> dict:
    d = dict(ligne)
    for k in JSON & d.keys():
        d[k] = json.loads(d[k]) if d[k] else None
    return d


class Base:
    """Toutes les écritures passent par ici. Une seule connexion, protégée par un verrou."""

    def __init__(self, chemin: Path | str) -> None:
        self.chemin = Path(chemin)
        if str(chemin) != ":memory:":
            self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self._verrou = threading.RLock()
        self._c = sqlite3.connect(str(chemin), check_same_thread=False, timeout=20)
        self._c.row_factory = sqlite3.Row
        with self._verrou, self._c:
            self._c.execute("PRAGMA foreign_keys=ON")
            self._c.execute("PRAGMA secure_delete=ON")  # un dossier effacé ne laisse pas de traces lisibles dans le fichier
            self._c.executescript(SCHEMA)

    def fermer(self) -> None:
        with self._verrou:
            self._c.close()

    def _tous(self, sql: str, args: Iterable = ()) -> list[dict]:
        with self._verrou:
            return [_fiche(r) for r in self._c.execute(sql, tuple(args)).fetchall()]

    def _un(self, sql: str, args: Iterable = ()) -> dict | None:
        r = self._tous(sql, args)
        return r[0] if r else None

    # --- Dossiers

    def creer_dossier(self, nom: str, signature: str = "", demo: bool = False) -> int:
        nom = " ".join(nom.split())[:120]
        if not nom:
            raise ErreurSaisie("Donnez un nom au dossier.")
        with self._verrou, self._c:
            return self._c.execute("INSERT INTO dossiers(nom, signature, demo, cree_le) VALUES(?,?,?,?)", (nom, signature.strip()[:200], int(demo), maintenant())).lastrowid

    def dossiers(self) -> list[dict]:
        ds = self._tous("SELECT * FROM dossiers ORDER BY demo, id DESC")
        for d in ds:
            d["comptes"] = self.comptes(d["id"])
        return ds

    def dossier(self, did: int) -> dict | None:
        return self._un("SELECT * FROM dossiers WHERE id=?", (did,))

    def modifier_dossier(self, did: int, nom: str, signature: str) -> None:
        nom = " ".join(nom.split())[:120]
        if not nom:
            raise ErreurSaisie("Donnez un nom au dossier.")
        with self._verrou, self._c:
            self._c.execute("UPDATE dossiers SET nom=?, signature=? WHERE id=?", (nom, signature.strip()[:200], did))

    def noter_controle(self, did: int) -> None:
        with self._verrou, self._c:
            self._c.execute("UPDATE dossiers SET controle_le=? WHERE id=?", (maintenant(), did))

    def supprimer_dossier(self, did: int) -> None:
        """Efface le dossier, ses clients et son journal. Sans autre dossier, efface aussi les réponses du registre."""
        with self._verrou:
            with self._c:
                self._c.execute("DELETE FROM dossiers WHERE id=?", (did,))
                if not self._c.execute("SELECT 1 FROM dossiers LIMIT 1").fetchone():
                    self._c.execute("DELETE FROM registre")
            self._c.execute("VACUUM")

    # --- Clients

    def importer(self, did: int, fichier: str, titres: list[str], lignes: list[tuple[int, list[str]]], roles: dict[str, int]) -> int:
        """Remplace le contenu du dossier par les lignes du fichier."""
        with self._verrou, self._c:
            for table in ("clients", "journal", "pas_doublons"):
                self._c.execute(f"DELETE FROM {table} WHERE dossier_id=?", (did,))
            self._c.execute("UPDATE dossiers SET fichier=?, titres=?, controle_le='' WHERE id=?", (fichier[:200], json.dumps(titres, ensure_ascii=False), did))
            for numero, ligne in lignes:
                c = cl.preparer(ligne, roles)
                c |= {"controle": "a_faire" if cl.nom_a_envoyer(c) else "inutile", "resultat": None}
                statut, raisons = cl.evaluer(c)
                travail = {k: c.get(k, "") for k in TRAVAIL}
                valeurs = {
                    **{k: c[k] for k in cl.CHAMPS}, "type": c["type"], "remarques": json.dumps(c["remarques"]), "controle": c["controle"],
                    "dossier_id": did, "ligne": numero, "original": json.dumps(ligne, ensure_ascii=False), "depart": json.dumps(travail, ensure_ascii=False),
                    "statut": statut, "raisons": json.dumps(raisons, ensure_ascii=False),
                }  # fmt: skip
                cur = self._c.execute(f"INSERT INTO clients({','.join(valeurs)}) VALUES({','.join('?' * len(valeurs))})", tuple(valeurs.values()))
                for champ, brut in (("siren", roles.get("siren")), ("siret", roles.get("siret")), ("tva", roles.get("tva")), ("cp", roles.get("cp"))):
                    avant = ligne[brut] if brut is not None and brut < len(ligne) else ""
                    if avant.replace(" ", "") != c[champ] and (avant or c[champ]):
                        self._journal(did, cur.lastrowid, champ, avant, c[champ], "nettoyage")
        return len(lignes)

    def _journal(self, did: int, cid: int, champ: str, avant: str, apres: str, origine: str) -> None:
        self._c.execute("INSERT INTO journal(dossier_id, client_id, quand, champ, avant, apres, origine) VALUES(?,?,?,?,?,?,?)", (did, cid, maintenant(), champ, avant, apres, origine))

    def client(self, cid: int, did: int | None = None) -> dict | None:
        return self._un("SELECT * FROM clients WHERE id=?" + (" AND dossier_id=?" if did is not None else ""), (cid,) if did is None else (cid, did))

    def tous_clients(self, did: int) -> list[dict]:
        return self._tous("SELECT * FROM clients WHERE dossier_id=? ORDER BY ligne, id", (did,))

    def filtrer(self, did: int, statut: str = "", texte: str = "", nature: str = "", page: int = 1, par_page: int = 50) -> tuple[list[dict], int]:
        ou, args = ["dossier_id=?"], [did]
        if statut in cl.STATUTS:
            ou.append("statut=?")
            args.append(statut)
        elif not statut:
            ou.append("statut NOT IN ('fusionne','retire')")
        if nature in cl.TYPES:
            ou.append("type=?")
            args.append(nature)
        for mot in texte.split()[:6]:
            motif = "%" + mot.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            ou.append("(nom LIKE ? ESCAPE '\\' OR nom_officiel LIKE ? ESCAPE '\\' OR siren LIKE ? ESCAPE '\\' OR siret LIKE ? ESCAPE '\\' OR ville LIKE ? ESCAPE '\\' OR cp LIKE ? ESCAPE '\\' OR code LIKE ? ESCAPE '\\')")
            args += [motif] * 7
        condition = " AND ".join(ou)
        with self._verrou:
            total = self._c.execute(f"SELECT COUNT(*) FROM clients WHERE {condition}", args).fetchone()[0]
        page = max(1, page)
        return self._tous(f"SELECT * FROM clients WHERE {condition} ORDER BY ligne, id LIMIT ? OFFSET ?", [*args, par_page, (page - 1) * par_page]), total

    def comptes(self, did: int) -> dict[str, int]:
        with self._verrou:
            n = dict(self._c.execute("SELECT statut, COUNT(*) FROM clients WHERE dossier_id=? GROUP BY statut", (did,)).fetchall())
        c = {s: n.get(s, 0) for s in cl.STATUTS}
        c["lignes"] = sum(n.values())
        c["suivis"] = c["pret"] + c["a_verifier"] + c["a_completer"] + c["attente"]
        c["score"] = int(100 * c["pret"] / c["suivis"]) if c["suivis"] else 0
        return c

    def _ecrire(self, c: dict, changements: dict, origine: str = "") -> dict:
        """Applique des changements, note au journal ceux qui touchent la fiche, puis recalcule le statut."""
        avant = dict(c)
        c = c | changements
        if c["type"] != avant["type"]:
            c["controle"] = ("a_faire" if avant["controle"] == "inutile" else avant["controle"]) if cl.nom_a_envoyer(c) else "inutile"
        c["statut"], c["raisons"] = cl.evaluer(c)
        colonnes = [k for k in c if k not in ("id", "dossier_id", "ligne", "original", "depart") and c[k] != avant.get(k)]
        if colonnes:
            valeurs = [json.dumps(c[k], ensure_ascii=False) if k in JSON else c[k] for k in colonnes]
            self._c.execute(f"UPDATE clients SET {', '.join(f'{k}=?' for k in colonnes)} WHERE id=?", (*valeurs, c["id"]))
        for champ in (*cl.CHAMPS, "nom_officiel", "type"):
            if origine and c[champ] != avant[champ]:
                self._journal(c["dossier_id"], c["id"], champ, avant[champ], c[champ], origine)
        return c

    def noter_resultat(self, cid: int, resultat: dict | None, controle: str = "fait") -> None:
        with self._verrou, self._c:
            c = self.client(cid)
            if c:
                self._ecrire(c, {"resultat": resultat if resultat is not None else c["resultat"], "controle": controle})

    def a_controler(self, did: int) -> list[int]:
        with self._verrou:
            return [r[0] for r in self._c.execute("SELECT id FROM clients WHERE dossier_id=? AND controle IN ('a_faire','erreur') AND retire=0 AND fusion_dans IS NULL ORDER BY ligne", (did,))]

    def accepter(self, cid: int, rang: int = 0, adresse_du_registre: bool = False) -> dict:
        with self._verrou, self._c:
            c = self.client(cid)
            props = (c["resultat"] or {}).get("propositions", []) if c else []
            if not 0 <= rang < len(props):
                raise ErreurSaisie("Cette proposition n'existe plus. Rechargez la page.")
            if not props[rang]["entreprise"]["active"]:
                raise ErreurSaisie("Cette entreprise est fermée : elle ne peut pas recevoir de facture.")
            n = cl.corrections(c, props[rang], adresse_du_registre)
            graves = [x for x in c["remarques"] if x in cl.SANS_GRAVITE]
            return self._ecrire(c, {**n, "choix": "accepte", "remarques": graves}, "registre")

    def accepter_sures(self, did: int, ids: Iterable[int]) -> int:
        n = 0
        with self._verrou, self._c:
            for cid in ids:
                c = self.client(cid, did)
                if c and cl.proposition_sure(c):
                    self.accepter(cid)
                    n += 1
        return n

    def decider(self, cid: int, choix: str) -> dict:
        """« garde » : mes données sont bonnes · « aucun » : aucune proposition ne va, à demander au client."""
        if choix not in ("garde", "aucun", ""):
            raise ErreurSaisie("Choix inconnu.")
        with self._verrou, self._c:
            c = self.client(cid)
            n: dict = {"choix": choix}
            niveau = (c["resultat"] or {}).get("niveau", "")
            if choix == "aucun" and niveau in ("autre_nom", "introuvable", "fermee"):
                n |= {"siren": "", "siret": "", "tva": "" if c["tva"].startswith("FR") else c["tva"]}  # numéro d'une autre entreprise
            if choix == "garde" and niveau in ("autre_nom", "adresse", "etab_ferme", "masquee") and c["resultat"]["propositions"] and niveau != "masquee":
                n["nom_officiel"] = c["resultat"]["propositions"][0]["entreprise"]["raison"]
            return self._ecrire(c, n, "utilisateur")

    def changer_type(self, did: int, ids: Iterable[int], nature: str) -> int:
        if nature not in cl.TYPES:
            raise ErreurSaisie("Nature inconnue.")
        n = 0
        with self._verrou, self._c:
            for cid in ids:
                c = self.client(cid, did)
                if c and c["type"] != nature:
                    self._ecrire(c, {"type": nature}, "utilisateur")
                    n += 1
        return n

    def retirer(self, cid: int, retire: bool) -> dict:
        with self._verrou, self._c:
            c = self.client(cid)
            self._journal(c["dossier_id"], cid, "liste", "suivi" if retire else "retiré", "retiré" if retire else "suivi", "utilisateur")
            return self._ecrire(c, {"retire": int(retire)})

    def modifier(self, cid: int, saisie: dict[str, str]) -> dict:
        """Correction à la main. Un nouveau numéro, nom ou code postal demande un nouveau contrôle."""
        with self._verrou, self._c:
            c = self.client(cid)
            n = {k: " ".join(str(v).split())[:300] for k, v in saisie.items() if k in (*cl.CHAMPS, "type")}
            for champ, valide, exemple in (("siren", siren_valide, "9 chiffres"), ("siret", siret_valide, "14 chiffres"), ("tva", tva_valide, "FR suivi de 11 caractères")):
                if champ in n:
                    n[champ] = "".join(n[champ].split()).upper()
                    if n[champ] and not valide(n[champ]):
                        raise ErreurSaisie(f"{cl.LIBELLES[champ]} : numéro incorrect ({exemple}). Vérifiez chaque chiffre.")
            siren, siret = n.get("siren", c["siren"]), n.get("siret", c["siret"])
            if siret and siren and siret[:9] != siren:
                if "siret" in n and n["siret"] != c["siret"] and n.get("siren", c["siren"]) == c["siren"]:
                    n["siren"] = siret[:9]  # seul le SIRET a changé : le SIREN suit
                elif "siren" in n and siren != c["siren"] and siret == c["siret"]:
                    n["siret"] = ""
                else:
                    raise ErreurSaisie("Le SIRET doit commencer par les 9 chiffres du SIREN.")
            elif siret and not siren:
                n["siren"] = siret[:9]
            if "type" in n and n["type"] not in cl.TYPES:
                raise ErreurSaisie("Nature inconnue.")
            change = any(n.get(k, c[k]) != c[k] for k in ("siren", "siret", "nom", "cp", "ville", "adresse"))
            if any(n.get(k, c[k]) != c[k] for k in ("siren", "siret", "tva")):
                n["remarques"] = []
            if change:
                n |= {"choix": "", "nom_officiel": "", "resultat": None, "controle": "a_faire" if cl.nom_a_envoyer(c | n) else "inutile"}
            return self._ecrire(c, n, "utilisateur")

    def revenir(self, cid: int) -> dict:
        """Remet la fiche comme à l'import."""
        with self._verrou, self._c:
            c = self.client(cid)
            n = dict(c["depart"])
            n |= {"choix": "", "retire": 0, "fusion_dans": None, "demande_le": "", "controle": "a_faire" if cl.nom_a_envoyer(c | n) else "inutile", "resultat": None}
            return self._ecrire(c, n, "retour à l'original")

    def noter(self, cid: int, note: str) -> None:
        with self._verrou, self._c:
            self._c.execute("UPDATE clients SET note=? WHERE id=?", (note.strip()[:1000], cid))

    def marquer_demande(self, cid: int, fait: bool) -> None:
        with self._verrou, self._c:
            self._c.execute("UPDATE clients SET demande_le=? WHERE id=?", (maintenant()[:10] if fait else "", cid))

    # --- Doublons

    def groupes_doublons(self, did: int) -> list[dict]:
        with self._verrou:
            ignores = {r[0] for r in self._c.execute("SELECT cle FROM pas_doublons WHERE dossier_id=?", (did,))}
        return db.chercher(self.tous_clients(did), ignores)

    def fusionner(self, did: int, garde: int, autres: Iterable[int]) -> dict:
        with self._verrou, self._c:
            c = self.client(garde, did)
            lignes = [x for i in dict.fromkeys(autres) if i != garde and (x := self.client(i, did))]
            if not c or not lignes:
                raise ErreurSaisie("Choisissez la fiche à garder et au moins une ligne à regrouper.")
            n = db.a_reprendre(c, lignes)
            if c["statut"] != "pret":  # une autre ligne déjà validée apporte sa validation
                sure = next((x for x in lignes if x["statut"] == "pret" and x["siren"] == (c["siren"] or n.get("siren"))), None)
                if sure:
                    n |= {k: sure[k] for k in ("resultat", "choix", "controle", "nom_officiel", "remarques")}
            c = self._ecrire(c, n, "fusion")
            for x in lignes:
                self._journal(did, x["id"], "liste", f"ligne {x['ligne']}", f"regroupée avec la ligne {c['ligne']}", "fusion")
                self._ecrire(x, {"fusion_dans": garde})
            return c

    def defusionner(self, cid: int) -> None:
        with self._verrou, self._c:
            c = self.client(cid)
            self._journal(c["dossier_id"], cid, "liste", "regroupée", "remise à part", "utilisateur")
            self._ecrire(c, {"fusion_dans": None})

    def pas_doublon(self, did: int, ids: list[int]) -> None:
        with self._verrou, self._c:
            for x, i in enumerate(ids):
                for j in ids[x + 1 :]:
                    self._c.execute("INSERT OR IGNORE INTO pas_doublons VALUES(?,?)", (did, db.cle((i, j))))

    # --- Journal et mémoire du registre

    def journal(self, did: int, cid: int | None = None) -> list[dict]:
        sql = "SELECT j.*, c.nom, c.ligne FROM journal j LEFT JOIN clients c ON c.id=j.client_id WHERE j.dossier_id=?"
        return self._tous(sql + (" AND j.client_id=?" if cid else "") + " ORDER BY j.id", (did, cid) if cid else (did,))

    def lire_cache(self, cle: str) -> str | None:
        limite = (datetime.now() - VALIDITE_REPONSE).isoformat(timespec="seconds")
        with self._verrou:
            r = self._c.execute("SELECT reponse FROM registre WHERE cle=? AND le>=?", (cle, limite)).fetchone()
        return r[0] if r else None

    def ecrire_cache(self, cle: str, texte: str) -> None:
        with self._verrou, self._c:
            self._c.execute("INSERT OR REPLACE INTO registre VALUES(?,?,?)", (cle, texte, maintenant()))
