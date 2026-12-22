"""Tableau de bord commercial à partir de fichiers CSV ouverts dans Excel ou LibreOffice.

Séparateur « ; » et encodage UTF-8 avec BOM : le format qu'Excel en français ouvre
correctement par un double clic. On distingue toujours :
- PRÉVU : ce que rapporteraient les abonnements en cours s'ils sont payés ;
- ENCAISSÉ : l'argent réellement reçu, inscrit à la main dans encaissements.csv.
"""

from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

FICHIERS: dict[str, list[str]] = {
    "prospects.csv": [
        "date_ajout", "entreprise", "metier", "ville", "adresse", "siren", "creation", "effectif", "source",
        "site_actuel", "telephone", "email", "statut", "date_dernier_contact", "prochaine_action",
        "date_prochaine_action", "notes",
    ],
    "ventes.csv": [
        "date_signature", "client", "formule", "prix_mensuel", "date_mise_en_ligne",
        "date_resiliation", "domaine", "renouvellement_domaine", "notes",
    ],
    "encaissements.csv": ["date", "client", "montant", "moyen", "facture", "notes"],
    "couts.csv": ["date", "libelle", "montant", "recurrence", "notes"],
}
STATUTS = [
    "a_verifier", "a_contacter", "ecarte", "contacte", "interesse", "maquette_envoyee", "signe", "refus",
    "ne_pas_recontacter",
]
CONTACTES = {"contacte", "interesse", "maquette_envoyee", "signe", "refus", "ne_pas_recontacter"}
INTERESSES = {"interesse", "maquette_envoyee", "signe"}
# Cotisations sociales d'un micro-entrepreneur en prestations de services BNC, 2026 :
# 25,6 % selon la plupart des sources, à confirmer sur autoentrepreneur.urssaf.fr.
TAUX_COTISATIONS = 0.256


def creer_si_absents(dossier: Path) -> list[Path]:
    dossier.mkdir(parents=True, exist_ok=True)
    crees = []
    for nom, colonnes in FICHIERS.items():
        chemin = dossier / nom
        if not chemin.exists():
            with chemin.open("w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f, delimiter=";").writerow(colonnes)
            crees.append(chemin)
    return crees


def lire_csv(chemin: Path) -> list[dict[str, str]]:
    if not chemin.exists():
        return []
    texte = chemin.read_text(encoding="utf-8-sig")
    if not texte.strip():
        return []
    premiere = texte.splitlines()[0]
    separateur = ";" if premiere.count(";") >= premiere.count(",") else ","
    lignes = csv.DictReader(texte.splitlines(), delimiter=separateur)
    return [
        {(k or "").strip(): (v or "").strip() for k, v in ligne.items()}
        for ligne in lignes
        if any((v or "").strip() for v in ligne.values())
    ]


def montant(texte: str) -> float:
    t = texte.replace("€", "").replace("\u202f", "").replace("\xa0", "").replace(" ", "").replace(",", ".")
    try:
        return float(t) if t else 0.0
    except ValueError:
        return 0.0


def jour(texte: str) -> date | None:
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%Y"):
        try:
            return datetime.strptime(texte.strip(), fmt).date()
        except ValueError:
            continue
    return None


@dataclass(frozen=True)
class Bilan:
    prospects: int
    par_statut: dict[str, int]
    contactes: int
    interesses: int
    signes: int
    clients_actifs: int
    mrr_prevu: float
    encaisse_total: float
    encaisse_mois: float
    encaisse_mois_precedent: float
    couts_ponctuels: float
    couts_mensuels: float
    cotisations_estimees_mois: float
    marge_prevue_mois: float
    relances_en_retard: list[str]
    domaines_a_renouveler: list[str]
    alertes: list[str]

    @property
    def taux_interet(self) -> float | None:
        return self.interesses / self.contactes if self.contactes else None

    @property
    def taux_conversion(self) -> float | None:
        return self.signes / self.contactes if self.contactes else None


def calculer(dossier: Path, aujourd_hui: date | None = None, taux: float = TAUX_COTISATIONS) -> Bilan:
    aujourd_hui = aujourd_hui or date.today()
    prospects = lire_csv(dossier / "prospects.csv")
    ventes = lire_csv(dossier / "ventes.csv")
    encaissements = lire_csv(dossier / "encaissements.csv")
    couts = lire_csv(dossier / "couts.csv")
    alertes: list[str] = []

    par_statut = Counter()
    relances = []
    for p in prospects:
        statut = p.get("statut", "").lower() or "a_contacter"
        if statut not in STATUTS:
            alertes.append(f"prospects.csv : statut inconnu « {statut} » pour {p.get('entreprise', '?')}")
        par_statut[statut] += 1
        echeance = jour(p.get("date_prochaine_action", ""))
        if echeance and echeance < aujourd_hui and statut not in {"signe", "refus", "ne_pas_recontacter"}:
            relances.append(f"{p.get('entreprise', '?')} ({echeance.strftime('%d/%m/%Y')}) : {p.get('prochaine_action', '')}")

    actifs = []
    domaines = []
    for v in ventes:
        fin = jour(v.get("date_resiliation", ""))
        if fin is None or fin > aujourd_hui:
            actifs.append(v)
        renouv = jour(v.get("renouvellement_domaine", ""))
        if renouv and (renouv - aujourd_hui).days <= 45 and (fin is None or fin > aujourd_hui):
            domaines.append(f"{v.get('domaine') or v.get('client', '?')} : {renouv.strftime('%d/%m/%Y')}")
    mrr = sum(montant(v.get("prix_mensuel", "")) for v in actifs)

    total = 0.0
    mois = 0.0
    mois_prec = 0.0
    precedent = (aujourd_hui.replace(day=1).toordinal() - 1)
    prec = date.fromordinal(precedent)
    for e in encaissements:
        m = montant(e.get("montant", ""))
        total += m
        d = jour(e.get("date", ""))
        if d and (d.year, d.month) == (aujourd_hui.year, aujourd_hui.month):
            mois += m
        elif d and (d.year, d.month) == (prec.year, prec.month):
            mois_prec += m

    ponctuels = 0.0
    mensuels = 0.0
    for c in couts:
        m = montant(c.get("montant", ""))
        recurrence = c.get("recurrence", "").lower()
        if recurrence.startswith("mens"):
            mensuels += m
        elif recurrence.startswith("ann"):
            mensuels += m / 12
        else:
            ponctuels += m

    cotisations = mrr * taux
    return Bilan(
        prospects=len(prospects),
        par_statut=dict(par_statut),
        contactes=sum(n for s, n in par_statut.items() if s in CONTACTES),
        interesses=sum(n for s, n in par_statut.items() if s in INTERESSES),
        signes=par_statut.get("signe", 0),
        clients_actifs=len(actifs),
        mrr_prevu=mrr,
        encaisse_total=total,
        encaisse_mois=mois,
        encaisse_mois_precedent=mois_prec,
        couts_ponctuels=ponctuels,
        couts_mensuels=mensuels,
        cotisations_estimees_mois=cotisations,
        marge_prevue_mois=mrr - cotisations - mensuels,
        relances_en_retard=relances,
        domaines_a_renouveler=domaines,
        alertes=alertes,
    )


def _eur(x: float) -> str:
    return f"{x:,.2f} €".replace(",", " ").replace(".", ",")


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.0f} %"


