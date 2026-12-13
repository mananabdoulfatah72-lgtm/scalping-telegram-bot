# Interactions v1 : conditions seules, par deux et par trois, par familles de sources (phase 4)

Commande : `uv run fluxes recherche interactions [--tables FICHIER ...] [--empreinte EMPREINTE]
[--barres DOSSIER] [--sans-seance AAAA-MM-JJ ...] [--tirages 1999] [--graine 20261213]
[--max-conjonctions 8000] [--sans-triplets] [--coeurs 1] [--sans-fichier]`

**Statut : EXPLORATOIRE - NON VALIDÉ.** Les niveaux 1 et 2 décrivent les séances enregistrées. Aucun
n'est une validation : seul le protocole gelé (`confluences_v2`), sur les séances APRÈS un gel, donne le
niveau 3. La commande ne gèle rien. Elle n'écrit ni dans la bibliothèque, ni dans le registre des confluences
gelées, ni dans les moteurs. Elle peut proposer au plus cinq candidates dans `a_geler.yaml` (section 12) :
c'est vous qui décidez de les geler, ou non. Aucun ordre n'est jamais envoyé.

Code : `src/fluxes/discovery/interactions.py` (calculs, purs) et `src/fluxes/discovery/interaction_render.py`
(rapports). Les études d'événements de la phase 3 (`event_stats.run`) sont réutilisées sans changement de
logique ; seul un champ s'ajoute (`hour_z`, la statistique réduite par le placebo de la même heure). Tests :
`tests/unit/test_interactions.py`.

## 1. Sorties

Dans `reports/recherche/<date_heure>/` (un nouveau dossier à chaque fois, jamais un ancien) :

* `5_interactions.md` : ce qui est testé, le hasard sur toute la famille, les niveaux 3, 2 et 1 (une ligne
  par groupe de trades, section 6), le détail par séance et par période, les candidates au gel, le reste,
  les limites, la commande pour reproduire ;
* `5_hypotheses.csv` : TOUTES les hypothèses (négatives et inévaluables comprises, avec leur raison) ;
* `5_pistes.csv` : les pistes des niveaux 1 et 2 avec leurs mesures et ce qui leur manque ;
* `6_sources.md` et `6_sources.csv` : valeur ajoutée de chaque famille de sources par rapport à ES seul ;
* `a_geler.yaml` : seulement si une piste satisfait la règle de la section 12 ;
* `provenance.json` : formule, tables lues, séances laissées de côté, candidates au gel, tirages, graine,
  plafond, cœurs.

`--sans-fichier` : console seulement, rien n'est écrit.

`--sans-seance AAAA-MM-JJ` (répétable) : la séance est retirée AVANT tout calcul (mêmes règles, mêmes
tirages, une séance de moins), par exemple une séance partielle qui fausse le placebo de la même heure
(diagnostic `uv run fluxes recherche heure`, `etudes_evenements_v1.md` section 12). Une date absente des
tables, mal écrite, ou qui ne laisse aucune séance est refusée. Le rapport, sa commande et `provenance.json`
disent quelles séances ont été laissées de côté.

## 2. Données lues et sources

Les mêmes observations que la phase 3 : tables de fusion des rejeux, conditions du laboratoire, événements
options SPX et SPY du protocole v2, configurations A à F, horizons des études d'événements
(`config/decouverte.yaml`). Chaque condition est rangée dans une source :

| Famille de la condition | Source |
|---|---|
| temps, structure, volatilité, autre | ES |
| orderflow (événements du moteur, mesures de la phase 2) | OF |
| options (états des moteurs options), intermarché, événements SPX | SPX |
| événements SPY | SPY |
| configurations A à F | CONF (à part) |

Les états options viennent du canal de contexte des moteurs options : SPX par défaut, d'où leur source.

Une conjonction appartient à la plus petite famille A à H qui contient toutes ses sources : A ES seul,
B ES + OF, C ES + SPX, D ES + SPY, E ES + SPX + SPY, F ES + OF + SPX, G ES + OF + SPY, H ES + OF + SPX + SPY.

**Mesures order flow continues (`--barres DOSSIER`).** Le dossier d'une phase 2 lancée avec ses barres
(`2_dimensions_par_barre.csv`). Pour chaque variable testée en signe ou en amplitude, deux conditions :
`mesure_<nom> = HAUT` (dans le tiers haut de TOUTES les barres ANTÉRIEURES, la séance en cours comprise)
et `= BAS` (tiers bas). Une barre sans mesure, ou avec moins de 120 valeurs antérieures, reste inconnue :
rien n'est deviné ni pris dans le futur. La nature de chaque variable (BRUTE, CALCULÉE, APPROXIMATION) reste
celle du registre de la phase 2 : une approximation ne devient pas une mesure du carnet.

