# Journal des versions FLUXES

Chaque étape est un commit distinct sur la branche `claude/quirky-newton-grn2rr`.

## 2026-12-15 - Régimes V2 : régimes de la fenêtre dans la console (affichage seulement)

Après la première séance de sa fenêtre, la console de `uv run fluxes recherche regimes-v2` ne montrait
que les régimes des séances de découverte ; ceux de la fenêtre n'étaient que dans le rapport (section
4.1). Elle donne maintenant, dès la première séance de la fenêtre :

- une ligne pour toute la fenêtre (`Fenêtre (n/40 séances, ES)`) : aux seuils 1,0 et 1,96, les barres
  et les séances de chaque régime, avec le minimum de séances d'un test (8) et d'une validation ;
- une ligne par séance de la fenêtre : ses barres de chaque régime aux deux seuils, indéterminé compris.

Affichage seulement (`regime_v2_render.py`) : le calcul (`regime_v2.py`, empreinte du code
`1a36588c605174a7`), le sceau de la définition `39aa116a5f8f8785`, les résultats, le rapport, les
tableaux, les confluences gelées et leur validation `confluences_v2` ne changent pas. Fiche de méthode
`docs/formulas/regimes_v2.md` (section 1). 2 tests de plus dans `tests/unit/test_regime_v2.py` (18 au
total, données synthétiques).

## 2026-12-14 - Étude des régimes V2 (regimes_v2), gelée avant sa propre fenêtre

Nouvelle étude, séparée et indépendante : `regimes_confluences_v1` (code, fiche, commande), le registre
des confluences gelées, leurs conditions, leur empreinte des moteurs, leur jugement par `confluences_v2`,
les fiches A à F et les fichiers de `config/` ne changent pas. Aucun ordre n'est envoyé.

- `fluxes.discovery.regime_v2` (calculs, purs) et `regime_v2_render` (rapport, tableaux, console),
  commande `uv run fluxes recherche regimes-v2 [--tables ...] [--sans-seance AAAA-MM-JJ] [--sans-fichier]`,
  en lecture seule. Fiche de méthode : `docs/formulas/regimes_v2.md`.
- Question : les confluences gelées au plus tard le 2026-12-13 et les fiches A à F (chacune à ses deux
  horizons jugés) ont-elles un avantage directionnel réel après coûts, dans quel régime de séance et dans
  quel sens ? ACHAT et VENTE séparés, chaque observation comparée à la référence de la même séance, du
  même régime, du même sens et au même horizon.
- Régime : celui de la V1 (t de Student de la dérive depuis l'ouverture, mouvements terminés avant la
  barre avec 30 s de marge), au seuil 1,0 qui décide et au seuil 1,96 décrit à côté, jamais choisi.
  Contrôle à chaque exécution qu'aucun régime n'utilise d'information future (recalcul à part sur le
  passé seul, écart minimal affiché).
- Répartition des régimes par séance et par demi-heure (New York et Paris) ; observations disponibles et
  insuffisances écrites en clair, avec les séances nécessaires au rythme observé.
- Mesures par cellule : fréquence (par séance, pour 100 barres du régime), séances indépendantes, net
  moyen, référence, écart, gagnants, trades un à la fois, profit factor, drawdown, part de la meilleure
  séance. Tests unilatéraux du net et de l'écart (bootstrap par séances et test exact par séance, p la
  plus grande) ; fenêtre des 40 premières séances à partir du 2026-12-14, regards à 20 et 40 séances,
  Holm à 0,025 à chaque regard sur la famille système × horizon × sens × régime ; règle de validation et
  de classement fixée d'avance ; séances de découverte exploratoires.
- Gel : définition scellée (`regime_v2.seal()`, épinglée par les tests) ; empreinte du code de calcul
  dans chaque rapport ; la V2 refuse de s'exécuter si la définition du régime de la V1 a changé.
- Tests : `tests/unit/test_regime_v2.py` (16, données synthétiques).

## 2026-12-14 - Affichage des livrables et de l'étude des régimes (après la première exécution réelle)

Affichage seulement : aucun calcul, aucun test statistique, aucune fiche, aucune confluence gelée, aucun
registre ni aucune empreinte ne change.

- `recherche regimes` : les totaux « Barres par régime » de la console comptaient aussi les barres des
  séances laissées de côté (`--sans-seance`), qui n'entrent dans aucune cellule. Ils les excluent
  désormais et les nomment à part (« laissée(s) de côté, hors totaux »). La console donne aussi la
  répartition au seuil de sensibilité 1,0, déclaré dans `regimes_confluences_v1` et décrit seulement.
- `recherche livrables`, livrable 7 : le moteur de contradictions (inchangé) compte « absente » une règle
  de données dont la barre n'a aucune donnée options, ou dont la correspondance SPX vers ES n'est pas
  mesurée. La couverture donne maintenant les raisons d'absence telles que le moteur les écrit (colonne
  du rapport ; console, pour les trois règles sans sens), pour qu'une absence faute de données ne soit
  jamais lue comme une règle vérifiée sur des données réelles.
- `recherche livrables`, livrable 5 : la console précise que le net est un net moyen par position et que
  la valeur entre parenthèses est le même trade sur 1 ES (même sortie), hors de la politique de risque
  au-delà de 250 $ ; l'en-tête nomme les séances laissées de côté.
- Tests : `test_deliverables.py` (10) et `test_regime_study.py` (22) complétés.

## 2026-12-14 - Livrables 5, 6 et 7 (fluxes recherche livrables)

- `fluxes.discovery.deliverables` (calculs, purs) et `deliverable_render` (rapports), commande
  `uv run fluxes recherche livrables [--tables ...] [--sans-seance AAAA-MM-JJ] [--sans-fichier]`, en
  lecture seule : fiches, confluences gelées, registre, empreinte, configuration et protocole inchangés.
- Livrable 5 : chaque fiche v1 (A à F) appliquée par le moteur des configurations, une position MES à la
  fois, par politique de sens (ACHAT seule, VENTE seule, les deux) et par horizon. Mesures : signaux bruts
  et positions, séances, net après coûts en MES et en 1 ES, taux de réussite, profit factor, pire creux,
  MFE/MAE, distribution, par séance, par régime, bloquées ou non. Sensibilité : glissement 0 et 2 ticks,
  sans stop, 1 ES au risque de la politique. Aux horizons jugés de la fiche : deux tests unilatéraux (net
  > 0, mieux que la référence de la même séance et du même sens), bootstrap et test par séance, Holm sur
  toutes les fiches, niveau par une règle fixée d'avance (2 prometteuse, 1 exploratoire ; le niveau 3
  reste à `configurations evaluer`), entonnoir des occurrences et séances nécessaires.
- Livrable 6 : dérive de la séance et dimensions de régime déclarées et présentes ; répartition,
  croisement avec la dérive, persistance ; ES seul dans chaque valeur contre les autres valeurs des mêmes
  séances, exploratoire, jamais validé ici.
- Livrable 7 : couverture des six règles de marché ; pour les trois règles qui ont un sens, la position
  dans le sens contredit fait-elle mieux là où la règle est absente ; valeur du blocage sur les positions
  des fiches telles qu'écrites. Tests écrits le 2026-12-13, jugés sur les 20 séances suivantes (famille
  fixée de 19, au moins 9 séances comparées pour une première validation) ; archives exploratoires.
- Sorties : `L5_configurations.md`, `L5_cellules.csv`, `L5_positions.csv`, `L6_regimes.md`,
  `L6_cellules.csv`, `L6_repartition.csv`, `L7_contradictions.md`, `L7_cellules.csv`, provenance.
- Tests : `tests/unit/test_deliverables.py` (9 tests). Fiche : `docs/formulas/livrables_v1.md`.

## 2026-12-14 - Régimes des confluences gelées, étude séparée (fluxes recherche regimes)

