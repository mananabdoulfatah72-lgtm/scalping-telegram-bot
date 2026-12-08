# research/ - fiches de recherche FLUXES

Ce dossier accueille les **configurations de recherche versionnées** (cahier des charges,
chapitre 12). Aucune configuration n'est encore écrite et aucun résultat n'existe.

## Confluences gelées (depuis le 2026-12-08)

`confluences_exemple.yaml` montre la forme d'une confluence candidate, une par famille A à F du
chapitre 6. Ce ne sont pas des hypothèses de FLUXES, et leurs identifiants sont refusés au gel.

1. Copiez-le vers `research/private/confluences.yaml`.
2. Remplacez les exemples par vos hypothèses, sous vos identifiants.
3. Lancez `uv run fluxes confluences geler`.
4. Après les séances suivantes et leur rejeu (`uv run fluxes orderflow rejouer --resultats`),
   lancez `uv run fluxes confluences evaluer`.

Le registre des confluences gelées (`research/private/confluences_gelees.jsonl`) est scellé et
chaîné : une confluence gelée ne se modifie ni ne se retire. Méthode :
`docs/formulas/confluences_v1.md`.

## Ce que contiendra chaque fiche (`research/specs/<identifiant>/v<N>.yaml`)

Identifiant unique, version, hypothèse, entrées, paramètres, données requises, horizon, règles
d'entrée, d'invalidation et de sortie, jeu de données de test, jeu de validation, résultats,
limites connues.

## Règles

* Une fiche publiée n'est jamais modifiée : toute évolution crée une nouvelle version, qui doit
  être identifiable et reproductible (empreinte de la configuration et des données utilisées).
* Les résultats historiques ne sont jamais écrasés.
* Un déclencheur n'est jamais modifié après observation du résultat.
* Aucune adaptation automatique des règles en mode réel.
* Les résultats chiffrés (`research/results/`) et les notes personnelles (`research/private/`)
  restent sur votre PC : ils sont exclus de Git, car ils sont calculés sur vos données FederGEX et
  Rithmic, qui ne doivent pas être redistribuées.
