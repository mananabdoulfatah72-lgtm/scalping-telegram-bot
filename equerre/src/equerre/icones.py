"""Icônes au trait (24 × 24), dessinées pour ce projet. Couleur : currentColor."""

from __future__ import annotations

ICONES: dict[str, str] = {
    "telephone": '<path d="M5 4h3l2 5-2.5 1.5a11 11 0 0 0 6 6L15 14l5 2v3a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',
    "courriel": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    "lieu": '<path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    "horloge": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "coche": '<path d="m5 12 5 5 9-10"/>',
    "bouclier": '<path d="M12 3 5 6v5c0 5 3.5 8.5 7 10 3.5-1.5 7-5 7-10V6z"/><path d="m9 12 2 2 4-4"/>',
    "outil": '<path d="M14.5 6.5a4 4 0 0 0-5.3 5.3L4 17l3 3 5.2-5.2a4 4 0 0 0 5.3-5.3l-2.5 2.5-2.5-.5-.5-2.5z"/>',
    "goutte": '<path d="M12 3s-6 6.5-6 11a6 6 0 0 0 12 0c0-4.5-6-11-6-11z"/>',
    "flamme": '<path d="M12 21a6 6 0 0 0 6-6c0-4-3-6-4-10-2 2-3 4-3 6-1-1-2-2-2-3-2 2-3 4-3 7a6 6 0 0 0 6 6z"/>',
    "eclair": '<path d="M13 3 5 14h6l-1 7 8-11h-6z"/>',
    "marteau": '<path d="M13 7 17 3l4 4-4 4z"/><path d="M15 9 5 19a1.5 1.5 0 0 1-2-2L13 7"/>',
    "rouleau": '<rect x="4" y="3" width="14" height="6" rx="1.5"/><path d="M18 6h2v5h-8v3"/><rect x="10.5" y="14" width="3" height="7" rx="1"/>',
    "carreau": '<rect x="4" y="4" width="7" height="7"/><rect x="13" y="4" width="7" height="7"/><rect x="4" y="13" width="7" height="7"/><rect x="13" y="13" width="7" height="7"/>',
    "toit": '<path d="M3 12 12 4l9 8"/><path d="M5 10v10h14V10"/><path d="M15 6V4h3v5"/>',
    "brique": '<rect x="3" y="5" width="18" height="14" rx="1"/><path d="M3 9.7h18M3 14.3h18M9 5v4.7M15 9.7v4.6M9 14.3V19"/>',
    "feuille": '<path d="M5 19c0-9 6-14 15-14 0 9-5 15-14 15"/><path d="M5 19 14 10"/>',
    "cle": '<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M17 6l3 3M14 9l2 2"/>',
    "niveau": '<rect x="2" y="9" width="20" height="6" rx="1.5"/><path d="M10 9v6M14 9v6"/>',
    "etoile": '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
    "devis": '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 12h7M9 16h5"/>',
    "calendrier": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "maison": '<path d="M3 11 12 4l9 7"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
    "fleche": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "photo": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-8 8"/>',
    "euro": '<path d="M17 6.5A7 7 0 1 0 17 17.5"/><path d="M4 10h9M4 14h9"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
}


def sprite(noms: set[str] | None = None) -> str:
    """Bloc <svg> de symboles à placer une fois par page (référencés par <use>)."""
    choisis = sorted(ICONES if noms is None else noms & ICONES.keys())
    symboles = "".join(
        f'<symbol id="i-{n}" viewBox="0 0 24 24">{ICONES[n]}</symbol>' for n in choisis
    )
    return (
        '<svg class="sprite" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">'
        f"{symboles}</svg>"
    )
