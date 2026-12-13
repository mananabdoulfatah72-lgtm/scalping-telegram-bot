# Découverte v1 (`decouverte_v1`) : recherche de nouvelles confluences

Statut : **étape 1 codée et testée sur données synthétiques** (`tests/unit/test_discovery.py`), jamais
encore exécutée sur vos séances. Conventions `PROVISIONAL` (`config/decouverte.yaml`), fixées avant toute
exécution et jamais ajustées sur les résultats.

Commande : `fluxes decouverte explorer [--tables F ...] [--empreinte X] [--diagnostic]`.

Tant que les séances ne suffisent pas (17 pour explorer, 26 pour valider), `fluxes laboratoire` décrit ce
que les séances enregistrées disent déjà, sans rien valider (`laboratoire_v1.md`).

Le moteur cherche dans vos tables de fusion des règles que personne ne lui a données. Il les juge sur des
séances qu'il n'a jamais vues, puis les confie au protocole des confluences gelées, qui les juge une seconde
fois sur les séances APRÈS leur gel. Les configurations A à F restent les hypothèses de référence :
elles ne sont ni modifiées ni remplacées, et la découverte ne les lit pas. Aucune sortie n'est un signal,
aucune ne dit « rentable », et FLUXES ne passe aucun ordre.

## 1. Audit de l'existant

### 1.1 Composants réutilisés tels quels

| Composant | Où | Ce que la découverte en fait |
|---|---|---|
| Table de fusion point-in-time | `intelligence/fusion.py`, `fusion_v1.md` | Une ligne par barre de séance régulière. Chaque ligne porte les conditions connues à la clôture de la barre plus le délai de grâce, puis les résultats futurs. Ce sont les observations. |
| Résultats futurs après coûts | `resultats_futurs_v1.md`, `config/costs.yaml` | Pour chaque horizon : le net d'un contrat acheté ou vendu, après commission et glissement, et les excursions. Ce sont les cibles. |
| Empreinte des moteurs | `cli._parameters_fingerprint` | Une seule empreinte par exécution : les tables produites avec d'autres paramètres ne se mélangent jamais. |
| Protocole des confluences | `validation/confluences.py`, `confluences_v1.md` | Il fixe ce que valent présent, absent et inconnu. La validation réutilise tel quel le même test : bootstrap par journées, groupes ABSENTE et SANS, Holm. |
| Gel scellé et registre | `fluxes confluences geler` | Le test prospectif. Une candidate VALIDEE est gelée par la commande existante, sans traitement à part. |
| Lecture des tables | `cli._read_fusion_rows` | Chaque barre ne compte qu'une fois ; une table en double est refusée. |
| Hachage canonique | `core/canonical.py` | Il fournit les sceaux de la bibliothèque. |

### 1.2 Données réellement disponibles (familles)

| Famille | Ce qui devient un littéral | Source |
|---|---|---|
| temps | `periode` | horloge de la séance |
| volatilité et régime | `volatilite`, `tendance_volatilite`, `directionnalite`, `volume` ; événements `volatilite/*` | moteur 4.6 sur le flux ES |
| structure | `structure`, `regime_structure` ; événements `structure/*` | moteur 4.5 sur le flux ES |
| order flow | événements `orderflow/GENRE/SENS` de qualité OK | moteur 4.4 sur le flux ES (passerelle de données) |
| options | `options_fraicheur`, `options_spot_zero_gamma`, `options_niveaux_majeurs`, `options_gex_vol`, `options_gex_oi`, `options_dex`, `options_vanna`, `options_charm`, `options_variation_gex_vol_5min` | moteurs 4.1 à 4.3 sur les instantanés FederGEX réels |
| intermarché | `intermarche_correspondance`, `intermarche_es_zero_gamma`, `intermarche_es_majeur_positif`, `intermarche_es_majeur_negatif` | moteur 4.7 |

* **Aucune donnée FederGEX n'est inventée ni estimée.** La découverte ne lit que les états que les moteurs
  options ont tirés d'instantanés réels.
* **Un état INDETERMINE ou INDISPONIBLE n'est jamais un littéral.** Pour les littéraux de sa dimension, la
  barre est alors inconnue : ni présente ni absente.
* **Les événements options sont exclus** : on ne sait pas quelles barres FederGEX a couvertes (`fusion_v1`
  §6).

### 1.3 Lacunes

