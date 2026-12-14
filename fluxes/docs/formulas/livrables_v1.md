# Livrables 5, 6 et 7 v1 : configurations A à F chiffrées, régimes, moteur de contradictions mesuré

Commande : `uv run fluxes recherche livrables [--tables FICHIER ...] [--sans-seance AAAA-MM-JJ ...]
[--sans-fichier]`

**Statut : recherche en lecture seule.** La commande lit les fiches de configuration
(`research/specs/<ID>/v1.yaml`), la configuration et les tables de fusion des rejeux. Elle n'écrit ni une
fiche, ni une confluence gelée, ni le registre, ni un jugement, ni la configuration. Les confluences gelées
le 2026-12-13 restent jugées par `uv run fluxes confluences evaluer` seulement, et les fiches par
`uv run fluxes configurations evaluer` seulement. Aucun ordre n'est jamais envoyé.

Code : `src/fluxes/discovery/deliverables.py` (calculs, purs) et `src/fluxes/discovery/deliverable_render.py`
(rapports). Elle réutilise sans les modifier :

* le moteur des configurations (`fluxes.configurations`) : occurrences, étapes, prise de position ;
* les régimes de `regimes_confluences_v1` : dérive de la séance, bootstrap par séance, test par séance ;
* le moteur de contradictions (`fluxes.contradictions`) : `market_checks` et les règles de
  `config/contradictions.yaml` ;
* la correction de Holm du protocole (`fluxes.validation.confluences`).

Tests : `tests/unit/test_deliverables.py`.

## 1. Sorties

Dans `reports/recherche/<date_heure>/` (un nouveau dossier à chaque fois) :

* `L5_configurations.md` : chaque fiche, avec :
  * son texte ;
  * son entonnoir (occurrences par étape et raisons principales, par sens) ;
  * ses mesures à tous les horizons ;
  * la distribution des positions ;
  * les résultats par séance et par régime ;
  * la sensibilité ;
  * son niveau et ce qui lui manque ;
  * puis une synthèse aux horizons jugés et les limites ;
* `L5_cellules.csv` : une ligne par fiche, politique de sens, horizon et variante ;
* `L5_positions.csv` : chaque position prise (variante de base, horizons jugés), heure de New York ;
* `L6_regimes.md` :
  * les régimes classables, leur nature, leur répartition et leur persistance ;
  * l'ES seul dans chaque valeur de régime ;
* `L6_cellules.csv`, `L6_repartition.csv` ;
* `L7_contradictions.md` :
  * la couverture de chaque règle de marché ;
  * les affirmations des trois règles qui ont un sens, par partie (archives, fenêtre, après) ;
  * les règles sans sens ;
  * la valeur du blocage ;
* `L7_cellules.csv` ;
* `provenance.json` : il contient :
  * la commande et la formule ;
  * les fiches et leurs sceaux ;
  * les séances laissées de côté et les jours lus ;
  * le nombre de barres ;
  * le nombre de tests de chaque livrable et le jour d'écriture des tests du livrable 7.

`--sans-fichier` affiche la console sans écrire de dossier. Une date de `--sans-seance` postérieure au
2026-12-13 est refusée : une séance de la fenêtre ne peut pas être écartée après coup.

## 2. Données et nature des variables

* **Tables de fusion** des rejeux (`reports/resultats/fusion_rejeu_*.csv`), lues comme par les autres
  commandes de recherche. Une barre n'est comptée qu'une fois, et un seul contrat est retenu par
  instrument et par jour.
* **Résultats :** ceux d'une position réelle simulée sur les prix des transactions (mouvement après la
  barre, horizon, stop de risque), après coûts. Rien n'est inventé : une barre sans résultat complet à
  l'horizon n'entre nulle part.
* **Positions du livrable 5 :** celles de la fiche, soit 1 MES, coûts de `config/costs.yaml`, stop de
  risque à 250 $ coûts compris, soit 197 ticks. Le résultat d'1 ES avec la même sortie est donné à
  côté, comme échelle seulement : au-delà de 250 $ il sort de la politique de risque.
* **Positions des livrables 6 et 7 :** une position MES ACHAT ou VENTE sur chaque barre ES de la séance
  régulière, de qualité OK, au prix de la découverte (`config/decouverte.yaml`).