## 3. Conjonctions : choisies sur leur support, jamais sur leurs résultats

Une paire ou un triplet de conditions est soutenu quand :

* ses conditions viennent de groupes différents (jamais deux valeurs d'une même dimension) ;
* il tient sur au moins 20 barres, et on sait qu'il ne tient pas sur au moins 20 autres ;
* il tient dans au moins 3 séances ;
* il tient sur strictement moins de barres que chacune de ses parties (et, pour un triplet, que chacune de
  ses paires) : une conjonction égale à une partie n'apporte rien.

Au-delà de `--max-conjonctions` (8000), chaque famille de sources reçoit à tour de rôle une part égale ;
dans une famille, deux paires pour un triplet, les plus fréquentes d'abord (égalités : par numéro de
condition). Les résultats ne sont jamais lus pour choisir. Le rapport compte, par famille et par taille, les
conjonctions soutenues, testées et non testées (à faire). Pour la mémoire, seuls les triplets que ce choix
peut prendre sont gardés (les plus soutenus de chaque famille, au plus le plafond) : le choix est identique
(test `test_keeping_only_the_selectable_triplets_changes_nothing_to_the_choice`).

`--sans-triplets` : paires seulement.

## 4. Statistique et corrections sur toute la famille

Chaque condition seule et chaque conjonction est une condition des études d'événements de la phase 3
(`docs/formulas/etudes_evenements_v1.md`) : les deux sens, chaque horizon, le net après les coûts de la
position MES, le placebo du décalage (`--tirages`), le placebo de la même heure (toutes les permutations des
séances à la même seconde de New York quand il y en a au plus 40 320), les intervalles par rééchantillonnage.

Le calcul se fait par blocs de 400 conditions avec la même graine, donc les mêmes tirages dans chaque bloc :
les dépassements et le maximum de la statistique réduite se combinent exactement sur la famille ENTIÈRE
(conditions seules, paires et triplets ensemble). Puis :

* Benjamini-Hochberg (FDR 5 %) sur les p du décalage, et séparément sur ceux de la même heure ;
* Westfall-Young max-T : p d'ensemble de chaque hypothèse = part des tirages dont la plus grande statistique
  réduite de la famille atteint la sienne (`family_p`, `hour_family_p`) ;