| Lacune | Conséquence | Remède |
|---|---|---|
| Peu de séances enregistrées | Avec les conventions actuelles, la validation demande au moins **26 séances** : 15 d'exploration, 1 d'embargo, 10 de validation. Une exploration est écrite à partir de 17 séances. Le diagnostic montre des règles à partir de 9. | Enregistrer chaque séance. Le moteur dit lui-même ce qui manque. |
| L'ordre des extrêmes dans un horizon est inconnu | On ne peut pas étudier objectif contre invalidation (qui est touché d'abord). Seules les excursions médianes sont données. | Étape 3 : la trajectoire des prix après l'entrée, depuis l'archive brute. |
| Une ligne ne porte que l'état de sa propre barre | Pas d'état décalé (il y a 5 ou 15 min) ni de transition. Le multi-unités de temps se limite aux horizons. | Étape 2 : littéraux décalés et transitions, lus sur les lignes précédentes de la même séance (point-in-time). |
| Les conditions sont catégorielles | Pas de variables numériques pour le regroupement en régimes ni pour les arbres. | Étape 3 : exporter les mesures numériques des moteurs dans la table de fusion. |
| Coûts : hypothèse à calibrer | Le glissement par côté est fixe (`ASSUMPTION_TO_CALIBRATE`). | Étape 2 : rejouer la validation avec un tick de glissement en plus (sensibilité). |
| Comparaison avec A à F non branchée | La référence actuelle est le marché (toutes les barres, même sens, même horizon). | Étape 2 : chaque fiche A à F mesurée sur les mêmes séances de validation. |

### 1.4 Dépendances

`numpy` passe dans les dépendances principales. La recherche se fait par produits de matrices, séance par
séance. Ni scikit-learn ni statsmodels : rien en v1 n'en a besoin (§8).

## 2. Architecture

```
reports/resultats/fusion_rejeu_*.csv          (rejeu commun : point-in-time, après coûts)
        │  cli._read_fusion_rows               (une barre une fois)
        ▼
discovery/dataset.py   build()                 littéraux VRAI / FAUX / INCONNU ; cibles nettes ; empreintes
        │  split_days()                        exploration (anciennes) | embargo | validation (récentes)
        ▼
discovery/search.py    search()                EXPLORATION SEULEMENT : règles de 1 ou 2 littéraux
        ▼
discovery/library.py   validate()              VALIDATION SEULEMENT : confluences.evaluate, Holm
        ├── research/private/decouverte/bibliotheque.jsonl     (ajout seul, chaîné, sur votre PC)
        ├── research/private/decouverte/a_geler_<exécution>.yaml (VALIDEE seulement)
        │        └── fluxes confluences geler  →  TEST : les séances APRÈS le gel, puis le mode ombre
        └── reports/decouverte/decouverte_<exécution>.md         (rapport, discovery/render.py)
```

`research/private/` et `reports/` sont exclus de Git : ni les résultats ni des valeurs dérivées de FederGEX ne
quittent votre PC.

## 3. Observations

* **Lignes.** Les barres de la racine étudiée (`instrument`, ES), dans l'ordre du temps. Chaque jour, on
  garde le contrat le plus présent (`one_contract`, comme les confluences). Une seule empreinte des moteurs
  et une seule hypothèse de coûts : sinon, refus motivé. On ne garde que les barres de qualité OK
  (`ok_bars_only`).
* **Littéraux.** Chaque valeur connue d'une dimension (`dimension = valeur`), et chaque événement du flux
  ES (`source/GENRE/SENS`). Les tests de présence, d'absence et d'inconnu sont exactement ceux d'une
  confluence gelée (`row_view`, `StateCondition.test`, `EventCondition.test`). Un événement n'est absent
  que si son moteur tournait, si les données qu'il exige étaient complètes sur la barre, et si aucun
  événement semblable n'a été vu sur des données dégradées.
* **Cibles, tenues à part.** Pour chaque horizon : le net d'achat et le net de vente après coûts, et les
  excursions favorable et défavorable en ticks. Construire les littéraux ne lit jamais une colonne future.
  Le test le vérifie : mélanger les résultats entre les barres ne change pas une seule case des littéraux.
* **Traçabilité.** Une empreinte des données (`donnees`), calculée sur chaque ligne retenue : identifiants,
  conditions, événements, résultats et coûts.
