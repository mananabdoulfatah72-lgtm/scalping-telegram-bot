# 03 - Stockage, journalisation, secrets

## Arborescence (`data/`, ignorée par Git)

```
data/raw/<mode>/<SOURCE>/<flux>/<AAAA-MM-JJ>/...     octets exacts reçus (LIVE ou tests)
data/quarantine/<mode>/<SOURCE>/<flux>/<date>/...    données invalides/incomplètes + raisons (Phase 2)
data/normalized/<mode>/<jeu>/date=<AAAA-MM-JJ>/...   données normalisées validées (Parquet, Phase 2)
data/analytics/<mode>/<jeu>/run=<id>/...             caractéristiques, scénarios
data/analytics/live/market_structure/jours/<SYM>_<AAAA-MM-JJ>.json   niveaux d'une journée (direct et rejeu)
data/analytics/live/volatility/jours/<ES|MES>_<AAAA-MM-JJ>.json      profil de volatilité d'une journée (direct et rejeu)
data/analytics/live/options/jours/<SPX|SPY>_<AAAA-MM-JJ>.json        profil options d'une journée (direct et rejeu)
data/audit/<mode>/<AAAA-MM-JJ>.audit.jsonl           journal de décision chaîné
data/inventory/<mode>/<AAAA-MM-JJ>.json             inventaire d'un jour de New York : couverture, trous, causes
```

## Archive brute

* Une ligne JSON par réponse/message : identifiant, source, flux, mode, `ts_recv_ns`,
  `ts_recv_mono_ns`, métadonnées de transport (jamais de secret), corps exact (UTF-8 ou base64)
  et son empreinte SHA-256 vérifiée à la relecture.
* Segments horaires (ou quotidiens) ; à la fermeture, scellement : compression zstd (Python 3.14),
  manifeste (`.manifest.json`, empreintes, nombre d'enregistrements, début et fin du scellement à
  l'horloge du PC). Un segment scellé n'est jamais rouvert. Une fin de fichier tronquée (crash) est isolée dans `.corrupt-tail`.
* Le scellement d'un segment qui vient d'être écrit se fait en arrière-plan : la réception
  n'attend jamais. L'empreinte est calculée pendant l'écriture, puis vérifiée sur le fichier
  pendant la compression ; un écart refuse le scellement et laisse le fichier en place. Un segment
  laissé par un arrêt brutal est revalidé ligne par ligne au démarrage suivant.
* FederGEX : flux `<TICKER>` (HTTP 200 + JSON lisible), `<TICKER>.invalid` (vide, non UTF-8, non
  JSON) et `<TICKER>.http-error` (429, 5xx, 4xx...). Les doublons octet pour octet sont signalés.
* Passerelle Quantower (flux `bridge`) : enregistrée par la recette et par `fluxes orderflow suivre`,
  par défaut quand `config/sources/quantower.yaml` le prévoit (droits de stockage cités),
  `--sans-enregistrement` pour ne rien stocker. En mode LIVE, seules les liaisons d'une connexion
  Rithmic sont enregistrées (et utilisées par le moteur order flow). Les heures de réception sont
  prises à la microseconde, la précision de l'archive : le rejeu d'un suivi enregistré
  (`fluxes orderflow rejouer --enregistrement <identifiant>`) redonne les barres affichées en direct ;
  il les compare à celles écrites pendant le suivi et donne les heures de scellement de l'archive.
  Volume mesuré : 42,3 Mo sur le disque pour une heure de séance américaine sur ES (4 segments).
  Le scellement final ignore Ctrl+C pendant ses quelques secondes : interrompu, il laisserait un
  segment invérifiable, jamais rejoué.
* Les données FederGEX sont à usage personnel : elles ne quittent pas votre machine et ne sont
  jamais committées.

## Inventaire du jour et bilan de séance

`fluxes inventaire` (et la fin de `fluxes seance`) relit l'archive d'un jour de New York. Il ne
retient que les segments scellés et vérifiés ; les segments non scellés ou corrompus sont listés,
jamais utilisés. Pour chaque flux, sur la séance régulière, il donne :

* la part de la séance réellement utilisable ;
* chaque trou, avec son heure, sa durée et sa cause. Pour la passerelle, la cause dit si elle était
  muette ou si ses battements arrivaient sans donnée de marché ;
* pour FederGEX, les périodes où le contenu était figé, périmé ou invalide, d'après les verdicts du
  direct (`reports/federgex/fraicheur_direct_<suivi>.jsonl` : heure, canal et verdict, aucune
  valeur du fournisseur).

Les seuils viennent de la configuration existante : 20 s sans réponse FederGEX valide, 5 s sans
donnée de marché, 3 s sans battement de la passerelle.

Le bilan de `fluxes seance` et le journal de chaque suivi sont écrits dans
`reports/seance/<AAAA-MM-JJ>/`. Ce dossier est ignoré par Git, comme `data/`.

## Sorties des moteurs (`reports/`, ignoré par Git)

* `reports/orderflow/` : barres (`barres_direct_<suivi>.jsonl`) et analyse v1
  (`analyse_direct_<suivi>.jsonl`, `analyse_rejeu_<...>.jsonl`).
* `reports/structure/` : structure de marché v1, une ligne par barre close (état), par événement
  et par journée terminée (`structure_direct_<suivi>.jsonl`, `structure_rejeu_<...>.jsonl`).
* Le résumé d'une journée terminée (ouverture, plus haut, plus bas et dernier prix de la séance,
  plus haut et plus bas de la nuit, chacun avec sa couverture) est aussi rangé dans
  `data/analytics/live/market_structure/jours/`. Les journées suivantes y lisent les niveaux de la
  veille. Le direct et le rejeu d'un enregistrement réel partagent ce dossier ; un résumé déjà
  enregistré n'est remplacé que par un résumé aux niveaux complets plus nombreux. Les données
  synthétiques des tests ont leur propre dossier.
