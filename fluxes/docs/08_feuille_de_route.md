# 08 - Feuille de route

Numérotation du cahier des charges (chapitre 16, phases 0 à 8). Chaque exigence, avec son état et ses
preuves, est dans `09_matrice_de_conformite.md`. Au 2026-12-04, sur 783 exigences : 265 faites, 189
partielles, 329 à faire, aucune bloquée.

« Fait » veut dire : code écrit et testé, et pour une source, essayée sur vos données réelles. Cela ne
veut jamais dire « rentable ». Une configuration, une formule ou une confluence n'est jugée utile
qu'après une validation statistique indépendante (phase 6), hors échantillon et après coûts. Des
tests logiciels qui passent n'en disent rien.

## Objectif

FLUXES est un moteur quantitatif de recherche et d'aide à la décision pour ES et MES. Il mesure
plusieurs dimensions du marché, les confronte statistiquement, puis présente des scénarios
justifiés. L'order flow n'est qu'une de ces couches.

L'exécution reste entièrement manuelle : FLUXES ne contient aucune commande d'ordre.

## État par phase (2026-12-04)

| Phase | Contenu | État |
|---|---|---|
| 0 - Audit de l'environnement | PC Windows 11, Python 3.14, `C:\FLUXES` | **terminée** : installation et recettes faites sur votre PC |
| 1 - Architecture et contrats | modules, schémas, temps, unités, provenance, erreurs, stockage brut, configuration | **terminée** |
| 2 - FederGEX | SPX et SPY réels, champs, fraîcheur, limites de requêtes, archive brute | **opérationnelle en direct** ; sens des champs et règle des unités confirmés par le support (2026-12-04) ; restent l'unité et l'échéance des IV et quelques champs annexes |
| 3 - Futures via Quantower (Rithmic) | MBP-10 réel, Time & Sales avec côté agresseur fourni, rejeu | **opérationnelle en direct** ; restent une coupure de la connexion Rithmic et le roulement vers H7 |
| 4 - Moteurs analytiques | un moteur indépendant et testé par dimension | **en cours** : order flow v0 opérationnel en direct ; order flow v1 (4.4 complet), options, structure, volatilité et inter-marchés v1 écrits et testés sur données synthétiques, non validés (tableau suivant) |
| 5 - Multi-couches et multi-horizons | configurations A à F du cahier, contradictions, horizons scalping, intraday et day trading | **en cours** : contradictions v1 et sept fiches de configurations A à F v1 écrites et testées sur données synthétiques (2026-12-09), non validées ; leurs verdicts attendent les séances qui suivent |
| 6 - Validation quantitative | replay, in-sample, hors échantillon, walk-forward, ablation, robustesse, coûts | à faire : l'outillage peut se construire sur données synthétiques ; son verdict exige plusieurs semaines de données réelles |
| 7 - Interface | terminal en lecture seule | à faire, après des calculs validés |
| 8 - Mode ombre en direct | scénarios horodatés sans ordre, mesurés après coup | à faire |

Contrôleur de risque (chapitre 11) : la politique Apex est complète et vérifiée dans
`config/risk/apex_50k.yaml` (règles du texte officiel et vos limites internes, 2026-12-04). Le
contrôleur est avancé juste après la collecte (ordre révisé le 2026-12-05, ci-dessous). Il lira le
solde et le P&L de votre compte en lecture seule dans Quantower, par un composant séparé de la
passerelle de marché (décidé le 2026-12-04, voir `docs/01`).

## Dimensions à étudier et à combiner

