# Laboratoire v1 (`laboratoire_v1`) : ce que les séances enregistrées disent de l'ES après chaque événement

Statut : **écrit et testé sur données synthétiques** (`tests/unit/test_laboratory.py`). Il n'a pas encore
été exécuté sur vos séances : il tourne sur votre PC, sur vos tables de fusion. Chaque chiffre qu'il produit
est **EXPLORATOIRE - NON VALIDÉ**. Ce n'est ni un signal ni une preuve de rentabilité, et FLUXES ne passe
aucun ordre.

Commande : `fluxes laboratoire [--tables F ...] [--empreinte X] [--sans-fichier]` (lecture seule).

Le laboratoire répond à une question : « qu'ont fait l'ES, puis une position MES après coûts, après chaque
événement, dans quels contextes, et cela tient-il sur une séance jamais vue ? ». Il ne lève pas les seuils
de la recherche validée (`decouverte_v1.md`). Il décrit ce qui existe déjà et dit pourquoi la recherche
validée ne peut pas encore conclure. Les configurations A à F restent les hypothèses de référence : il ne
les modifie pas, il les lit comme des événements, avec les mêmes contrôles (§11).

## 1. Sorties

Elles sont écrites dans `reports/laboratoire/<AAAA-MM-JJ_HHMMSS>` (heure de New York), sur votre PC. Le
dossier `reports/` est exclu de Git. Rien n'est écrasé : chaque exécution a son propre dossier.

| Fichier | Contenu |
|---|---|
| `1_couverture.md` | Lignes lues, retenues et écartées (avec le motif) ; pourquoi la recherche validée n'a aucun littéral utilisable ; disponibilité par famille ; INDETERMINE, INDISPONIBLE et absente par dimension et par séance ; les autres familles quand une famille est inconnue ; alignement point-in-time. |
| `2_event_studies.md` | Chaque événement à chaque horizon et dans chaque sens, contre les barres sans lui ; chaque régime seul ; chaque événement dans chaque régime. |
| `3_confluences.md` | Classement des littéraux par information ; recherche exhaustive des combinaisons d'une ou deux conditions, avec placebo ; dépendances (phi). |
| `4_validation.md` | Walk-forward (trouvé sur les premières séances, mesuré sur la suivante) ; hypothèses classées, avec leurs raisons. |
| `5_modeles.md` | Comparaison hors échantillon : ES seul, ES + SPX, ES + SPX + SPY. |
| `6_configurations.md` | Les configurations A à F lues comme des événements (§11) : ce que mesure `net_seule`, configurations lues ou non (et pourquoi), signaux donnés ensemble, résultats à chaque horizon, régimes, lecture « mauvaise en général, dans certains contextes, ou mal évaluée ». |
| `*.csv` | Chaque ligne de chaque tableau (séparateur `;`, décimales à virgule). |
| `provenance.json` | Commande, version du code (commit Git), tables, lignes lues, retenues et écartées par motif, séances et barres par séance, empreintes des moteurs et des données, position jugée, découpage de la recherche validée, réglages, sorties, limites. |

