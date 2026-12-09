# research/ - fiches de recherche FLUXES

Ce dossier accueille les **configurations de recherche versionnées** (cahier des charges,
chapitres 6, 7 et 12). Sept fiches v1 sont écrites depuis le 2026-12-09 : **aucune n'est validée**,
et aucun résultat n'est encore jugé.

## Configurations A à F (`research/specs/<identifiant>/v<N>.yaml`)

| Fiche | Idée | Contrôle à battre |
|---|---|---|
| A | retournement après une cassure qui échoue, dans une zone gamma de SPX projetée sur ES | D1 |
| B | cassure tenue confirmée par l'initiative agressive, spot SPX sous son zéro gamma | E |
| C | expansion directionnelle de la volatilité, GEX (intérêt ouvert) négatif | aucun |
| D1 | le retournement de A, order flow seul | aucun |
| D2 | déséquilibres empilés confirmés par l'initiative agressive ou le carnet | aucun |
| E | la cassure de B sans options | D2 |
| F | B dans un marché directionnel, hors de la zone du plus grand niveau gamma positif | B |

Chaque fiche contient : identifiant, version, hypothèse, entrées, données requises, paramètres
(barre, fenêtre, empreinte des moteurs), horizons jugés, règles d'entrée, d'invalidation et de
sortie, jeu de test, jeu de validation, résultats et limites connues. Chacune est jugée sur les
séances qui suivent sa date d'écriture, et seulement sur leur nombre fixé dans la fiche ; elle doit
battre le reste de la séance, son contexte retiré et son contrôle. Méthode :
`docs/formulas/configurations_v1.md`.

1. Après chaque séance enregistrée, lancez `uv run fluxes orderflow rejouer --resultats`.
2. `uv run fluxes configurations lister` vérifie les fiches et l'empreinte des moteurs.
3. `uv run fluxes configurations evaluer` écrit le rapport, les positions virtuelles et le journal
   des occurrences dans `reports/configurations/` (hors Git).

Tant que les séances jugées manquent, le verdict reste EN ATTENTE ; un verdict
SUPÉRIEURE HORS ÉCHANTILLON n'autorise encore rien : il ouvre le mode shadow, puis seulement
1 MES avec un risque d'au plus celui de votre politique de risque.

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

## Règles

* Une fiche publiée n'est jamais modifiée : toute évolution crée une nouvelle version, qui doit
  être identifiable et reproductible (empreinte de la configuration et des données utilisées).
* Les résultats historiques ne sont jamais écrasés.
* Un déclencheur n'est jamais modifié après observation du résultat.
* Aucune adaptation automatique des règles en mode réel.
* Les résultats chiffrés (`research/results/`) et les notes personnelles (`research/private/`)
  restent sur votre PC : ils sont exclus de Git, car ils sont calculés sur vos données FederGEX et
  Rithmic, qui ne doivent pas être redistribuées.
