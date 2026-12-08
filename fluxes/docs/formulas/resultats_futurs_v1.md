# Résultats futurs par horizon v1 : méthode, formules, limites

**Statut : NON VALIDÉ STATISTIQUEMENT.** Ce calcul décrit ce qui a suivi chaque observation dans
vos enregistrements. C'est une description de l'échantillon, jamais une validation : aucune moyenne
de la synthèse n'est un avantage démontré. Une configuration n'est retenue qu'après des tests hors
échantillon sur plusieurs semaines (phase 6), puis le mode ombre.

- Code : `src/fluxes/multi_horizon/outcomes.py` (identifiant de formule `resultats_futurs_v1`,
  cité par chaque résultat) ; rendu : `src/fluxes/multi_horizon/render.py` ; statistiques :
  `src/fluxes/validation/metrics.py`. Fonctions pures : aucune lecture de l'horloge.
- Paramètres : `config/horizons.yaml` (statut PROVISIONAL : horizons, temps de réaction, type
  d'ordre), `config/costs.yaml` (modèle de coûts de référence), `config/instruments.yaml` (valeur du
  tick).
- Commande : `uv run fluxes orderflow rejouer --resultats` (avec `--resume` pour un bilan court,
  `--enregistrement <suivi>` pour un seul suivi). Les barres, l'analyse order flow v1, la
  structure de marché v1 et la volatilité v1 sont celles du rejeu habituel ; `--resultats` ajoute la
  mesure.
- Sorties (usage personnel, ne pas publier) :
  - `reports/resultats/resultats_rejeu_<…>.jsonl` : une ligne par observation et par horizon ;
  - `reports/resultats/synthese_rejeu_<…>.md` : la synthèse par groupe d'observations et par horizon ;
  - `reports/resultats/regimes_rejeu_<…>.csv` : les mêmes résultats découpés par condition de
    l'observation (période de la journée, régimes), pour un tableur (section 9) ;
  - section « Résultats futurs par horizon » à la fin du bilan du rejeu.
- Isolation : une erreur interne arrête les résultats futurs seuls, une fois, en le disant ; les
  barres, les analyses et leurs fichiers continuent.
- Rien ne déclenche quoi que ce soit : FLUXES ne passe, ne modifie ni n'annule aucun ordre.

## 1. Correspondance avec le cahier des charges

| Exigence du cahier | Où | Section |
|---|---|---|
| Plusieurs horizons de détention, sans décider à l'avance lequel est supérieur (5) | chaque observation est mesurée sur tous les horizons, avec les mêmes coûts | 2, 6 |
| Trois familles : scalping, intraday, day trading (5.1 à 5.3) | familles A, B et C de `config/horizons.yaml` | 2 |
| Coûts de transaction et glissement (5.1, 5.4) | résultat net de chaque position | 6 |
| Déclencheur précis dont le potentiel demande plus de temps (5.2) ; continuation intraday ou simple mouvement de quelques minutes (5.3) | le même déclencheur, côte à côte sur les horizons courts et longs | 9 |
| Pas de position overnight (5.3) | aucun résultat ne dépasse la fin de la séance régulière | 4 |
| Espérance nette, profit factor, taux de réussite, gains et pertes moyens, MAE, MFE, nombre d'opportunités, frais et slippage (5.4) | synthèse | 5, 9 |
| Performance par régime et par session (5.4) ; résultats par session et par régime (10) ; ne pas supposer qu'une configuration fonctionne de la même façon dans tous les régimes (4.6) | contexte de chaque observation, résultats par condition | 2, 9 |
| Bases cohérentes, jamais deux hypothèses de frais différentes comparées (5.4) | une hypothèse de coûts par instrument et par synthèse | 6 |
| Replay : ordre chronologique, aucun biais d'anticipation, aucune information future, données manquantes explicites, frais et slippage, sessions, résultats reproductibles (9) | | 7, 8 |

## 2. Observations

Une observation est un moment où FLUXES savait quelque chose. Deux sources :

1. **La référence** : la clôture de chaque barre de la séance régulière. Elle ne porte aucune
   information ; elle dit ce qui suit un moment quelconque de la séance. Un événement ne présente un
   intérêt que s'il fait mieux que la référence sur le même horizon, avec les mêmes coûts.