- `fluxes.discovery.regime_study` : pour chaque confluence du registre (lu, jamais écrit), la vente et
  l'achat dans chaque régime de la séance (haussier, baissier, latéral), puis sur toutes les barres classées
  le sens gelé (décrit), le sens opposé et le sens adapté au régime. Régime d'une barre : t de la dérive de
  l'ES depuis l'ouverture de la séance régulière, à partir des seuls mouvements à 1 minute terminés avant
  qu'elle soit connue ; indéterminé avant 30 mouvements.
- Mêmes groupes, mêmes minimums et même bootstrap que le protocole gelé, dans la cellule ; en plus un test
  exact par séance (combinaisons de signes), parce que le bootstrap seul rejette trop souvent avec peu de
  séances (mesuré : 126 jeux sur 4 000 au lieu de 25 au seuil de 0,625 % avec 8 séances). Holm sur les 32
  tests des quatre confluences.
- Séances de découverte décrites, jamais testées ; fenêtre du protocole testée une fois complète ; séances
  suivantes décrites. Mesures : barres et séances, net par barre, barres gagnantes, trades sans
  chevauchement, facteur de profit, pire creux, par séance et par période, part de la meilleure séance ;
  séances nécessaires quand l'échantillon manque. Classement par une règle fixée d'avance.
- Commande `uv run fluxes recherche regimes [--tables ...] [--sans-seance AAAA-MM-JJ] [--sans-fichier]` :
  `7_regimes_confluences.md`, `7_regimes_cellules.csv`, `7_regimes_barres.csv`, provenance. Une date de
  `--sans-seance` postérieure au gel est refusée.
- Confluences gelées, registre, empreinte, configuration et protocole inchangés.
- Tests : `tests/unit/test_regime_study.py` (22 tests). Fiche : `docs/formulas/regimes_confluences_v1.md`.

## 2026-12-13 - Phase 4 v2 : groupes de trades, référence de la même heure, --sans-seance, candidates au gel

- Groupes : les pistes qui prennent exactement les mêmes trades (même sens, même horizon, mêmes barres)
  forment un groupe ; le rapport 5 et la console montrent la première de chaque groupe et son nombre de
  variantes, `5_pistes.csv` les garde toutes.
- Par piste : net par trade sans sa meilleure séance ; net des AUTRES séances à 15 minutes près de l'heure
  de chaque trade (ce que l'heure seule a donné ailleurs) et l'écart ; pour une conjonction, le plus faible
  apport quand on retire une de ses conditions (le test du protocole gelé).
- `--sans-seance AAAA-MM-JJ` (répétable) pour `recherche interactions` et `recherche heure` : séance retirée
  avant tout calcul (une séance partielle, par exemple) ; date absente ou mal écrite refusée.
- `a_geler.yaml` : au plus cinq candidates choisies par une règle fixée d'avance (`interactions_v1`,
  section 12), contrôlées comme au gel et jamais une confluence déjà gelée ; rien n'est gelé
  automatiquement. Rapport 5 : nouvelle section 7 (candidates), sections suivantes renumérotées.
- Mêmes tirages, mêmes niveaux : les hypothèses, les placebos et les niveaux 1 et 2 ne changent pas.
- Tests : `tests/unit/test_interactions.py` (13 tests, dont la commande avec `--barres` et une séance
  retirée). Fiche : `docs/formulas/interactions_v1.md` (sections 1, 6, 10 à 12).

## 2026-12-13 - Phase 4 : interactions par deux et par trois, familles de sources A à H (fluxes recherche interactions)

- `fluxes.discovery.interactions` : conditions seules, paires et triplets choisis sur leur seul support
  (jamais sur leurs résultats), part égale par famille de sources A à H, deux paires pour un triplet ;
  testés avec les placebos de la phase 3 par blocs aux mêmes tirages, puis FDR et max-T sur la famille
  ENTIÈRE ; niveaux 1 (piste exploratoire) et 2 (prometteuse, à valider) aux règles fixées d'avance, apport
  de chaque conjonction sur sa meilleure partie ; niveau 3 réservé au protocole gelé. Mesures par piste :
  trades sans chevauchement, net MES et ES équivalent après coûts, gagnants, facteur de profit, pire creux,
  MFE et MAE, par séance et par période. Repère du hasard à côté des pistes.
- Valeur ajoutée par famille (rapport 6) : ridge hors séance sur les conditions de chaque famille, lue
  contre ES seul et contre toujours acheter ou toujours vendre.
- `--barres DOSSIER` : mesures order flow de la phase 2 en tiers HAUT et BAS calculés sur les seules barres
  antérieures.
- Mémoire bornée : seuls les triplets que le choix peut prendre sont gardés (même choix, testé).
- `event_stats` : champ `hour_z` ajouté (statistique réduite par le placebo de la même heure) ; résultats
  de la phase 3 inchangés.
- Commande `uv run fluxes recherche interactions` (un cœur par défaut) : `5_interactions.md`,
  `5_hypotheses.csv`, `5_pistes.csv`, `6_sources.md`, `6_sources.csv`, provenance.
- Tests : `tests/unit/test_interactions.py` (10 tests). Fiche : `docs/formulas/interactions_v1.md`.

## 2026-12-13 - Diagnostic du placebo à heure identique (fluxes recherche heure)

- `fluxes.discovery.hour_check` : couverture des séances, barres gardées par chaque permutation, le même
  placebo (inchangé) sur toutes les barres, sur les heures présentes dans toutes les séances et sans la
  séance la moins couverte ; part des p <= 5 % par horizon ; règle de lecture fixée d'avance.
- Commande `uv run fluxes recherche heure` (quelques secondes, un cœur par défaut) : rapport
  `4bis_diagnostic_heure.md`, CSV et provenance. Les rapports 3 et 4 et leurs nombres ne changent pas.
- Tests : `tests/unit/test_hour_check.py` (5 tests). Fiche : `docs/formulas/etudes_evenements_v1.md`, section 12.

## 2026-12-13 - Études d'événements : calcul sur un cœur, le PC reste frais

* `fluxes recherche evenements` limite les produits de matrices de numpy à un cœur du processeur
  (`--coeurs 1` par défaut ; `--coeurs N` pour en prendre plus). Avant, le calcul prenait tous les cœurs
  à pleine charge pendant des minutes et pouvait éteindre un portable (batterie usée, chauffe).
* Avancement de chaque placebo affiché toutes les 30 s.
* Même logique, mêmes tirages, mêmes résultats : seule la durée change. Nouvelle dépendance
  `threadpoolctl` (limite les cœurs de numpy pendant le calcul seulement).
* Tests : le calcul tourne bien sur un cœur ; résultats identiques avec ou sans l'avancement ;
  `--coeurs 0` refusé.

## 2026-12-13 - Études d'événements renforcées : placebos nombreux, FDR et max-T (phase 3, rapports 3 et 4)

* Nouvelle commande `fluxes recherche evenements [--tables ...] [--empreinte ...] [--tirages N]
  [--graine 20261213] [--sans-fichier]` (`docs/formulas/etudes_evenements_v1.md`). Elle lit les tables de
  fusion sans rejeu et teste chaque condition du laboratoire, dans les deux sens et à chaque horizon des
  études d'événements :
  * états des moteurs ;
  * événements du flux ES ;
  * événements options SPX et SPY ;
  * configurations A à F.
* Statistique : l'écart du laboratoire (net MES de ses barres moins net des barres où elle est connue
  absente).
* Deux placebos, chacun appliqué en une fois à toutes les hypothèses :
  * décalage des résultats dans la séance, par défaut 20 tirages par hypothèse et au moins 9 999, au lieu
    des 20 tirages de l'ancien placebo ;
  * séances permutées à la même heure, toutes les permutations jusqu'à 8 séances : test exact, qui garde
    ce que l'heure explique seule.