| Dimension | Source réelle | Moteur | État |
|---|---|---|---|
| Time & Sales, delta, CVD | Quantower ; côté agresseur fourni, jamais estimé | order flow v0 | opérationnel en direct |
| Footprint | idem | order flow v0 ; déséquilibres v1 | v0 en direct ; v1 testé, non validé |
| Carnet MBP-10, liquidité | Quantower, 10 niveaux par prix (MBP, pas MBO) | order flow v0 ; flux du carnet v1 | v0 en direct ; v1 testé, non validé |
| Absorption, pulling et stacking | dérivés des deux lignes précédentes | order flow v1 | testé, non validé ; les annulations sont estimées |
| Structure des prix, VWAP | transactions enregistrées | Market Structure (4.5) | v1 écrite, testée sur données synthétiques, non validée |
| Volatilité et régimes | transactions enregistrées ; volatilité implicite FederGEX par strike (sens confirmé ; unité et échéance non précisées) | Volatility & Regime (4.6) | v1 sur les transactions écrite, testée sur données synthétiques, non validée ; régimes indéterminés jusqu'à environ 4 à 7 séances ; IV FederGEX pas encore utilisée |
| Options SPX et SPY | FederGEX, voir ci-dessous | Options, Gamma Dynamics, Greeks (4.1 à 4.3) | ingestion en direct ; moteurs v1 écrits, testés sur données synthétiques, non validés ; variations, niveaux et impulsions indéterminés jusqu'à environ 4 à 7 séances ; positions du spot et signes disponibles dès la première minute |
| Relation ES et SPX | spot FederGEX à l'heure du snapshot, dernière transaction ES à cette heure | Cross-Market (4.7) | v1 écrite, testée sur données synthétiques, non validée ; en rejeu seulement ; jamais un strike SPX recopié en niveau ES : zone avec son incertitude, refusée si elle est trop large |

Champs FederGEX vus dans les vraies réponses, et dont le sens est confirmé par écrit par le support
(2026-12-04) :