def afficher(dossier: Path, aujourd_hui: date | None = None) -> None:
    crees = creer_si_absents(dossier)
    for c in crees:
        print(f"Fichier créé (à remplir dans Excel ou LibreOffice) : {c}")
    b = calculer(dossier, aujourd_hui)
    print("\n=== PROSPECTION ===")
    print(f"Prospects enregistrés : {b.prospects}")
    for s in STATUTS:
        if b.par_statut.get(s):
            print(f"  {s:<20} {b.par_statut[s]}")
    print(f"Contactés : {b.contactes} · intéressés : {b.interesses} ({_pct(b.taux_interet)}) · signés : {b.signes} ({_pct(b.taux_conversion)} des contactés)")
    print("\n=== REVENUS ===")
    print(f"Clients actifs : {b.clients_actifs}")
    print(f"PRÉVU    : {_eur(b.mrr_prevu)} par mois si tous les abonnements en cours sont payés")
    print(f"ENCAISSÉ : {_eur(b.encaisse_mois)} ce mois-ci · {_eur(b.encaisse_mois_precedent)} le mois dernier · {_eur(b.encaisse_total)} au total")
    print("\n=== COÛTS ET MARGE (estimation) ===")
    print(f"Coûts récurrents : {_eur(b.couts_mensuels)} par mois · dépenses ponctuelles cumulées : {_eur(b.couts_ponctuels)}")
    print(f"Cotisations sociales estimées ({100 * TAUX_COTISATIONS:.1f} % du prévu) : {_eur(b.cotisations_estimees_mois)} par mois")
    print(f"Marge prévue : {_eur(b.marge_prevue_mois)} par mois (avant impôt sur le revenu)")
    if b.relances_en_retard:
        print("\n=== RELANCES EN RETARD ===")
        for r in b.relances_en_retard:
            print(f"  - {r}")
    if b.domaines_a_renouveler:
        print("\n=== NOMS DE DOMAINE À RENOUVELER (45 jours) ===")
        for d in b.domaines_a_renouveler:
            print(f"  - {d}")
    for a in b.alertes:
        print(f"! {a}")