* **Position jugée (2026-12-12).** Les résultats sont ceux de la position traitée, `position: MES` dans
  `config/decouverte.yaml`, et non ceux de l'ES de la table. Le net de chaque barre est recalculé à partir
  de son mouvement en ticks : commission et glissement de `config/costs.yaml` pour cette racine, stop de
  risque de la politique de risque, coûts compris, et sortie à l'horizon ou au stop. Une seule hypothèse de
  coûts d'origine est admise dans les tables, et les grilles de cotation doivent être identiques ; sinon la
  commande refuse. Le texte des coûts est écrit dans le rapport et dans l'empreinte. Le fichier à geler
  porte `position: MES` : depuis le protocole confluences_v2 (2026-12-13), `confluences evaluer` juge de
  même, avec la position, ses coûts et son stop figés au gel (`confluences_v2.md`).

## 4. Découpage chronologique

Les séances sont triées. Les plus anciennes (`exploration_share`) forment l'**exploration** ; viennent
ensuite `embargo_days` séances écartées, puis la **validation**, qui regroupe les plus récentes.
L'embargo limite le lien entre la dernière séance explorée et la première validée. Le **test** n'est
jamais dans ce découpage : il se fait sur les séances APRÈS le gel d'une candidate. Trop peu de séances :

* d'exploration : rien n'est cherché, sauf `--diagnostic`, qui n'écrit rien et ne valide rien ;
* de validation : les règles restent `EXPLORATOIRE`.

Même en diagnostic, la recherche ne lit que le bloc d'exploration : les séances de validation ne sont
jamais vues.

## 5. Recherche (exploration seulement)

Toute règle d'un ou de deux littéraux est examinée, pour chaque sens et chaque horizon. Deux littéraux d'un
même groupe ne sont jamais combinés : deux valeurs d'une même dimension, ou deux sens d'un même événement.
Un littéral n'est utilisable que s'il est VRAI sur au moins `min_present` barres et `min_present_days`
séances d'exploration. Ce filtre ne lit aucun résultat.

Pour une règle, avec Y le net après coûts de son sens à son horizon :

* PRESENTE : tous ses littéraux VRAIS. ABSENTE : tous connus, pas tous VRAIS. SANS x (règle de deux
  littéraux) : x FAUX et l'autre VRAI. Ce dernier groupe dit si x apporte quelque chose.