* zero gamma, gamma majeurs positif et négatif, GEX net par volume et par OI ;
* gamma par strike ;
* Flow (variations les plus significatives) et Build (cumul du GEX Volume depuis l'ouverture) ;
* DEX, Vanna et Charm, SPX et SPY seulement : profil par strike, agrégats et extrêmes ;
* volatilité implicite des calls et des puts par strike, quand elle est disponible ; son unité et
  son échéance ne sont pas précisées ;
* fraîcheur et horodatages.

Règles d'usage pour les moteurs options :

* les expositions sont dans l'échelle propre au fournisseur : jamais converties en dollars, jamais
  comparées ni additionnées d'une exposition à l'autre ;
* formules et conventions de signe ne sont pas divulguées : aucune lecture directionnelle d'un signe
  sans validation statistique ;
* ce sont des expositions modélisées, pas un relevé des positions des teneurs de marché.

Limites de FederGEX :

* ses données ne couvrent que la séance régulière américaine ;
* seul l'instantané courant est documenté ; sans collecte par FLUXES, il n'y a pas d'historique
  options.

## Architecture de recherche à construire (phases 5 et 6)

1. **Moteurs indépendants.** Chacun a son paquet, sa formule documentée et ses tests. Ses sorties
   sont horodatées (heure de l'événement et heure de calcul) et portent leur provenance et leur
   qualité. L'order flow et FederGEX suivent déjà ce contrat.
2. **Données normalisées et analytiques** (chapitre 9), stockées en colonnes et séparées du brut.
   * Une table de caractéristiques par barre et par instrument, où chaque dimension se joint à date :
     une valeur n'entre qu'après son heure de calcul, pour qu'il n'y ait aucune anticipation.
   * Une valeur manquante reste indisponible ; elle n'est jamais remplie.
3. **Résultats futurs** dans une table séparée : rendement, MFE et MAE par horizon, en ticks, après
   coûts. Les caractéristiques ne les voient jamais. Version 1 écrite le 2026-12-07
   (`fluxes orderflow rejouer --resultats`, `docs/formulas/resultats_futurs_v1.md`).
4. **Registre des configurations** (chapitre 12). Chaque configuration a :
   * un identifiant et une version ;
   * une hypothèse, des entrées, des paramètres et des règles ;
   * ses jeux de données ;
   * ses résultats, en ajout seul.
5. **Moteur de validation** (chapitre 10) :
   * découpage chronologique, walk-forward avec purge entre apprentissage et test ;
   * une période finale hors échantillon, jamais utilisée pour régler ;
   * ablation : chaque configuration comparée à elle-même privée d'une couche (options, order flow,
     structure, volatilité), et configurations A à F comparées entre elles ;
   * sensibilité des paramètres ;
   * tests multiples, en déclarant le nombre de configurations essayées ;
   * intervalles de confiance ;
   * résultats par session et par régime, après commissions et glissement.
6. **Mode ombre.** Les scénarios du direct sont horodatés puis mesurés après coup, sans ordre.

## Chemin critique : les données

Aucune validation statistique n'est possible avant plusieurs semaines de données réelles. Chaque
séance non enregistrée est perdue pour le contexte options.

À chaque séance régulière, une seule commande suffit : `fluxes seance` (2026-12-05).

1. **Contrôles avant le départ.**
   * Clé FederGEX présente et port de la passerelle libre.
   * Place sur le disque, estimée d'après le débit de vos propres archives.
   * Écart de l'horloge du PC, mesuré auprès d'un serveur de temps et jamais corrigé. Hors
     tolérance, la séance ne part pas sans `--malgre-horloge`.
2. **Les deux suivis côte à côte.** Le suivi FederGEX (affichage calme) et le suivi order flow
   tournent chacun dans son propre processus : l'arrêt de l'un n'arrête pas l'autre. Le suivi
   order flow calcule aussi la structure de marché v1 et range le résumé de la journée.
3. **Arrêt en fin de séance régulière** : 16:00 New York par défaut, ou `--jusqua` / `--duree`.
   Avec une heure de fin, l'order flow continue 15 s de plus : la barre de 15:59 se ferme
   d'elle-même, et les plus haut, plus bas et dernier prix de la séance restent complets.
4. **Inventaire du jour** (aussi seul : `fluxes inventaire`), puis un bilan dans
   `reports/seance/`. Pour chaque flux, il donne :
   * la part de la séance réellement utilisable ;
   * chaque trou, avec son heure et sa cause ;
   * les segments non scellés ou corrompus.

État : écrit et testé sur données synthétiques, **pas encore essayé sur votre PC**. Les deux
commandes séparées (`fluxes federgex suivre`, `fluxes orderflow suivre`) restent le repli.

Resynchroniser l'horloge du PC avant la séance (`w32tm /resync`). Idéalement, enregistrer aussi la
nuit, pour les plus hauts et plus bas de la nuit et de la veille. Lancer la collecte au moins une
heure avant l'ouverture (08:30 New York, en général 14:30 à Paris) : sinon la première heure n'a pas
de volatilité longue, qui demande 60 barres de suite (`docs/formulas/volatility_v1.md`, § 13). Une
heure de séance ES en milieu de journée occupe environ 42 Mo d'archive compressée ; l'ouverture est
plus chargée.

## Ordre de construction (révisé le 2026-12-07, à votre demande)

Votre évaluation Apex dure encore une trentaine de jours, soit environ 18 séances régulières :

* Noël et le jour de l'an sont fermés ;
* le 24 décembre est écourté ;
* le roulement de ESZ6 vers ESH7 a lieu vers le 10 décembre.

C'est trop peu pour valider statistiquement une configuration. Pendant l'évaluation, toutes les
analyses de FLUXES restent donc des recherches (`RESEARCH_ONLY`), jamais des signaux.

Le 2026-12-07, vous avez demandé de développer d'abord les moteurs quantitatifs des chapitres 4 à 6,
avec tous leurs éléments, pour que chaque dimension soit mesurée et combinable sur les rejeux. Le
contrôleur de risque passe donc après eux ; il reste obligatoire avant toute application, même en
mode ombre. Chemin convenu pour une configuration : la trouver sur les rejeux, la figer, la vérifier
hors échantillon, la suivre en mode ombre, puis seulement l'appliquer à 1 MES, risque au plus 250 $.

Le 2026-12-08, vous avez ajouté deux règles :

* chaque moteur construit est suivi de sa vérification sur les données réelles disponibles, pas
  seulement sur des données synthétiques ;
* aucune confluence n'est jugée pertinente ou rentable sans comparaison statistique indépendante
  (`docs/05`).

1. Collecte de séance en une commande (`fluxes seance`) : écrite et testée ; utilisée chaque
   séance à partir du 2026-12-08. L'order flow v1 est stabilisé (rejeu réel fait) ; reste son gel.
2. Moteurs quantitatifs des chapitres 4 à 6, dans cet ordre :
   * **Market Structure (4.5)** : écrit et testé sur données synthétiques le 2026-12-07
     (`docs/formulas/market_structure_v1.md`) ; il tourne avec `fluxes orderflow suivre` et
     `rejouer`. Reste son rejeu sur un enregistrement réel.
   * **Rejeu commun** de tous les moteurs sur un enregistrement. Fait le 2026-12-07 : les résultats
     futurs de chaque barre et de chaque événement, par horizon (30 s à la fin de séance), après
     coûts, avec `fluxes orderflow rejouer --resultats`. Les réponses FederGEX archivées des mêmes
     jours y sont fusionnées dans l'ordre du temps depuis le 2026-12-08 (contexte options de chaque
     observation, événements options devenus observations), puis les conditions inter-marchés
     (4.7). La table de fusion à date existe depuis le 2026-12-08 (ci-dessous).
   * **Volatility & Regime (4.6)** : écrit et testé sur données synthétiques le 2026-12-08
     (`docs/formulas/volatility_v1.md`) ; il tourne avec `fluxes orderflow suivre` et `rejouer`.
     Les résultats futurs sont aussi répartis par période de la journée et par régime. Les
     régimes restent « indéterminés » jusqu'à environ 4 à 7 séances enregistrées.
   * **Options (4.1 à 4.3)** : écrits et testés sur données synthétiques le 2026-12-08
     (`docs/formulas/options_v1.md`), sur les champs FederGEX réels uniquement ; ils tournent avec
     `fluxes federgex suivre` (donc `fluxes seance`) et `fluxes federgex rejouer`, et donnent leur
     contexte aux observations ES de `fluxes orderflow rejouer --resultats`. Leur vérification sur vos
     réponses réelles archivées est écrite et testée sur données synthétiques le 2026-12-08 :
     `fluxes valider options` (cohérence des horodatages, fraîcheur, changements de régime,
     déterminisme, `docs/formulas/validation_options_v1.md`). Restent son lancement sur votre PC et
     le rejeu de vos réponses réelles, qui construit la référence des séances précédentes.
   * **Cross-Market (4.7)** : écrit et testé sur données synthétiques le 2026-12-08
     (`docs/formulas/cross_market_v1.md`) ; il tourne avec `fluxes orderflow rejouer --resultats`
     (en rejeu seulement : les deux flux sont collectés par deux processus séparés). Sa vérification
     sur vos enregistrements est `fluxes valider intermarche` : paires, décalage d'horloge, basis,
     correspondance, couverture. Restent son lancement sur votre PC, puis plusieurs séances des deux
     flux.
   * **Cadre de fusion** : écrit et testé sur données synthétiques le 2026-12-08.
     * La table à date (`docs/formulas/fusion_v1.md`) met une ligne par barre ES de la séance,
       réunissant order flow, volatilité, structure, GEX, Gamma Dynamics, Greeks et inter-marchés.
       Elle est écrite par `fluxes orderflow rejouer --resultats`.
     * Le protocole des confluences gelées (`docs/formulas/confluences_v1.md`) s'utilise avec
       `fluxes confluences geler` puis `evaluer`.
     * Restent vos premières hypothèses à geler, puis leur jugement sur les séances qui suivent le
       gel.
   * Order flow 4.4 : les 14 éléments qui restaient (accélérations, divergences delta/prix,
     changements de déséquilibre du carnet…) sont écrits et testés, non validés.
   * **Chapitres 5 et 6** : le moteur de contradictions et les configurations A à F v1 sont écrits
     et testés sur données synthétiques (2026-12-09), non validés. Leurs sept fiches
     (`research/specs/`) sont jugées sur les séances qui suivent leur écriture
     (`fluxes configurations evaluer`). Reste la sélection des horizons.