La console affiche un résumé de chaque rapport (« ce qu'il faut coller »). Mêmes tables et mêmes réglages
donnent les mêmes résultats : les tirages du placebo ont une graine fixe. Pour rester lisible, le résumé :

* donne, par horizon, les 6 meilleurs événements, chacun dans son meilleur sens seulement. Les coûts font
  des deux sens des miroirs : l'achat gagne à peu près ce que la vente perd, moins deux fois les coûts ;
* fusionne les doublons exacts, c'est-à-dire deux littéraux vrais et connus sur exactement les mêmes barres.
  C'est le cas d'une configuration déclenchée par un seul événement : « A (= B) » ;
* liste les hypothèses PROMETTEUSE du score le plus haut au plus bas, puis les NEGATIVE du plus bas au plus
  haut. Une NEGATIVE qui n'est que l'autre sens d'une PROMETTEUSE au même horizon n'est pas répétée, mais
  elle est comptée.

Rien n'est retiré des rapports : tous les sens, les plus défavorables et chaque hypothèse y sont.

## 2. Données lues

* **Barres.** Les tables de fusion des rejeux (`reports/resultats/fusion_rejeu_*.csv`). Chaque barre est
  comptée une seule fois : les doublons entre tables sont refusés, avec le motif. On garde l'instrument
  étudié (ES), les barres de qualité OK et un seul contrat par jour, comme dans la découverte (§3 de
  `decouverte_v1.md`).
* **Résultats de la position jugée.** Les nets des tables sont recalculés pour la position traitée,
  `position: MES` dans `config/decouverte.yaml`, à partir du mouvement en ticks de la table. La commission
  et le glissement viennent de `config/costs.yaml`. Le stop de risque vient de la politique de risque
  (`max_risk_per_trade_usd` de `config/risk/apex_50k.yaml`, coûts compris). La sortie se fait à l'horizon, ou au stop si l'excursion
  défavorable l'atteint (l'ordre des extrêmes n'étant pas connu, le stop est supposé touché en premier).
  Les grilles de cotation doivent être identiques, sinon la commande refuse. Le texte des coûts est écrit
  dans chaque rapport.
* **Événements options.** Chaque événement d'un canal FederGEX reçu pendant une barre devient un littéral
  `options SPX/GENRE/SENS` ou `options SPY/GENRE/SENS` :
  * présent quand il est vu sur la barre ;
  * absent seulement si le contexte SPX de la barre est frais (`options_fraicheur = OK`) et si aucun
    événement semblable n'a été vu sur des données dégradées ;
  * inconnu sinon.

  SPY est collecté par le même processus, aux mêmes sondages : on le suppose couvert quand SPX est frais.
  C'est une hypothèse, écrite dans chaque rapport, à remplacer par un contexte SPY par barre. Ces littéraux
  sont hors de la recherche validée v1 (`HORS_V1`) : le laboratoire seul les décrit.
* **Aucune valeur inventée.** INDETERMINE, INDISPONIBLE et les dimensions absentes ne deviennent jamais
  des littéraux. Elles ne retirent pas la barre : elles rendent inconnues, sur cette barre, les seules
  hypothèses qui les contiennent.

## 3. Couverture : pourquoi 0 littéral utilisable

Le rapport 1 redonne, pour chaque littéral, le seuil de la recherche validée qui le bloque, et pour chaque
famille le nombre de littéraux bloqués par chaque motif.

Avec 5 ou 6 séances, l'exploration en reçoit `int(n x 0,6)` = 3. Or `min_present_days` vaut 5 : aucun
littéral ne peut l'atteindre, quelle que soit sa couverture. La cause est le nombre de séances, pas une
jointure ni un horodatage.

La recherche validée peut explorer à partir de **17 séances** enregistrées, et valider à partir de **26**.
Le rapport calcule ces deux nombres avec le découpage lui-même, à partir des réglages en vigueur. Les seuils
ne sont jamais abaissés pour produire une découverte.

## 4. Event studies

Pour chaque événement, chaque sens (ACHAT, VENTE) et chaque horizon de `event_horizons` présent dans les
tables (de 30 s à la fin de séance) :

| Colonne | Définition |
|---|---|
| Référence | Avant les événements : le net d'un achat et d'une vente sur toutes les barres, sans condition, le mouvement moyen avant coûts et les séances en baisse, à chaque horizon. C'est la tendance des séances. Pendant des séances de baisse, une vente gagne d'elle-même : un événement ne compte que s'il fait mieux que ses barres sans lui (écart), jamais parce que son net est positif. |
| Signal | L'événement sur la barre, connu 2 s après sa clôture. |
| Issue | Position de 1 contrat de la position jugée, entrée à la première transaction au moins 5 s après la connaissance de la barre, tenue jusqu'à l'horizon (ou au stop de risque). |
| Barres | Barres avec l'événement et un résultat complet. |
| Sans chevauchement | Un signal à la fois par séance : le premier, puis le premier qui commence après la fin de l'horizon du précédent. Pour la fin de séance, le premier de la séance. Leur net moyen et leur part de gagnants sont donnés aussi : aucune position n'y est comptée deux fois. |
| Net moyen, IC 95 % | Moyenne en dollars par contrat, après coûts. L'erreur est groupée par séance (CR1 : les barres d'une séance ne sont pas indépendantes), jamais plus petite que l'erreur classique s / √n : avec peu de séances, une erreur groupée peut tomber près de zéro par hasard. L'intervalle utilise la loi de Student à G - 1 degrés de liberté, G = nombre de séances (12,706 pour G = 2, 2,776 pour G = 5). Avec peu de séances il est large, comme il doit l'être. |
| Médiane, quartiles, gagnants | Distribution du net. |
| Brut | Mouvement moyen en ticks dans le sens, avant coûts. |
| MFE / MAE | Excursions favorable et défavorable médianes dans l'horizon, en ticks. |
| Sans l'événement | Barres où l'événement est connu absent (le témoin). |
| Écart, score | Net avec moins net sans. Score = écart / erreur, l'erreur groupée par séance avec le plancher classique, × 1,96 / t975(C - 1), C = séances comparées (avec et sans l'événement). Un score de 2 dit donc la même chose avec 2 ou 30 séances (`decouverte_v1.md` §5). Il classe, il ne prouve rien. |
| Écart même période | L'écart calculé à l'intérieur de chaque période de la journée, pondéré par les barres de l'événement. L'heure est ainsi retirée : un événement qui ne survient que le matin, quand tout gagne, n'y garde pas d'écart. |
| Séances meilleures | Séances où le net avec l'événement dépasse le net sans lui. |