* verdicts avec la règle de la phase 3 (au-delà de l'ensemble, au-delà du FDR, hasard, inévaluable).

Avec 1999 tirages, le p minimal vaut 1/2000. Le contrôle d'ensemble reste fiable au seuil de 5 %. Le FDR ne
retient rien tant que moins de m / (0,05 × 2000) hypothèses atteignent ce p minimal (m hypothèses testées) :
il est rapporté, il ne compte pas dans les niveaux. Le rapport donne ce nombre.

## 5. Niveaux (règles fixées avant toute donnée)

**Niveau 3 - validé.** Jamais ici. Seul `uv run fluxes confluences evaluer` sur les séances APRÈS un gel,
coûts compris, selon le protocole gelé.

**Niveau 2 - prometteur, à valider.** Toutes ces conditions :

1. net moyen positif dans l'étude d'événements ET sur les trades sans chevauchement ;
2. au moins 20 trades sans chevauchement, sur au moins 4 séances ;
3. positif dans au moins deux séances sur trois (arrondi au-dessus) et signe stable (phase 3) ;
4. facteur de profit d'au moins 1,3 ;
5. positif à l'horizon voisin (le plus faible des deux voisins) ;
6. placebo de la même heure : p <= 5 % ;
7. contrôle d'ensemble sur toute la famille (max-T, décalage) : p <= 5 % ;
8. pour une conjonction : elle bat sa meilleure partie (z de Welch >= 1,96, section 6).

**Niveau 1 - piste exploratoire.** Net moyen positif (étude et trades), au moins 8 trades sur 3 séances, un
des deux placebos à p <= 5 % AVANT correction et, pour une conjonction, un apport positif sur sa meilleure
partie. La colonne « ce qui manque » dit ce qui la sépare du niveau 2.

**Repère du hasard.** Le rapport et la console donnent le nombre d'hypothèses à p <= 5 % au décalage dans
les données et en médiane sous le hasard seul : tant que l'écart est faible, la plupart des pistes de
niveau 1 sont attendues du hasard. Les pistes ne disparaissent pas pour autant : elles se trient.

## 6. Mesures de chaque piste

* **Trades sans chevauchement** : une position à la fois ; un signal pendant un trade ouvert (même séance,
  avant la fin de l'horizon) est ignoré.
* Net par trade MES après coûts (commission aller-retour et glissement d'un tick par côté), total MES, total
  ES équivalent (mêmes ticks avec les coûts ES, pour illustration : au stop de risque MES, un ES risque dix
  fois plus), gagnants, facteur de profit, pire creux de la courbe cumulée, MFE et MAE moyens (ticks),
  quartiles, détail par séance et par période de la journée.
* **Apport sur la meilleure partie** : la partie (condition seule, ou paire d'un triplet) au meilleur net
  moyen ; trades de la conjonction contre trades de cette partie là où la conjonction ne tient PAS ; écart des
  moyennes et z de Welch.
* **Groupe (variantes)** : les pistes qui prennent exactement les mêmes trades (même sens, même horizon,
  mêmes barres de départ) forment un groupe, numéroté dans l'ordre des pistes. Le rapport et la console
  listent la première de chaque groupe et le nombre de variantes ; `5_pistes.csv` les garde toutes. Deux
  formulations des mêmes trades ne sont qu'une observation.
* **Sans sa meilleure séance** : net par trade une fois retirés les trades de la séance au meilleur total ;
  une piste portée par une seule journée y devient faible ou négative.
* **Autres jours, même heure** : pour chaque trade, net moyen du même sens et du même horizon sur toutes les
  barres éligibles des AUTRES séances qui commencent à 15 minutes près (900 s, `same_hour_window`) de son
  heure de New York ; moyenne sur les trades. C'est ce que l'heure seule a donné ailleurs. **Écart** : net
  par trade de la piste moins cette référence. Une piste qui ne fait que suivre une heure favorable de
  l'échantillon a un écart proche de zéro.
* **Chaque condition retirée (la plus faible)** : pour une conjonction, on retire tour à tour chacune de ses
  conditions ; pour chaque reste, trades de la conjonction contre trades du reste là où la conjonction ne
  tient pas (même calcul que l'apport) ; on garde le plus faible des écarts et son z. C'est le test du
  protocole gelé : une condition qui n'apporte rien fait échouer la confluence.

## 7. Valeur ajoutée par famille de sources (rapport 6)

* Par famille A à H et configurations : hypothèses testées, part à p <= 5 % (décalage, même heure), pistes
  des niveaux 1 et 2.
* **Ridge hors séance** sur les conditions SEULES de chaque famille (pénalité fixe du laboratoire) : chaque
  séance est exclue à son tour ; le modèle appris sur les autres choisit, barre par barre, le sens qu'il
  attend positif sur la séance qu'il n'a pas vue. Net par séance et corrélation prédite / réalisée, lus
  contre la famille A (ES seul) et contre « toujours acheter » et « toujours vendre ». Les barres qui se
  chevauchent comptent chacune : totaux gonflés, comparables entre familles, ce n'est pas une stratégie.

## 8. Reproduction

Mêmes tables, même empreinte des moteurs, même graine, mêmes options : mêmes nombres. La commande exacte est
écrite en fin de rapport et dans `provenance.json`.

## 9. Coût du calcul

Un cœur par défaut (`--coeurs`), avancement affiché toutes les 30 s. Mesuré ici sur des données synthétiques
de six séances : 2220 conditions sur 2 horizons en 19 s et 280 Mo ; la recherche du support sur
470 conditions (plus de trois millions de triplets soutenus) en 26 s et 160 Mo. Sur les archives réelles
(jusqu'à 8000 conjonctions sur tous les horizons), compter quelques minutes sur un cœur. Les groupes, la
référence de la même heure et le retrait de chaque condition ne sont calculés que pour les pistes : mesuré
ici, 4 s pour 1763 pistes sur deux horizons (un cœur).

## 10. Exigences de la directive et preuves

| Exigence | Où | Preuve |
|---|---|---|
| Familles A à H, apport réel par rapport à ES seul | `FAMILY_SETS`, `models` | test du modèle B meilleur que A quand l'order flow porte l'effet |
| Seules, paires, triplets si les observations le permettent | `candidates`, `select` | tests du support et du partage du plafond |
| Ne pas présumer l'intérêt d'une combinaison | `_increment`, critère 8 | une paire sans apport reste au niveau 1 |
| Pistes exploratoires montrées, jamais présentées comme validées | `_level`, rapport 5 | niveaux 1, 2 et 3 séparés ; niveau 3 vide ici |
| Pas de résultat positif fabriqué | `select` sans résultats, max-T | le hasard seul ne donne aucun niveau 2 (test) |
| Corrections sur toute la famille | `_combine`, `_corrected` | mêmes résultats avec des blocs de 3 ou de 400 (test) |
| Aucune fuite de données futures | `with_flow_measures` | changer une barre future ne change pas les tiers passés (test) |
| Coûts réalistes | `obs.net`, `EsTerms` | net MES après coûts ; ES équivalent calculé (test) |
| Un cœur, PC frais | `threadpool_limits` | `--coeurs 0` refusé (test) |
| Doublons montrés comme une seule observation | `classify` (groupes), `distinct` | une copie d'une condition tombe dans le même groupe (test) |
| Référence de l'heure sur les autres jours | `_same_hour` | un effet de l'heure seule est retrouvé, une séance seule ne donne rien (test) |
| Le retrait de chaque condition, comme au gel | `_ablation` | la paire plantée perd à chaque retrait (test) |
| Séance partielle laissée de côté sans toucher aux règles | `--sans-seance`, `_studied_observations` | date absente ou mal écrite refusée ; avec `--barres`, les tiers se forment sans la séance retirée (tests) |
| Gel jamais automatique, règle fixée d'avance | `freeze_shortlist`, `_freeze_choice` | `a_geler.yaml` accepté tel quel par le gel ; une confluence gelée n'est plus proposée (test) |

## 11. Limites

* Six séances : le placebo de la même heure ne descend pas sous 1/720 ; une piste de niveau 1 ou 2 reste un
  résultat d'exploration, souvent gonflé (malédiction du gagnant).
* Les conjonctions non testées faute de plafond restent à faire (comptées dans le rapport).
* Les mesures order flow continues n'entrent qu'avec `--barres`.
* Pas d'apprentissage non linéaire : avec six séances, un modèle plus riche apprendrait le bruit ; la ridge
  hors séance sert de référence, pas de stratégie.
* NQ et MNQ : aucune donnée enregistrée, rien n'est testé.
* La référence de la même heure est une moyenne sur peu de séances (cinq autres au plus avec six) : elle
  écarte les pistes qui suivent l'heure, elle ne prouve pas qu'une piste en est indépendante.
* Les candidates au gel sont choisies sur les séances déjà vues : la règle les trie, elle ne les valide
  pas. Leur net observé est attendu plus haut que ce qu'elles donneront (malédiction du gagnant).

## 12. Liste à geler (`a_geler.yaml`)

Règle fixée avant de la lancer, jamais ajustée après observation. Une piste est candidate si :

1. elle est de niveau 1 ou 2 ;
2. son placebo de la même heure donne p <= 5 % ;
3. chacune de ses conditions peut être nommée par une confluence : un état (jamais une mesure de la phase 2,
   `mesure_*`), un événement du flux ES (order flow, structure, volatilité) ou des moteurs options ; jamais
   une configuration A à F (jugée par sa propre commande) ;
4. pour une conjonction : chaque condition retirée lui fait perdre (le plus faible écart de la section 6
   est positif) ;
5. elle reste positive sans sa meilleure séance ;
6. elle fait mieux que les autres jours à la même heure (écart positif) ;
7. une seule par groupe de trades, la première dans l'ordre des pistes (niveau 2 d'abord, puis borne basse
   du net moyen) ;
8. au plus cinq (`FREEZE_MAX`), dans cet ordre ;
9. chacune est contrôlée comme au gel (format, vocabulaire, bornes des jours d'évaluation de
   `config/confluences.yaml`) et comparée au registre : une confluence déjà gelée (mêmes conditions, même
   sens, même horizon, quel que soit son nom) n'est jamais proposée. Les écartées sont listées avec leur
   motif dans la section 7 du rapport.

Le fichier est au format de `uv run fluxes confluences geler --fichier` (protocole `confluences_v2`) :
identifiant (celui du laboratoire pour une condition seule ; `P4-` suivi des mots des conditions, du sens,
de l'horizon et de six caractères de l'empreinte du contenu pour une conjonction), hypothèse en clair,
instrument, position, sens, horizon, jours d'évaluation (`prospective_days` de `config/discovery.yaml`),
conditions. Chaque candidate porte en commentaire ce qui a été observé, marqué EXPLORATOIRE. L'en-tête
rappelle que chaque confluence gelée entre dans la correction de Holm de TOUTES les confluences gelées :
geler davantage relève la barre de celles déjà gelées. Une confluence est jugée sur les séances APRÈS le
jour de son gel (date de New York), jamais modifiée ensuite. La commande avertit aussi quand l'empreinte des
moteurs des tables étudiées diffère de la configuration actuelle : gelées maintenant, les candidates seraient
jugées avec les moteurs actuels.