* Corrections sur la famille entière :
  * Benjamini-Hochberg ;
  * max-T de Westfall et Young (statistiques standardisées par leur placebo) ;
  * calibration : combien de « découvertes » le hasard fabrique par tirage, contre les données.
* Par hypothèse :
  * comptes bruts et sans chevauchement ;
  * net, médiane, quartiles, gagnants, brut en ticks, MFE et MAE ;
  * intervalles par séances rééchantillonnées ;
  * écart dans la même période ;
  * écart sans chaque séance ;
  * séances meilleures ;
  * puissance et séances nécessaires.
* Une condition fixe sur toute une séance ne bouge pas sous le décalage : INÉVALUABLE (« placebo sans
  dispersion »). Une hypothèse définie par l'heure ne bouge pas quand les séances sont permutées : elle
  sort de la famille de ce placebo, et le rapport 4 dit combien. L'écart-type des placebos est calculé en
  deux passes, sans résidu d'arrondi pris pour de la dispersion.
* La console signale une hypothèse retenue qui perd quand même après coûts, que l'heure seule peut
  expliquer, ou dont le signe change sans une séance.
* Les hypothèses gelées sont placées dans la famille, en lecture seule : le registre n'est jamais écrit.
* Rapports `3_etudes_evenements.md` et `4_statistiques_placebo.md`, tables
  `3_etudes_evenements.csv` et `4_placebo_tirages.csv`, `provenance.json`.
* Laboratoire : trois fonctions internes deviennent publiques, sans changement de calcul (`spaced_rows`,
  `same_period_difference`, `strata`).
* Tests :
  * l'écart égale celui du laboratoire ;
  * p, max-T et permutation des séances recalculés par force brute ;
  * les tirages ne dépendent pas des lots et se répètent avec la graine ;
  * le hasard seul ne retient rien ;
  * un effet planté est retenu sur la famille ;
  * un effet de l'heure seule ne survit pas à la permutation des séances ;
  * une condition fixe sur toute une séance est inévaluable ;
  * une hypothèse retenue qui perd quand même le dit ;
  * motifs d'inévaluabilité ;
  * séance retirée et bootstrap à la main ;
  * rapports, CSV, console ;
  * commande avec une hypothèse gelée lue sans être modifiée.

## 2026-12-13 - Recherche order flow : lecture des contrôles corrigée

* Un lien retenu dont le contrôle de l'heure seul ne tranche pas (q > 0,05) mais dont le contrôle heure +
  barre tient (q <= 0,05) était lu « disparaît une fois l'heure retirée ». Il est désormais lu « l'heure
  seule ne tranche pas ; tient une fois l'heure et la barre retirées : à confirmer ». Le contrôle heure +
  barre retire lui aussi l'heure ; pour une variable lente, le placebo du contrôle de l'heure seul est
  large, et retirer l'activité de la barre le resserre.
