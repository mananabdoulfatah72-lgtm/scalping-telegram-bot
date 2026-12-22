# /// script
# requires-python = ">=3.11"
# dependencies = ["pyarrow>=15"]
# ///
"""Prospects d'un pays hors de France, depuis les données ouvertes Overture Maps.

Dans C:\\FLUXES\\equerre :
    uv run outils/prospects_overture.py --pays djibouti

Écrit suivi/prospects-djibouti.csv, un fichier qui n'est jamais envoyé sur GitHub. Si le fichier
existe déjà, seules les entreprises nouvelles sont ajoutées : les statuts déjà notés ne bougent pas.
Le script ne lit que la zone du pays dans les fichiers mondiaux, par morceaux : environ 60 Mo
téléchargés au lieu de 13 Go. Sources et licences : https://docs.overturemaps.org/attribution/
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from equerre.pays import COLONNES, PAYS, Pays, lignes_prospects, pays_de  # noqa: E402

DEPOT = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/"
COLONNES_LUES = [
    "names", "confidence", "websites", "socials", "emails", "phones", "addresses",
    "operating_status", "basic_category", "taxonomy", "brand", "bbox",
]


def _telecharger(url: str, plage: str | None = None, essais: int = 4) -> bytes:
    for essai in range(essais):
        try:
            requete = urllib.request.Request(url, headers={"Range": f"bytes={plage}"} if plage else {})
            with urllib.request.urlopen(requete, timeout=120) as reponse:
                return reponse.read()
        except OSError:
            if essai == essais - 1:
                raise
            time.sleep(2 * (essai + 1))
    raise AssertionError("inaccessible")


class FichierDistant(io.RawIOBase):
    """Un fichier du dépôt Overture lu par morceaux (requêtes HTTP Range)."""

    def __init__(self, url: str, taille: int):
        self.url, self.taille, self.position, self.octets_lus = url, taille, 0, 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, decalage: int, origine: int = 0) -> int:
        base = {0: 0, 1: self.position, 2: self.taille}[origine]
        self.position = base + decalage
        return self.position

    def read(self, n: int = -1) -> bytes:
        n = self.taille - self.position if n is None or n < 0 else min(n, self.taille - self.position)
        if n <= 0:
            return b""
        donnees = _telecharger(self.url, f"{self.position}-{self.position + n - 1}")
        self.position += len(donnees)
        self.octets_lus += len(donnees)
        return donnees

    def readinto(self, tampon) -> int:
        donnees = self.read(len(tampon))
        tampon[: len(donnees)] = donnees
        return len(donnees)


def _lister(prefixe: str, delimiteur: str = "") -> str:
    url = f"{DEPOT}?list-type=2&prefix={prefixe}" + (f"&delimiter={delimiteur}" if delimiteur else "")
    return _telecharger(url).decode("utf-8")


def derniere_version() -> str:
    versions = re.findall(r"<Prefix>release/([^/<]+)/</Prefix>", _lister("release/", "/"))
    if not versions:
        sys.exit("✗ impossible de lire la liste des versions d'Overture Maps (connexion ?).")
    return sorted(versions)[-1]


def lire_lieux(version: str, pays: Pays) -> tuple[list[dict], int]:
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    liste = _lister(f"release/{version}/theme=places/type=place/")
    fichiers = list(zip(re.findall(r"<Key>([^<]+)</Key>", liste), map(int, re.findall(r"<Size>(\d+)</Size>", liste)), strict=True))
    lon_min, lat_min, lon_max, lat_max = pays.cadre
    lieux: list[dict] = []
    octets = 0
    for rang, (cle, taille) in enumerate(fichiers, 1):
        print(f"  fichier {rang}/{len(fichiers)}…", end="\r", flush=True)
        distant = FichierDistant(DEPOT + cle, taille)
        parquet = pq.ParquetFile(distant)
        meta = parquet.metadata
        chemins = [meta.row_group(0).column(j).path_in_schema for j in range(meta.row_group(0).num_columns)]
        k = {c: chemins.index(f"bbox.{c}") for c in ("xmin", "xmax", "ymin", "ymax")}
        groupes = []
        for i in range(meta.num_row_groups):
            g = meta.row_group(i)
            s = {c: g.column(j).statistics for c, j in k.items()}
            if s["xmin"].min <= lon_max and s["xmax"].max >= lon_min and s["ymin"].min <= lat_max and s["ymax"].max >= lat_min:
                groupes.append(i)
        if groupes:
            table = parquet.read_row_groups(groupes, columns=COLONNES_LUES)
            x, y = pc.struct_field(table["bbox"], "xmin"), pc.struct_field(table["bbox"], "ymin")
            dans_le_cadre = pc.and_(
                pc.and_(pc.greater_equal(x, lon_min), pc.less_equal(x, lon_max)),
                pc.and_(pc.greater_equal(y, lat_min), pc.less_equal(y, lat_max)),
            )
            lieux.extend(table.filter(dans_le_cadre).to_pylist())
        octets += distant.octets_lus
    print(" " * 30, end="\r")
    return lieux, octets


def _cle(ligne: dict[str, str]) -> tuple[str, str]:
    return re.sub(r"\W+", " ", (ligne.get("entreprise") or "").lower()).strip(), (ligne.get("telephone") or "").strip()


def ecrire(chemin: Path, lignes: list[dict[str, str]]) -> int:
    """Ajoute les lignes nouvelles au fichier (créé au besoin, en UTF-8 avec BOM pour Excel)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    deja: set[tuple[str, str]] = set()
    if chemin.exists():
        with chemin.open(encoding="utf-8-sig", newline="") as f:
            deja = {_cle(li) for li in csv.DictReader(f, delimiter=";")}
    nouvelles = [li for li in lignes if _cle(li) not in deja]
    nouveau_fichier = not chemin.exists()
    with chemin.open("a", encoding="utf-8-sig" if nouveau_fichier else "utf-8", newline="") as f:
        sortie = csv.DictWriter(f, fieldnames=COLONNES, delimiter=";", lineterminator="\r\n", extrasaction="ignore")
        if nouveau_fichier:
            sortie.writeheader()
        sortie.writerows(nouvelles)
    return len(nouvelles)