Le **temps jusqu'au mouvement favorable** et le **temps jusqu'à l'invalidation** ne sont pas mesurables :
la table de fusion ne garde pas l'ordre des extrêmes. Il faudrait la trajectoire après l'entrée (étape 3
de la découverte).

## 5. Régimes

* **Chaque régime seul.** Chaque valeur des dimensions de `descriptive.regimes` (période, volatilité,
  tendance de volatilité, directionnalité, volume, structure, contexte GEX et zéro gamma, position de l'ES
  par rapport au zéro gamma SPX), contre les autres barres connues.
* **Chaque événement dans chaque régime.** Contre les barres du même régime sans lui. Les écarts les plus
  favorables et les plus défavorables disent où un signal aide et où il perd son intérêt.

Les régimes de volatilité demandent des séances antérieures aux mêmes heures. Les premières séances
enregistrées restent donc INDETERMINE. Les remplir après coup avec des séances postérieures serait une
fuite : ce n'est jamais fait.

## 6. Variables, interactions et confluences

* **Information mutuelle.** Elle est mesurée entre chaque littéral et l'issue en trois classes (achat
  gagnant après coûts, vente gagnante, ni l'un ni l'autre), en bits, avec la correction de Miller-Madow
  (biais des petits échantillons), et ramenée à zéro si elle est négative. Elle mesure une dépendance sans
  dire dans quel sens. Le rapport la croise avec l'écart et le score de chaque sens.
* **Combinaisons d'une ou deux conditions.** C'est la recherche exhaustive de la découverte (`search`), sur
  toutes les séances, avec les seuils descriptifs de `config/decouverte.yaml` (section `descriptive`). Elles
  ne sont jamais envoyées en validation ni gelées. Le rapport donne, pour chacune, le groupe sans chaque
  condition, le score et les séances meilleures.
