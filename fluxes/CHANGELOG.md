# Journal des versions FLUXES

Chaque étape est un commit distinct sur la branche `claude/quirky-newton-grn2rr`.

## En cours - Phase 2 (2026-12-03)

* Matrice de conformité vérifiable : registre `docs/conformite/` (927 lignes du cahier, chacune
  avec son état et ses preuves), copie de référence du cahier, commande `fluxes conformite`,
  matrice générée `docs/09`, tests de couverture ligne à ligne et d'existence des preuves.
* FederGEX : 54 requêtes réelles (SPX et SPY pendant la séance et à la clôture, NDX, QQQ, GLD,
  USO après la clôture), 54 réponses HTTP 200 ; structure des 6 canaux et cadence documentées
  (docs/02), couverture de l'abonnement Elite, questions complémentaires au support (docs/07).
* Feuille de route alignée sur la numérotation du cahier (phases 0 à 8).

## 0.1.0 - Phase 1 (2026-12-03)

* `4911ff4` Squelette du projet et contrats de données (temps ns, ticks, provenance, contrats
  marché/options/qualité/preuves/scénarios/risque).
* `8534b61` Configuration validée (YAML strict), secrets par variables d'environnement, journaux
  JSON avec masquage.
* `ba006dc` Garde-fous contre la fuite de secrets dans un dépôt public (tests de propreté).
* `79bb3a7` Archive brute append-only (scellement zstd, manifestes, reprise après crash) et journal
  d'audit chaîné.
* `a173738` Qualité des données (fraîcheur, séquences, carnet, horloge) et gate fail-closed.
* `43cc62f` Client FederGEX configuré d'après la documentation officielle (limites, 429, backoff,
  capture brute, découverte de schéma) et CLI.
* `084ba00` Interface Rithmic en lecture seule, garde-fou de sortie, tests de sûreté statiques.
* `53a46c0` Mode proxy FederGEX ; **premier test réel réussi** (6/6 réponses, SPX et SPY).
* Documentation française (`docs/01` à `08`), scripts Windows `audit_windows.ps1` et
  `bootstrap.ps1`.

Aucun ordre automatique n'est possible dans aucune version.
