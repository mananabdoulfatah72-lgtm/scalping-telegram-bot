"""Commandes : uv run equerre <commande> …"""

from __future__ import annotations

import argparse
import functools
import http.server
import socketserver
import sys
import threading
import webbrowser
import zipfile
from pathlib import Path

from . import __version__
from .generateur import MARQUE_SORTIE, SiteInvalide, SortieRefusee, generer
from .metiers import METIERS
from .modele import FICHIER, lire
from .modele_fiche import LISEZMOI_PHOTOS, fiche_vierge

RACINE = Path(__file__).resolve().parents[2]


def _console_utf8() -> None:
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass


def _afficher_problemes(problemes) -> None:
    for p in problemes:
        print(("  ✗ " if p.niveau == "erreur" else "  ! ") + str(p))


def _lire_ou_quitter(dossier: Path):
    fiche, problemes = lire(dossier)
    _afficher_problemes(problemes)
    if fiche is None:
        n = sum(p.niveau == "erreur" for p in problemes)
        print(f"\n{n} erreur(s) à corriger dans {dossier / FICHIER}. Rien n'a été généré.")
        raise SystemExit(1)
    return fiche


def _generer(dossier: Path, sortie: Path | None = None):
    fiche = _lire_ou_quitter(dossier)
    sortie = sortie or dossier / "site"
    try:
        rapport = generer(fiche, sortie)
    except (SortieRefusee, SiteInvalide) as exc:
        print(f"\n✗ {exc}")
        raise SystemExit(1) from None
    mode = {"fictive": "DÉMONSTRATION (entreprise fictive)", "maquette": "MAQUETTE (non indexée)"}.get(fiche.demo, "PRODUCTION")
    print(
        f"\n✓ Site généré : {rapport.sortie}\n"
        f"  {len(rapport.pages)} pages, {rapport.fichiers} fichiers, {rapport.octets / 1024:.0f} Ko · mode {mode}"
    )
    return fiche, rapport


def cmd_nouveau(args) -> None:
    dossier = Path(args.dossier)
    if (dossier / FICHIER).exists():
        print(f"✗ {dossier / FICHIER} existe déjà : je ne l'écrase pas.")
        raise SystemExit(1)
    m = METIERS.get(args.metier)
    if m is None:
        print("✗ Métier inconnu. Choix : " + ", ".join(METIERS))
        raise SystemExit(1)
    (dossier / "photos").mkdir(parents=True, exist_ok=True)
    (dossier / FICHIER).write_text(fiche_vierge(m), encoding="utf-8")
    (dossier / "photos" / "LISEZMOI.txt").write_text(LISEZMOI_PHOTOS, encoding="utf-8")
    print(f"✓ Dossier créé : {dossier}\n  Remplissez {dossier / FICHIER} puis lancez : uv run equerre verifier {dossier}")


def cmd_verifier(args) -> None:
    fiche = _lire_ou_quitter(Path(args.dossier))
    print(f"✓ Fiche valide : {fiche.nom} ({fiche.metier_libelle}, {fiche.ville})")


def cmd_generer(args) -> None:
    _generer(Path(args.dossier), Path(args.sortie) if args.sortie else None)


class _Gestionnaire(http.server.SimpleHTTPRequestHandler):
    """Sert /contact comme /contact.html (comme l'hébergeur) et la page 404 du site."""

    def send_head(self):  # noqa: D401
        chemin = Path(self.translate_path(self.path))
        if not chemin.exists() and chemin.with_suffix(".html").is_file():
            self.path = self.path.split("?")[0] + ".html"
        elif not chemin.exists():
            page = Path(self.directory) / "404.html"
            if page.is_file():
                contenu = page.read_bytes()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(contenu)))
                self.end_headers()
                return _Octets(contenu)
        return super().send_head()

    def log_message(self, format, *args):  # noqa: A002
        pass


class _Octets:
    def __init__(self, contenu: bytes) -> None:
        self.contenu = contenu

    def read(self, *_):
        c, self.contenu = self.contenu, b""
        return c

    def close(self) -> None:
        pass


