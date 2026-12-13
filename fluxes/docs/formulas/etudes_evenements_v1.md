# Études d'événements v1 : placebos nombreux et corrections sur la famille (phase 3)

Commande : `uv run fluxes recherche evenements [--tables FICHIER ...] [--empreinte EMPREINTE]
[--tirages N] [--graine 20261213] [--sans-fichier]`

**Statut : EXPLORATOIRE - NON VALIDÉ.** Ces tests décrivent les séances enregistrées. Ils ne valident
aucune hypothèse : seules les séances APRÈS un gel la jugent (protocole `confluences_v2`). La commande ne
gèle rien. Elle n'écrit ni dans la bibliothèque, ni dans le registre des confluences gelées, ni dans les
moteurs ou leurs tables.

Code : `src/fluxes/discovery/event_stats.py` (calculs, purs) et `src/fluxes/discovery/event_render.py`
(rapports). Tests : `tests/unit/test_event_stats.py`.

## 1. Sorties

Dossier `reports/recherche/<date_heure>` (sur votre PC, exclu de Git). Deux rapports écrits dans la même
seconde ne s'écrasent pas : le second prend le suffixe `_2`.

| Fichier | Contenu |
|---|---|
| `3_etudes_evenements.md` | Rapport 3 de la directive : verdicts, hypothèses gelées (lecture seule), hypothèses au-delà du hasard, plus petits p, résultats négatifs, inévaluables, puissance, limites |
| `3_etudes_evenements.csv` | Une ligne par hypothèse, toutes les colonnes de la section 6 |
| `4_statistiques_placebo.md` | Rapport 4 : méthodes, calibration sous le hasard, barre du contrôle d'ensemble, résolution, graines |
| `4_placebo_tirages.csv` | Pour chaque tirage de chaque placebo : hypothèses au-dessus de leur 95e centile, plus fort z |
| `provenance.json` | Commande, tables, barres, jours, empreintes des moteurs et des données, coûts, horizons, paramètres, version du code |

## 2. Données lues

Les mêmes que le laboratoire (`laboratoire_v1.md` §2), sans rejeu :

* les tables de fusion de vos rejeux (`reports/resultats/fusion_rejeu_*.csv`), chaque barre une fois ;
* l'instrument étudié (ES), les barres de qualité OK et un seul contrat par jour ;
* le résultat de la position jugée (`position: MES`) : commission et glissement de `config/costs.yaml`, stop
  de risque de la politique de risque ;
* les conditions : états des moteurs, événements du flux ES, événements options SPX et SPY (connus absents
  seulement quand le contexte SPX est frais), configurations A à F lues par leur propre moteur ;
* les horizons des études d'événements (`descriptive.event_horizons` de `config/decouverte.yaml`) présents
  dans les tables.

Aucune valeur n'est inventée. Une condition INDETERMINEE ou inconnue rend la barre inconnue pour cette
seule hypothèse. Elle n'y est ni présente ni absente.

## 3. Hypothèses et statistique

Une hypothèse = une condition × un sens (ACHAT, VENTE) × un horizon. La famille compte toutes les
conditions du laboratoire : c'est parmi elles que les hypothèses gelées ont été choisies. Les paires et
triplets relèvent de la phase 4.

Pour l'hypothèse *k* (condition *c*, horizon *h*, sens *s*) :

* P = barres où *c* est VRAIE et le résultat à *h* complet ;
* A = barres où *c* est connue FAUSSE et le résultat complet (le témoin) ;
* y = net d'un contrat MES, coûts et stop compris, en dollars.

**Écart** : `T_k = moyenne(y sur P) - moyenne(y sur A)`. C'est exactement l'écart du laboratoire
(`Effect.difference`) ; un test le vérifie.

Les résultats sont aussi donnés seuls :