* La lecture signale un sens inversé entre le lien sans contrôle et le contrôle heure + barre.
* Le décompte de la console et du rapport sépare : tiennent à l'heure, tiennent à heure + barre, tiennent
  aux deux (« 5 aussi au-delà de leur barre » comptait ceux qui tiennent à heure + barre, qu'ils tiennent
  ou non à l'heure).
* Test : chaque lecture et le décompte, sur des liens construits à la main.

## 2026-12-13 - Recherche order flow : contrôles de l'heure et de la barre, reprise sans rejeu (phase 3)

* Chaque lien avec le futur du rapport 2 est testé deux fois de plus, avec la même statistique, le même
  bootstrap par séances et le même placebo :
  * **heure** : variable et cible (en rangs) perdent leur moyenne aux mêmes minutes (± 2 barres) des
    AUTRES séances, pour qu'une forme commune de la journée ne fasse plus le lien à elle seule ;
  * **heure + barre** : elles perdent en plus leur droite sur l'activité de prix de la barre elle-même
    (son mouvement pour une cible signée, son trajet en ticks pour une amplitude).
* Chaque contrôle a son générateur et sa correction de Benjamini-Hochberg. Les tests sans contrôle gardent
  leurs tirages : leurs p et q ne changent pas.
* Le rapport ajoute une section « Contrôle de l'heure de la journée et de la barre », une colonne dans la
  synthèse et une lecture par lien. Ces colonnes figurent aussi dans `2_liens_futurs.csv`.
* La console affiche désormais **tous** les liens retenus (et non plus les 10 premiers), avec leurs
  contrôles, puis ceux qui n'apparaissent qu'avec un contrôle.
* Nouvelle option `--barres reports/recherche/<dossier>` : relit le fichier par barre d'un rapport
  précédent au lieu de rejouer l'archive (quelques secondes au lieu du rejeu). Elle refuse une autre
  formule, un nombre de barres différent, un fichier modifié (empreinte SHA-256, pour les rapports écrits
  désormais) ou une autre durée de barre. La provenance garde le dossier repris et sa propre provenance.
* Le fichier par barre est écrit à 12 chiffres significatifs (6 avant), et la provenance ajoute la durée
  des barres et l'empreinte du fichier. Deux rapports écrits dans la même seconde ne s'écrasent plus.
* Tests :
  * résidus de l'heure et de la droite, calculés à la main ;
  * une forme de la journée seule disparaît avec le contrôle de l'heure, un vrai lien reste ;
  * un lien qui n'est que le mouvement de la barre disparaît avec le contrôle de la barre ;
  * le fichier par barre se relit à l'identique ;
  * la reprise par la commande donne les mêmes tests sans contrôle, au dernier chiffre, et refuse un
    fichier modifié, un dossier inconnu, une autre formule ou une autre durée de barre.

## 2026-12-13 - Recherche order flow : pas d'intervalle avec une seule séance

* Avec une seule séance portant un test (par exemple `--jours` sur un seul jour), le bootstrap par
  séances redonnait toujours la même séance : l'intervalle à 95 % se réduisait à un point [x ; x], qui
  avait l'air certain. Il n'est plus calculé et s'affiche « - ». Il en va de même quand une variable
  n'est mesurée que sur une des séances lues.
* Les tirages du bootstrap restent faits : ceux du placebo qui suivent, donc les p et les q, sont
  inchangés. Le rapport et la fiche le disent.
* Test : une séance, puis deux séances dont une seule porte la variable (intervalle absent pour elle,
  présent pour les autres, p identique au calcul direct).

## 2026-12-13 - Les 14 dimensions order flow (phase 2 de la directive de recherche)

* Nouvelle commande `fluxes recherche orderflow [--jours ...] [--symboles ...] [--barre 60] [--tirages 5000]
  [--graine 20261213]`, en lecture seule (`docs/formulas/dimensions_orderflow_v1.md`).
* Elle rejoue le moteur order flow v1 sans le modifier : mêmes barres, mêmes paramètres, même empreinte des
  moteurs. Le laboratoire et le gel ne changent pas.
* Une ligne par barre de la séance régulière, avec 65 variables réparties sur les 14 dimensions de la
  directive : volume et delta, CVD, OFI, MLOFI, profondeur, ajouts, retraits et annulations, absorption,
  déséquilibres et concentration, changements de pression, intensité, épuisement, agressions successives,
  réactions après déséquilibres et divergences.
* Chaque variable déclare :
  * sa nature : BRUTE, CALCULEE ou APPROXIMATION ;
  * ses sources (champs de la passerelle) ;
  * sa formule ;
  * le besoin de données de sa barre : prix, contenu, cotations, instantanés ou flux du carnet.

  Une barre qui n'a pas ces données ne donne aucune valeur. La raison est comptée, rien n'est estimé à la
  place.
* Les annulations et l'absorption sont déclarées non mesurables directement (carnet agrégé par prix) et
  calculées comme des APPROXIMATIONS, avec leurs limites. Le MLOFI est une APPROXIMATION calculée sur les
  instantanés.
* Statistiques par variable :
  * distribution et persistance ;
  * corrélation de rangs avec le mouvement futur, signé ou en taille, à la barre suivante, 5 min, 15 min
    et 1 h (15 variables de sens, 4 d'amplitude, les autres décrites) ;
  * études d'événements pour les réactions après déséquilibres et les divergences, avec événements bruts
    et indépendants.
* Chaque test reçoit :
  * un intervalle à 95 % par bootstrap de séances entières ;
  * une p-value par placebo de décalage circulaire dans chaque séance (5 000 tirages par défaut, graine
    documentée, un générateur par test) ;
  * la correction de Benjamini-Hochberg sur tous les tests ;
  * sa puissance : plus petit effet détectable, et séances nécessaires.
* Un verdict sépare les liens de sens des liens d'amplitude, qui ne donnent pas de direction.
* Sorties : `reports/recherche/<horodatage>/2_dimensions_orderflow.md`, cinq tables CSV et
  `provenance.json`.

## 2026-12-13 - Audit des données, source par source (phase 1 de la directive de recherche)

* Nouvelle commande `fluxes audit donnees [--jours ...] [--tables ...] [--sans-fusion]`, en lecture seule
  (`docs/formulas/audit_donnees_v1.md`). Elle distingue trois niveaux : archivé, exploitable et intégré.
* Passerelle Quantower, par jour, symbole et type de message :
  * comptes et cadence par seconde de séance ;
  * trois délais (passerelle - source, réception - passerelle, réception - source) et heures hors ordre ;
  * pertes de séquence pendant et entre les liaisons, lignes rejetées ;
  * présence des champs et valeurs catégorielles ;
  * niveaux du carnet réellement transmis et signes d'un carnet ordre par ordre ;
  * configuration annoncée par le hello.
* FederGEX, par jour et canal :
  * réponses, contenus identiques, statuts, intervalles et délais (timestamp, age_ms, Greeks) ;
  * chaque chemin des réponses, avec ses valeurs null, nulles, non finies ou textuelles.
* Registre testé : chaque champ et chaque variable est classé BRUTE, CALCULEE ou APPROXIMATION, avec le
  moteur qui le lit, ou « non lu ».
* Sorties : `reports/audit/<horodatage>/1_audit_donnees.md`, six tables CSV et `provenance.json`.

## 2026-12-13 - Laboratoire : changements de signe, deux états ou une transition ?

* Nouveau rapport `7_transitions.md` (et `transitions.csv`, `transitions_familles.csv`,
  `transitions_seances.csv`), section 7 de la console. Pour chaque source options et chaque exposition
  (DEX, Vanna, Charm, GEX net) :
  * comptes par sens et par séance ;
  * alternance des deux genres : deux changements de même sens à la suite signalent une remise à zéro ;
  * durée du nouveau signe, décrite après coup, jamais une condition.
* Groupes de barres décrits comme des événements, avec la même position, les mêmes coûts et le même
  témoin : chaque sens (lu exactement comme le gel), le changement quel qu'en soit le sens, le changement
  net ou l'aller-retour dans les 15 minutes, l'état confirmé qui suit, le signe de la minute du canal de
  contexte.
* Lecture factuelle des deux sens : effet commun (le moment du changement compte, pas le sens), effets
  opposés (le sens compte) ou écarts faibles. Elle tient compte du signe de l'écart dans la même période
  et du score.
* Ces groupes ne sont ni cherchés, ni comptés dans le placebo, ni proposés au gel : la recherche, les
  hypothèses et `a_geler.yaml` ne changent pas. Les hypothèses gelées restent séparées.
* Méthode : `docs/formulas/laboratoire_v1.md` §12.

## 2026-12-13 - Protocole confluences_v2 : événements options gelables, position MES figée au gel

* Un événement des moteurs options d'un canal suivi (SPX, SPY) peut être une condition de confluence :
  `greeks SPY/SIGNE_DEX_NEGATIF`, `options SPX/CROISEMENT_ZERO_GAMMA/BAISSE`, etc. Les genres et leurs
  sens viennent de la liste propre des moteurs (`event_kinds`) ; un genre, un sens ou un canal inconnu
  est refusé au gel, avec la liste des possibles.
* Fraîcheur, la même que celle du laboratoire (`options_event_test`) :
  * présent s'il est reçu pendant la barre sur des données de qualité OK ;
  * absent seulement si le contexte SPX était frais à la clôture et les moteurs options en marche ;
  * sinon inconnu, et la barre n'entre dans aucun groupe.
* La position jugée est figée au gel : 1 MES, commission, glissement, stop de risque de 197 ticks
  (250 $ coûts compris), écrite dans le registre et couverte par le sceau. Le résultat est calculé par la
  même fonction que la découverte, le laboratoire et les configurations (`multi_horizon/position.py`).
* Compatibilité : les lignes v1 gardent leur sceau (vérifié contre un sceau de la version précédente),
  leur format et leur jugement sur les résultats propres des lignes.
* `fluxes laboratoire` écrit `a_geler.yaml` :
  * ses hypothèses PROMETTEUSE au format du gel, une par condition, sens et horizon, jamais fusionnées ;
  * un identifiant lisible et stable ;
  * ce qui a été observé, en commentaire.

  La console donne la commande de gel. La découverte écrit aussi la position dans son fichier à geler.
* Tout événement émis dans les tests des moteurs options est vérifié contre la liste des genres gelables.
* Méthode : `docs/formulas/confluences_v2.md`.

## 2026-12-12 - Laboratoire : NEGATIVE contrôlé par l'heure, et une référence sans condition

* Vu sur l'exécution réelle corrigée : NEGATIVE n'exigeait pas, contrairement à PROMETTEUSE, que l'écart
  tienne dans la même période de la journée. Désormais NEGATIVE est le miroir de chaque condition. Sinon
  l'hypothèse reste INDISTINCTE avec le motif « l'heure de la journée explique l'écart ».
* Référence sans condition, dans la console et le rapport 2 : par horizon, le net d'un achat et d'une
  vente sur toutes les barres, le mouvement moyen avant coûts et les séances en baisse. Pendant des séances
  de baisse, toute vente gagne : seul l'écart avec les barres sans l'événement dit si un événement apporte
  quelque chose.
* Le texte du rapport 2 décrit le score corrigé (plancher classique, échelle de Student).

## 2026-12-12 - Laboratoire et découverte : score corrigé quand peu de séances sont comparées

* Défaut vu sur une exécution réelle à 6 séances. L'erreur groupée par séance peut tomber près de zéro par
  hasard quand une hypothèse n'est comparée que sur 2 séances. Cela donnait des scores de plusieurs
  centaines, un placebo sans signification et de faux statuts PROMETTEUSE sur des régimes connus sur
  2 séances seulement.
* Correction, dans la recherche (`search`), les effets du laboratoire et les event studies :
  * l'erreur n'est jamais plus petite que l'erreur classique (la plus grande des deux) ;
  * le score est multiplié par 1,96 / t975(séances comparées − 1), la loi de Student. Un score de 2 dit
    ainsi la même chose avec 2 ou 30 séances ;
  * sous deux séances comparées, il n'y a pas de score.
* Les seuils (`promising_score`, placebo) sont inchangés : ils s'appliquent au score corrigé. La méthode du
  score fait partie de l'identité d'une exécution de la découverte (`SCORE_METHOD`).
* Les résultats d'une exécution antérieure du laboratoire restent ceux de leur version de code (indiquée
  dans leur provenance). Relancez `fluxes laboratoire` pour obtenir les scores corrigés.
* Résumé de la console plus lisible (les rapports restent complets) :
  * un seul sens par événement, le meilleur ;
  * doublons exacts fusionnés, par exemple « A (= B) » ;
  * hypothèses classées par score ;
  * négatives qui ne sont que le miroir d'une prometteuse comptées et non répétées ;
  * décimales à virgule dans les raisons ;
  * résultat sans les occurrences bloquées pour les configurations.

## 2026-12-12 - Laboratoire v1 : ce que les séances enregistrées disent de l'ES après chaque événement

* `fluxes laboratoire` (lecture seule) écrit six rapports, leurs tableaux et leur provenance dans
  `reports/laboratoire/<date_heure>` sur votre PC :
  * couverture, et pourquoi la recherche validée n'a encore aucun littéral utilisable (17 séances pour
    explorer, 26 pour valider) ;
  * event studies de 30 s à la fin de séance, contre les barres sans l'événement et dans la même période :
    signaux sans chevauchement, IC 95 % groupé par séance, MFE et MAE ;
  * régimes ;
  * information mutuelle, combinaisons d'une ou deux conditions, avec placebo et correction par le
    maximum ;
  * walk-forward et hypothèses PROMETTEUSE (exploratoire), NEGATIVE, INDISTINCTE ou INEVALUABLE, chacune
    avec ses raisons ;
  * modèles ridge hors échantillon : ES seul, ES + SPX, ES + SPX + SPY ;
  * configurations A à F lues par leur propre moteur et jugées comme des événements, avec :
    * déclencheur seul, déclenchée, non bloquée ;
    * doublons et signaux donnés ensemble ;
    * stops de risque atteints, régimes ;
    * une lecture : mauvaise en général, dans certains contextes, ou mal évaluée.

    `net_seule` est défini : unité, coûts, entrée, sortie, et double compte des occurrences proches.

  Tout est EXPLORATOIRE - NON VALIDÉ, et les seuils validés sont inchangés. Méthode :
  `docs/formulas/laboratoire_v1.md`.