def cmd_apercu(args) -> None:
    _, rapport = _generer(Path(args.dossier))
    gestionnaire = functools.partial(_Gestionnaire, directory=str(rapport.sortie))
    for port in range(args.port, args.port + 20):
        try:
            serveur = socketserver.ThreadingTCPServer(("127.0.0.1", port), gestionnaire)
            break
        except OSError:
            continue
    else:
        print("✗ Aucun port libre trouvé.")
        raise SystemExit(1)
    url = f"http://127.0.0.1:{port}/"
    print(f"\nAperçu : {url}  (Ctrl+C pour arrêter)")
    if not args.sans_navigateur:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nAperçu arrêté.")
    finally:
        serveur.server_close()


def cmd_zip(args) -> None:
    dossier = Path(args.dossier)
    fiche, rapport = _generer(dossier)
    if fiche.demo == "fictive":
        print("! Démonstration fictive : ce ZIP sert à montrer un exemple, pas à publier un vrai site.")
    archive = dossier / f"{dossier.resolve().name}-site.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(rapport.sortie.rglob("*")):
            if f.is_file() and f.name != MARQUE_SORTIE:
                z.write(f, f.relative_to(rapport.sortie).as_posix())
    print(f"✓ Archive prête à déposer chez l'hébergeur : {archive}")


def cmd_demos(args) -> None:
    dossiers = sorted(p.parent for p in (RACINE / "demos").glob(f"*/{FICHIER}"))
    if not dossiers:
        print("Aucune démo trouvée dans demos/.")
        return
    for d in dossiers:
        print(f"\n— {d.name}")
        _generer(d)


def cmd_suivi(args) -> None:
    from .suivi import afficher

    afficher(Path(args.dossier) if args.dossier else RACINE / "suivi")


def cmd_vente(args) -> None:
    from .vente import generer_vente

    dossier = RACINE / "vente"
    rapport, brouillon = generer_vente(dossier, dossier / "site")
    etat = "BROUILLON (mentions à compléter, non indexé)" if brouillon else "prête à publier"
    print(f"✓ Page de vente générée : {rapport.sortie} · {rapport.fichiers} fichiers · {etat}")