2. **Les événements des moteurs** : order flow v1 (zones de déséquilibres empilés, absorption
   potentielle, retraits et reconstitutions de liquidité, suivis), structure de marché v1
   (sommets, creux, BOS, MSS, cassures et leur suivi, sorties de consolidation, consolidations,
   expansions, régimes) et volatilité v1 (changements de régime, expansion directionnelle, volumes
   inhabituels, résumés de période). Les annonces de niveaux (genre `NIVEAU`) ne sont pas des faits
   de marché : elles ne sont pas observées. Ce que la fin du flux clôt (suivis devenus
   indéterminés, période résumée « fin du flux avant la fin de la période ») ne dit rien du marché,
   seulement que l'enregistrement s'est arrêté : ce n'est pas observé non plus.

**Contexte** : chaque observation porte les conditions connues à la fin de sa barre (celle sur
laquelle repose l'événement, jamais une barre antérieure ou postérieure) : période de la journée,
régimes de volatilité, de tendance de la volatilité, de directionnalité et de volume (volatilité v1,
`docs/formulas/volatility_v1.md` §11), structure et régime de la structure de marché v1. Une
condition inconnue vaut INDETERMINE.

**Moment où l'information est connue** : la fin de la barre sur laquelle repose l'observation, plus
le délai de clôture des barres (2 s par défaut), c'est-à-dire le moment où le suivi en direct
l'aurait affichée. Seules les observations connues pendant la séance régulière (09:30 à 16:00
New York, calendrier de `config/sessions.yaml`) sont suivies.

**Groupes** de la synthèse : instrument (ES, MES), source, genre, sens, qualité des données.

- Le sens vient de l'événement : `HAUSSE` ou `BAISSE` (structure), `ACHAT` ou `VENTE` (agresseurs
  d'une zone de déséquilibres empilés), `BID` ou `ASK` (côté du carnet d'une absorption potentielle,
  d'un retrait ou d'une reconstitution). Il n'indique pas le sens d'une position : la synthèse donne
  l'achat et la vente pour chaque groupe, sans supposer une continuation ni un retournement.
- Un événement trouvé sur des données dégradées forme un groupe à part (« sur données dégradées »).
  La référence n'est pas séparée par qualité : la clôture d'une barre ne porte aucune information.

## 3. Entrée

- Temps de réaction : `reaction_seconds` (5 s), le temps de lire et d'agir à la main.
- **Entrée** : la première transaction dont l'heure source est au moins égale au moment connu plus
  le temps de réaction ; prix d'entrée : le prix de cette transaction.
- Le glissement n'est pas dans le prix : il est retiré dans les coûts (section 6).
- Entrée après la fin de la séance régulière : statut `HORS_SEANCE`, aucune valeur.
- Aucune transaction avant la fin de la séance : statut `INCOMPLET`, avec la raison.

## 4. Sortie

- **Horizon fixe** h (30 s à 2 h) : la dernière transaction strictement avant l'heure de la
  transaction d'entrée plus h.
- **Fin de séance** (famille C) : la dernière transaction strictement avant la fin de la séance
  régulière (16:00 New York).