* **Placebo et correction des tests multiples.** La même recherche est relancée sur les résultats décalés
  dans le temps au sein de chaque séance : chaque séance est décalée de son propre tirage, entre un quart
  et trois quarts de ses barres, et les conditions sont gardées. Le hasard seul donne ainsi :
  * le nombre de combinaisons « meilleures que leurs groupes » : une statistique faible, que beaucoup
    atteignent par hasard ;
  * le meilleur score.

  Une combinaison ou une hypothèse n'est marquée **au-dessus du hasard** que si son score dépasse le
  95e centile du meilleur score des tirages. Cette correction porte sur le maximum de toutes les règles
  essayées.
* **Dépendances.** Corrélation phi de deux littéraux de groupes différents, sur les barres où les deux
  sont connus. Au-delà de 0,9, ce sont des quasi-doublons : les combiner n'ajoute rien.
* **Triplets.** Ils ne sont pas testés : avec quelques séances, une cellule de trois conditions a trop peu
  de barres. On les ajoutera quand le nombre de séances le permettra.

## 7. Validation

* **Walk-forward.** Pour k = max(2, `min_present_days` descriptif) jusqu'à n - 1, les combinaisons sont
  cherchées sur les séances 1 à k, puis mesurées sur la séance k + 1, jamais lue par la recherche. Le
  rapport compare le net moyen par barre en recherche et le jour suivant. Un net qui s'effondre hors
  échantillon dit que les combinaisons ne persistent pas.