* La découverte juge la position traitée, MES (`position` dans `config/decouverte.yaml`), et non l'ES de
  la table. Les coûts MES et le stop de risque de la politique sont déduits de chaque résultat.
* Les événements options SPX et SPY deviennent des littéraux du laboratoire. Ils ne sont connus absents que
  si le contexte SPX est frais.
* Testé sur données synthétiques seulement : effets plantés retrouvés, bruit indistinct, aucune lecture de
  la séance mesurée.

## 2026-12-10 - Moteur de découverte v1 (étape 1) : nouvelles confluences cherchées, jugées hors échantillon

* `fluxes decouverte explorer` : recherche exhaustive des règles d'une ou deux conditions (états des moteurs,
  événements du flux ES) pour chaque sens et chaque horizon, nets après coûts, sur les séances les plus
  anciennes ; validation sur les plus récentes, jamais vues (protocole des confluences, Holm) ; bibliothèque
  chaînée des candidates sur votre PC ; fichier à geler pour le test sur les séances APRÈS le gel. Les
  configurations A à F sont inchangées. Méthode, audit et feuille de route : `docs/formulas/decouverte_v1.md`.
* Testé sur données synthétiques seulement (effet planté retrouvé et validé, bruit jamais validé, aucune
  fuite) ; il faut au moins 26 séances enregistrées pour une validation (`--diagnostic` avant, sans rien
  écrire). `numpy` devient une dépendance principale.

## 2026-12-10 - Order flow v1 : retrait de liquidité et déséquilibre sans réaction corrigés

* Les deux règles d'origine ne pouvaient pas se déclencher sur ES (fiche `orderflow_v1.md` §31) :
  retrait de liquidité = annulations estimées inhabituelles et liquidité affichée en baisse (§7) ; sans
  réaction du prix = déséquilibre de profondeur moyen inhabituel du carnet sans variation du prix moyen
  vers le côté le plus chargé (§30). Mêmes paramètres, même identifiant de formule : l'empreinte des
  tables ne change pas ; aucune fiche de configuration ne se déclenche sur ces événements.

## En cours - Phases 2 à 4 (2026-12-04)

Les sources sont opérationnelles en direct ; les moteurs analytiques sont en cours (`docs/08`).

* `616b96d` Matrice de conformité vérifiable du cahier des charges.
* `b25d9ec`, `b1288f7` Passerelle de données Quantower (sans aucun ordre) et recette live : 8 critères sur 8
  sur MESZ6.
* `787ddac` Règles Apex Legacy 50K, commissions, installation en une commande.
* `7e0783f`, `2117725` Snapshots FederGEX SPX et SPY normalisés, premier suivi en direct.
* `0fc9e9a` FederGEX et ES opérationnels en direct, règles Apex confirmées.
* `4738e5e`, `d88ad04` Moteur order flow v0 (barres, delta, CVD, footprint, carnet reconstruit) ; rejeu
  réel ES ; le scellement de l'archive ne gèle plus la réception.
* `6d14f5d`, `de5d595`, `40bada0` Order flow v0 en direct avec enregistrement du flux brut. Le rejeu
  d'un suivi explique ses retards et ses écarts du carnet.
* Analyse order flow v1, **non validée statistiquement**, avec des seuils de départ
  (`config/orderflow.yaml`) :
  - déséquilibres diagonaux et empilés ;
  - enchères potentiellement inachevées ;
  - flux du carnet près du meilleur prix ;
  - absorption potentielle (indice) et son suivi ;
  - retraits (estimation) et reconstitutions (fait observé) de liquidité.

  Son code est isolé des barres et de l'enregistrement. Méthode : `docs/formulas/orderflow_v1.md`.
* Rejeu de l'heure enregistrée avec l'analyse v1 : aucun arrêt, barres identiques au direct. Il a
  révélé que la reconstitution était observée à chaque barre : elle n'est plus un événement que si
  elle est inhabituelle par rapport aux barres précédentes.
* Vos limites de risque internes déclarées (250 $ par position, 500 $ par jour, objectif gain/risque
  1:2) inscrites dans `config/risk/apex_50k.yaml`, avec un contrôle de cohérence.