* **Nature des variables :**
  * Les régimes sont des variables **CALCULÉES** :
    * la dérive de la séance, sur les barres ES closes et connues ;
    * la période, sur l'heure de la barre ;
    * les états des moteurs structure (4.5) et volatilité (4.6), sur les barres ES ;
    * les états options (4.1 à 4.3), sur les valeurs SPX/SPY reçues.
  * Les niveaux SPX projetés sur l'ES (4.7) sont une **APPROXIMATION**.
  * Les règles de contradiction lisent des événements order flow **CALCULÉS** à partir du flux ES de la
    passerelle : côté agresseur fourni par la plateforme, carnet par niveaux de prix (MBP). Ce ne sont
    pas des messages ordre par ordre.
  * Aucune de ces variables n'est une donnée brute. Voir le registre des variables de
    `uv run fluxes audit donnees`.

## 3. Livrable 5 : configurations A à F chiffrées

### 3.1 Positions

Chaque fiche v1 est appliquée par le moteur des configurations, sur les barres de son contrat de signal
écrites avec son empreinte, comme le fait `configurations evaluer` :

* une occurrence **DECLENCHEE** (contexte, confirmations et invalidations remplis) sur une barre de
  qualité OK ouvre une position ;
* l'entrée se fait 5 s après que la barre est connue, pour la durée de l'horizon ;
* il n'y a qu'**une position à la fois** par fiche, politique de sens et horizon : un signal pendant une
  position ouverte n'est pas pris (il compte dans les signaux bruts, pas dans les positions).

Les positions que le moteur de contradictions bloquerait sont comptées. Elles sont aussi montrées à part
(« non bloquées » et « bloquées »), et le livrable 7 mesure la valeur du blocage.

### 3.2 Cellules

* **Politiques de sens, mesurées séparément :**
  * ACHAT seule ;
  * VENTE seule ;
  * ACHAT et VENTE, quand la fiche a les deux blocs.
  
  Une fiche à un seul sens n'a que sa politique.
* **Horizons :** tous ceux de `config/horizons.yaml` sont mesurés dans la variante de base. Seuls les
  horizons **jugés**, écrits dans la fiche avant tout résultat, reçoivent :
  * les variantes ;
  * un test ;
  * un niveau.
  
  Les autres horizons sont décrits.
* **Variantes (sensibilité) :**
  * base ;
  * glissement 0 tick ;
  * glissement 2 ticks par côté ;
  * sans stop de risque ;
  * 1 ES au risque de la politique (stop ES à 250 $ coûts compris, soit 17 ticks).
* **Mesures :**
  * signaux bruts et positions prises ;
  * séances ;
  * achats et ventes ;
  * net moyen et total après coûts, en MES et en 1 ES à la même sortie ;
  * coûts par position ;
  * taux de réussite ;
  * profit factor ;
  * pire creux ;
  * pire série de pertes ;
  * stops touchés ;
  * MFE et MAE moyens (ticks) ;
  * quantiles 0, 10, 25, 50, 75, 90 et 100 % ;
  * gain et perte moyens ;
  * écart à la référence ;
  * par séance (positions, total, gagnantes) ;
  * par régime de dérive ;
  * part de la meilleure séance et net sans elle ;
  * bloquées et non bloquées.
* **Référence :** le net moyen de toutes les barres éligibles de la même séance, dans le même sens, au
  même horizon, sur les barres que lit la fiche. C'est ce que donnerait une entrée au hasard ce jour-là.

### 3.3 Tests

Ils ne portent que sur les horizons jugés, dans la variante de base, quand la cellule a au moins 10
positions sur au moins 2 séances (minimums descriptifs de `config/decouverte.yaml`).

Deux affirmations sont testées, toutes deux unilatérales :

1. le net moyen est supérieur à 0 ;
2. le net moyen est supérieur à la référence.

Chaque affirmation est testée de deux façons :

* bootstrap des séances du protocole (même règle de décalage) ;
* test exact par séance sur les signes des totaux de séance. Il est exact jusqu'à 16 séances ; au-delà,
  ce sont des tirages à graine fixe.

La p retenue est la plus grande des quatre. La correction de Holm est faite sur toutes les cellules
testées de toutes les fiches.

### 3.4 Niveaux (règle fixée avant toute donnée)