- Un horizon fixe dont la fin dépasse la fin de la séance régulière ne donne aucun résultat
  (`HORS_SEANCE`, « l'horizon de … dépasse la fin de la séance régulière ») : aucune position ne
  passe la clôture, aucune n'est raccourcie en silence.

## 5. Mouvement et excursions

Prix en ticks (0,25 point pour ES et MES).

- **Mouvement** = prix de sortie - prix d'entrée, du point de vue d'un achat.
- **Plus haut atteint** = plus haut prix traité de l'entrée à la sortie (comprises) - prix d'entrée
  (positif ou nul).
- **Plus bas atteint** = prix d'entrée - plus bas prix traité sur la même fenêtre (positif ou nul).
- Pour un achat, le plus haut atteint est l'excursion favorable maximale (MFE) et le plus bas
  l'excursion défavorable maximale (MAE) ; pour une vente, c'est l'inverse.

Ce sont des prix de transactions, pas des prix bid ou ask : un ordre stop placé à ce prix aurait pu
être exécuté plus loin.

## 6. Coûts

Pour un contrat, avec le modèle de référence de `config/costs.yaml` :

```
net d'un achat = (mouvement - 2 x glissement) x valeur du tick - commission aller-retour
net d'une vente = (-mouvement - 2 x glissement) x valeur du tick - commission aller-retour
```

arrondis au cent. Glissement : nombre de ticks par côté du modèle pour le type d'ordre de
`config/horizons.yaml` (1 tick pour un ordre au marché). Avec les valeurs actuelles (commissions à
confirmer sur un relevé de votre compte) :

| Instrument | Valeur du tick | Commission aller-retour | Mouvement nul | Mouvement de +4 ticks : achat / vente |
|---|---|---|---|---|
| ES | 12,50 $ | 3,98 $ | -28,98 $ dans les deux sens | +21,02 $ / -78,98 $ |
| MES | 1,25 $ | 1,02 $ | -3,52 $ dans les deux sens | +1,48 $ / -8,52 $ |

Un mouvement nul coûte donc 28,98 $ sur ES : il faut un mouvement moyen d'environ 2,3 ticks dans le
sens de la position (2 ticks de glissement plus la commission, 3,98 / 12,50 = 0,32 tick) pour couvrir
les coûts.

- Le même modèle sert à tous les horizons et à tous les groupes. Chaque résultat porte son
  hypothèse (modèle, commission, glissement, valeur du tick, type d'ordre, réaction).
- Une synthèse refuse deux hypothèses de coûts différentes pour un même instrument (erreur, aucun
  résultat mélangé) ; ES et MES forment des lignes distinctes, nommées dès que les deux sont présents.

## 7. Données manquantes

La fenêtre de l'entrée à la sortie doit être couverte par des barres order flow contiguës et
complètes. Sinon, aucune valeur n'est donnée, seulement la première raison trouvée
(statut `INCOMPLET`) :

| Raison | Sens |
|---|---|
| trou de données entre X et Y | aucune barre entre deux barres enregistrées (flux interrompu) |
| barre de X incomplète (…) | messages perdus, barre partielle, transactions arrivées après la clôture de la barre, etc. |
| aucune barre après X | l'enregistrement s'arrête avant la fin de la fenêtre |
| aucune barre avant X | l'enregistrement commence après le début de la fenêtre |
| aucune barre enregistrée ce jour-là | |
| aucune transaction entre X et la fin de la séance régulière | |

Rien n'est interpolé, prolongé ni remplacé par une valeur simulée. Les jours fériés et les séances
écourtées ne sont pas connus du calendrier : un horizon qui passerait par une clôture anticipée
trouve « aucune barre après … » et ne donne aucun résultat.

## 8. Ordre du temps et absence d'anticipation

- Les observations viennent des mêmes moteurs que le suivi en direct, nourris dans l'ordre des
  messages enregistrés : un moteur ne voit jamais une donnée postérieure à sa barre.
- Les résultats utilisent les transactions qui suivent l'observation : c'est l'objet de la mesure.
  Ils ne sont calculés qu'une fois la journée de l'observation terminée (première barre d'une
  journée suivante, ou fin du rejeu), et ne retournent jamais vers les moteurs.
- Journée de négociation : celle du calendrier CME (18:00 à 17:00 New York) ; seules les
  transactions de la séance régulière sont gardées pour les résultats.
- Les transactions sont triées par heure source ; deux transactions de même heure gardent leur ordre
  d'arrivée.
- Reproductible : la même archive avec la même configuration donne les mêmes résultats.

## 9. Synthèse

Pour chaque horizon, une ligne par groupe d'observations (la référence d'abord) :

- complets / total : nombre de résultats calculés sur le nombre d'observations (le nombre
  d'opportunités) ;
- mouvement moyen en ticks ± erreur type, médiane, part des hausses et des baisses ;
- achat et vente : résultat net moyen d'un contrat pris à chaque observation dans ce sens
  (espérance nette), puis la part des positions gagnantes, le gain moyen et la perte moyenne, et le
  profit factor (gains / pertes ; « sans perte » quand il n'est pas défini, jamais infini) ;
- plus haut et plus bas moyens atteints (section 5) ;
- les résultats non calculés, comptés par raison.

Lecture : comparez une ligne à la référence du même horizon. Un même déclencheur lu sur les horizons
courts et longs montre si son effet tient quelques secondes, plusieurs minutes ou la séance (5.2,
5.3).

**Par condition** (`regimes_rejeu_<…>.csv`) : pour chaque groupe et chaque horizon, une ligne
`toutes` / `toutes` (le groupe entier, comme la synthèse), puis une ligne par condition rencontrée
(`periode` = OUVERTURE, `volatilite` = FORTE, …), avec les mêmes colonnes : complets, total,
mouvement moyen, erreur type, médiane, parts de hausses et de baisses, achat et vente (net moyen,
part gagnante, gain et perte moyens, profit factor), plus haut et plus bas moyens. Séparateur « ; »,
virgule décimale, UTF-8 avec marque d'ordre (accents lisibles dans un tableur français). Les lignes
d'une même condition se répartissent le groupe entier : leurs totaux s'additionnent. Comparez une
condition à la référence de la même condition (la séance entière ne bouge pas comme l'ouverture).

Précautions, rappelées en tête de la synthèse :

- Échantillon de développement (in-sample) : ce qui y paraît bon peut ne pas se reproduire.
- Observations qui se chevauchent : une barre par minute suivie sur 2 h donne 120 fenêtres qui se
  recouvrent ; elles ne sont pas indépendantes et l'erreur type est alors optimiste.
- Comparaisons multiples : avec des dizaines de groupes et 9 horizons, certaines lignes paraîtront
  bonnes par hasard ; le découpage par condition multiplie encore les lignes et réduit chacune. Une
  ligne n'est qu'une piste à vérifier hors échantillon.
- Drawdown et plus longue série de pertes : calculés par `validation/metrics.py`, mais ils n'ont de
  sens que pour des positions prises l'une après l'autre (configurations à une position à la fois,
  chapitre 6) ; ils ne figurent pas dans cette synthèse.

## 10. Limites de la v1

- Sorties à durée fixe seulement : pas encore d'objectif ni de stop. Les sorties sur objectif ou
  stop, et donc la durée moyenne des positions, viendront avec les configurations (chapitre 6).
- Glissement fixe (1 tick par côté) et commissions relevées sur les pages officielles : à confirmer
  sur vos relevés et à calibrer en mode ombre.
- Résultats par régime et par période de la journée : disponibles (section 9), mais les régimes de
  volatilité restent INDETERMINE tant que la référence des séances précédentes est insuffisante
  (environ 4 à 7 séances enregistrées) ; la stabilité semaine après semaine demande plusieurs
  semaines d'enregistrements (phase 6).
- Contexte options FederGEX pas encore joint (4.1 à 4.3, 4.7).
- Les événements observés sont ceux des moteurs v1, non validés, avec leurs paramètres de départ.

## 11. Une ligne du fichier détaillé

| Champ | Contenu |
|---|---|
| `type`, `formule`, `validation` | `resultat`, `resultats_futurs_v1`, `NON VALIDÉ STATISTIQUEMENT` |
| `observation`, `source`, `genre`, `sens`, `symbole`, `qualite_observation` | l'observation (identifiant de l'événement, ou `<symbole>-<début de barre>Z-BARRE` pour la référence) |
| `connue_utc`, `connue_locale` | moment où l'information est connue |
| `famille`, `famille_libelle`, `horizon`, `horizon_s` | l'horizon (`horizon_s` vide pour la fin de séance) |
| `statut`, `raison` | `COMPLET`, `INCOMPLET` ou `HORS_SEANCE` ; la raison quand il n'y a pas de valeur |
| `entree_utc`, `prix_entree`, `sortie_utc`, `prix_sortie` | heures source et prix en points |
| `mouvement_ticks`, `plus_haut_ticks`, `plus_bas_ticks` | section 5 |
| `net_achat_usd`, `net_vente_usd` | section 6, en dollars, sous forme de texte décimal exact |
| `couts` | l'hypothèse de coûts : instrument, modèle, commission, glissement, valeur du tick, ordre, réaction, contrats |
| `contexte` | les conditions à la fin de la barre de l'observation : `periode`, `volatilite`, `tendance_volatilite`, `directionnalite`, `volume`, `structure`, `regime_structure` |