* Politique Apex complète et vérifiée : alerte à 750 $ du seuil de liquidation, au plus 2 pertes
  consécutives par jour, aucune heure limite interne (`NONE`, une décision distincte d'une valeur
  manquante), 500 $ par jour comme simple repère. Pertes commissions et glissement compris
  (`losses_include_costs`, requis pour qu'une politique soit complète).
* Décision : le contrôleur de risque lira votre compte en lecture seule dans Quantower, par un
  composant séparé de la passerelle de marché, sans aucune action possible (`docs/01`).
* Réponse écrite du support FederGEX (résumée dans `docs/07`, jamais publiée) : DEX, Vanna, Charm,
  GEX, Flow, Build et horodatages confirmés dans le registre des champs ; l'IV reste « observée »
  (unité, échéance et méthode non précisées). Quatre précisions du fournisseur accompagnent
  désormais chaque snapshot : échelle propre au fournisseur, signes et formules non divulgués,
  expositions modélisées, IV seulement quand elle est disponible.
* Collecte de séance en une commande (`fluxes seance`), écrite et testée sur données synthétiques,
  **pas encore essayée sur votre PC** :
  - contrôles avant le départ : clé, port, disque estimé d'après vos archives, horloge mesurée par
    une requête SNTP (jamais corrigée) ;
  - suivis FederGEX et order flow côte à côte, dans deux processus, jusqu'à la fin de séance ;
  - suivi FederGEX en affichage calme (`--calme`), avec ses verdicts de fraîcheur conservés ;
  - inventaire du jour (`fluxes inventaire`) : part utilisable de la séance, trous et causes,
    segments non scellés ou corrompus ; bilan dans `reports/seance/`.
* Ordre de construction révisé pour la fenêtre d'évaluation Apex : le contrôleur de risque passe
  juste après la collecte (`docs/08`).
* Structure de marché v1 (chapitre 4.5 du cahier), **non validée statistiquement**, paramètres de
  départ dans `config/market_structure.yaml`. Elle est écrite et testée sur données synthétiques,
  **pas encore rejouée sur un enregistrement réel** :
  - niveaux du jour : ouverture, plus haut et plus bas de la séance et de la nuit, niveaux de la
    veille (d'après les résumés de journée enregistrés), opening ranges de 5, 15, 30 et 60 min.
    Chacun porte sa couverture (complet, partiel, indisponible) et, s'il n'est pas complet, ce qui
    manque ;
  - VWAP de séance exact (sommes entières), écart-type, bandes et écart de la clôture ;
  - sommets et creux (HH, LH, HL, LL), BOS et MSS ;
  - cassures de niveau et sorties de consolidation, suivies jusqu'à « tenue », « fausse cassure »
    ou « indéterminée » ;
  - consolidations, expansions de barre et de séance, régimes directionnel et rotatif (rendement
    d'efficacité de Kaufman) ;
  - un trou du flux ou une barre incomplète remet la structure à zéro, et le dit.

  Elle tourne dans `fluxes orderflow suivre` et `rejouer`, donc dans `fluxes seance`. Une erreur
  interne n'arrête qu'elle : les barres, l'analyse order flow et l'enregistrement continuent.
  Méthode : `docs/formulas/market_structure_v1.md`.
* Ordre de construction révisé le 2026-12-07 à votre demande : les moteurs des chapitres 4 à 6
  passent en premier, puis le registre des configurations et la validation (`docs/08`).
* Résultats futurs par horizon v1 (chapitres 5.1 à 5.4, 9 et 10 du cahier), avec
  `fluxes orderflow rejouer --resultats`. C'est une **description de l'échantillon, pas une
  validation** :
  - observations : chaque barre de la séance régulière (la référence) et chaque événement order
    flow v1 et structure v1. Les événements portent désormais leur sens (hausse, baisse, achat,
    vente, bid, ask) ;
  - horizons de `config/horizons.yaml` : 30 s à 5 min, 15 min à 2 h, fin de séance. Entrée à la
    première transaction 5 s après le moment où l'information est connue ;
  - mesures : mouvement, plus haut et plus bas atteints, net d'un achat et d'une vente après
    commission et glissement, avec le même modèle de coûts pour tous les horizons ;
  - une fenêtre mal couverte (trou, barre incomplète) ne donne aucune valeur, seulement sa raison.
    Aucun résultat ne dépasse la fin de la séance régulière ;
  - synthèse par groupe et par horizon : espérance nette, part gagnante, gains et pertes moyens,
    profit factor, excursions. Deux hypothèses de coûts ne sont jamais mélangées.

  Méthode : `docs/formulas/resultats_futurs_v1.md`.
* Volatilité et régimes de marché v1 (chapitre 4.6 du cahier), **non validée statistiquement**,
  paramètres de départ dans `config/volatility.yaml`. Elle est écrite et testée sur données
  synthétiques, **pas encore rejouée sur un enregistrement réel** :
  - caractéristiques de chaque barre : volatilité réalisée courte (15 barres) et longue (60), leur
    rapport, efficacité du chemin, mouvement net et volume ;
  - aucun seuil absolu : chaque caractéristique est classée par son rang parmi les valeurs des
    mêmes heures (± 15 min, dans la même période) des 20 séances précédentes du même instrument ;
  - régimes : volatilité faible, moyenne ou forte ; contraction, stabilité ou expansion ; range,
    intermédiaire ou directionnel ; volume inhabituel. Un changement n'est annoncé qu'après 3
    barres de suite ; expansion directionnelle signalée ;
  - périodes de la journée (Asie, Europe, ouverture, matinée, midi, après-midi, clôture, après
    séance), chacune résumée et comparée aux mêmes périodes complètes des séances précédentes ;
  - profil de chaque journée rangé dans `data/analytics/live/volatility/jours/` : il sert de
    référence aux journées suivantes, jamais aux précédentes ;
  - tant que la référence n'a pas 100 valeurs, le régime est « indéterminé », avec sa raison :
    il faut environ 4 à 7 séances enregistrées. Une erreur interne n'arrête qu'elle.
* Les résultats futurs sont aussi répartis par condition : chaque observation porte la période de
  la journée, les régimes de volatilité et la structure à la fin de sa barre. Tableau par période
  et par régime dans `reports/resultats/regimes_rejeu_<...>.csv`, lisible dans un tableur. Une
  clôture due à la fin du flux enregistré n'est plus observée : elle ne dit rien du marché.

  Méthode : `docs/formulas/volatility_v1.md`.
* Moteurs options v1 (chapitres 4.1 Options Intelligence, 4.2 Gamma Dynamics et 4.3 Greeks
  Intelligence du cahier), **non validés statistiquement**, paramètres de départ dans
  `config/options.yaml`. Ils sont écrits et testés sur données synthétiques, **pas encore rejoués
  sur vos réponses FederGEX réelles** :
  - seuls les champs de la correspondance versionnée sont lus, tels que fournis : GEX net par
    volume et par OI, zéro gamma, niveaux majeurs, gamma par strike, Flow, Build, DEX, Vanna,
    Charm, IV ; jamais convertis en dollars, aucun signe lu comme une direction ;
  - une valeur par minute de séance (SPX, SPY), celle de la dernière réponse utilisable reçue avant
    la fin de la minute : jamais d'une réponse de plus de 30 s, ni de ce qui est reçu après ;
  - mesures calculées : concentration du gamma, plus forte variation d'un strike, impulsions Flow
    et Build, part des ajouts, gamma autour des niveaux, écart entre les profils GEX volume et OI
    normalisés, écarts du spot aux niveaux et aux extrêmes des Greeks, IV au strike le plus proche
    du spot ;
  - aucun seuil absolu : variations sur 5 et 15 min et depuis l'ouverture, niveaux et montants des
    impulsions classés par leur rang parmi les mêmes heures des séances précédentes du même canal ;
    « indéterminé » sous 100 valeurs de référence (environ 4 à 7 séances enregistrées) ;
  - croisements du spot, niveaux et extrêmes déplacés, changements de signe annoncés après 3
    réponses utilisables de suite ; chaque événement garde ses faits et les références brutes des
    réponses de l'archive ;
  - chaque bloc Greek est jugé sur sa propre heure source ; leur âge et la cadence des mises à
    jour sont mesurés ;
  - profil de chaque journée dans `data/analytics/live/options/jours/`, référence des journées
    suivantes seulement.

  Ils tournent dans `fluxes federgex suivre` (donc `fluxes seance`) et `fluxes federgex rejouer`.
  Avec `fluxes orderflow rejouer --resultats`, les réponses FederGEX archivées des mêmes jours sont
  lues au fil des barres : chaque observation ES porte le contexte SPX de la minute finie à la fin
  de sa barre, et chaque événement options devient une observation. Une erreur interne n'arrête
  qu'eux. Méthode : `docs/formulas/options_v1.md`.
* Vérification des moteurs options sur vos réponses FederGEX archivées (`fluxes valider options`).
  Elle est écrite et testée sur données synthétiques, **pas encore lancée sur vos réponses
  réelles**. Elle relit les réponses d'un jour (ou de tous) sans écrire aucun profil :
  - **horodatages** : ordre `timestamp`, `fetchedAt` et réception de chaque réponse, avance de
    l'heure source, `session_id` stable dans la journée, heures des blocs Greeks et des impulsions
    Flow et Build. Une seule incohérence met le contrôle « à examiner », avec ses exemples ;
  - **fraîcheur** : verdicts pendant la séance, trous de plus de 30 s sans réponse utilisable
    (ouverture et clôture comprises), minutes calculées et raisons des minutes manquantes, retards
    mesurés (récupération, réception, `age_ms`, blocs Greeks) ;
  - **changements de régime** : côtés du spot (zéro gamma, niveaux majeurs) et signes (GEX, DEX,
    Vanna, Charm), bruts et confirmés, avec leurs durées ;
  - **déterminisme** : deux passes complètes doivent donner une empreinte identique.

  Console compacte, détail dans `reports/validation/` (usage personnel, à ne pas publier). Ces
  contrôles disent si les moteurs lisent correctement vos données, jamais si une mesure prédit
  quoi que ce soit. Méthode : `docs/formulas/validation_options_v1.md`.
* Correspondance inter-marchés v1 (4.7), **non validée statistiquement**, avec des paramètres de
  départ (`config/cross_market.yaml`) :
  - paires mesurées : spot FederGEX d'une réponse nouvelle à l'heure de son snapshot, dernière
    transaction ES ou MES à cette heure (au plus 1 s avant, dans une barre complète) ; l'horloge
    du PC n'y entre pas ;
  - rapport ES / canal et basis sur les 5 dernières minutes : 80 % centraux, au moins 10 paires ;
  - spot, zéro gamma et niveaux majeurs portés sur la grille ES avec leur incertitude, jamais
    recopiés ; `REJETE` quand l'incertitude dépasse la moitié de l'écart des strikes ;
  - diagnostics jamais appliqués : décalage d'horloge le moins dispersé, couverture un pas en
    avant, erreur du centre, rapport SPY / SPX ;
  - 4 conditions de plus pour chaque observation de `fluxes orderflow rejouer --resultats`
    (`reports/intermarche/`), en rejeu seulement. Une erreur interne n'arrête que lui.

  Vérification sur vos enregistrements : `fluxes valider intermarche`, écrite et testée sur données
  synthétiques, **pas encore lancée sur vos données réelles**. Méthode :
  `docs/formulas/cross_market_v1.md`.
* Table de fusion v1 (chapitre 6 : un même cadre pour order flow, volatilité, structure, GEX, Gamma
  Dynamics et Greeks). `fluxes orderflow rejouer --resultats` écrit aussi
  `reports/resultats/fusion_rejeu_<...>.csv` :
  - une ligne par barre de la séance régulière, avec les 20 conditions de tous les moteurs et les
    événements du flux ES connus à sa clôture ;
  - la complétude des données de la barre et les moteurs arrêtés ;
  - à part, ses résultats sur les 9 horizons ;
  - une empreinte des paramètres des moteurs : deux paramétrages ne se mélangent jamais.

  Même archive et même configuration redonnent le même fichier, octet pour octet. Méthode :
  `docs/formulas/fusion_v1.md`.
* Confluences gelées v1 (chapitres 6, 10 et 12), écrites et testées sur données synthétiques ;
  **aucune confluence n'est encore gelée ni jugée sur vos données** :
  - `fluxes confluences geler` scelle vos hypothèses (`research/private/confluences.yaml`, hors
    Git) dans un registre chaîné. Elles ne se modifient ni ne se retirent : une nouvelle version
    est une nouvelle confluence. Une valeur, un genre ou un sens impossible est refusé avant le gel,
    avec la liste des possibles ;
  - `fluxes confluences evaluer` juge chaque confluence sur les seules séances après son gel, au
    nombre fixé au gel. Elle est comparée à son absence et à chacune de ses conditions retirée
    (ablation) : bootstrap par journées, correction de Holm sur tout le registre ;
  - verdicts : en attente, échantillon insuffisant, non supérieure, supérieure hors échantillon.
    Jamais « rentable » : la suite reste le mode shadow, puis 1 MES avec un risque d'au plus 250 $.

  Exemple de forme par famille A à F du chapitre 6 : `research/confluences_exemple.yaml` (ce ne sont
  pas des hypothèses ; leurs identifiants sont refusés au gel). Méthode :
  `docs/formulas/confluences_v1.md`.
* Collecte interrompue (PC éteint, plantage, arrêt forcé) : le dernier segment de l'archive, resté
  ouvert, n'était jamais utilisé. Désormais :
  - chaque collecte tient un verrou que le système libère à sa mort, quelle qu'en soit la cause ;
  - `fluxes sceller` scelle les segments ouverts dont aucune collecte ne tient plus le verrou, ou,
    pour les collectes d'avant les verrous, sans écriture depuis 10 min ;
  - chaque ligne est vérifiée avant le scellement. Une dernière ligne coupée est mise de côté
    (`.corrupt-tail`) et comptée ; un segment illisible ailleurs reste tel quel et est signalé ;
  - le manifeste indique que le segment a été récupéré, et l'inventaire le liste ;
  - `fluxes seance` le fait aussi en fin de séance, avant l'inventaire.

  Testé avec un vrai processus tué en pleine écriture ; ce qui n'était pas écrit sur le disque au
  moment de la coupure manque et apparaît comme un trou.
* Messages perdus du flux ES détaillés par endroit : dans une liaison, à l'ouverture d'une liaison,
  entre deux liaisons. Entre deux liaisons, le résumé dit combien de messages la passerelle n'a pas
  envoyés faute de récepteur connecté, d'après son propre compteur : elle numérote aussi ces
  messages, par exemple entre deux suivis. Ce ne sont pas des pertes d'un enregistrement.
* `fluxes seance` lance, après l'inventaire et le bilan, les contrôles du jour : `fluxes valider options`,
  puis `fluxes valider intermarche` si ES a été collecté. Ils sont en lecture seule. Un contrôle qui
  échoue est signalé, avec la commande pour le relancer ; le bilan déjà écrit n'est jamais touché.
  Premiers contrôles sur une séance réelle complète (2026-12-08) : moteurs options et inter-marchés.
* Contrôleur de risque Apex 50K (chapitre 11), écrit et testé. **Il ne lit pas encore votre compte** :
  vous saisissez ses valeurs, et une valeur non saisie donne `INCONNU`, jamais une supposition.
  `fluxes risque evaluer` juge un plan saisi (instrument, sens, entrée, stop, objectif, contrats,
  horizon) d'après `config/risk/apex_50k.yaml` et `config/costs.yaml` :
  - risque en dollars, commissions et glissement compris, comparé au maximum par position ;
  - limite journalière, pertes consécutives, taille cumulée ES et MES, heure de fermeture, sortie
    prévue avant la fermeture selon l'horizon ;
  - seuil de liquidation suiveur (plus haut du compte, plafond) et pire cas : l'objectif presque
    atteint relève le seuil, puis le stop est touché. Alerte sous la marge déclarée ;
  - verdict RISK ACCEPTABLE, RISK WARNING ou RISK REJECTED : un seul refus suffit. Le rapport
    gain/risque est affiché, jamais un filtre ;
  - chaque évaluation est ajoutée à `research/private/journal_risque.jsonl`, hors Git.

  Le compte virtuel du futur mode shadow suit les mêmes règles. FLUXES ne passe aucun ordre : le
  verdict aide votre décision, il ne la remplace pas.
* Order flow 4.4 : les 14 éléments qui restaient sont écrits et testés (24 tests,
  `tests/unit/test_orderflow_detectors.py`). Ils sont **non validés statistiquement**, avec des
  paramètres de départ (`config/orderflow.yaml`, sections `dom`, `moves`, `acceleration`,
  `divergence`, `profile`). Chaque barre garde désormais ses données brutes : bande des
  transactions, instantanés MBP-10, incréments du carnet par seconde et déséquilibre du flux aux
  meilleurs prix (OFI, Cont, Kukanov et Stoikov 2014). Événements nouveaux, chacun comparé à la
  médiane des barres précédentes aux données complètes :
  - carnet (B, D, F) : concentration par niveau, pression du carnet, instabilité de liquidité,
    épuisement de liquidité affichée, changements rapides du carnet, changements de déséquilibre ;
  - mouvements (D) : traversées agressives de niveaux, cassures suivies d'un rejet, sweeps
    potentiels. Le sweep est un indice : les ordres au-delà du niveau ne sont pas visibles ;
  - accélérations d'achats et de ventes agressifs, divergences delta / prix (F) ;
  - zones de volume élevé et de faible volume du profil de la séance, point par point (E).

  Données manquantes ou incomplètes : aucun événement. Méthode : `docs/formulas/orderflow_v1.md`,
  §15 à §28. Reste : le rejeu de vos enregistrements réels, puis la validation statistique.
* Moteur de contradictions v1 (chapitre 6), écrit et testé, **non validé statistiquement** (règles
  de départ dans `config/contradictions.yaml`, statut PROVISIONAL). Aucun poids, aucun score :
  - six contrôles de marché sur chaque barre de la table de fusion. Chacun est présent, absent ou
    non évaluable, toujours avec sa raison :
    - contexte gamma positif mais forte expansion directionnelle ;
    - delta sans progression du prix ;
    - absorption puis poursuite du mouvement agressif ;
    - pression du carnet sans réaction du prix ;
    - options périmées alors que le flux ES est en direct ;
    - correspondance SPX vers ES rejetée ;
  - deux nouveaux événements order flow pour cela (§29 et §30) :
    - delta sans progression du prix ;
    - pression du carnet sans réaction du prix moyen, mesurée sur les mêmes mises à jour des
      meilleurs prix que l'OFI ;
  - une hypothèse est déclarée à l'avance : sens, conditions, confirmations, invalidations. Pour
    elle, le moteur :
    - classe chaque élément SUPPORTING, CONTRADICTING, NEUTRAL, INSUFFICIENT ou INVALID, avec sa
      raison ;
    - montre chaque contradiction, majeure ou mineure ; aucune n'est cachée ;
    - rend un verdict qui bloque : INVALIDE, CONTRADICTOIRE, DONNÉES INSUFFISANTES ou
      CONFIRMATION INSUFFISANTE. Sans contradiction majeure, l'hypothèse reste RESEARCH_ONLY ;
  - aucun sens n'est déduit du signe du GEX, ni d'une condition options ou inter-marchés : une
    configuration qui le ferait est refusée au chargement.

  `fluxes contradictions analyser` applique les contrôles à vos tables de fusion, en lecture seule,
  et écrit dans `reports/contradictions/`. Méthode : `docs/formulas/contradictions_v1.md`. Reste à
  faire, dans l'ordre :
  - relancer `fluxes orderflow rejouer --resultats` sur vos enregistrements, pour les deux
    nouveaux événements ;
  - lancer l'analyse ;
  - comparer avec et sans blocage en mode shadow, hors échantillon.
* Configurations A à F v1 (chapitres 6, 7 et 12), écrites et testées, **non validées
  statistiquement** (`config/configurations.yaml`, statut PROVISIONAL). Sept fiches de recherche
  sont écrites le 2026-12-09, avant les séances qui les jugent (`research/specs/<ID>/v1.yaml`) :
  - A : retournement après une cassure qui échoue, dans une zone gamma de SPX projetée sur ES ;
  - B : cassure tenue confirmée par l'initiative agressive, spot SPX sous son zéro gamma ;
  - C : expansion directionnelle de la volatilité, GEX (intérêt ouvert) négatif ;
  - D1 et D2 : order flow seul (le retournement de A ; des déséquilibres empilés), sans FederGEX ;
  - E : la cassure de B sans options ;
  - F : B dans un marché directionnel, hors de la zone du plus grand niveau gamma positif.

  Chaque fiche fixe son contexte, ses déclencheurs, confirmations et invalidations, sa sortie, ses
  horizons jugés, son contrôle et le nombre de séances qui la jugent. Elle est scellée (empreinte
  de son contenu) et liée à l'empreinte des paramètres des moteurs. Le moteur :
  - lit chaque occurrence point-in-time, à la clôture des barres de sa fenêtre ; une lecture
    inconnue n'est jamais lue comme une absence ;
  - donne son stade et sa sortie du chapitre 7 (NO TRADE, INSUFFICIENT DATA, CONTRADICTORY, WAIT
    ou RESEARCH ONLY), avec le contrôle du moteur de contradictions, mesuré à part ;
  - prend une position virtuelle d'1 MES à la fois par fiche, sortie au temps à chaque horizon,
    avec le stop de risque de la politique, supposé touché en premier ;
  - juge chaque fiche sur les seules séances qui suivent son écriture, contre le reste de la
    séance, son contexte retiré et son contrôle (F contre B, B contre E, E contre D2, A contre D1) :
    bootstrap par journées, correction de Holm. Les séances jusqu'au 2026-12-09 sont décrites,
    jamais jugées.

  Pour cela, le sens possible de chaque genre d'événement order flow est fixé (une condition au
  sens impossible est refusée), et une hypothèse du moteur de contradictions peut porter des
  déclencheurs. `fluxes configurations lister` vérifie les fiches ; `fluxes configurations
  evaluer` écrit le rapport, les positions et le journal des occurrences dans
  `reports/configurations/`, hors Git. Méthode : `docs/formulas/configurations_v1.md`. Reste à
  faire, dans l'ordre :
  - relancer `fluxes orderflow rejouer --resultats` sur vos enregistrements : les tables écrites
    avec d'autres paramètres des moteurs ont une autre empreinte et ne sont pas lues ;
  - attendre les séances jugées (20 à 60 selon la fiche), verdict EN ATTENTE jusque-là ;
  - simuler le stop de la méthode et l'objectif en mode shadow.
* Correction du rejeu sur plusieurs enregistrements, trouvée le 2026-12-09 dans votre rejeu de toutes
  les séances. Les identifiants des niveaux du carnet encore actifs à la fin d'une session de la
  passerelle n'étaient jamais effacés. L'enregistrement suivant nomme ses niveaux autrement : lus
  ensemble, ils faisaient croire à un carnet « ordre par ordre » (MBO). Le carnet restait alors non
  synchronisé jusqu'à la fin du rejeu, et le flux du carnet n'était complet que sur le premier
  enregistrement. Conséquences : retraits et reconstitutions de liquidité presque absents, contrôle
  PRESSION_SANS_REACTION non évaluable et, par lui, occurrences des configurations bloquées
  (« données insuffisantes »). Un Stop/Run de la passerelle pendant un suivi pouvait provoquer le même défaut.

  Désormais, une nouvelle session de la passerelle, son arrêt ou des messages perdus effacent ces
  identifiants et les meilleurs prix connus. Jusqu'à la cotation suivante, aucun incrément n'est
  classé près ou loin d'un ancien bid ou ask, et aucune transaction n'y est comparée. Trois tests
  échouent sans la correction, dont le rejeu de deux enregistrements de deux jours. Les paramètres
  ne changent pas (même empreinte) ; les séances jugées par les fiches commencent après la
  correction. Relancer `fluxes orderflow rejouer --resultats` récrit les tables.
* Contrôlés sur le même rejeu, sans défaut trouvé, et laissés tels quels : les accélérations
  agressives, rares par définition (fenêtre de 10 s au moins 3 fois la médiane des fenêtres les
  plus fortes des 20 barres précédentes, et au moins 2 fois le côté opposé) ; les retraits nets de
  liquidité (annulations moins ajouts), dont la référence en valeur absolue rend l'événement très
  exigeant ; le delta sans progression du prix, sans aucun plafond par jour. Changer ces seuils
  après avoir vu vos données serait un ajustement a posteriori. Cela changerait aussi l'empreinte
  et rendrait les sept fiches v1 illisibles : ce sera, le cas échéant, une version 2 des moteurs.

## Phase 2 (2026-12-03)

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