def _chemin_court(chemin: Path) -> str:
    """Chemin relatif au dossier courant quand c'est possible, entre guillemets s'il contient un espace."""
    try:
        texte = str(chemin.resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        texte = str(chemin)
    return f'"{texte}"' if " " in texte else texte


def _oublier_touches_tapees_d_avance() -> None:
    """Vide les touches tapées avant la question : un Entrée pendant l'attente ne doit pas y répondre."""
    try:
        if sys.platform == "win32":
            import msvcrt

            while msvcrt.kbhit():
                msvcrt.getwch()
        else:
            import termios

            termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
    except Exception:  # console inhabituelle : la question est posée quand même
        pass


def _console_interactive() -> bool:
    return sys.stdin is not None and sys.stdin.isatty()


def _demander(question: str) -> str | None:
    """Pose une question dans la console. None s'il n'y a personne pour répondre (pas de clavier)."""
    if not _console_interactive():
        return None
    _oublier_touches_tapees_d_avance()
    try:
        return input(question).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def _ouvrir_dans_navigateur(lien: str) -> bool:
    """Ouvre le lien dans le navigateur par défaut ; False s'il n'y arrive pas."""
    import webbrowser

    try:
        return bool(webbrowser.open(lien, new=2))
    except Exception:
        return False


def cmd_tri(args) -> None:
    from .tri import ErreurTri, trier

    fichier = Path(args.fichier) if args.fichier else RACINE / "suivi" / "prospects.csv"
    if not _console_interactive():
        sys.exit("✗ cette commande pose des questions : lance-la directement dans PowerShell.")
    print(f"Vérification des prospects « a_verifier » de {_chemin_court(fichier)}, un par un.")
    try:
        b = trier(fichier, _demander, ouvrir=_ouvrir_dans_navigateur)
    except ErreurTri as e:
        sys.exit(f"✗ {e}")
    print()
    reprise = "uv run equerre tri" + (f" --fichier {args.fichier}" if args.fichier else "")
    if not b.a_verifier:
        print(f"Aucun prospect « a_verifier » dans {fichier.name}.")
        if not args.fichier:
            print("  Pour en trouver d'autres : uv run equerre prospects --metier plombier --departement 35")
        return
    if not b.verifies:
        print("Rien n'a été modifié.")
    else:
        print(
            f"✓ {b.verifies} prospect(s) vérifié(s) : {b.a_contacter} à contacter, {b.ecartes} écarté(s). "
            f"Il en reste {b.restants} à vérifier."
        )
        if b.sauvegarde:
            print(f"  Copie de ton fichier d'avant : {_chemin_court(b.sauvegarde)}")
    if b.restants:
        print(f"  Pour continuer plus tard : {reprise}")
    if b.a_contacter:
        from .pays import pays_de

        if args.fichier and pays_de(Path(args.fichier).stem.removeprefix("prospects-")):
            print("Ensuite : avant d'appeler à l'étranger, lis docs\\test-djibouti.md (prix, appels, ce qui reste à adapter).")
        else:
            print("Ensuite : appelle les prospects « a_contacter », avec le script de commercial\\prospection.md.")


def cmd_maquette(args) -> None:
    from .maquette import (
        ErreurMaquette,
        chercher_prospect,
        ecrire,
        fiche_annuaire,
        preparer,
        siren_affiche,
    )
    from .prospects import ErreurAnnuaire

    fichier = Path(args.fichier) if args.fichier else RACINE / "suivi" / "prospects.csv"
    try:
        siren, ligne = chercher_prospect(fichier, args.prospect)
        print(f"Annuaire des entreprises : lecture de la fiche du SIREN {siren_affiche(siren)}…")
        r = fiche_annuaire(siren)
        prep = preparer(
            r, ligne, metier=args.metier, telephone=args.telephone, email=args.email, demander_telephone=_demander
        )
        dossier = Path(args.dossier) if args.dossier else RACINE / "clients" / prep.dossier
        chemin = ecrire(dossier, prep)
    except (ErreurMaquette, ErreurAnnuaire) as exc:
        print(f"✗ {exc}")
        raise SystemExit(1) from None

    f = prep.remplissage
    depuis = f" · créée en {f.annee_creation}" if f.annee_creation else ""
    print(f"\n✓ Maquette préparée : {chemin}")
    print(f"  {f.nom} · {prep.metier.libelle} · {f.ville} · {f.statut} · SIRET {f.siret}{depuis}")
    if ligne is None:
        print(f"  (entreprise absente de {fichier.name} : pense à l'y noter pour le suivi)")
    if prep.alertes:
        print("\nÀ faire :")
        for alerte in prep.alertes:
            print(f"  • {alerte}")

    fiche, problemes = lire(dossier)
    if fiche is None:
        print("\nLa maquette ne peut pas encore être affichée :")
        _afficher_problemes([p for p in problemes if p.niveau == "erreur"])
        print(f"Corrige ces lignes dans {chemin}, puis : uv run equerre apercu {_chemin_court(dossier)}")
        raise SystemExit(1)
    restants = sorted({p.champ for p in problemes if "COMPLÉTER" in p.message})
    if restants:
        print("\nEncore « [À COMPLÉTER] » (visible sur la maquette) : " + ", ".join(restants))
    print(
        "\nEnsuite :\n"
        f"  1. Ouvre la fiche : notepad {_chemin_court(chemin)}\n"
        f"     - l'annuaire écrit sans accents (ici « {f.ville} ») : Ctrl+H corrige partout d'un coup ;\n"
        "     - relis les textes proposés : la liste de ce que le client doit valider est en haut.\n"
        f"  2. Regarde la maquette : uv run equerre apercu {_chemin_court(dossier)}\n"
        "  3. Quand tu l'as montrée au prospect : statut maquette_envoyee dans prospects.csv."
    )


def cmd_contrat(args) -> None:
    from .contrat import ContratImpossible, generer_contrat

    try:
        chemin, manques = generer_contrat(Path(args.dossier), RACINE)
    except ContratImpossible as e:
        sys.exit(f"✗ {e}")
    print(f"✓ Bon de commande, CGV et formulaire de rétractation : {chemin}")
    if manques:
        print(f"! MODÈLE À NE PAS FAIRE SIGNER : complète vente/identite.toml ({', '.join(manques)})")
    print("  Imprime-le en 2 exemplaires (Ctrl+P), ou enregistre-le en PDF depuis la fenêtre d'impression.")
    print("  Rappel : modèle de CGV non relu par un juriste ; voir juridique/contrats.md avant la première signature.")
    if not args.sans_navigateur:
        webbrowser.open(chemin.resolve().as_uri())


def cmd_prospects(args) -> None:
    from datetime import date

    from .prospects import (
        CODE_POSTAL,
        DEPARTEMENT,
        NAF_PAR_METIER,
        ErreurAnnuaire,
        ajouter_au_fichier,
        chercher,
        sirens_connus,
    )

    metiers = [m.strip().lower() for m in (args.metier or "").split(",") if m.strip()]
    inconnus = [m for m in metiers if m not in NAF_PAR_METIER]
    if inconnus:
        sys.exit(f"✗ métier inconnu : {', '.join(inconnus)}. Possibles : {', '.join(NAF_PAR_METIER)}")
    naf = [c.strip().upper() for c in (args.naf or "").split(",") if c.strip()]
    if not metiers and not naf:
        sys.exit("✗ indique au moins un métier, par exemple : --metier plombier")
    departement = (args.departement or "").strip().upper() or None
    if departement and departement.isdigit() and len(departement) == 1:
        departement = "0" + departement
    codes_postaux = [c.strip() for c in (args.code_postal or "").split(",") if c.strip()]
    if not departement and not codes_postaux:
        sys.exit("✗ indique une zone : --departement 35 ou --code-postal 35000,35200")
    if departement and not DEPARTEMENT.match(departement):
        sys.exit(f"✗ département invalide : {departement} (exemples : 35, 06, 2A, 974)")
    mauvais = [c for c in codes_postaux if not CODE_POSTAL.match(c)]
    if mauvais:
        sys.exit(f"✗ code postal invalide : {', '.join(mauvais)}")
    fichier = Path(args.fichier) if args.fichier else RACINE / "suivi" / "prospects.csv"
    aujourd_hui = date.today()
    try:
        res = chercher(
            metiers, departement, codes_postaux, args.max, sirens_connus(fichier),
            aujourd_hui=aujourd_hui, anciennete_min=args.anciennete, naf_libres=naf,
        )
    except ErreurAnnuaire as e:
        sys.exit(f"✗ {e}")
    print(
        f"Annuaire des entreprises : {res.total_annuaire} entreprise(s) active(s) de 0 à 5 salariés"
        f" (codes {', '.join(res.codes)}) · {res.pages_lues} page(s) lue(s)"
    )
    if res.exclus:
        print("Écartées : " + " · ".join(f"{n} {motif}" for motif, n in res.exclus.most_common()))
    if not res.ajoutes:
        print("Aucun nouveau prospect. Élargis la zone (--departement) ou ajoute un métier.")
        return
    print(f"\n{len(res.ajoutes)} nouveau(x) prospect(s) :")
    for p in res.ajoutes:
        annee = p.creation.year if p.creation else "?"
        print(f"  - {p.entreprise} · {p.metier} · {p.ville} · depuis {annee} · {p.effectif}")
    if args.apercu:
        print("\nAperçu seulement : rien n'a été écrit (retire --apercu pour les ajouter).")
        return
    try:
        n = ajouter_au_fichier(fichier, res.ajoutes, aujourd_hui)
    except ErreurAnnuaire as e:
        sys.exit(f"✗ {e}")
    print(f"\n✓ {n} ligne(s) ajoutée(s) à {fichier} avec le statut « a_verifier ».")
    print("  Pour chacune : cherche l'entreprise sur Google Maps, note son téléphone et si elle a un site,")
    print("  puis passe le statut à « a_contacter » (ou supprime la ligne). Règles : commercial/prospection.md")


def main(argv: list[str] | None = None) -> None:
    _console_utf8()
    p = argparse.ArgumentParser(prog="equerre", description="Site pour tous : sites internet pour artisans (outil equerre).")
    p.add_argument("--version", action="version", version=f"equerre {__version__}")
    sp = p.add_subparsers(dest="commande", required=True, metavar="commande")

    a = sp.add_parser("nouveau", help="créer le dossier d'un nouveau client avec une fiche à remplir")
    a.add_argument("dossier", help="exemple : clients/plomberie-dupont")
    a.add_argument("--metier", default="autre", help="plombier, electricien, menuisier, peintre, …")
    a.set_defaults(fn=cmd_nouveau)

    a = sp.add_parser("verifier", help="vérifier la fiche d'un client")
    a.add_argument("dossier")
    a.set_defaults(fn=cmd_verifier)

    a = sp.add_parser("generer", help="fabriquer le site (dossier site/ du client)")
    a.add_argument("dossier")
    a.add_argument("--sortie", help="autre dossier de sortie (facultatif)")
    a.set_defaults(fn=cmd_generer)

    a = sp.add_parser("apercu", help="fabriquer le site et l'ouvrir dans le navigateur")
    a.add_argument("dossier")
    a.add_argument("--port", type=int, default=8000)
    a.add_argument("--sans-navigateur", action="store_true")
    a.set_defaults(fn=cmd_apercu)

    a = sp.add_parser("zip", help="fabriquer le site et le mettre dans un ZIP à déposer chez l'hébergeur")
    a.add_argument("dossier")
    a.set_defaults(fn=cmd_zip)

    a = sp.add_parser("demos", help="fabriquer les sites de démonstration (dossier demos/)")
    a.set_defaults(fn=cmd_demos)

    a = sp.add_parser("suivi", help="tableau de bord : prospects, ventes, coûts, revenus encaissés")
    a.add_argument("dossier", nargs="?", help="dossier des fichiers CSV (par défaut : suivi/)")
    a.set_defaults(fn=cmd_suivi)

    a = sp.add_parser("prospects", help="trouver des artisans de ta zone dans l'annuaire officiel des entreprises")
    a.add_argument("--metier", help="un ou plusieurs métiers séparés par des virgules : plombier,electricien")
    a.add_argument("--departement", help="exemple : 35")
    a.add_argument("--code-postal", help="un ou plusieurs codes postaux : 35000,35200")
    a.add_argument("--max", type=int, default=30, help="nombre maximum de nouveaux prospects (30 par défaut)")
    a.add_argument("--anciennete", type=int, default=2, help="ancienneté minimale en années (2 par défaut)")
    a.add_argument("--naf", help="codes d'activité supplémentaires, par exemple 43.91A (facultatif)")
    a.add_argument("--fichier", help="fichier de prospects (par défaut : suivi/prospects.csv)")
    a.add_argument("--apercu", action="store_true", help="afficher sans rien écrire")
    a.set_defaults(fn=cmd_prospects)

    a = sp.add_parser("tri", help="vérifier les prospects un par un : numéro, site actuel, à contacter ou non")
    a.add_argument("--fichier", help="fichier de prospects (par défaut : suivi/prospects.csv)")
    a.set_defaults(fn=cmd_tri)

    a = sp.add_parser("maquette", help="préparer la maquette d'un prospect intéressé, pré-remplie depuis l'annuaire")
    a.add_argument("prospect", help="SIREN (9 chiffres) ou une partie du nom noté dans prospects.csv")
    a.add_argument("--telephone", help="numéro du prospect (sinon : celui de prospects.csv, ou la commande le demande)")
    a.add_argument("--email", help="e-mail du prospect, s'il n'est pas noté dans prospects.csv")
    a.add_argument("--metier", help="métier du site, si l'annuaire ne suffit pas : " + ", ".join(METIERS))
    a.add_argument("--fichier", help="fichier de prospects (par défaut : suivi/prospects.csv)")
    a.add_argument("--dossier", help="dossier de la maquette (par défaut : clients/nom-de-l-entreprise)")
    a.set_defaults(fn=cmd_maquette)

    a = sp.add_parser("contrat", help="préparer le bon de commande, les CGV et le formulaire de rétractation d'un client")
    a.add_argument("dossier")
    a.add_argument("--sans-navigateur", action="store_true")
    a.set_defaults(fn=cmd_contrat)

    a = sp.add_parser("vente", help="fabriquer la page de vente de l'offre (dossier vente/)")
    a.set_defaults(fn=cmd_vente)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