* `reports/volatilite/` : volatilité et régimes v1, une ligne par barre close (état), par
  événement et par journée terminée (`volatilite_direct_<suivi>.jsonl`,
  `volatilite_rejeu_<...>.jsonl`).
* Le profil de volatilité d'une journée terminée (caractéristiques de chaque barre et résumé de
  chaque période) est rangé dans `data/analytics/live/volatility/jours/`, par instrument (ES ou
  MES, d'un contrat au suivant) et par journée. Les journées suivantes s'y comparent, jamais les
  précédentes.
  Le direct et le rejeu d'un enregistrement réel partagent ce dossier ; un profil déjà enregistré
  n'est remplacé que par un profil aux valeurs connues plus nombreuses. Les données synthétiques
  des tests ont leur propre dossier.
* `reports/options/` : moteurs options v1 (4.1 à 4.3), une ligne par minute de séance et par canal
  (état), par événement et par journée terminée : `options_direct_<suivi>.jsonl` (`fluxes federgex
  suivre`, donc `fluxes seance`), `options_rejeu_<jour|tout>.jsonl` (`fluxes federgex rejouer`),
  `options_rejeu_es_<...>.jsonl` (`fluxes orderflow rejouer --resultats`). Ces fichiers décrivent
  vos données FederGEX : usage personnel, ne pas les publier.
* `reports/intermarche/` : correspondance inter-marchés v1 (4.7) d'un rejeu lancé avec
  `--resultats` : une ligne par minute de séance, canal et symbole (basis, fenêtre, zones ES du spot
  et des niveaux, statut, référence brute de la réponse utilisée), par journée et par bilan SPY /
  SPX (`intermarche_rejeu_es_<...>.jsonl`). Ces fichiers décrivent vos données FederGEX et ES :
  usage personnel, ne pas les publier.
* Le profil options d'une journée terminée (valeurs connues de chaque mesure par minute, montants
  des impulsions, cadence des mises à jour) est rangé dans `data/analytics/live/options/jours/`, par
  canal et par journée. Les journées suivantes s'y comparent, jamais les précédentes. Le direct et
  le rejeu des réponses archivées partagent ce dossier ; un profil déjà enregistré n'est remplacé que
  par un profil aux valeurs connues plus nombreuses. Les données synthétiques des tests ont leur
  propre dossier.