* **NIVEAU 2 - prometteuse :** à l'horizon jugé, toutes les conditions suivantes :
  * au moins `min_trades` positions (30) et `min_trade_days` séances avec une position (8),
    `config/configurations.yaml` ;
  * net moyen après coûts > 0 ;
  * écart à la référence > 0 ;
  * profit factor > 1 ;
  * net > 0 sans la meilleure séance ;
  * positive sur plus de la moitié des séances ;
  * p avant correction ≤ α (0,05).
* **NIVEAU 1 - exploratoire :** net > 0 et écart à la référence > 0, mais au moins une autre condition
  manque. Le rapport dit laquelle.
* **AUCUN AVANTAGE OBSERVÉ :** net ≤ 0 ou pas mieux que la référence.
* **AUCUNE POSITION.**
* **NIVEAU 3 - validée hors échantillon :** jamais ici. C'est le rôle de `configurations evaluer`, sur
  les séances postérieures à l'écriture de chaque fiche, avec sa propre procédure.

Séances nécessaires : quand les positions ou les séances manquent, le rapport projette au rythme observé
le nombre de séances à ajouter.

### 3.5 Audit et amélioration des fiches

L'entonnoir dit où se perdent les occurrences : hors contexte, contexte inconnu, invalidée, non
confirmée, données inconnues, deux sens à la fois. Le livrable compare aussi :

* les politiques de sens ;
* les horizons ;
* les variantes.

**Une amélioration n'est jamais appliquée par la commande.** Une autre politique, un autre horizon ou un
autre seuil est une piste décrite. Elle ne devient une fiche que si elle est écrite et datée dans une
nouvelle version (`v2.yaml`), et elle n'est jugée que sur les séances postérieures à cette écriture. Une
fiche v1 n'est jamais modifiée après observation.

## 4. Livrable 6 : régimes

* **Dimensions étudiées :**
  * la dérive de la séance (`regime_derive`, définie dans `regimes_confluences_v1`) ;
  * les dimensions de régime déclarées dans `config/decouverte.yaml` (`descriptive.regimes`) qui sont
    présentes dans les tables. Une dimension déclarée mais absente est nommée, jamais inventée.
* **Valeurs inconnues :** une valeur inconnue ou non évaluable (et la dérive INDÉTERMINÉE avant 30
  mouvements) n'est jamais classée. Elle est comptée à part.
* **Répartition :**
  * barres et séances de chaque valeur ;
  * part parmi les barres connues ;
  * croisement avec la dérive (BAISSIER, LATÉRAL, HAUSSIER, inconnue).
* **Persistance :**
  * changements de valeur par séance, entre barres connues consécutives ;
  * longueur moyenne d'un passage dans une valeur.
* **ES seul dans chaque valeur :** pour chaque valeur connue, chaque sens et chaque horizon descriptif
  (5 min, 15 min, 1 h), le net par barre des barres dans la valeur est comparé à celui des barres des
  mêmes séances où la dimension est connue avec une autre valeur. Les tests sont les deux de
  `regimes_confluences_v1` (bootstrap et test par séance), la p retenue est la plus grande, et la
  correction de Holm porte sur toutes les cellules testées.
* **Minimums descriptifs :** 10 barres dans la valeur, sur 2 séances, et 10 barres comparées.
* **Statuts possibles :**
  * ÉCHANTILLON INSUFFISANT ;
  * non significative ;
  * p ≤ α avant correction seulement ;
  * p ≤ α après correction (exploratoire).

  **Rien n'est validé ici** : aucune séance n'a été réservée avant ces tests. Les régimes des quatre
  confluences gelées sont dans `uv run fluxes recherche regimes`.

## 5. Livrable 7 : moteur de contradictions mesuré

* **Couverture :** pour chacune des six règles de marché (`market_checks`, sur chaque barre étudiée) :
  * barres PRÉSENTE, ABSENTE et NON ÉVALUABLE ;
  * séances où elle est présente ;
  * sens contredit (lecture haussière ou baissière) ;
  * raisons principales d'absence, telles que le moteur les écrit. Le moteur (inchangé) compte ABSENTE
    une règle de données dont la barre n'a aucune donnée options (« aucune donnée options sur la barre »)
    ou dont la correspondance SPX vers ES n'est pas mesurée (`intermarche_correspondance = NON_MESURE`).
    Une telle absence ne dit rien de la règle : ces raisons sont aussi données en console, pour les trois
    règles sans sens ;
  * raisons principales de non-évaluation.
