"""Lecture des horaires saisis en français (« 8h-12h, 14h-18h », « fermé »)."""

from __future__ import annotations

import re

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
JOURS_SCHEMA = {
    "lundi": "Monday",
    "mardi": "Tuesday",
    "mercredi": "Wednesday",
    "jeudi": "Thursday",
    "vendredi": "Friday",
    "samedi": "Saturday",
    "dimanche": "Sunday",
}
PLAGE = re.compile(
    r"(\d{1,2})\s*(?:h|H|:)\s*(\d{2})?\s*(?:-|–|—|à)\s*(\d{1,2})\s*(?:h|H|:)\s*(\d{2})?"
)
FERME = re.compile(r"^\s*(ferm[ée]e?s?|-|—)\s*$", re.IGNORECASE)
RENDEZ_VOUS = re.compile(r"rendez[- ]vous|\brdv\b", re.IGNORECASE)


def plages(texte: str) -> list[tuple[str, str]]:
    """Plages horaires lisibles, au format HH:MM. Liste vide si rien de lisible."""
    resultat = []
    for h1, m1, h2, m2 in PLAGE.findall(texte):
        a, b = int(h1), int(h2)
        ma, mb = int(m1 or 0), int(m2 or 0)
        if not (0 <= a <= 24 and 0 <= b <= 24 and ma < 60 and mb < 60):
            continue
        resultat.append((f"{a:02d}:{ma:02d}", f"{b:02d}:{mb:02d}"))
    return resultat


def est_ferme(texte: str) -> bool:
    return bool(FERME.match(texte))


def specification(horaires: dict[str, str]) -> list[dict[str, object]]:
    """openingHoursSpecification schema.org, jours regroupés par plages identiques."""
    groupes: dict[tuple[str, str], list[str]] = {}
    for jour in JOURS:
        texte = horaires.get(jour, "")
        if not texte or est_ferme(texte):
            continue
        for plage in plages(texte):
            groupes.setdefault(plage, []).append(JOURS_SCHEMA[jour])
    return [
        {
            "@type": "OpeningHoursSpecification",
            "dayOfWeek": jours,
            "opens": ouvre,
            "closes": ferme,
        }
        for (ouvre, ferme), jours in groupes.items()
    ]


def sur_rendez_vous(texte: str) -> bool:
    return bool(RENDEZ_VOUS.search(texte))