* **Hypothèses** (un littéral, un sens, un horizon) :

  | Statut | Règle |
  |---|---|
  | PROMETTEUSE (exploratoire) | Toutes les conditions suivantes : net moyen > 0 après coûts ; meilleure que sans elle ; score >= `promising_score` (score ramené à l'échelle normale par Student, §4) ; meilleure aussi dans la même période de la journée (sans objet pour une période elle-même) ; meilleure sur au moins `stable_share` des séances comparées, et au moins deux séances comparées. Marquée en plus au-dessus du hasard, ou non (§6). |
  | NEGATIVE | Le miroir de chaque condition : net < 0, pire que sans elle, score <= -`promising_score`, pire aussi dans la même période de la journée (sans objet pour une période elle-même), rarement meilleure. Gardée et affichée : une hypothèse négative est un résultat. Si seule la même période manque, elle reste INDISTINCTE avec ce motif : l'heure de la journée explique l'écart (un événement qui ne survient qu'à l'heure où tout achat perd n'est pas négatif en lui-même). |
  | INDISTINCTE | Ni l'une ni l'autre. Les conditions manquées sont données. |
  | INEVALUABLE | Échantillon trop petit (barres avec ou sans, séances), ou erreur non estimable. Le motif est donné. |

  Aucune n'est validée. Une hypothèse ne devient « robuste » qu'après validation sur des séances jamais
  vues (la recherche validée), puis gel (`fluxes confluences geler`), puis jugement sur les séances APRÈS
  le gel, puis mode ombre.

  **Fichier à geler (`a_geler.yaml`, depuis le 2026-12-13).** Les PROMETTEUSE qu'une confluence peut
  nommer (état, événement du flux ES ou événement options ; jamais une configuration A à F) sont écrites
  au format du gel, protocole confluences_v2 : une confluence par condition, sens et horizon, la position
  du laboratoire (MES), un identifiant lisible et stable, et en commentaire ce qui a été observé. La console
  donne la commande `fluxes confluences geler --fichier ...`. Les événements options y sont lus par la même
  fonction que le gel (`options_event_test`). Voir `confluences_v2.md`.

## 8. Modèles : ES seul, ES + SPX, ES + SPX + SPY

* **Méthode.** Régression ridge du net (un modèle pour l'achat, un pour la vente) sur les littéraux vrais
  de la barre (0 ou 1), sur colonnes standardisées. La pénalité est égale au nombre de barres
  d'apprentissage : elle est fixée à l'avance et jamais ajustée sur les résultats.
* **Hors échantillon.** Une séance est laissée de côté à la fois, et le modèle est appris sur toutes les
  autres. Les horizons ne dépassent jamais la séance : laisser une séance entière de côté ne laisse aucun
  chevauchement entre apprentissage et test, d'où l'absence de purge à ajouter.
* **Mesures.** La corrélation entre la prévision et le net réalisé d'un achat sur la séance laissée de
  côté, et le nombre de séances où le modèle bat ES seul. S'y ajoute le net moyen des barres où un sens est
  prévu positif après coûts : ces barres se chevauchent, c'est une mesure, pas une courbe de trading.
* **Familles.**
  * ES seul : temps, order flow, structure, volatilité.
  * ES + SPX : en plus, le contexte options, l'inter-marchés (niveaux SPX ramenés sur ES) et les
    événements options SPX.
  * ES + SPX + SPY : en plus, les événements options SPY, seule donnée SPY des tables.
* **Verdict.** Un modèle ne s'améliore sur ES seul que si sa corrélation moyenne est plus haute ET s'il
  bat ES seul sur au moins `stable_share` des séances laissées de côté (au moins deux).

### Méthodes choisies, et celles écartées pour l'instant

| Méthode | Utilité | Avec nos données (quelques séances, des centaines de littéraux binaires) | Décision |
|---|---|---|---|
| Comparaisons par événement, témoin, même période | Ce qu'un événement change, l'heure retirée | Faisable, transparent | Fait |
| Erreur groupée par séance, Student | Incertitude honnête avec peu de séances | Faisable | Fait |
| Information mutuelle | Tri des variables | Faisable sur des littéraux binaires | Fait |
| Placebo (décalage dans la séance) | Ce que le hasard donne ; correction par le maximum | Faisable | Fait |
| Ridge, une séance laissée de côté | Les données options améliorent-elles la prévision ? | Faisable, stable, sans réglage | Fait |
| Arbres peu profonds | Règles lisibles | Sur des littéraux binaires, revient à la recherche exhaustive, instable sur peu de séances | Écarté pour l'instant |
| Forêts aléatoires, gradient boosting | Structure non linéaire | Trop de paramètres pour quelques milliers de barres corrélées ; un score élevé serait du surapprentissage | Écarté avant environ 60 séances |
| Regroupement (clustering) | Régimes non nommés | Il faut des variables numériques continues, et plus de séances | Étape 3 de la découverte |

## 9. Protocole anti-surapprentissage : ce qui est fait ici et ce qui ne l'est qu'ailleurs

| Exigence | Ici | Ailleurs |
|---|---|---|
| Découpage chronologique, validation postérieure | Walk-forward, une séance à la fois | Recherche validée (`decouverte_v1.md` §4) |
| Test final jamais touché | Non : toutes les séances sont décrites | Séances après le gel (`confluences_v1.md`) |
| Purge, embargo | Inutiles entre séances (les horizons s'arrêtent à la fin de séance) | Embargo d'une séance dans la recherche validée |
| Bootstrap par séance | Erreur groupée par séance | Bootstrap par journées du protocole des confluences |
| Correction des tests multiples | Placebo, maximum des scores | Holm en validation |
| Contrôles appariés | Sans l'événement, même période, même régime | Contrôles des fiches A à F |
| Performance nette | Coûts MES déduits partout | Idem |
| Stabilité | Séances meilleures, walk-forward | Validation, puis mode ombre |

## 10. Audit temporel

* **Garanties de construction (code et tests).**
  * Une barre ne lit que les réponses FederGEX reçues par le PC avant sa fin : c'est l'heure de réception
    qui compte, jamais `timestamp` ni `fetchedAt`.
  * Elle n'est connue que 2 s après sa fin, et l'entrée se fait au moins 5 s plus tard.
  * Les références historiques ne lisent que des séances antérieures.
  * Aucun littéral ne lit une colonne de résultat.
* **Ce qui est vérifié à chaque exécution** (rapport 1) :
  * aucune barre n'est connue avant sa fin ;
  * aucune barre n'est hors d'ordre ;
  * une seule convention de coûts et d'entrée ;
  * le pas des barres et le délai de connaissance.
* **Limites connues.**
  * L'écart d'horloge du PC est mesuré par `fluxes seance` (seuil de qualité 250 ms) ; il est à comparer à
    la marge de 2 s.
  * De rares barres du flux ES arrivent avec plus de 2 s de retard : le rejeu les connaît alors un peu plus
    tôt que le direct. Le bilan de séance les liste, mais elles ne sont pas encore marquées dans les
    tables. C'est un développement justifié, qui demande un nouveau rejeu.

## 11. Configurations A à F lues comme des événements

* **Lecture.** Chaque fiche acceptée (`research/specs`, mêmes contrôles que `fluxes configurations
  evaluer`) est lue par son propre moteur sur les barres ES écrites à son empreinte, un contrat par jour.
  Une fiche écrite pour une autre empreinte n'est pas lue : le rapport le dit, avec l'empreinte.
* **Littéraux.** Par fiche et par sens : `DECLENCHEUR` (un déclencheur vu, quel que soit le reste),
  `DECLENCHEE` (contexte, confirmations et absence d'invalidation connus et satisfaits) et
  `DECLENCHEE_NON_BLOQUEE` (sans blocage du moteur de contradictions). Par sens : `AU_MOINS_UNE_DECLENCHEE`,
  chaque barre une seule fois.
* **Connaissance.** Un littéral de configuration n'est connu que sur les barres que sa fiche lit. Il est
  inconnu, jamais absent, là où un déclencheur ne pouvait pas être vu (événement semblable sur données
  dégradées, moteur arrêté, données incomplètes : règle des événements) et là où l'étape est indéterminée
  (contexte, confirmation ou invalidation inconnu). « Au moins une » n'est connue absente que si toutes les
  fiches du sens sont décidées.
* **Mêmes contrôles que tout événement.** Signaux sans chevauchement, IC groupé par séance, témoin sans
  elle et dans la même période, régimes, statut du rapport 4, placebo. S'y ajoutent les stops de risque
  atteints, le déclencheur seul (ce qu'apportent le contexte et les confirmations) et l'autre sens sur les
  mêmes barres.
* **`net_seule`.** C'est la colonne `net_seule_<horizon>` du journal des occurrences : dollars US par
  contrat MES, coûts MES déduits. L'entrée se fait à la première transaction au moins 5 s après que la
  barre est connue ; la sortie se fait à l'horizon, ou au stop de risque, supposé touché en premier. Elle
  compte chaque occurrence seule : deux occurrences proches comptent deux fois le même mouvement. Le
  laboratoire donne les deux comptes, par occurrence et sans chevauchement.
* **Doublons.** Les barres où plusieurs fiches du même sens sont déclenchées, et celles où l'autre sens
  l'est aussi, sont comptées : deux fiches déclenchées ensemble ne sont pas deux preuves indépendantes.
* **Lecture.** Les faits sont tirés des signes et des seuils de description, jamais d'un seuil nouveau :
  * brut contre elle, ou dans son sens mais sans payer les coûts ;
  * l'autre sens meilleur ;
  * filtre qui améliore ou dégrade le déclencheur seul ;
  * signe qui change sans chevauchement ;
  * stops atteints ;
  * régimes décrits meilleurs ou pires que sans elle.

  Le rapport ne change aucune fiche : une v2 s'écrit avant les séances qui la jugent.

## 12. Exigences et preuves

| Exigence | Preuve |
|---|---|
| Un événement options n'est connu que s'il pouvait être vu | `test_an_options_event_is_known_only_when_it_could_have_been_seen` |
| Incertitude groupée par séance, Student | `test_the_mean_error_is_clustered_by_session_and_the_interval_follows_student` |
| Avec deux séances, une erreur groupée proche de zéro ne fait jamais une hypothèse prometteuse (plancher classique, échelle de Student) | `test_with_two_sessions_a_clustered_error_near_zero_never_makes_a_promising_literal`, `test_the_error_is_never_below_the_conventional_one_and_the_score_has_one_scale_by_student` |
| La recherche et le laboratoire donnent le même score à un même littéral | `test_the_search_and_the_laboratory_give_one_literal_the_same_score` |
| Le résumé : un sens par événement, doublons exacts fusionnés, hypothèses classées par score, miroirs comptés | `test_the_summary_shows_each_event_once_by_its_best_side_and_ranks_the_hypotheses` |
| NEGATIVE exige d'être pire aussi dans la même période, comme son miroir | `test_negative_needs_to_be_worse_within_the_same_period_too_like_its_mirror` |
| La référence sans condition : ce que donnait n'importe quelle barre | `test_the_reference_says_what_any_bar_gave_without_condition` |
| Aucune position comptée deux fois | `test_an_event_study_counts_each_held_position_once` |
| L'heure de la journée retirée | `test_the_same_period_takes_the_hour_of_the_day_out` |
| Information mutuelle | `test_the_information_ranks_a_predictive_literal_above_noise` |
| Contrôle dans le même régime | `test_a_regime_cell_compares_with_the_same_regime_without_the_event` |
| Le walk-forward ne lit jamais la séance mesurée | `test_the_walk_forward_never_reads_the_session_it_measures` |
| Un modèle n'apprend jamais la séance qu'il prévoit | `test_each_model_is_judged_on_a_session_it_never_learned_from` |
| Statuts et raisons, effets plantés retrouvés, bruit indistinct | `test_promising_negative_indistinct_and_impossible_each_with_their_reasons`, `test_promising_needs_the_same_period_except_for_the_period_itself_and_is_marked_against_chance` |
| Rapports marqués NON VALIDÉ, tableaux complets, provenance | `test_every_report_is_exploratory_traced_and_every_table_is_complete`, `test_cli_writes_the_six_reports_their_tables_and_the_provenance` |
| Une configuration n'est connue que là où son moteur pouvait décider ; chaque barre une seule fois ; doublons comptés | `test_a_configuration_is_known_only_where_its_engine_could_decide_and_each_bar_counts_once` |
| A à F jugées avec les contrôles de tout événement (stops atteints, déclencheur seul, régimes, lecture) | `test_report_six_judges_each_configuration_with_the_checks_of_every_event` |
| Les vraies fiches lues par leur propre moteur ; une fiche d'une autre empreinte signalée non lue | `test_cli_reads_the_research_configurations_with_their_own_engine` |
| Aucune exécution d'ordres | Le module lit des tables et écrit des fichiers sur votre PC ; aucun appel réseau ni courtier dans `fluxes/discovery` |

## 13. Limites

* Exploratoire : toutes les séances sont décrites ensemble, et des centaines d'hypothèses sont regardées
  sur les mêmes séances. Le placebo et le walk-forward en mesurent l'effet sans l'annuler.
* Quelques séances, c'est quelques observations vraiment indépendantes : une hypothèse « prometteuse » sur
  5 séances peut disparaître à la sixième.
* Les régimes (volatilité, directionnalité, volume) ne sont connus que sur les séances qui ont assez de
  séances antérieures de référence : sur les premières séances, leurs littéraux ne comparent que 2 ou 3
  séances, et leur score est fortement réduit par Student. C'est voulu.
* Le glissement est une hypothèse fixe (`config/costs.yaml`) : vos exécutions manuelles peuvent coûter
  plus.
* Le laboratoire ne voit que ce que les moteurs mettent dans la table de fusion.