* `reports/resultats/` : résultats futurs d'un rejeu lancé avec `--resultats`, une ligne par
  observation et par horizon avec son contexte (`resultats_rejeu_<...>.jsonl`), leur synthèse
  (`synthese_rejeu_<...>.md`) et le tableau par période de la journée et par régime
  (`regimes_rejeu_<...>.csv`, séparateur « ; », virgule décimale). Description de l'échantillon,
  pas une validation (`docs/formulas/resultats_futurs_v1.md`). La table de fusion
  (`fusion_rejeu_<...>.csv`) y met une ligne par barre de la séance : conditions de tous les
  moteurs, événements, résultats par horizon à part (`docs/formulas/fusion_v1.md`). Elle contient
  des valeurs dérivées de FederGEX : usage personnel, ne pas la publier.
* `reports/confluences/` : jugement des confluences gelées (`fluxes confluences evaluer`), rapport
  `evaluation_<AAAA-MM-JJ>.md` et tableur `.csv`, une ligne par comparaison. Vos candidates
  (`research/private/confluences.yaml`) et leur registre scellé et chaîné
  (`research/private/confluences_gelees.jsonl`) restent sur votre PC, hors Git ; le registre ne se
  modifie qu'en ajout, par `fluxes confluences geler` (`docs/formulas/confluences_v1.md`).
* `reports/validation/` : contrôles des moteurs options sur les réponses FederGEX archivées
  (`fluxes valider options`) : rapport détaillé `options_<jour|tout>.txt`, un contrôle par ligne
  (`..._controles.csv`), les trous de la séance (`..._trous.csv`) et les changements de régime
  confirmés (`..._regimes.csv`), séparateur « ; ». Une nouvelle vérification du même jour remplace
  ces fichiers. La commande lit les profils de journée sans jamais les modifier. Ces fichiers
  décrivent vos données FederGEX : usage personnel, ne pas les publier
  (`docs/formulas/validation_options_v1.md`). Les mesures de l'inter-marchés sur vos
  enregistrements (`fluxes valider intermarche`) y écrivent `intermarche_<jour|tout>.txt`,
  `..._controles.csv`, `..._minutes.csv` (basis, zone ES du spot, statut, minute par minute) et
  `..._decalages.csv` (dispersion du basis par décalage essayé), en lecture seule
  (`docs/formulas/cross_market_v1.md` §9).

## Journal d'audit chaîné

Chaque entrée contient l'empreinte de la précédente (`GENESIS` au départ) : toute modification
a posteriori est détectée (`verify_chain`). Types : démarrage/arrêt, instantané de configuration,
version de modèle, scénario, rejet, évaluation de risque, résultat en mode ombre, qualité, note.
Un journal dont la chaîne est cassée n'est pas rouvert en écriture.

## Journaux techniques (`logs/`, ignorés par Git)

JSON Lines (`fluxes.jsonl`, rotation 50 Mio x 20) avec horodatage ns. Tout passe par le masquage :
secrets chargés, motifs `Authorization`/`api_key`/`token`/`password`, paramètres d'URL sensibles,
forme des clés FederGEX (`fgx_...`). Option `-v` pour les afficher aussi à l'écran.

## Secrets

* Uniquement par variables d'environnement, chargées depuis `.env` (ignoré par Git) sur votre PC.
* `.env.example` ne contient aucune valeur (vérifié par un test).
* Dans une session cloud, la clé FederGEX est un secret réseau injecté par le proxy : le processus
  ne la détient jamais.
* Tests de propreté du dépôt (dépôt public) : fichiers sensibles ignorés, aucune forme de secret ni
  fichier de données parmi les fichiers committables.
