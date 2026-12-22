"""Préparation des images : orientation corrigée, métadonnées supprimées
(dont la position GPS des photos de téléphone), WebP en plusieurs largeurs."""

from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

LARGEURS = (480, 960, 1600)


@dataclass(frozen=True)
class ImagePrete:
    versions: tuple[tuple[str, int], ...]  # (chemin relatif, largeur)
    largeur: int
    hauteur: int

    @property
    def src(self) -> str:
        # version intermédiaire par défaut
        return self.versions[min(1, len(self.versions) - 1)][0]

    @property
    def srcset(self) -> str:
        return ", ".join(f"{chemin} {larg}w" for chemin, larg in self.versions)


def empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()[:10]


def _ouvrir(source: Path) -> Image.Image:
    with Image.open(source) as brute:
        image = ImageOps.exif_transpose(brute)
        image.load()
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
    # Copie sans aucune métadonnée (EXIF, GPS, XMP, commentaires)
    propre = Image.new(image.mode, image.size)
    propre.paste(image)
    return propre


def preparer(source: Path, dossier_img: Path, base: str, largeurs: tuple[int, ...] = LARGEURS) -> ImagePrete:
    image = _ouvrir(source)
    w, h = image.size
    cle = empreinte(source)
    tailles = sorted({min(larg, w) for larg in largeurs})
    versions = []
    for larg in tailles:
        hh = max(1, round(h * larg / w))
        reduite = image if larg == w else image.resize((larg, hh), Image.Resampling.LANCZOS)
        nom = f"{base}-{cle}-{larg}.webp"
        reduite.save(dossier_img / nom, "WEBP", quality=78, method=6)
        versions.append((f"img/{nom}", larg))
    hmax = round(h * tailles[-1] / w)
    return ImagePrete(tuple(versions), tailles[-1], hmax)


def preparer_logo(source: Path, dossier_img: Path) -> ImagePrete:
    cle = empreinte(source)
    if source.suffix.lower() == ".svg":
        nom = f"logo-{cle}.svg"
        shutil.copyfile(source, dossier_img / nom)
        return ImagePrete(((f"img/{nom}", 0),), 0, 0)
    image = _ouvrir(source)
    w, h = image.size
    hauteur = min(h, 96)  # affiché à 48 px de haut : 2 × pour les écrans haute densité
    largeur = max(1, round(w * hauteur / h))
    nom = f"logo-{cle}.webp"
    image.resize((largeur, hauteur), Image.Resampling.LANCZOS).save(dossier_img / nom, "WEBP", quality=90)
    return ImagePrete(((f"img/{nom}", largeur),), largeur, hauteur)


def preparer_partage(source: Path, dossier_img: Path) -> str:
    """Image pour les aperçus de partage (réseaux sociaux, messageries) : JPEG 1200 px."""
    image = _ouvrir(source).convert("RGB")
    w, h = image.size
    larg = min(1200, w)
    image = image.resize((larg, max(1, round(h * larg / w))), Image.Resampling.LANCZOS)
    nom = f"partage-{empreinte(source)}.jpg"
    image.save(dossier_img / nom, "JPEG", quality=82, optimize=True, progressive=True)
    return f"img/{nom}"


def favicon_svg(initiales: str, couleur: str, texte: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<rect width="64" height="64" rx="14" fill="{couleur}"/>'
        f'<text x="32" y="42" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" '
        f'font-size="{28 if len(initiales) > 1 else 34}" font-weight="700" fill="{texte}">{initiales}</text>'
        "</svg>"
    )