* net moyen, médiane, quartiles, part de gagnants ;
* les mêmes sur les signaux sans chevauchement (un à la fois par séance sur l'horizon) ;
* mouvement brut en ticks dans le sens ;
* MFE et MAE médianes en ticks ;
* stops atteints.

Un net positif ne fait jamais retenir une hypothèse.

## 4. Les deux placebos

Chaque tirage réarrange les résultats UNE fois pour TOUTES les hypothèses. Leurs dépendances (sens
opposés, horizons voisins, conditions corrélées) sont ainsi gardées, et les corrections de la section 5
lisent les mêmes tirages.

### 4.1 Décalage dans la séance

Pour chaque séance de *n* barres, un décalage *k* est tiré uniformément dans [⌊n/4⌋, ⌊3n/4⌋]. Une séance
de moins de 4 barres n'est pas décalée. La barre *i* prend le résultat (et son éligibilité) de la barre
`(i + k) mod n` de la même séance. Les conditions ne bougent pas.

Ce qui reste : les barres, les grappes d'événements, l'autocorrélation des résultats et la tendance de
chaque séance. Ce qui est rompu : l'alignement entre la condition et ce qui la suit.

C'est le placebo du laboratoire (`descriptive.py`, `shifted`), avec des milliers de tirages au lieu de 20.
Le décalage est compté en barres retenues : une barre de qualité autre que OK retirée raccourcit la
séance. Pour les horizons longs (2 h, fin de séance), un décalage peut chevaucher la fenêtre d'origine. Le
placebo garde alors une part du vrai lien, ce qui rend le test prudent.

`p_k = (1 + #{tirages b : T_k^b ≥ T_k - 1e-9}) / (1 + B)`, unilatéral : chaque sens est sa propre
hypothèse. *B* compte les tirages où l'écart est défini.

### 4.2 Séances permutées à la même heure

Chaque barre est repérée par sa seconde du jour, heure de New York. Pour une permutation π des séances,
la barre de la séance *d* à l'heure *t* prend le résultat de la barre de la séance π(d) à la même heure.
Si cette barre n'existe pas, la barre ne compte pas dans ce tirage.

* Jusqu'à 8 séances (40 320 permutations), toutes les permutations sont tirées, l'identité comprise.
  `p_k = #{π : T_k^π ≥ T_k} / D!` : c'est un test exact si les séances sont interchangeables.
* Au-delà, *B* permutations sont tirées au hasard avec la graine (graine, 2), et
  `p = (1 + #) / (1 + B)`.

Ce placebo garde ce que l'heure de la journée explique seule. Une hypothèse qui bat le décalage mais pas
ce placebo peut venir de l'heure, pas de la condition. Une condition définie par l'heure (`periode`)
donne le même écart, ou presque, dans toutes les permutations : son p vaut 1 ou presque. Sans aucune
dispersion, elle sort de la famille de ce placebo (ni q ni p d'ensemble à ce placebo) ; le rapport 4
dit combien.

## 5. Corrections sur la famille

**Famille testée** : les hypothèses avec au moins une barre P, au moins une barre A, au moins 2 séances qui
les portent, et un placebo (décalage) dispersé. Ces critères ne lisent que les conditions, jamais les
résultats alignés. Les autres sont INÉVALUABLES, avec leur motif. Une condition fixe sur toute une séance
(un état du jour) garde les mêmes barres sous le décalage : son placebo n'a aucune dispersion, elle est
INÉVALUABLE ici (« placebo sans dispersion ») et ne se jugerait qu'entre séances. L'écart-type du placebo
est calculé en deux passes : la formule E[x²] - E[x]² laisse un résidu d'arrondi qui passerait pour de la
dispersion.

**Benjamini-Hochberg** sur les *p* de la famille : q-value, part de fausses découvertes à 5 %. Pour le
placebo des séances permutées, la famille est celle des hypothèses testées qu'il fait varier
(section 4.2) ; ses q et ses p d'ensemble sont calculés sur elle.

**Max-T de Westfall et Young** (erreur sur la famille entière) :

1. Chaque statistique est standardisée par la moyenne μ_k et l'écart-type σ_k de son propre placebo,
   estimés sur les 1 000 premiers tirages (tous s'il y en a moins). Ces tirages restent aussi des tirages
   du placebo.
2. `M^b = max_k (T_k^b - μ_k) / σ_k` sur la famille, pour chaque tirage.
3. `p_ensemble_k = (1 + #{b : M^b ≥ z_k}) / (1 + B)`, avec `z_k = (T_k - μ_k) / σ_k`.

La standardisation empêche les hypothèses à placebo large (événements rares, en grappes) d'écraser les
autres. Le maximum garde la dépendance réelle entre les hypothèses : la correction est moins sévère que
Bonferroni quand elles sont corrélées, et exacte sur la famille.

**Calibration** :

* Pour chaque tirage, on compte les hypothèses au-dessus du 95e centile de leur propre placebo, estimé sur
  les 1 000 premiers tirages. Une hypothèse est au-dessus quand elle dépasse strictement la valeur que plus
  de 5 % des tirages atteignent.
* Ce compte est le nombre de « découvertes » que le hasard fabrique sur cette famille, dépendances
  comprises. Le même compte est fait sur les données.
* `p global = (1 + #{b : compte^b ≥ compte observé}) / (1 + B)`. Ce p répond à une seule question : la
  famille contient-elle plus de signaux que le hasard ? Il complète le max-T, il ne le remplace pas.

**Tirages par défaut** : `max(9 999, 20 × hypothèses - 1)`.

* Le plus petit p possible est 1/(B + 1).
* Benjamini-Hochberg ne peut retenir une hypothèse seule que si `1/(B + 1) ≤ 5 % / hypothèses`, soit
  `B ≥ 20 × hypothèses - 1`. Avec moins de tirages, seules des grappes d'hypothèses au plancher passent.
  Le rapport 4 le dit.
* Le max-T n'a pas cette limite.

Pour le placebo des séances permutées, toutes les permutations sont déjà là : seules plus de séances
l'affinent. Le rapport donne leur nombre.

**Avec 20 tirages** (l'ancien placebo du laboratoire), le plus petit p possible était 1/21 = 0,048 et le
95e centile du hasard tenait à un ou deux tirages. Il disait si la recherche entière faisait mieux que le
hasard. Il ne départageait pas les hypothèses.

## 6. Contrôles et colonnes par hypothèse

| Colonne | Définition |
|---|---|
| barres, indépendantes, séances | Comptes bruts ; un signal à la fois par séance sur l'horizon (le premier d'une séance pour la fin de séance) ; séances qui la portent |
| témoin | Barres A |
| net moyen [IC 95 %] | Bootstrap par séances : séances tirées avec remise, leurs barres ensemble, 1 999 tirages, graine (graine, 3), centiles 2,5 et 97,5 ; aucun intervalle sous 2 séances qui la portent |
| écart [IC 95 %] | Même bootstrap, P et A des mêmes séances tirées |
| même période | Écart calculé dans chaque période de la journée, pondéré par les barres de P (laboratoire) |
| séances meilleures | Séances où la moyenne de P dépasse celle de A, sur les séances qui ont les deux |
| sans une séance (min, max), signe stable | L'écart recalculé sans chaque séance ; stable si son signe ne change jamais |
| écart détectable | `(z(0,975) + z(0,8)) × écart-type(y sur P) / √indépendantes` = 2,80 × …, l'incertitude du témoin négligée |
| séances nécessaires | `⌈(2,80 × écart-type / |écart|)² / (indépendantes / séances)⌉` : pour détecter l'écart observé s'il était réel. Il est sans doute gonflé par la sélection (malédiction du gagnant) : le vrai besoin est plus grand |
| p, q, p ensemble, z | Décalage dans la séance (sections 4.1 et 5) |
| p, q, p ensemble même heure | Séances permutées (section 4.2) |

## 7. Verdicts

| Verdict | Règle |
|---|---|
| AU-DELÀ DU HASARD (contrôle d'ensemble) | p ensemble ≤ 5 % |
| AU-DELÀ DU HASARD (FDR 5 %) | sinon q ≤ 5 % |
| NON DISTINGUÉE DU HASARD | ni l'un ni l'autre |
| INÉVALUABLE | aucune barre avec un résultat complet ; aucun témoin ; une seule séance ; placebo sans dispersion |

Au-delà du hasard ne veut pas dire rentable. Le rapport 3 compte à part les hypothèses retenues :

* dont le net moyen après coûts est nul ou négatif ;
* qui ne battent pas le placebo de la même heure ;
* dont le signe change quand une séance est retirée.

Il compte aussi les hypothèses non retenues dont le net est positif.

## 8. Hypothèses gelées

Le registre (`research/private/confluences_gelees.jsonl`) est lu, vérifié par ses sceaux, et jamais écrit.
Chaque confluence gelée d'une seule condition est placée dans la famille : son écart, son p, son q, son p
ensemble et son verdict ici. Les séances qui l'ont fait choisir ne peuvent pas la confirmer. Seules les
séances après son gel la jugent (`uv run fluxes confluences evaluer`).

## 9. Reproduction

* (graine, 1) : décalages, tirés tous d'avance (tirages × séances) ;
* (graine, 2) : permutations au hasard, quand il en faut ;
* (graine, 3) : bootstrap.

Les tirages ne dépendent pas de leur découpage en lots de calcul (un test le vérifie). La commande écrite
dans les rapports redonne les mêmes nombres.

**Charge du processeur.** Les produits de matrices de numpy prennent tous les cœurs par défaut : des
minutes à pleine charge, comme un test de stress, peuvent éteindre un portable (batterie usée, chauffe).
La commande limite donc le calcul à un cœur (`--coeurs 1` par défaut, `--coeurs N` pour en prendre plus)
et dit où en est chaque placebo toutes les 30 s. Le nombre de cœurs ne change ni les tirages ni les
résultats : seulement la durée.

## 10. Exigences de la directive et preuves

| Exigence (section 3 de la directive) | Où |
|---|---|
| Event studies sur tous les horizons, acheteurs et vendeurs | Famille : conditions × 2 sens × horizons des études d'événements |
| Bootstrap par blocs de séances | IC du net et de l'écart |
| Permutations, placebos, documentés avec méthode et graine | Sections 4 et 9 ; `4_placebo_tirages.csv` |
| FDR et contrôle des tests multiples | Benjamini-Hochberg et max-T de Westfall et Young |
| Groupes témoins | Barres sans la condition ; même période ; séances permutées à la même heure |
| Stabilité | Une séance retirée ; séances meilleures |
| Comptes bruts et indépendants, séances, moyenne, médiane, gagnants, MFE/MAE, distribution, IC, p avant et après correction, brut et net, témoin | `3_etudes_evenements.csv` |
| Ne jamais présenter une hypothèse comme prometteuse parce que son rendement moyen est positif | Verdicts sur l'écart et les placebos ; section « Résultats négatifs » |
| Nombre de séances supplémentaires nécessaires | Colonne « séances nécessaires » et section « Puissance » |

## 11. Limites

* Peu de séances : intervalles grossiers ; le placebo de la même heure ne descend pas sous 1/D!.
* Sortie à l'horizon, ou au stop de risque dès que l'excursion défavorable de l'horizon l'atteint, même si
  le cours revient ensuite (ordre des extrêmes absent de la table de fusion : règle prudente du
  laboratoire). Le temps jusqu'au mouvement favorable n'est pas mesurable.
* Les événements options ne sont absents que si le contexte SPX de la barre est frais. SPY est supposé
  couvert alors (laboratoire).
* Les décalages de l'horizon « fin de séance » chevauchent toujours la fenêtre d'origine : test prudent.
* Les réactions et divergences des 14 dimensions (rapport 2) ne sont pas encore des conditions des tables
  de fusion : elles restent testées en ticks dans le rapport 2.
* Paires et triplets : phase 4.

## 12. Diagnostic du placebo à heure identique (`diagnostic_heure_v1`)

Sur six séances réelles, les données sont tombées sous toutes les permutations de ce placebo (p global
1,0000) : le hasard seul ne fait cela qu'environ une fois sur 720 quand les séances sont interchangeables.
`uv run fluxes recherche heure` (module `fluxes.discovery.hour_check`) le mesure sans rien changer au
placebo ni aux rapports 3 et 4 :

1. **Couverture** : barres de chaque séance et part de ses barres aux secondes de la journée présentes dans
   toutes les séances.
2. **Barres gardées** : pour chaque permutation tirée, part des barres qui gardent un résultat. Les données
   gardent toutes leurs barres ; une permutation en perd quand la séance d'arrivée n'a pas de barre à cette
   heure, et ses écarts sont alors plus dispersés.
3. **Le même placebo sur trois jeux de barres** (fonction `event_stats.run` inchangée, 999 tirages du
   décalage, dont seul le placebo à heure identique est lu) : toutes les barres (les nombres de la phase 3),
   les heures présentes dans toutes les séances (aucune permutation ne peut y perdre de barre), ces heures
   sans la séance la moins couverte.
4. **Par horizon** : part des hypothèses à p <= 5 % au placebo à heure identique (environ 5 % attendus du
   hasard seul, moins quand les tirages sont à égalité).

Règle de lecture, fixée avant toute donnée : données parmi les 5 % d'arrangements les plus calmes (p global
>= 0,95) sur toutes les barres mais plus sur les heures communes : la couverture explique le déficit et le
placebo se lit sur les heures communes ; toujours parmi les plus calmes : la couverture ne l'explique pas.
Sorties : `4bis_diagnostic_heure.md`, `4bis_diagnostic_heure.csv`, `provenance.json`.

`--sans-seance AAAA-MM-JJ` (répétable, comme pour `recherche interactions`) retire une séance AVANT tout
calcul : par exemple pour vérifier, une fois une séance partielle mise de côté, que le placebo se comporte
comme attendu sur toutes les barres des séances restantes. Une date absente des tables, mal écrite, ou qui
ne laisse aucune séance est refusée ; le rapport et `provenance.json` disent quelles séances ont été
laissées de côté.
