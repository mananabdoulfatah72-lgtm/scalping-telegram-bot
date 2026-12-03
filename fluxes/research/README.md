# research/ - fiches de recherche FLUXES

Ce dossier accueillera, à partir de la phase 5, les **configurations de recherche versionnées**
(cahier des charges, chapitre 12). Il est vide pour l'instant : aucune configuration n'a encore
été écrite, et aucun résultat n'existe.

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