def main(arguments: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Prospects d'un pays hors de France (données ouvertes Overture Maps).")
    p.add_argument("--pays", default="djibouti", help=f"pays : {', '.join(PAYS)}")
    p.add_argument("--sortie", help="fichier CSV (par défaut : suivi/prospects-<pays>.csv)")
    p.add_argument("--version", help="version d'Overture Maps (par défaut : la plus récente)")
    p.add_argument("--apercu", action="store_true", help="compter seulement, sans rien écrire")
    args = p.parse_args(arguments)
    pays = pays_de(args.pays)
    if pays is None:
        sys.exit(f"✗ pays inconnu : {args.pays}. Pays prévus : {', '.join(PAYS)}.")
    sortie = Path(args.sortie) if args.sortie else RACINE / "suivi" / f"prospects-{pays.nom.lower()}.csv"
    version = args.version or derniere_version()
    print(f"Lecture des lieux de {pays.nom} dans Overture Maps (version {version}), environ 60 Mo…")
    lieux, octets = lire_lieux(version, pays)
    lignes, ecartes = lignes_prospects(lieux, pays, date.today(), f"Overture Maps {version}")
    avec_numero = sum(bool(li["telephone"]) for li in lignes)
    avec_email = sum(bool(li["email"]) for li in lignes)
    print(f"✓ {len(lieux)} lieux lus ({round(octets / 1e6)} Mo téléchargés).")
    print(f"  {len(lignes)} entreprises sans site indiqué : {avec_numero} avec un numéro, {avec_email} avec un e-mail.")
    print("  Écartés : " + ", ".join(f"{n} {raison}" for raison, n in sorted(ecartes.items(), key=lambda kv: -kv[1])))
    if args.apercu:
        print("Aperçu seulement : rien n'a été écrit.")
        return
    ajoutees = ecrire(sortie, lignes)
    print(f"✓ {ajoutees} prospect(s) ajouté(s) dans {sortie}, avec le statut « a_verifier ».")
    print(f"Ensuite, vérifie-les un par un : uv run equerre tri --fichier {sortie.relative_to(RACINE) if sortie.is_relative_to(RACINE) else sortie}")


if __name__ == "__main__":
    main()