* **Règles avec un sens** (DELTA_SANS_PROGRESSION, ABSORPTION_PUIS_POURSUITE, PRESSION_SANS_REACTION).
  L'affirmation, écrite le 2026-12-13 avant les séances qui la jugent, est la suivante : une position
  dans le sens contredit fait mieux, par barre et dans les mêmes séances, là où la règle est ABSENTE que
  là où elle est PRÉSENTE contre ce sens. Elle est testée pour chaque sens contredit et chaque horizon
  descriptif. L'amplitude moyenne du mouvement (ticks, présente puis absente) est décrite à côté.
* **Règles sans sens** (OPTIONS_PERIMEES, CORRESPONDANCE_REJETEE, GAMMA_POSITIF_EXPANSION) : elles sont
  décrites dans les deux sens, aucune direction n'est affirmée.
* **Valeur du blocage :** les positions des fiches telles qu'écrites (leur politique, leur premier
  horizon jugé, variante de base) sont réparties en non bloquées et bloquées. L'affirmation est que les
  non bloquées font mieux. Le rapport donne aussi le détail par verdict et par règle de contradiction
  majeure.
* **Parties (jamais choisies après coup) :**
  * **archives** (séances jusqu'au 2026-12-13) : minimums descriptifs, p avant et après correction,
    exploratoire ;
  * **fenêtre** (les 20 premières séances après le 2026-12-13, `default_evaluation_days`) : minimums du
    protocole (30 barres présentes, 8 séances, 30 barres comparées). Les cellules restent EN ATTENTE
    (n/20 séances) jusqu'à la fenêtre complète. Elles sont ensuite jugées une fois : VALIDÉE PAR
    L'ÉTUDE si la p corrigée est ≤ 0,05, sinon NON SUPÉRIEURE ou ÉCHANTILLON INSUFFISANT ;
  * **après** la fenêtre : décrites.
* **Famille fixée d'avance, par partie :** 3 règles × 2 sens × 3 horizons + 1 blocage = **19 tests**. Une
  p manquante compte pour 1 dans la correction de Holm. Avec k séances comparées, le test par séance ne
  descend pas sous 1/2^k. La première validation demande donc au moins ceil(log2(19 / 0,05)) = **9
  séances** où les deux groupes ont des barres.

## 6. Ce qui ne change pas (et comment c'est vérifié)

* Fiches v1, confluences gelées, registre, empreinte des moteurs (a5ac2a3f0e0be6e8), configuration et
  protocole sont inchangés. Le test de la commande compare les fiches avant et après et refuse une
  séance écartée postérieure au gel.
* Graines fixées, aucun parallélisme : un seul cœur.

## 7. Limites

* Avec 5 séances complètes d'archives, aucune fiche ne peut atteindre le NIVEAU 2, qui exige 8 séances
  avec une position. Le test par séance ne descend pas sous 1/32, et la correction sur plusieurs fiches
  rend le seuil encore plus bas. Les chiffres d'archives sont exploratoires. Les fiches A à F ont été
  écrites le 2026-12-09, après avoir vu les séances précédentes : sur ces séances, leurs chiffres sont
  optimistes par construction.
* Une position à la fois par cellule : les signaux qui se chevauchent ne sont pas des positions
  indépendantes, et les positions d'une même séance ne le sont pas non plus. C'est pourquoi les tests
  portent sur les séances.
* La référence et les régimes sont décrits par barre ; un régime rare ou une règle rarement présente
  reste ÉCHANTILLON INSUFFISANT. Une absence de significativité ne prouve pas une absence d'effet.
* Le blocage mélange des fiches et des horizons différents. Il mesure le moteur tel qu'il est branché sur
  les fiches v1, pas une règle isolée.
* Résultats simulés sur les prix des transactions avec un glissement supposé (sensibilité de 0 à 2
  ticks). Ce ne sont pas des exécutions réelles.

## 8. Reproduction

Les mêmes tables et les mêmes fiches donnent les mêmes nombres. Durée : de quelques secondes à quelques
minutes selon le nombre de séances, sur un seul cœur.