3. Registre des configurations et moteur de validation. Le gel des confluences et leur jugement
   hors échantillon, avec ablation et correction des tests multiples, existent depuis le
   2026-12-08 ; le registre des configurations complètes (entrée, invalidation, sortie) depuis le
   2026-12-09 (`research/specs/`, `docs/formulas/configurations_v1.md`). Restent :
   * le walk-forward ;
   * la robustesse et la sensibilité des paramètres.

   Ils sont testés sur données synthétiques, puis appliqués quand l'historique suffit.
4. Contrôleur de risque Apex, déterministe et sans aucune action sur le compte : le contrôle d'un
   plan avant l'entrée est écrit et testé (`fluxes risque evaluer`) ; le suivi en séance attend le
   lecteur de compte.
   * **Contrôle d'un plan avant l'entrée.** La perte au stop vaut distance × taille × valeur du
     tick, plus commissions et glissement supposé ; elle doit rester au plus à 250 $. Sont aussi
     contrôlés :
     - l'objectif gain/risque ;
     - le budget restant du jour ;
     - les pertes consécutives ;
     - la distance au seuil de liquidation ;
     - le temps restant avant 16:59.
   * **Suivi en séance** (seuil suiveur, pertes du jour, alertes). Il demande le lecteur de compte
     en lecture seule : un composant séparé de la passerelle de marché, à essayer sur votre compte.
5. Ensuite, dans l'ordre :
   * mode ombre ;
   * moteur de décision ;
   * interface.