* différence = moyenne(Y | PRESENTE) − moyenne(Y | ABSENTE), en dollars par barre et par contrat ;
* l'erreur type est groupée par séance (méthode delta sur des rapports de sommes, facteur G/(G−1)) : les
  barres d'une même séance ne sont pas indépendantes. Elle n'est jamais plus petite que l'erreur classique
  de deux moyennes, √(s²_PRESENTE / n_PRESENTE + s²_ABSENTE / n_ABSENTE). Avec peu de séances, l'erreur
  groupée peut tomber près de zéro par hasard : quand les moyennes de deux séances se ressemblent, elle
  ne voit plus la dispersion des barres. On garde la plus grande des deux (conseil d'Angrist et Pischke).
  Ce plancher a été ajouté après une exécution réelle à 6 séances : des littéraux connus sur 2 séances
  seulement y recevaient des scores de plusieurs centaines ;
* score = différence / erreur type × 1,96 / t975(C − 1), où C est le nombre de **séances comparées**
  (séances qui ont des barres PRESENTE et des barres ABSENTE) et t975 le quantile à 97,5 % de la loi de
  Student. Le facteur ramène le score à l'échelle d'une loi normale au point 95 % : un score de 2 dit la
  même chose quel que soit le nombre de séances. Le facteur vaut 0,15 pour C = 2, 0,71 pour 5, 0,76 pour
  6 et 0,96 au-delà de 30. Sous deux séances comparées, il n'y a pas de score : la différence se confond
  alors avec l'écart entre séances ;
* **Le score ne fait que classer.** Ce n'est jamais une valeur p : on a comparé autant d'hypothèses qu'en
  compte le rapport (« hypothèses comparées »). La méthode du score (`SCORE_METHOD`) fait partie de
  l'identité d'une exécution : une exécution calculée autrement est une autre exécution.

Une règle n'est retenue que si :

* chaque groupe est assez grand : `min_present`, `min_present_days`, `min_compared` ;
* sa moyenne après coûts est **positive** : faire mieux que son absence tout en perdant de l'argent n'est
  pas une hypothèse de trade ;
* elle dépasse ABSENTE et chaque groupe SANS.

On garde les `max_candidates` meilleurs scores. Une règle est écartée si elle partage plus de
`max_overlap` de ses barres (indice de Jaccard) avec une règle déjà gardée du même sens, quel que soit
l'horizon : la même découverte deux fois n'en fait pas deux. Chaque règle gardée est décrite, sans test,
par :

* les excursions médianes ;
* sa moyenne à chaque horizon ;
* sa moyenne dans chaque contexte de `periode`, `volatilite`, `directionnalite`, `regime_structure` et
  `options_gex_vol`.

Un contexte qui compte vraiment se teste comme règle de deux littéraux, et la recherche les examine déjà
toutes.

## 6. Validation (séances jamais vues)

Les règles gardées sont jugées par `confluences.evaluate`, sans aucune modification, sur les seules séances
de validation :

* chacune est gelée fictivement la veille de la validation, au dernier jour d'embargo ;
* son horizon fixe ses séances de validation, au moins `min_validation_days` ;
* le test est un bootstrap par journées contre ABSENTE et contre chaque groupe SANS. La valeur p retenue
  est la plus grande des comparaisons ;
* Holm corrige sur toutes les règles jugées de l'exécution.

Statut d'une candidate :

* **VALIDEE** : supérieure hors échantillon après Holm, **et** moyenne nette après coûts positive sur la
  validation ;
* **REJETEE** : non supérieure, ou supérieure mais pas positive après coûts ;
* **ECHANTILLON_INSUFFISANT** : trop peu de barres dans un groupe ;
* **EXPLORATOIRE** : non jugée, faute de séances de validation.

Une exécution est déterminée par les données, les conventions et la formule, sans horloge. Les mêmes
tables donnent donc la même exécution, les mêmes tirages et le même verdict : on ne peut pas relancer pour
obtenir un autre tirage.

## 7. Bibliothèque, gel et test

* **Bibliothèque** : `research/private/decouverte/bibliotheque.jsonl`. On ne fait qu'y ajouter des lignes.
  Chaque ligne porte le sceau de la précédente (`precedent`, `sceau`).
* **Ligne d'exécution** : formule, conventions complètes, empreinte des moteurs, coûts, empreinte des
  données, tables, les trois blocs de séances, et les nombres de littéraux, d'hypothèses comparées,
  jugeables, meilleures et envoyées.
* **Ligne de candidate** : règle, familles, statistiques d'exploration, profils par horizon et par
  contexte, puis validation complète : verdict, raisons, comparaisons, p, p de Holm, famille.
* Une ligne modifiée ou retirée est signalée, et plus rien n'est ajouté tant que la chaîne est rompue.
  Une exécution déjà présente n'est jamais ajoutée deux fois.
* Le rapport donne le total cumulé des candidates et des validées. Chaque exécution ajoute des hypothèses,
  et ce total les rend visibles.
* **Gel** : le fichier `a_geler_<exécution>.yaml` ne contient que les candidates VALIDEE. Il est au format
  de `fluxes confluences geler`, avec `jours_evaluation = prospective_days`. Le gel reprend toutes ses
  vérifications : vocabulaire, identifiant unique, sceau, chaîne du registre. Holm s'applique ensuite sur
  tout le registre.
* **Test** : les séances APRÈS le gel seulement, lues par `fluxes confluences evaluer`, puis le mode ombre.
  Ce n'est qu'ensuite, si tout tient, qu'un essai manuel à 1 MES est envisageable, avec un risque d'au
  plus 250 $.

## 8. Méthodes envisagées : utilité et faisabilité avec nos données

| Méthode | Utilité | Faisable maintenant ? | Décision |
|---|---|---|---|
| Recherche exhaustive de règles (profondeur ≤ 2) | Transparente ; chaque hypothèse est comptée ; même langage que les confluences gelées. | Oui : quelques centaines de littéraux, produits de matrices. | **Étape 1, faite.** |
| Analyse des interactions | Dit si A ET B valent plus que A seul ou B seul. | Oui : ce sont les groupes SANS. | **Étape 1, faite.** |
| Analyse par horizon | Horizon de détention. | Oui : les 9 horizons de la table. | **Étape 1, faite** (recherche et profil). |
| Analyse par régime | Contexte où une règle vaut ou se perd. | Oui, sous forme de règles régime ET condition, plus un profil descriptif. | **Étape 1, faite.** |
| Règles de profondeur 3 | Plus de finesse. | Non : environ 100 fois plus d'hypothèses, sans la puissance pour les juger. | Refusé en v1. |
| Littéraux décalés et transitions | Multi-unités de temps, séquences. | Oui, depuis les lignes précédentes de la séance. | Étape 2. |
| Comparaison avec A à F, sensibilité aux coûts | Mission 7 ; réalisme de l'exécution. | Oui. | Étape 2. |
| Arbres de décision peu profonds | Générateur de règles sur des variables numériques. | Non : avec des variables catégorielles, ils reviennent à la recherche exhaustive, et ils sont instables sur peu de séances. | Étape 3, après l'export numérique. |
| Regroupement en régimes | Régimes non nommés. | Non : il faut des variables numériques et beaucoup de séances. | Étape 3. |
| Sélection de variables (lasso, information mutuelle) | Tri préalable. | Le filtre de support et le score le font déjà ; peu de gain à quelques centaines de littéraux. | Étape 3, si le nombre de littéraux explose. L'information mutuelle est décrite par le laboratoire (`laboratoire_v1.md` §6). |
| Description exploratoire (event studies, régimes, placebo, walk-forward, ridge ES / ES + SPX / ES + SPX + SPY) | Ce que les séances déjà enregistrées disent, avant la recherche validée. | Oui, marquée EXPLORATOIRE - NON VALIDÉ. | **Fait : `fluxes laboratoire`** (`laboratoire_v1.md`). |
| Modèles non linéaires (boosting) | Détecter s'il existe une structure prévisible quelconque. | Non avant environ 60 séances, avec une validation glissante purgée. Jamais comme signal. | Étape 4. |

## 9. Exigences et mise en œuvre

| Exigence | Mise en œuvre | Preuve |
|---|---|---|
| Aucune fuite de données futures | Les littéraux sont lus à la clôture de la barre (point-in-time) ; aucune colonne future n'entre dans un littéral. L'exploration ne lit jamais la validation, ni la validation l'exploration. | `test_the_literals_read_only_what_the_bar_knew_at_its_close`, `test_the_exploration_never_reads_the_sessions_of_validation` |
| Aucune donnée FederGEX inventée | Seuls les états des moteurs options sont lus ; INDETERMINE et INDISPONIBLE ne sont jamais des littéraux ; les événements options sont exclus. | `test_unknown_values_degraded_events_and_options_events_are_never_literals` |
| Pas de surapprentissage présenté comme un avantage | Le score ne fait que classer ; le nombre d'hypothèses comparées est affiché ; Holm s'applique en validation ; le test se fait après le gel ; le bruit n'est pas validé. | `test_noise_is_never_validated` |
| Exploration, validation et test séparés | Découpage chronologique avec embargo ; test sur les séances après le gel. | `test_the_sessions_are_split_in_time_order_and_never_mixed` |
| Commissions, glissement, exécution | Nets après coûts de la table ; moyenne positive exigée ; une seule hypothèse de coûts par exécution. | `test_better_than_its_absence_but_losing_after_costs_is_rejected` |
| Analyse par régime et par horizon | Règles régime ET condition ; profils par horizon et par contexte. | `test_the_contexts_say_where_a_rule_gave_what_without_testing` |
| Traçabilité complète | Exécution déterminée par les données et les conventions ; bibliothèque chaînée ; conventions et empreintes enregistrées. | `test_the_library_is_append_only_and_chained` |
| Aucune exécution d'ordres | Le module ne fait que lire des tables et écrire des fichiers sur votre PC. | aucun appel réseau ni courtier dans `fluxes/discovery` |

## 10. Limites

* Validée ne veut pas dire rentable. Une candidate VALIDEE est seulement admise au test prospectif.
* Le glissement est une hypothèse fixe ; vos exécutions manuelles réelles peuvent coûter plus.
* La découverte ne voit que ce que les moteurs mettent dans la table de fusion. Une idée qui demande une
  autre mesure exige d'abord cette mesure dans un moteur.
* Les séances d'un mois de marché se ressemblent : une règle validée en décembre et en janvier peut
  disparaître au trimestre suivant. C'est pour cela qu'existent le test après gel puis le mode ombre.

## 11. Feuille de route

| Étape | Contenu | État |
|---|---|---|
| 1 | Observations, découpage, recherche de profondeur 2, validation, bibliothèque, gel, commande, tests | **terminée** (données synthétiques) ; non exécutée sur vos séances |
| 2 | Littéraux décalés et transitions ; fiches A à F et marché sur les mêmes séances de validation ; sensibilité au glissement | non commencée |
| 3 | Trajectoire après l'entrée (objectif contre invalidation) ; export numérique ; arbres peu profonds ; régimes non supervisés | non commencée |
| 4 | Détecteur global (boosting, validation glissante purgée), seulement après environ 60 séances | non commencée |
