from __future__ import annotations

from equerre.horaires import est_ferme, plages, specification, sur_rendez_vous
from equerre.themes import THEMES, contraste, texte_sur, variables


def test_plages():
    assert plages("8h-12h, 14h-18h") == [("08:00", "12:00"), ("14:00", "18:00")]
    assert plages("8h30 – 17h45") == [("08:30", "17:45")]
    assert plages("7h à 19h") == [("07:00", "19:00")]
    assert plages("fermé") == []
    assert est_ferme("Fermé") and not est_ferme("8h-12h")
    assert sur_rendez_vous("sur rendez-vous") and sur_rendez_vous("RDV")


def test_specification_regroupe_les_jours():
    spec = specification({"lundi": "8h-12h", "mardi": "8h-12h", "samedi": "fermé", "dimanche": "sur rendez-vous"})
    assert spec == [{"@type": "OpeningHoursSpecification", "dayOfWeek": ["Monday", "Tuesday"], "opens": "08:00", "closes": "12:00"}]


def test_themes_lisibles():
    for nom, t in THEMES.items():
        v = variables(t.principale, t.accent)
        assert contraste(t.principale, "#FFFFFF") >= 4.5, nom
        assert contraste(v["c"], v["c-texte"]) >= 4.5, nom
        assert contraste(v["a"], v["a-texte"]) >= 4.5, nom
        assert contraste(v["c-fonce"], v["c-texte"]) >= 4.5, nom
        assert contraste(v["c"], v["c-clair"]) >= 4.5, nom


def test_texte_sur_fond():
    assert texte_sur("#FFFFFF") != "#FFFFFF"
    assert texte_sur("#000000") == "#FFFFFF"
